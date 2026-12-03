"""修复：排除 .git.bak 与产物目录，重建暂存区并审计。"""
import subprocess
from pathlib import Path

ROOT = Path(r"C:\Users\文宇航\Desktop\资料\Zhiyan-Agent")


def git(*args, check=False):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        print(f"  git {' '.join(args)} 失败: {r.stderr[:200]}")
    return r


# 1. 追加忽略规则
extra = """
# ------------------------------------------------------------
# 迁移时的旧 git 备份 —— 内含 188MB pack，绝不能进仓库
# ------------------------------------------------------------
**/.git.bak/
**/.git.bak

# 解析中间产物（帧图片，可重新生成）
zhiyan-ai/backend/pipeline_out/
zhiyan-ai/demo/data/
docs/nodeframes/
docs/screenshots/
docs/demo_shots/
docs/gapcheck/
docs/video_types/
"""
gi = ROOT / ".gitignore"
text = gi.read_text(encoding="utf-8")
if ".git.bak" not in text:
    gi.write_text(text + extra, encoding="utf-8")
    print("已追加 .gitignore 规则")

# 2. 清空暂存区重新加
git("reset")
print("已清空暂存区")

git("add", "-A")
print("已重新暂存")

# 3. 审计
out = git("diff", "--cached", "--name-only", "-z")
files = [f for f in out.stdout.split("\0") if f]
print(f"\n暂存文件数: {len(files)}")

sizes = []
for rel in files:
    p = ROOT / rel
    try:
        if p.is_file():
            sizes.append((p.stat().st_size, rel))
    except OSError:
        pass

total = sum(s for s, _ in sizes)
print(f"总体积: {total / 1024 / 1024:.1f} MB")

BAN = [".git.bak/", "node_modules/", ".venv/", "__pycache__/", "data/models/",
       "data/uploads/", "data/assets/", "video_out/", "backend/videos/",
       "pipeline_out/", "demo/data/"]
bad = [(s, r) for s, r in sizes if any(b in r.replace("\\", "/") for b in BAN)]
print(f"违规文件: {len(bad)}")
for s, r in sorted(bad, reverse=True)[:10]:
    print(f"  {s/1024/1024:8.1f} MB  {r}")

over100 = [(s, r) for s, r in sizes if s > 100 * 1024 * 1024]
print(f"超过 100MB 的文件: {len(over100)}")
for s, r in over100:
    print(f"  ★ {s/1024/1024:.1f} MB  {r}")

print("\n最大的 10 个:")
for s, r in sorted(sizes, reverse=True)[:10]:
    print(f"  {s/1024:9.1f} KB  {r}")
