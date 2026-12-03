"""端到端验证：Java 代理 + Python 清理，识别孤儿资产。"""
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8081"


def call(method, path, token=None, timeout=180):
    req = urllib.request.Request(BASE + path, data=b"" if method == "POST" else None,
                                 method=method)
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw[:150]
    except Exception as e:
        return 0, str(e)


print("=" * 72)
print("资产清理端到端验证")
print("=" * 72)

# 登录
st, r = call("POST", "/api/auth/login")
print("需要先登录…")
import urllib.request as u
req = u.Request(BASE + "/api/auth/login",
                data=json.dumps({"email": "admin2@test.local",
                                 "password": "Test123456"}).encode(),
                method="POST")
req.add_header("Content-Type", "application/json")
with u.urlopen(req, timeout=30) as resp:
    token = json.loads(resp.read().decode())["token"]
print(f"登录 OK")

# ① 预览
print("\n① 通过 Java 代理预览孤儿数据")
st, d = call("GET", "/api/admin/assets/orphans", token=token)
print(f"   HTTP {st}")
if isinstance(d, dict):
    print(f"   总资产:   {d.get('total_assets')}")
    print(f"   孤儿目录: {len(d.get('orphan_dirs', []))} 个")
    print(f"   空目录:   {len(d.get('empty_dirs', []))} 个")
    print(f"   孤儿资产: {len(d.get('orphan_assets', []))} 个")
    print(f"   缺失文件: {len(d.get('missing_files', []))} 个")
    print(f"   可释放:   {d.get('orphan_mb')} MB")

    if d.get("orphan_assets"):
        print("\n   孤儿资产明细（课程已删除）:")
        for x in d["orphan_assets"][:5]:
            print(f"     {x['id']}  {x['size_bytes']/1024/1024:6.1f}MB  "
                  f"{str(x['title'])[:24]}")
else:
    print(f"   {d}")

# ② dry-run
print("\n② dry-run 清理（默认，不删）")
st, r = call("POST", "/api/admin/assets/orphans/clean", token=token)
print(f"   HTTP {st}")
if isinstance(r, dict):
    print(f"   dry_run = {r.get('dry_run')}")
    print(f"   将删除目录: {len(r.get('will_delete_dirs', []))}")
    print(f"   将删除资产: {len(r.get('will_delete_assets', []))}")
    print(f"   将释放:     {r.get('will_free_mb')} MB")

# ③ 尝试不带 confirm 直接删（应被拒）
print("\n③ 尝试 dryRun=false 但不带 confirm（应被拒）")
st, r = call("POST", "/api/admin/assets/orphans/clean?dryRun=false", token=token)
print(f"   HTTP {st}  (期望 400)  {'✓' if st == 400 else '✗'}")
if isinstance(r, dict):
    print(f"   {r.get('message')}")

print("\n" + "=" * 72)
print("验证完成（真实清理需手动执行 dryRun=false&confirm=true）")
print("=" * 72)
