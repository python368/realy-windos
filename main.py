# -*- coding: utf-8 -*-
"""Relay for Windows —— 入口（对应原版 main.swift）。"""
import os
import sys

from PySide6.QtCore import QCoreApplication
from PySide6.QtWidgets import QApplication

from relay.agent import RelayAgentEngine
from relay.automation import AutomationLayer
from relay.memory_store import MemoryStore
from relay.providers.manager import ProviderManager
from relay.search.manager import SearchManager
from relay.theme import RelayTheme
from relay.ui.main_window import MainWindow


def main():
    QCoreApplication.setOrganizationName("Relay")
    QCoreApplication.setApplicationName("Relay")
    app = QApplication(sys.argv)
    app.setApplicationDisplayName("Relay")

    theme = RelayTheme()
    memory_store = MemoryStore()
    provider_manager = ProviderManager()
    search_manager = SearchManager()
    automation = AutomationLayer()
    agent_engine = RelayAgentEngine(
        memory_store=memory_store,
        provider_manager=provider_manager,
        search_manager=search_manager,
        automation=automation,
    )

    window = MainWindow(theme, memory_store, provider_manager, search_manager,
                        agent_engine)
    window.show()

    # 打包自检钩子（仅当显式设置环境变量时生效，正常使用无影响）
    _autoquit = os.environ.get("RELAY_AUTOQUIT_MS")
    if _autoquit:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(int(_autoquit), app.quit)

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
