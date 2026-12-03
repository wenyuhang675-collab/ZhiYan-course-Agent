"""总智能体入口页验证。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = r"C:\Users\文宇航\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe"
OUT = Path(__file__).resolve().parent.parent.parent / "docs" / "demo_shots"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    user = json.loads(
        (Path(__file__).resolve().parent / "_test_user.json").read_text(encoding="utf-8-sig")
    )
    errors: list[str] = []
    failures: list[str] = []

    def check(label: str, ok: bool, detail: str = "") -> bool:
        print(f"  {'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
        if not ok:
            failures.append(label)
        return ok

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=CHROME)
        page = browser.new_page(viewport={"width": 1600, "height": 950})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        print("[1] 登录并打开 /assistant")
        page.goto("http://127.0.0.1:5173", wait_until="domcontentloaded", timeout=60000)
        page.evaluate(
            """(u) => localStorage.setItem('digital-human-auth', JSON.stringify({
                token: u.token, user: { id: u.userId, email: u.email, nickname: 'AI测试' } }))""",
            user,
        )
        page.goto("http://127.0.0.1:5173/assistant", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3000)
        print(f"    标题: {page.title()}")

        body = page.inner_text("body")
        check("页面已加载", "AI 学习助手" in body or "问点什么" in body)
        check("导航有 AI 助手入口", "AI 助手" in body)
        check("显示课程范围", "我能回答的范围" in body)
        page.screenshot(path=str(OUT / "p5-1-entry.png"))
        print("    截图 p5-1-entry.png")

        # 侧栏课程
        stats = page.evaluate("""() => {
            const t = document.body.innerText;
            const m = t.match(/(\\d+)\\s*门课程\\s*·\\s*(\\d+)\\s*个知识点/);
            return m ? { courses: m[1], nodes: m[2] } : null;
        }""")
        print(f"    侧栏统计: {stats}")
        check("显示课程统计", stats is not None)

        print("\n[2] 建议问题：平台有哪些课程")
        page.locator("text=平台上有哪些课程？").first.click()
        page.wait_for_timeout(1200)
        samples = []
        for _ in range(20):
            page.wait_for_timeout(500)
            try:
                samples.append(len(page.inner_text("body")))
            except Exception:  # noqa: BLE001
                samples.append(0)
        growth = sum(1 for a, b in zip(samples, samples[1:]) if b > a)
        print(f"    文本增长次数: {growth}")
        page.wait_for_timeout(2000)
        body2 = page.inner_text("body")
        check("流式输出", growth >= 3, f"growth={growth}")
        check("回答提到课程", "死锁" in body2 or "生产者" in body2)
        page.screenshot(path=str(OUT / "p5-2-chat.png"))
        print("    截图 p5-2-chat.png")

        print("\n[3] 跨课程提问")
        ta = page.locator("textarea").first
        ta.fill("哪门课讲过 PV 操作？在第几分钟？")
        ta.press("Enter")
        page.wait_for_timeout(1500)
        try:
            page.wait_for_selector("button:has-text('发送')", timeout=60000)
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(2500)
        body3 = page.inner_text("body")
        has_time = any(k in body3 for k in ("14:30", "10:57", "08:14", "分钟"))
        check("跨课程回答带时间点", has_time)
        check("回答提到 PV", "PV" in body3)
        page.screenshot(path=str(OUT / "p5-3-cross.png"))
        print("    截图 p5-3-cross.png")

        print("\n[4] 我的笔记")
        ta.fill("我的笔记里记过什么？")
        ta.press("Enter")
        page.wait_for_timeout(1500)
        try:
            page.wait_for_selector("button:has-text('发送')", timeout=60000)
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(2500)
        page.screenshot(path=str(OUT / "p5-4-notes.png"))
        print("    截图 p5-4-notes.png")

        print(f"\n[5] 控制台错误: {len(errors)}")
        for e in errors[:6]:
            print(f"    ! {e[:170]}")

        browser.close()

    rel = [e for e in errors if "409" not in e]
    print("\n" + "=" * 60)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
    if rel:
        print(f"控制台错误 {len(rel)} 条")
    print("✓ 入口页验证通过" if not failures and not rel else "✗ 有失败项")
    return 0 if not failures and not rel else 1


if __name__ == "__main__":
    sys.exit(main())
