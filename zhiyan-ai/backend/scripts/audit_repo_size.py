"""统计两个工程的文件体积，找出需要排除/用 LFS 的大文件。"""
import subprocess
from pathlib import Path

REPOS = {
    "Zhiyan-Agent": Path(r"D:\rag\Zhiyan-Agent"),
    "数字人讲解": Path(r"C:\Users\文宇航\Desktop\资料\AI智能体\数字人讲解"),
}

# 生成物/依赖目录：不需要进 git
EXCLUDE_DIRS = {
    ".venv", "node_modules", "__pycache__", ".git", "target", "dist", "build",
    ".idea", ".vscode", "temp", "tmp",
}

for name, root in REPOS.items():
    print("=" * 66)
    print(f"{name}  {root}")
    print("=" * 66)

    # git 里已跟踪的大文件
    tracked = subprocess.run(
        ["git", "ls-files"], cwd=root, capture_output=True, text=True,
        encoding="utf-8", errors="replace",
    ).stdout.splitlines()

    big = []
    total_tracked = 0
    for rel in tracked:
        p = root / rel
        if not p.is_file():
            continue
        size = p.stat().st_size
        total_tracked += size
        if size > 5 * 1024 * 1024:
            big.append((size, rel))

    print(f"git 跟踪文件数: {len(tracked)}   总大小: {total_tracked/1024/1024:.0f} MB")
    print(f"超过 5MB 的文件: {len(big)}")
    for size, rel in sorted(big, reverse=True):
        flag = " ★超100MB" if size > 100 * 1024 * 1024 else ""
        print(f"  {size/1024/1024:7.1f} MB  {rel}{flag}")

    # 磁盘上未跟踪但很大、且不属于排除目录的
    print()
    untracked_big = []
    tracked_set = set(tracked)
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        parts = set(p.relative_to(root).parts)
        if parts & EXCLUDE_DIRS:
            continue
        rel = p.relative_to(root).as_posix()
        if rel in tracked_set:
            continue
        try:
            size = p.stat().st_size
        except OSError:
            continue
        if size > 20 * 1024 * 1024:
            untracked_big.append((size, rel))

    print(f"未跟踪但 >20MB 的文件: {len(untracked_big)}")
    for size, rel in sorted(untracked_big, reverse=True)[:15]:
        print(f"  {size/1024/1024:7.1f} MB  {rel}")
    print()
