"""验证后台接口（按真实 snake_case 字段名）。"""
import json
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8081"


def call(method, path, body=None, token=None):
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, raw


st, r = call("POST", "/api/auth/login",
             {"email": "admin2@test.local", "password": "Test123456"})
token = r.get("token") if isinstance(r, dict) else None
print("登录:", st, "token ok:", bool(token))

print()
print("=" * 62)
print("大课程（snake_case）")
print("=" * 62)
st, groups = call("GET", "/api/admin/groups", token=token)
print("HTTP", st)
if isinstance(groups, list):
    for g in groups:
        print(f"  {g.get('title'):16s} course_count={g.get('course_count')}  "
              f"sort_order={g.get('sort_order')}")
    if groups:
        print("  原始字段:", sorted(groups[0].keys()))

print()
print("=" * 62)
print("课程（snake_case + last_parse）")
print("=" * 62)
st, courses = call("GET", "/api/admin/courses", token=token)
print("HTTP", st, f"共 {len(courses) if isinstance(courses, list) else '?'} 门")
if isinstance(courses, list):
    for c in courses:
        lp = c.get("last_parse") or {}
        print(f"  {c.get('title')[:18]:20s} code={c.get('code'):16s} "
              f"parse={lp.get('status', '-'):8s} nodes={lp.get('node_count', 0):2d} "
              f"ver={lp.get('version', '-')}")
    if courses:
        print("  原始字段:", sorted(courses[0].keys()))
        if courses[0].get("last_parse"):
            print("  last_parse 字段:", sorted(courses[0]["last_parse"].keys()))

print()
print("=" * 62)
print("防重复解析验证")
print("=" * 62)
target = "ef0884f8-c52e-11f0-bbfe-d4939027e4ff"
st, r = call("POST", f"/api/admin/courses/{target}/parse",
             {"force": False}, token=token)
print(f"  force=false -> HTTP {st}")
if isinstance(r, dict):
    print(f"    message: {r.get('message')}")
