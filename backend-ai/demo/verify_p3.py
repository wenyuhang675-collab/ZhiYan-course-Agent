"""P3 集成验证：在目标项目的真实页面里跑通完整链路。

验证点：
  1. 登录后进入播放页，本地视频能播放且可拖动
  2. AI 助手显示当前知识点（进度对齐）
  3. 对话流式输出，带时间引用
  4. 保存笔记 → 笔记计数增加
  5. 点时间戳能跳转视频
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = r"C:\Users\文宇航\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe"
OUT = Path(__file__).resolve().parent.parent.parent / "docs" / "demo_shots"
OUT.mkdir(parents=True, exist_ok=True)

# 死锁课程在本项目里的 UUID
DEADLOCK_ID = "8959e440-c534-11f0-bbfe-d4939027e4ff"


def main() -> int:
    user = json.loads((Path(__file__).resolve().parent / "_test_user.json").read_text(encoding="utf-8-sig"))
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

        print("[1] 注入登录态并打开播放页")
        page.goto("http://127.0.0.1:5173", wait_until="domcontentloaded", timeout=60000)
        page.evaluate(
            """(u) => {
                localStorage.setItem('digital-human-auth', JSON.stringify({
                    token: u.token,
                    user: { id: u.userId, email: u.email, nickname: 'AI测试' }
                }));
            }""",
            user,
        )
        page.goto(f"http://127.0.0.1:5173/player/{DEADLOCK_ID}", wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(3500)
        print(f"    标题: {page.title()}")

        # ---- 视频 ----
        print("\n[2] 本地视频")
        meta = page.evaluate("""() => {
            const v = document.querySelector('video');
            if (!v) return { found: false };
            return { found: true, src: v.currentSrc, duration: v.duration,
                     readyState: v.readyState, error: v.error ? v.error.code : null };
        }""")
        print(f"    src={meta.get('src')}")
        print(f"    duration={meta.get('duration')} readyState={meta.get('readyState')} error={meta.get('error')}")
        check("视频已加载", meta.get("found") and meta.get("error") is None)
        check("用的是本地地址", "/videos/" in str(meta.get("src")))
        if not meta.get("duration"):
            failures.append("视频元数据未就绪")

        # ---- AI 助手 ----
        print("\n[3] AI 助手组件")
        page.wait_for_timeout(1500)
        has_panel = page.locator("text=🤖 课程 AI 助手").count()
        check("助手面板存在", has_panel > 0)
        page.screenshot(path=str(OUT / "p3-1-player.png"))
        print("    截图 p3-1-player.png")

        # 推荐问题
        sugg = page.locator("text=这一节讲的什么？").count()
        check("建议问题按钮存在", sugg > 0)

        # ---- 进度对齐：跳到 523s ----
        print("\n[4] 进度对齐（跳到 08:43）")
        page.evaluate("() => { const v = document.querySelector('video'); v.currentTime = 523; }")
        page.wait_for_timeout(3000)
        ctx = page.evaluate("""() => {
            const el = [...document.querySelectorAll('span')].find(s => /^\\d{2}:\\d{2}$/.test(s.textContent.trim()));
            return el ? el.textContent.trim() : '';
        }""")
        body_text = page.inner_text("body")
        print(f"    上下文条时间: {ctx}")
        has_node = "死锁产生的必要条件" in body_text
        check("显示当前知识点标题", has_node)
        page.screenshot(path=str(OUT / "p3-2-node-context.png"))
        print("    截图 p3-2-node-context.png")

        # ---- 对话 ----
        print("\n[5] 流式对话")
        ta = page.locator("textarea").first
        if ta.count() == 0:
            failures.append("找不到输入框")
            browser.close()
            return 1
        ta.fill("这一节讲的什么？")
        ta.press("Enter")
        page.wait_for_timeout(1200)

        # 采样文本增长
        samples = []
        for _ in range(24):
            page.wait_for_timeout(500)
            try:
                samples.append(len(page.locator("body").inner_text()))
            except Exception:  # noqa: BLE001
                samples.append(0)
        growth = sum(1 for a, b in zip(samples, samples[1:]) if b > a)
        print(f"    文本增长次数: {growth}")
        print(f"    采样: {samples[:16]}")
        page.screenshot(path=str(OUT / "p3-3-chat.png"))
        print("    截图 p3-3-chat.png")

        page.wait_for_timeout(3000)
        body2 = page.inner_text("body")
        check("流式输出（文本逐步增长）", growth >= 3, f"growth={growth}")
        check("回答提到当前知识点", "必要条件" in body2 or "互斥" in body2)

        # ---- 保存笔记 ----
        print("\n[6] 一键保存笔记")
        before = page.locator("text=/📝 笔记 \\d+/").first.inner_text()
        print(f"    保存前: {before}")
        save_btn = page.locator("text=📌 保存为笔记").first
        if save_btn.count() > 0:
            save_btn.click()
            page.wait_for_timeout(2500)
            after = page.locator("text=/📝 笔记 \\d+/").first.inner_text()
            print(f"    保存后: {after}")
            check("笔记计数增加", after != before, f"{before} → {after}")
        else:
            print("    （回答气泡上没找到保存按钮，试节点上下文条的）")
            alt = page.locator("text=保存本节").first
            if alt.count() > 0:
                alt.click()
                page.wait_for_timeout(2500)
                after = page.locator("text=/📝 笔记 \\d+/").first.inner_text()
                check("笔记计数增加", after != before, f"{before} → {after}")
            else:
                failures.append("找不到保存入口")
        page.screenshot(path=str(OUT / "p3-4-saved.png"))
        print("    截图 p3-4-saved.png")

        # ---- 笔记面板 + 跳转 ----
        print("\n[7] 笔记面板与时间戳跳转")
        page.locator("text=/📝 笔记 \\d+/").first.click()
        page.wait_for_timeout(2000)
        jump = page.locator("text=/\\d{2}:\\d{2} 跳转/").first
        if jump.count() > 0:
            label = jump.inner_text()
            jump.click()
            page.wait_for_timeout(2500)
            cur = page.evaluate("() => document.querySelector('video').currentTime")
            print(f"    点「{label}」→ currentTime={cur:.1f}s")
            check("时间戳跳转生效", cur > 0, f"{cur:.1f}s")
        else:
            failures.append("笔记面板里没有时间戳按钮")
        page.screenshot(path=str(OUT / "p3-5-notes.png"))
        print("    截图 p3-5-notes.png")

        print(f"\n[8] 控制台错误: {len(errors)}")
        for e in errors[:6]:
            print(f"    ! {e[:170]}")

        browser.close()

    print("\n" + "=" * 62)
    rel_errors = [e for e in errors if '409' not in e]
    ignored = [e for e in errors if '409' in e]
    if ignored:
        print(f'（已忽略 {len(ignored)} 条 409：测试脚本重复注册账号所致）')
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
    if rel_errors:
        print(f"控制台错误 {len(rel_errors)} 条：")
        for e in rel_errors[:4]:
            print(f"  ! {e[:150]}")

    ok = not failures and not rel_errors
    print("\n" + ("✓ P3 集成验证通过" if ok else "✗ 有失败项"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
