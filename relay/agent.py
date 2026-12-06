# -*- coding: utf-8 -*-
"""Agent 核心引擎 —— 1:1 移植自原版 RelayAgentEngine.swift（类名 AgentEngine，
按 D-2 裁决使用 ContentView 引用的 RelayAgentEngine）。

行为与原版逐行对应（含全部"怪癖"，详见 docs/checklists/移植决策基准.md）：
- plan() 请求模型后丢弃输出，返回硬编码示例计划
- observe() 每轮调用两次
- recover() 恒 False
- currentTask 为值语义：@Published 不更新 -> 面板计划列表为空，state 正常更新
"""
from __future__ import annotations

import asyncio
import datetime as dt
import threading
import uuid

from PySide6.QtCore import QObject, Signal

from .automation import AutomationLayer
from .memory_store import MemoryStore
from .models import (ActionStatus, ActionType, AgentAction, AgentStateKind,
                     AgentTask, ChatMessage, ChatOptions, MessageRole,
                     Observation, SystemInfo, StreamEvent, StreamEventType)
from .providers.manager import ProviderManager
from .search.manager import SearchManager
from .models import now


class RelayAgentEngine(QObject):
    state_changed = Signal()
    current_task_changed = Signal()
    observations_changed = Signal()
    error_message_changed = Signal()

    def __init__(self, memory_store: MemoryStore, provider_manager: ProviderManager,
                 search_manager: SearchManager, automation: AutomationLayer,
                 parent: QObject | None = None):
        super().__init__(parent)
        self._memory_store = memory_store
        self._provider_manager = provider_manager
        self._search_manager = search_manager
        self._automation = automation
        self._state: AgentStateKind = AgentStateKind.idle
        self._failed_error: str | None = None
        self._current_task: AgentTask | None = None
        self._observations: list = []
        self._error_message: str | None = None
        self._stop_flag = False
        self._thread: threading.Thread | None = None

    # -- 原版 @Published 属性 --
    @property
    def state(self) -> AgentStateKind:
        return self._state

    @state.setter
    def state(self, v: AgentStateKind):
        self._state = v
        self.state_changed.emit()

    @property
    def failed_error(self) -> str | None:
        return self._failed_error

    @property
    def current_task(self) -> AgentTask | None:
        return self._current_task

    @current_task.setter
    def current_task(self, v: AgentTask | None):
        self._current_task = v
        self.current_task_changed.emit()

    @property
    def observations(self) -> list:
        return self._observations

    @property
    def error_message(self) -> str | None:
        return self._error_message

    @error_message.setter
    def error_message(self, v: str | None):
        self._error_message = v
        self.error_message_changed.emit()

    # -- 原版 startTask / stopTask --
    def start_task(self, goal: str):
        task = AgentTask(goal=goal)
        self.current_task = task
        self.state = AgentStateKind.observing
        self._stop_flag = False
        self._thread = threading.Thread(target=self._run_loop, args=(task,), daemon=True)
        self._thread.start()

    def stop_task(self):
        self._stop_flag = True
        self.current_task = None
        self.state = AgentStateKind.idle

    def _run_loop(self, task: AgentTask):
        try:
            asyncio.run(self._task_loop(task))
        except Exception as e:
            print(f"⚠️ Agent 循环异常: {e}")
            self.state = AgentStateKind.failed
            self._failed_error = str(e)
            self.state_changed.emit()

    # -- 核心循环：Observe -> Plan -> Act -> Verify -> Recover（原版逐行对应） --
    async def _task_loop(self, task: AgentTask):
        while (not task.is_completed and not task.has_failed
               and not self._stop_flag and self._current_task is task):
            try:
                # 1. Observe
                self._set_state(AgentStateKind.observing)
                observation = await self._observe()
                self._observations.append(observation)
                self.observations_changed.emit()

                # 2. Plan（原版: 第二次 observe 作为参数）
                self._set_state(AgentStateKind.planning)
                plan = await self._plan(goal=task.goal,
                                        observation=await self._observe(),
                                        history=task.actions)
                task.actions = plan
                task.currentActionIndex = 0

                # 3. Act + Verify 循环
                for index, action in enumerate(list(plan)):
                    if self._current_task is not task or self._stop_flag:
                        break
                    task.currentActionIndex = index

                    self._set_state(AgentStateKind.acting)
                    action.status = ActionStatus.executing
                    result = await self._act(action)
                    action.status = ActionStatus.completed
                    action.result = result

                    self._set_state(AgentStateKind.verifying)
                    verified = await self._verify(action, expected_result=result)
                    if not verified:
                        self._set_state(AgentStateKind.recovering)
                        recovered = await self._recover(action, error="验证失败")
                        if not recovered:
                            raise RuntimeError("恢复失败")

                self._set_state(AgentStateKind.completed)
                task.state = AgentStateKind.completed.value
            except Exception as e:
                msg = str(e)
                self.state = AgentStateKind.failed
                self._failed_error = msg
                self.state_changed.emit()
                task.state = AgentStateKind.failed.value

    def _set_state(self, s: AgentStateKind):
        self.state = s

    # -- Observe（原版: SystemInfo 传 0） --
    async def _observe(self) -> Observation:
        snapshot = None
        try:
            snapshot = await self._automation.capture_screen()
        except Exception:
            snapshot = None
        windows = await self._automation.get_open_windows()
        active_app = await self._automation.get_active_application()
        clipboard = await self._automation.get_clipboard()
        selected = await self._automation.get_selected_text()
        return Observation(
            timestamp=now(), screenSnapshot=snapshot, activeApp=active_app,
            openWindows=windows, clipboardContent=clipboard, selectedText=selected,
            systemInfo=SystemInfo(cpuUsage=0, memoryUsage=0, diskSpace=0))

    # -- Plan（原版: 先请求后端，丢弃输出，返回硬编码示例计划） --
    async def _plan(self, goal: str, observation: Observation, history: list) -> list:
        backend = self._provider_manager.selected_backend
        if backend is None:
            raise RuntimeError("未配置模型 Provider")

        system_prompt = (
            "You are Relay, an AI agent that controls macOS. "
            "Generate a sequence of actions to achieve the user's goal.\n"
            f"Available action types: {', '.join(a.value for a in ActionType)}\n"
            f"Current observation: Active app: {observation.activeApp or 'none'}, "
            f"Windows: {', '.join(f'{w.appName}: {w.windowTitle}' for w in observation.openWindows)}\n"
            f"History: {'; '.join(f'{a.type.value}: {a.description}' for a in history)}\n"
            f"Goal: {goal}\n"
            "Return JSON array of actions with: type, description, parameters."
        )
        messages = [
            ChatMessage(role=MessageRole.system, content=system_prompt),
            ChatMessage(role=MessageRole.user, content=goal),
        ]
        # 原版: 消费流但解析为空
        try:
            async for _event in backend.chat(messages=messages, attachments=[],
                                             tools=None, options=ChatOptions()):
                pass
        except Exception:
            pass

        # 原版: 简化：返回示例计划
        return self._sample_plan()

    def _sample_plan(self) -> list:
        """原版 plan() 的硬编码示例计划（D-11 裁决：照搬）。"""
        return [
            AgentAction(type=ActionType.observe, description="观察当前屏幕状态"),
            AgentAction(type=ActionType.openApp, description="打开目标应用",
                        parameters={"appName": "Finder"}),
            AgentAction(type=ActionType.click, description="点击目标按钮",
                        parameters={"x": "100", "y": "200"}),
        ]

    # -- Act（原版 switch 与结果文案逐字对应） --
    async def _act(self, action: AgentAction) -> str:
        p = action.parameters
        t = action.type
        if t == ActionType.observe:
            obs = await self._observe()
            return f"观察完成: {obs.activeApp or '无活动应用'}"
        if t == ActionType.click:
            x = float(p.get("x", "0") or 0)
            y = float(p.get("y", "0") or 0)
            await self._automation.click(x=x, y=y)
            return f"点击完成 ({x}, {y})"
        if t == ActionType.type:
            text = p.get("text", "")
            await self._automation.type(text=text)
            return f"输入完成: {text}"
        if t == ActionType.keyPress:
            key = p.get("key", "")
            await self._automation.press_key(key)
            return f"按键完成: {key}"
        if t == ActionType.scroll:
            dx = float(p.get("dx", "0") or 0)
            dy = float(p.get("dy", "0") or 0)
            await self._automation.scroll(dx=dx, dy=dy)
            return "滚动完成"
        if t == ActionType.openApp:
            app = p.get("appName", "")
            await self._automation.open_application(named=app)
            return f"打开应用: {app}"
        if t == ActionType.closeApp:
            app = p.get("appName", "")
            await self._automation.close_application(named=app)
            return f"关闭应用: {app}"
        if t == ActionType.openFile:
            path = p.get("path", "")
            await self._automation.open_file(at=path)
            return f"打开文件: {path}"
        if t == ActionType.saveFile:
            path = p.get("path", "")
            content = p.get("content", "")
            await self._automation.save_file(at=path, content=content)
            return f"保存文件: {path}"
        if t == ActionType.runCommand:
            cmd = p.get("command", "")
            output = await self._automation.run_shell_command(cmd)
            return f"命令执行完成: {output}"
        if t == ActionType.search:
            query = p.get("query", "")
            results = await self._search_manager.search(query=query)
            return f"搜索完成，找到 {len(results)} 个结果"
        if t == ActionType.wait:
            seconds = float(p.get("seconds", "1") or 1)
            await asyncio.sleep(seconds)
            return "等待完成"
        if t == ActionType.custom:
            return "自定义动作执行"
        return "自定义动作执行"

    # -- Verify（原版: 结果文本不含"失败"/"错误"即通过） --
    async def _verify(self, action: AgentAction, expected_result: str) -> bool:
        return ("失败" not in expected_result) and ("错误" not in expected_result)

    # -- Recover（原版: 打印日志，恒返回 False） --
    async def _recover(self, action: AgentAction, error: str) -> bool:
        print(f"🔄 恢复动作: {action.description}, 错误: {error}")
        return False
