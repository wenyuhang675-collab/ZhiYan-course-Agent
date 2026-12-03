"""通过 Obsidian Local REST API 写入笔记。

REST API 端点：
  GET  /vault/{path}          读文件
  PUT  /vault/{path}          写文件
  POST /vault/{path}          追加
  GET  /vault/                列目录
"""
import json
import sys

import httpx

BASE = "http://127.0.0.1:27123"
KEY = "81298a4a9c4988b601a5ed96f4c12568003f1a329d5939c8b7cf5c4b5845cd75"
H = {"Authorization": f"Bearer {KEY}"}


def list_vault():
    r = httpx.get(f"{BASE}/vault/", headers=H, timeout=10)
    print("列目录 HTTP", r.status_code)
    if r.status_code == 200:
        d = r.json()
        files = d.get("files", [])
        print(f"顶层条目 {len(files)} 个:")
        for f in files[:20]:
            print("  ", f)
    return r.status_code == 200


def write_note(path: str, content: str) -> bool:
    """写入（覆盖）一个笔记。path 相对 vault 根。"""
    r = httpx.put(
        f"{BASE}/vault/{path}",
        headers={**H, "Content-Type": "text/markdown"},
        content=content.encode("utf-8"),
        timeout=30,
    )
    ok = r.status_code in (200, 201, 204)
    print(f"  写入 {path}: HTTP {r.status_code} {'OK' if ok else r.text[:100]}")
    return ok


if __name__ == "__main__":
    print("=" * 60)
    print("Obsidian REST API 连通性测试")
    print("=" * 60)
    if not list_vault():
        print("连接失败，退出")
        sys.exit(1)
    print()
    print("=" * 60)
    print("写入测试笔记")
    print("=" * 60)
    test = """---
title: _连通性测试
type: note
status: draft
created: 2026-12-03
tags:
  - type/test
---

# 连通性测试

如果能看到这条笔记，说明 REST API 写入正常。
"""
    write_note("00-Inbox/_test.md", test)
