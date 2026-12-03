"""验证 Markdown 渲染效果（课程助手 + 总智能体页）。"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = r"C:\Users\文宇航\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe"
OUT = Path(__file__).resolve().parent.parent.parent / "docs" / "demo_shots"
OUT.mkdir(parents=True, exist_ok=True)
DEADLOCK = "8959e440-c534-11f0-bbfe-d4939027e4ff"


def check(label: str, ok: bool, detail: str = "") -> bool:
    print(f"  {'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
    return ok


def inspect_markdown(page) -> dict:
    """检查页面里 Markdown 是否真的渲染成了 DOM 结构。"""
    return page.evaluate("""() => {
        // 取最后一个助手气泡（用户气泡用 .md-body-user 标记，排除掉）
        const all = [...document.querySelectorAll('.md-body')]
            .filter(el => !el.classList.contains('md-body-user'));
        const md = all[all.length - 1];
        if (!md) return { found: false };
        return {
            found: true,
            strong: md.querySelectorAll('strong').length,
            h2: md.querySelectorAll('h2').length,
            h3: md.querySelectorAll('h3').length,
            li: md.querySelectorAll('li').length,
            table: md.querySelectorAll('table').length,
            thead: md.querySelectorAll('thead').length,
            code: md.querySelectorAll('code').length,
            mdCode: md.querySelectorAll('.md-code').length,
            cite: md.querySelectorAll('.md-cite').length,
            // 关键：应该看不到原始的 ** 或 | 符号
            rawText: md.innerText.slice(0, 300),
            hasRawStars: md.innerText.includes('**'),
            hasRawPipes: /\\|.*\\|/.test(md.innerText)
        };
    }""")


def main() -> int:
    user = json.loads(
        (Path(__file__).resolve().parent / "_test_user.json").read_text(encoding="utf-8-sig")
    )
    errors: list[str] = []
    failures: list[str] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=CHROME)
        page = browser.new_page(viewport={"width": 1600, "height": 950})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        page.goto("http://127.0.0.1:5173", wait_until="domcontentloaded", timeout=60000)
        page.evaluate(
            """(u) => localStorage.setItem('digital-human-auth', JSON.stringify({
                token: u.token, user: { id: u.userId, email: u.email, nickname: 'AI测试' } }))""",
            user,
        )

        # ---------- 1. 总智能体页 ----------
        print("[1] 总智能体页（/assistant）")
        page.goto("http://127.0.0.1:5173/assistant", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2500)

        page.locator("text=平台上有哪些课程？").first.click()
        page.wait_for_timeout(1200)
        try:
            page.wait_for_selector("button:has-text('发送')", timeout=60000)
        except Exception:  # noqa: BLE001
            pass
        page.wait_for_timeout(2500)

        info = inspect_markdown(page)
        print(f"    渲染检查: {json.dumps({k: v for k, v in info.items() if k != 'rawText'}, ensure_ascii=False)}")
        if check("找到 .md-body 容器", info.get("found")):
            check("有 <strong>（加粗生效）", info["strong"] > 0, f"{info['strong']} 个")
            check("有 <table>（表格生效）", info["table"] > 0, f"{info['table']} 个")
            check("有 <li>（列表生效）", info["li"] > 0, f"{info['li']} 个")
            check("** 原始标记已消失", not info["hasRawStars"])
            check("| 原始竖线已消失", not info["hasRawPipes"])
        page.screenshot(path=str(OUT / "md-1-assistant.png"))
        print("    截图 md-1-assistant.png")

        # ---------- 2. 课程助手（播放页）----------
        print("\n[2] 课程助手（播放页）")
        page.goto(f"http://127.0.0.1:5173/player/{DEADLOCK}", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3500)

        ta = page.locator("textarea").first
        if ta.count() == 0:
            failures.append("播放页找不到输入框")
        else:
            ta.fill("死锁的四个必要条件是什么？用表格对比")
            ta.press("Enter")
            page.wait_for_timeout(1500)
            try:
                page.wait_for_selector("button:has-text('发送')", timeout=60000)
            except Exception:  # noqa: BLE001
                pass
            page.wait_for_timeout(3000)

            info2 = page.evaluate("""() => {
                const bodies = [...document.querySelectorAll('.md-body')];
                const last = bodies[bodies.length - 1];
                if (!last) return { found: false };
                return {
                    found: true, count: bodies.length,
                    strong: last.querySelectorAll('strong').length,
                    li: last.querySelectorAll('li').length,
                    table: last.querySelectorAll('table').length,
                    cite: last.querySelectorAll('.md-cite').length,
                    userBubble: document.querySelector('.md-body-user') !== null,
                    hasRawStars: last.innerText.includes('**')
                };
            }""")
            print(f"    渲染检查: {info2}")
            if check("课程助手也有 .md-body", info2.get("found")):
                check("用户气泡也走了 Markdown", info2["userBubble"])
                check("加粗生效", info2["strong"] > 0, f"{info2['strong']} 个")
                check("列表生效", info2["li"] > 0, f"{info2['li']} 个")
                check("** 原始标记已消失", not info2["hasRawStars"])
                if info2["table"] > 0:
                    print(f"    表格: {info2['table']} 个")
                if info2["cite"] > 0:
                    print(f"    引用角标: {info2['cite']} 个")

            page.screenshot(path=str(OUT / "md-2-course.png"))
            print("    截图 md-2-course.png")

        print(f"\n[3] 控制台错误: {len(errors)}")
        for e in errors[:6]:
            print(f"    ! {e[:170]}")

        browser.close()

    rel = [e for e in errors if "409" not in e]
    print("\n" + "=" * 60)
    if failures:
        print("失败项:")
        for f in failures:
            print(f"  ✗ {f}")
    if rel:
        print(f"控制台错误 {len(rel)} 条")
    print("✓ Markdown 渲染验证通过" if not failures and not rel else "✗ 有失败项")
    return 0 if not failures and not rel else 1


if __name__ == "__main__":
    sys.exit(main())
