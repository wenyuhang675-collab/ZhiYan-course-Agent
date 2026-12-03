"""演示页浏览器校验：多视频切换 + 交互 + 视频跳转 + 截图。"""
from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

CHROME = r"C:\Users\文宇航\AppData\Local\ms-playwright\chromium-1223\chrome-win64\chrome.exe"
URL = "http://127.0.0.1:8100"
OUT = Path(__file__).resolve().parent.parent.parent / "docs" / "demo_shots"
OUT.mkdir(parents=True, exist_ok=True)


def check_course(page, slug: str, shot: str, failures: list[str]) -> dict:
    """切到某个视频，做一轮校验。"""
    print(f"\n--- 视频: {slug} ---")
    page.select_option("#courseSelect", slug)
    page.wait_for_timeout(2500)

    items = page.locator(".tl-item").count()
    nodes_data = page.evaluate("() => fetch('/api/courses/' + location.hash.slice(1) + '/nodes').then(r=>r.json())")
    meta = page.evaluate("""() => {
        const v = document.getElementById('video');
        return { duration: v.duration, readyState: v.readyState, error: v.error ? v.error.code : null,
                 src: v.currentSrc };
    }""")
    print(f"  知识点条目 : {items}")
    print(f"  顶部标签   : {page.locator('#pillNodes').inner_text()}")
    print(f"  视频       : duration={meta['duration']:.1f}s readyState={meta['readyState']} error={meta['error']}")
    print(f"  视频源     : {meta['src']}")

    if items != nodes_data["node_count"]:
        failures.append(f"{slug}: 时间轴条目 {items} != 数据 {nodes_data['node_count']}")
    if meta["error"]:
        failures.append(f"{slug}: 视频加载错误 code={meta['error']}")

    # 点第二个节点，验证跳转
    target = nodes_data["nodes"][1]
    page.locator(".tl-item").nth(1).click()
    page.wait_for_timeout(1800)
    t = page.evaluate("() => document.getElementById('video').currentTime")
    print(f"  跳到 #1   : {t:.1f}s （应约 {target['start']:.1f}s）{target['title']}")
    if abs(t - target["start"]) > 3:
        failures.append(f"{slug}: 跳转不准 {t:.1f} vs {target['start']:.1f}")

    title = page.locator("#dtTitle").inner_text()
    if title != target["title"]:
        failures.append(f"{slug}: 详情标题不符 {title!r} != {target['title']!r}")

    segs = page.locator(".seg").count()
    print(f"  进度条分界 : {segs}")
    if segs != nodes_data["node_count"]:
        failures.append(f"{slug}: 进度条分界 {segs} != {nodes_data['node_count']}")

    # 播放跟随
    page.evaluate("() => document.getElementById('video').play()")
    page.wait_for_timeout(2500)
    playing = page.locator(".tl-item.playing").count()
    page.evaluate("() => document.getElementById('video').pause()")
    print(f"  播放中高亮 : {playing}")
    if playing != 1:
        failures.append(f"{slug}: 播放高亮数量异常 {playing}")

    page.screenshot(path=str(OUT / shot))
    print(f"  截图       : {shot}")

    # 统计一下内容体量
    kp = sum(len(n["key_points"]) for n in nodes_data["nodes"])
    ta = sum(len(n["teacher_additions"]) for n in nodes_data["nodes"])
    tm = sum(len(n["terms"]) for n in nodes_data["nodes"])
    cf = [n["ocr_confidence"] for n in nodes_data["nodes"] if n["ocr_confidence"] > 0]
    avg = sum(cf) / len(cf) if cf else 0
    print(f"  内容统计   : 关键点 {kp} | 术语 {tm} | 老师补充 {ta} | OCR 均值 {avg*100:.1f}%")

    return {
        "slug": slug,
        "nodes": nodes_data["node_count"],
        "kp": kp,
        "terms": tm,
        "extras": ta,
        "ocr": avg,
        "duration": meta["duration"],
    }


def main() -> int:
    errors: list[str] = []
    failures: list[str] = []
    stats = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=CHROME)
        page = browser.new_page(viewport={"width": 1600, "height": 950})
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(f"pageerror: {e}"))

        print("[1] 打开页面")
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2500)
        print(f"    title = {page.title()}")

        opts = page.locator("#courseSelect option").count()
        print(f"    视频选择器选项: {opts}")
        if opts < 1:
            failures.append("课程选择器为空")

        courses = page.evaluate("() => fetch('/api/courses').then(r=>r.json()).then(d=>d.courses.map(c=>c.slug))")
        print(f"    课程清单: {courses}")

        for i, slug in enumerate(courses):
            stats.append(check_course(page, slug, f"multi-{i + 1}-{slug}.png", failures))

        print(f"\n[2] 控制台错误: {len(errors)}")
        for e in errors[:6]:
            print(f"    ! {e[:170]}")

        browser.close()

    print("\n" + "=" * 66)
    print("汇总")
    print("=" * 66)
    print(f"{'视频':<22}{'知识点':>6}{'关键点':>7}{'术语':>6}{'补充':>6}{'OCR':>8}{'时长':>8}")
    for s in stats:
        print(f"{s['slug']:<22}{s['nodes']:>6}{s['kp']:>7}{s['terms']:>6}{s['extras']:>6}"
              f"{s['ocr']*100:>7.1f}%{s['duration']:>7.0f}s")

    if failures:
        print("\n失败项：")
        for f in failures:
            print(f"  ✗ {f}")
    if errors:
        print(f"\n控制台错误 {len(errors)} 条")

    ok = not failures and not errors
    print("\n" + ("✓ 全部通过" if ok else "✗ 有失败项"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
