"""演示页笔记功能验证：保存按钮 / 抽屉 / 时间戳跳转。"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = r"C:\Users\文宇航\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe"
URL = "http://127.0.0.1:8100"
OUT = Path(__file__).resolve().parent.parent.parent / "docs" / "demo_shots"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    errors: list[str] = []
    failures: list[str] = []

    def check(label: str, ok: bool, detail: str = "") -> bool:
        print(f"  {'✓' if ok else '✗'} {label}" + (f"  {detail}" if detail else ""))
        return ok

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=CHROME)
        page = browser.new_page(viewport={"width": 1600, "height": 950})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        print("[1] 打开页面")
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2500)
        print(f"    title={page.title()}")

        before = page.locator("#noteCount").inner_text()
        print(f"    笔记计数: {before}")

        print("\n[2] 打开笔记抽屉")
        page.locator("#btnNotes").click()
        page.wait_for_timeout(1500)
        opened = page.locator("#notesDrawer.open").count()
        check("抽屉已打开", opened == 1)
        if opened != 1:
            failures.append("抽屉未打开")
        items = page.locator(".nd-item").count()
        print(f"    已有笔记: {items} 条")
        page.screenshot(path=str(OUT / "notes-1-drawer.png"))

        print("\n[3] 点「保存为笔记」保存当前节点总结")
        page.locator("#ndClose").click()
        page.wait_for_timeout(400)
        # 切到第 5 个知识点（死锁产生的必要条件）
        page.locator(".tl-item").nth(4).click()
        page.wait_for_timeout(1500)
        title = page.locator("#dtTitle").inner_text()
        print(f"    当前节点: {title}")

        save_btn = page.locator("button[data-save='AUTO_SUMMARY']").first
        check("保存按钮存在", save_btn.count() > 0)
        if save_btn.count() == 0:
            failures.append("保存按钮不存在")
            browser.close()
            return 1

        save_btn.click()
        page.wait_for_timeout(2500)
        after = page.locator("#noteCount").inner_text()
        print(f"    保存后计数: {before} → {after}")
        check("笔记计数增加", int(after) == int(before) + 1)
        if int(after) != int(before) + 1:
            failures.append("保存后计数未增加")

        print("\n[4] 保存老师额外补充")
        extra_btn = page.locator("button[data-save='TEACHER_ADDITION']").first
        if extra_btn.count() > 0:
            extra_btn.click()
            page.wait_for_timeout(2500)
            after2 = page.locator("#noteCount").inner_text()
            print(f"    计数: {after} → {after2}")
            check("老师补充也能保存", int(after2) == int(after) + 1)
            if int(after2) != int(after) + 1:
                failures.append("老师补充保存失败")
        else:
            print("    （该节点没有老师补充区块）")

        print("\n[5] 打开抽屉查看新笔记")
        page.locator("#btnNotes").click()
        page.wait_for_timeout(1800)
        items2 = page.locator(".nd-item").count()
        print(f"    笔记条目: {items2}")
        check("抽屉里能看到新笔记", items2 >= int(before) + 1)
        page.screenshot(path=str(OUT / "notes-2-saved.png"))

        # 检查时间戳显示
        anchors = page.locator(".nd-anchor").count()
        print(f"    带时间戳的笔记: {anchors}")
        check("笔记带时间戳", anchors >= 2)

        print("\n[6] 点时间戳跳转视频")
        first_anchor = page.locator(".nd-anchor").first
        anchor_text = first_anchor.inner_text()
        target = float(first_anchor.get_attribute("data-jump"))
        first_anchor.click()
        page.wait_for_timeout(2500)
        cur = page.evaluate("() => document.getElementById('video').currentTime")
        print(f"    点「{anchor_text}」→ 视频 currentTime={cur:.1f}s（目标 {target:.1f}s）")
        check("跳转到位", abs(cur - target) < 5)
        if abs(cur - target) >= 5:
            failures.append(f"跳转不准 {cur:.1f} vs {target:.1f}")

        print("\n[7] 搜索笔记")
        page.locator("#ndSearch").fill("死循环")
        page.locator("#ndSearch").press("Enter")
        page.wait_for_timeout(2500)
        found = page.locator(".nd-item").count()
        sub = page.locator("#ndSub").inner_text()
        print(f"    搜索「死循环」→ {found} 条  ({sub})")
        check("搜索有结果", found >= 1)
        page.screenshot(path=str(OUT / "notes-3-search.png"))

        print(f"\n[8] 控制台错误: {len(errors)}")
        for e in errors[:5]:
            print(f"    ! {e[:170]}")

        browser.close()

    print("\n" + "=" * 60)
    if failures:
        print("失败项：")
        for f in failures:
            print(f"  ✗ {f}")
    if errors:
        print(f"控制台错误 {len(errors)} 条")
    ok = not failures and not errors
    print("✓ 笔记功能全部通过" if ok else "✗ 有失败项")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
