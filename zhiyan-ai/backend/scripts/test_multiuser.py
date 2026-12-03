"""多用户隔离验证。

验证点：
  1. 两个用户各自保存笔记，互不可见
  2. A 用户的笔记不能被 B 用户检索到
  3. B 用户不能删除 A 用户的笔记（越权防护）
  4. 学习画像按用户隔离
  5. JWT 里确实带 userId，且 Spring Boot 正确透传
"""
from __future__ import annotations

import json
import sys

import httpx

SB = "http://127.0.0.1:8081"
ZY = "http://127.0.0.1:8000"
DEADLOCK = "8959e440-c534-11f0-bbfe-d4939027e4ff"
SLUG = "deadlock"

failures: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"  {'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
    if not ok:
        failures.append(label)
    return ok


def register(email: str, nickname: str) -> dict:
    """注册（已存在则登录）。"""
    body = {"email": email, "password": "test123456", "nickname": nickname}
    r = httpx.post(f"{SB}/api/auth/register", json=body, timeout=30)
    if r.status_code != 200:
        r = httpx.post(f"{SB}/api/auth/login", json={"email": email, "password": "test123456"}, timeout=30)
    r.raise_for_status()
    data = r.json()
    # 后端 Jackson 是 SNAKE_CASE
    return {
        "token": data.get("token"),
        "userId": data.get("user_id") or data.get("userId"),
        "email": email,
        "nickname": nickname,
    }


def decode_jwt_uid(token: str) -> str | None:
    """本地解码 JWT payload 看有没有 uid（不验签）。"""
    import base64

    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload))
        return data.get("uid")
    except Exception:  # noqa: BLE001
        return None


def main() -> int:
    print("=" * 68)
    print("多用户隔离验证")
    print("=" * 68)

    print("\n[1] 注册两个用户")
    ua = register("multi_a@demo.local", "用户A")
    ub = register("multi_b@demo.local", "用户B")
    print(f"    A: {ua['email']}  uid={ua['userId']}")
    print(f"    B: {ub['email']}  uid={ub['userId']}")
    check("两个用户 id 不同", ua["userId"] != ub["userId"])

    print("\n[2] JWT 里带 userId")
    uid_a = decode_jwt_uid(ua["token"])
    uid_b = decode_jwt_uid(ub["token"])
    print(f"    A token uid={uid_a}")
    print(f"    B token uid={uid_b}")
    check("A 的 token 含 uid", uid_a == ua["userId"])
    check("B 的 token 含 uid", uid_b == ub["userId"])

    headers_a = {"Authorization": f"Bearer {ua['token']}"}
    headers_b = {"Authorization": f"Bearer {ub['token']}"}

    print("\n[3] 两人各存一条笔记（经 Spring Boot，走 JWT → X-User-Id）")
    note_a = httpx.post(
        f"{SB}/api/ai/notes",
        json={
            "course_id": DEADLOCK,
            "content": "【A的笔记】死锁四个必要条件：互斥、不剥夺、请求和保持、循环等待。",
            "title": "A的死锁笔记",
            "node_index": 4,
            "anchor_seconds": 521.0,
            "source": "MANUAL",
        },
        headers=headers_a,
        timeout=60,
    ).json()
    note_b = httpx.post(
        f"{SB}/api/ai/notes",
        json={
            "course_id": DEADLOCK,
            "content": "【B的笔记】PV 操作顺序：前 V 后 P，互斥 P 必须在同步 P 之后。",
            "title": "B的PV笔记",
            "source": "MANUAL",
        },
        headers=headers_b,
        timeout=60,
    ).json()
    print(f"    A 笔记 id={note_a.get('id')}")
    print(f"    B 笔记 id={note_b.get('id')}")
    check("A 保存成功", bool(note_a.get("id")))
    check("B 保存成功", bool(note_b.get("id")))

    print("\n[4] 各自的笔记列表互不可见")
    list_a = httpx.get(f"{SB}/api/ai/notes?course_id={DEADLOCK}", headers=headers_a, timeout=30).json()
    list_b = httpx.get(f"{SB}/api/ai/notes?course_id={DEADLOCK}", headers=headers_b, timeout=30).json()
    ids_a = [n["id"] for n in list_a.get("notes", [])]
    ids_b = [n["id"] for n in list_b.get("notes", [])]
    print(f"    A 看到 {len(ids_a)} 条: {ids_a}")
    print(f"    B 看到 {len(ids_b)} 条: {ids_b}")
    check("A 看不到 B 的笔记", note_b.get("id") not in ids_a)
    check("B 看不到 A 的笔记", note_a.get("id") not in ids_b)
    check("A 能看到自己的", note_a.get("id") in ids_a)
    check("B 能看到自己的", note_b.get("id") in ids_b)

    print("\n[5] 语义检索也隔离")
    search_a = httpx.get(
        f"{SB}/api/ai/notes?course_id={DEADLOCK}", headers=headers_a, timeout=30
    )
    # 用 Python 服务直接测检索（Spring 未代理 search 接口）
    r_a = httpx.get(
        f"{ZY}/api/notes/search",
        params={"q": "PV 操作顺序", "top_k": 5, "user_id": ua["userId"]},
        timeout=60,
    ).json()
    r_b = httpx.get(
        f"{ZY}/api/notes/search",
        params={"q": "PV 操作顺序", "top_k": 5, "user_id": ub["userId"]},
        timeout=60,
    ).json()
    res_a = [x["id"] for x in r_a.get("results", [])]
    res_b = [x["id"] for x in r_b.get("results", [])]
    print(f"    A 搜「PV 操作顺序」→ {len(res_a)} 条，含 B 的笔记: {note_b.get('id') in res_a}")
    print(f"    B 搜「PV 操作顺序」→ {len(res_b)} 条，含自己的: {note_b.get('id') in res_b}")
    check("A 搜不到 B 的笔记", note_b.get("id") not in res_a)
    if res_b:
        check("B 能搜到自己的笔记", note_b.get("id") in res_b)
    else:
        print("    （B 的检索结果为空，跳过该项）")

    print("\n[6] 越权删除防护")
    del_cross = httpx.delete(
        f"{SB}/api/ai/notes/{note_a['id']}", headers=headers_b, timeout=30
    )
    print(f"    B 删 A 的笔记 → HTTP {del_cross.status_code}")
    still_a = httpx.get(f"{SB}/api/ai/notes?course_id={DEADLOCK}", headers=headers_a, timeout=30).json()
    check("跨用户删除被拒绝", del_cross.status_code >= 400)
    check("A 的笔记仍在", note_a["id"] in [n["id"] for n in still_a.get("notes", [])])

    print("\n[7] 学习画像隔离")
    # 画像走 Python 服务（Spring 未代理）
    import urllib.parse

    httpx.delete(f"{ZY}/api/profile", headers={"X-User-Id": ua["userId"]}, timeout=30)
    httpx.delete(f"{ZY}/api/profile", headers={"X-User-Id": ub["userId"]}, timeout=30)
    httpx.post(
        f"{ZY}/api/courses/{SLUG}/chat/stream",
        json={"message": "记住我的学习目标：入门操作系统", "seconds": 100},
        headers={"X-User-Id": ua["userId"]},
        timeout=180,
    )
    prof_a = httpx.get(f"{ZY}/api/profile", headers={"X-User-Id": ua["userId"]}, timeout=30).json()
    prof_b = httpx.get(f"{ZY}/api/profile", headers={"X-User-Id": ub["userId"]}, timeout=30).json()
    print(f"    A 画像: {prof_a.get('profile')}")
    print(f"    B 画像: {prof_b.get('profile')}")
    check("A 的画像有内容", bool(prof_a.get("profile")))
    check("B 的画像为空（未受影响）", not prof_b.get("profile"))

    print("\n[8] 数据落库归属正确")
    import sqlite3
    from pathlib import Path as P

    db = P(r"D:\rag\Zhiyan-Agent\backend\app\data\zhiyan.db")
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT id, user_id, title FROM study_notes WHERE id IN (?,?)",
        (note_a["id"], note_b["id"]),
    ).fetchall()
    for r in rows:
        print(f"    {r['title']} → user_id={r['user_id']}")
    owners = {r["id"]: r["user_id"] for r in rows}
    check("A 的笔记归属 A", owners.get(note_a["id"]) == ua["userId"])
    check("B 的笔记归属 B", owners.get(note_b["id"]) == ub["userId"])
    conn.close()

    print("\n" + "=" * 68)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
        return 1
    print("✓ 多用户隔离全部通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
