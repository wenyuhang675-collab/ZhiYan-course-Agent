"""端到端验证云端管线：run_cloud_pipeline 完整流程。

会调用真实的云端 API（有缓存则免费）。
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import PARSE_MODE  # noqa: E402
from app.video.assets import ensure_dirs  # noqa: E402

VIDEO = Path("app/data/uploads/ec43de926b76/original.mp4")
COURSE_ID = "ef0884f8-c52e-11f0-bbfe-d4939027e4ff"
AID = "e2e-test"

print("=" * 74)
print("云端管线端到端验证")
print("=" * 74)
print(f"PARSE_MODE = {PARSE_MODE}")
print(f"视频       = {VIDEO}  ({VIDEO.stat().st_size/1024/1024:.1f} MB)")
print()

# 准备一个测试资产记录
from app.video import assets as ast  # noqa: E402

ensure_dirs(AID)
existing = ast.get_asset(AID, owner_user_id="admin")
if not existing:
    ast.create_asset(
        original_path=str(VIDEO),
        title="端到端测试",
        owner_user_id="admin",
        course_id=COURSE_ID,
        slug="e2e-test",
        size_bytes=VIDEO.stat().st_size,
    )
    # create_asset 自己生成 id，这里改用返回的 id
    print("提示：create_asset 会生成新 id，本次测试直接用该 id")

# 用真实资产 id
rows = __import__("sqlite3").connect("app/data/zhiyan.db").execute(
    "select id, title from video_assets order by created_at desc limit 1"
).fetchall()
print("最新资产:", rows)
if not rows:
    print("没有资产记录，先创建一个")
    sys.exit(1)

real_aid = rows[0][0]
print(f"使用资产 id = {real_aid}")
print()

# 直接调云端管线
from app.video.cloud_pipeline import run_cloud_pipeline  # noqa: E402

t0 = time.time()
try:
    result = run_cloud_pipeline(
        aid=real_aid,
        video_path=str(VIDEO),
        title="2.1.1 进程的概念、组成、特征",
        course_id=COURSE_ID,
    )
except Exception as exc:  # noqa: BLE001
    print(f"\n✗ 失败: {type(exc).__name__}: {exc}")
    sys.exit(1)

wall = time.time() - t0
print()
print("=" * 74)
print("成功")
print("=" * 74)
for k, v in result.items():
    print(f"  {k}: {v}")
print(f"  墙钟: {wall:.1f}s")

# 验证落库
import sqlite3  # noqa: E402

db = sqlite3.connect("app/data/zhiyan.db")
db.row_factory = sqlite3.Row
nodes = db.execute(
    "select node_index,title,start_seconds,end_seconds,summary,visual_relations "
    "from video_nodes where course_id=? order by node_index",
    (COURSE_ID,),
).fetchall()

print()
print("=" * 74)
print(f"数据库校验：{len(nodes)} 个节点")
print("=" * 74)
with_vr = 0
for n in nodes:
    has = "V" if n["visual_relations"] else "-"
    if n["visual_relations"]:
        with_vr += 1
    print(f"  #{n['node_index']} [{n['start_seconds']:6.0f}-{n['end_seconds']:6.0f}] "
          f"{has} {n['title'][:28]}")
print()
print(f"  有图示关系: {with_vr}/{len(nodes)}")
print(f"  有总结:     {sum(1 for n in nodes if n['summary'])}/{len(nodes)}")

# 清理测试资产
print()
print("清理测试资产…")
ast.delete_asset(real_aid, owner_user_id="admin")
print("完成")
