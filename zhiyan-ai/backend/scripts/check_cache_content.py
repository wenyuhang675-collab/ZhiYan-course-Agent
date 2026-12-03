"""检查刚才全字段输出的缓存内容。"""
import glob
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.video import mm_cache  # noqa: E402

Q = chr(34)

p = Path("app/data/uploads/ec43de926b76/original.mp4")
fh = mm_cache.file_digest(p)
print("文件哈希:", fh[:16])

files = glob.glob(f"app/data/mm_cache/{fh[:2]}/{fh}/*.json")
print("缓存文件数:", len(files))

for f in files:
    d = json.loads(Path(f).read_text(encoding="utf-8"))
    print(f"  {Path(f).name}  out={d['output_tokens']}  len={len(d['content'])}")

if not files:
    sys.exit(0)

best = max(files, key=lambda x: len(json.loads(Path(x).read_text(encoding="utf-8"))["content"]))
d = json.loads(Path(best).read_text(encoding="utf-8"))
c = d["content"]

print()
print("=" * 70)
print("最长输出分析")
print("=" * 70)
print("长度:", len(c))
print("开头:", c[:90].replace("\n", " "))
print("结尾:", c[-120:].replace("\n", " "))
print()
print("含 terms :", Q + "terms" + Q in c)
print("含 visual:", Q + "visual_relations" + Q in c)
n_start = c.count(Q + "start" + Q)
n_terms = c.count(Q + "terms" + Q)
print(f"节点数(start)={n_start}  terms 次数={n_terms}")
print()
if Q + "terms" + Q not in c:
    print("结论: 模型没有输出 terms 字段")
elif n_terms < n_start:
    print(f"结论: terms 只在 {n_terms}/{n_start} 个节点出现")
else:
    print("结论: terms 齐全")
