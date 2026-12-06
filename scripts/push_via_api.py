# -*- coding: utf-8 -*-
"""通过 GitHub REST API 推送当前工作树（不依赖 git 协议直连）。

用法: $env:GH_TOKEN='<PAT>'; py scripts/push_via_api.py "commit message"
- 以 origin/main 当前 HEAD 为父提交创建单个新提交
- token 仅从环境变量读取，不落盘
"""
import base64
import os
import subprocess
import sys

import httpx

TOKEN = os.environ.get("GH_TOKEN", "").strip()
if not TOKEN:
    print("ERROR: 请设置 GH_TOKEN 环境变量")
    sys.exit(1)

OWNER, REPO = "python368", "realy-windos"
API = f"https://api.github.com/repos/{OWNER}/{REPO}"
HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
}
MESSAGE = sys.argv[1] if len(sys.argv) > 1 else "Relay for Windows: 1:1 port (PySide6)"


def main():
    with httpx.Client(timeout=60.0) as c:
        # 1. 当前 HEAD 与树
        r = c.get(f"{API}/git/refs/heads/main", headers=HEADERS)
        r.raise_for_status()
        head_sha = r.json()["object"]["sha"]
        r = c.get(f"{API}/git/commits/{head_sha}", headers=HEADERS)
        r.raise_for_status()
        base_tree = r.json()["tree"]["sha"]
        print("parent commit:", head_sha, "base tree:", base_tree)

        # 2. 文件列表（与本地 git 跟踪一致）
        proc = subprocess.run(
            ["C:\\Program Files\\Git\\cmd\\git.exe", "-c", "core.quotepath=false", "ls-files"],
            capture_output=True, cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        )
        files = proc.stdout.decode("utf-8", errors="replace").splitlines()
        files = [f for f in files if f.strip()]
        print("files:", len(files))

        # 3. 逐文件创建 blob
        entries = []
        for path in files:
            data = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), path), "rb").read()
            r = c.post(f"{API}/git/blobs", headers=HEADERS,
                       json={"content": base64.b64encode(data).decode(), "encoding": "base64"})
            r.raise_for_status()
            sha = r.json()["sha"]
            entries.append({"path": path.replace("\\", "/"), "mode": "100644",
                            "type": "blob", "sha": sha})
            print("  blob", path, sha[:8])

        # 4. 创建树（保留基础树，仅覆盖/新增本次文件）
        r = c.post(f"{API}/git/trees", headers=HEADERS,
                   json={"base_tree": base_tree, "tree": entries})
        r.raise_for_status()
        tree_sha = r.json()["sha"]
        print("new tree:", tree_sha)

        # 5. 创建提交
        r = c.post(f"{API}/git/commits", headers=HEADERS,
                   json={"message": MESSAGE, "tree": tree_sha, "parents": [head_sha]})
        r.raise_for_status()
        commit_sha = r.json()["sha"]
        print("new commit:", commit_sha)

        # 6. 更新 ref
        r = c.patch(f"{API}/git/refs/heads/main", headers=HEADERS,
                    json={"sha": commit_sha})
        r.raise_for_status()
        print("PUSH OK ->", f"https://github.com/{OWNER}/{REPO}/commit/{commit_sha[:8]}")


if __name__ == "__main__":
    main()
