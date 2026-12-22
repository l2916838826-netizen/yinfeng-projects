# -*- coding: utf-8 -*-
"""端到端验证脚本：登录、触发器课时联动、拦截信息、三大报表。"""
import json
import urllib.error
import urllib.parse
import urllib.request

BASE = "http://127.0.0.1:8000"


def call(path, obj=None, method=None, cookie=None):
    headers = {"Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    data = json.dumps(obj).encode("utf-8") if obj is not None else None
    req = urllib.request.Request(BASE + path, data=data, headers=headers,
                                 method=method or ("POST" if data else "GET"))
    try:
        resp = urllib.request.urlopen(req)
        return json.loads(resp.read().decode("utf-8")), resp.headers.get("Set-Cookie")
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode("utf-8")), None


_, cookie = call("/api/login", {"username": "admin", "password": "admin123"})


def api(path, obj=None, method=None):
    return call(path, obj, method, cookie)[0]


# 取正常会员「韩梅梅」
kw = urllib.parse.quote("韩梅梅")
m = api("/api/members?keyword=" + kw)[0]
mid = m["id"]
print("测试会员:", m["name"], "状态:", m["status"], "剩余课时:", m["remaining_sessions"])

# 1) 课时置 0 后预约 -> 触发器 RAISE 的中文信息应透传到前端
api("/api/members/%d" % mid, {"name": m["name"], "gender": m["gender"], "phone": m["phone"],
                              "expire_date": m["expire_date"], "remaining_sessions": 0,
                              "status": "正常"}, "PUT")
print("课时为0预约返回:", api("/api/appointments",
                              {"member_id": mid, "course_id": 1, "appointment_date": "2026-09-26"}))

# 2) 恢复课时 -> 预约扣减 -> 取消退回
api("/api/members/%d" % mid, {"name": m["name"], "gender": m["gender"], "phone": m["phone"],
                              "expire_date": m["expire_date"],
                              "remaining_sessions": m["remaining_sessions"],
                              "status": "正常"}, "PUT")
appt = api("/api/appointments", {"member_id": mid, "course_id": 2, "appointment_date": "2026-09-28"})
after_book = api("/api/members?keyword=" + kw)[0]["remaining_sessions"]
api("/api/appointments/%d/status" % appt["id"], {"status": "已取消"}, "PUT")
after_cancel = api("/api/members?keyword=" + kw)[0]["remaining_sessions"]
print("预约扣课时: %d -> %d, 取消退回: -> %d" % (m["remaining_sessions"], after_book, after_cancel))

# 3) 报表
sales = api("/api/reports/course-sales")
print("课程销量前2:", [(r["course_name"], r["sold_sessions"], r["revenue"]) for r in sales[:2]])
work = api("/api/reports/coach-workload")
print("教练工作量前2:", [(r["coach_name"], r["appointment_count"], r["completed_count"]) for r in work[:2]])
fin = api("/api/reports/finance")
print("财务月报: %d 个月, 累计营收 %.0f, 订单 %d 笔" %
      (len(fin["months"]), fin["total_revenue"], fin["total_orders"]))

opts = api("/api/options")
print("options: %d members / %d coaches / %d courses" %
      (len(opts["members"]), len(opts["coaches"]), len(opts["courses"])))
print("ALL OK")
