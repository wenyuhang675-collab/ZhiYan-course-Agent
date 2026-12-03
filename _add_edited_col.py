"""给 video_nodes 加 edited_at 列（人工校对痕迹）。"""
import sqlite3

DB = r"C:\Users\文宇航\Desktop\资料\Zhiyan-Agent\backend-ai\backend\app\data\zhiyan.db"
conn = sqlite3.connect(DB)

cols = [r[1] for r in conn.execute("PRAGMA table_info(video_nodes)")]
if "edited_at" in cols:
    print("edited_at 已存在，跳过")
else:
    conn.execute("ALTER TABLE video_nodes ADD COLUMN edited_at REAL")
    conn.commit()
    print("已添加 edited_at 列")

cols = [r[1] for r in conn.execute("PRAGMA table_info(video_nodes)")]
print(f"\n当前 {len(cols)} 列，最后 3 个: {cols[-3:]}")
conn.close()
