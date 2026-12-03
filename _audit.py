"""审计已暂存的文件：找出会违反 GitHub 限制的内容。"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"C:\Users\文宇航\Desktop\资料\Zhiyan-Agent")

out = subprocess.run(
    ["git", "diff", "--cached", "--name-only", "-z"],
    cwd=ROOT, capture_output=True,
)
files = [f for f in out.stdout.decode("utf-8", "replace").split("\0") if f]
print(f"暂存文件数: {len(files)}")

sizes = []
for rel in files:
    p = ROOT / rel
    try:
        if p.is_file():
            sizes.append((p.stat().st_size, rel))
    except OSError:
        pass

total = sum(s for s, _ in sizes)
print(f"总体积: {total/1024/1024:.1f} MB")
print()

# 违规项
BAN_PATTERNS = [
    ".git.bak/", "node_modules/", ".venv/", "__pycache__/",
    "data/models/", "data/uploads/", "data/assets/",
    "video_out/", "backend/videos/",
]
banned = [(s, r) for s, r in sizes
          if any(pat in r.replace("\\", "/") for pat in BAN_PATTERNS)]

print(f"=== 违规文件（应排除）: {len(banned)} ===")
for s, r in sorted(banned, reverse=True)[:15]:
    print(f"  {s/1024/1024:8.1f} MB  {r}")

print()
print("=== 最大的 20 个暂存文件 ===")
for s, r in sorted(sizes, reverse=True)[:20]:
    flag = "  ★>100MB" if s > 100 * 1024 * 1024 else ("  !>10MB" if s > 10 * 1024 * 1024 else "")
    print(f"  {s/1024:9.1f} KB  {r}{flag}")

sys.exit(0)
