"""端到端核验：样带成组确认 → 有限范围采用 → 撤销更正 → 追核 → 补查 → 完整估计。

仅用于开发自测，使用独立的 WORKBENCH_DB 数据库。
"""
import json
import os
import sys
import urllib.request
import urllib.error

BASE = os.environ.get("CHECK_BASE", "http://127.0.0.1:8011")
PASS, FAIL = [], []


def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read().decode())


def check(name, cond, detail=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS" if cond else "FAIL"), "-", name, ("| " + str(detail) if detail else ""))


def action(module, entry_id, act):
    return call("POST", f"/api/{module}/{entry_id}/actions", {"action": act})


# ── 1. 初始台账：北/南合格，东段复查中 ──
st, payload = call("GET", "/api/census-transect/transects?survey_period=2026%E5%B9%B4%E7%AC%AC%E4%BA%8C%E6%9C%9F")
transects = {t["实际样带"]: t for t in payload["data"]}
check("台账返回三条样带", len(transects) == 3, list(transects))
check("北段合格", transects["北段"]["合格"] is True)
check("南段合格", transects["南段"]["合格"] is True)
check("东段不合格(栖息地需复查)", transects["东段"]["合格"] is False
      and "需复查" in transects["东段"]["不合格原因"], transects["东段"]["不合格原因"])
check("北段依据可回查", "普查记录#8" in transects["北段"]["普查依据摘要"])
check("北段18只", transects["北段"]["生效只数"] == 18)
check("南段12只", transects["南段"]["生效只数"] == 12)

# ── 2. 重复选中同一样带被拦截 ──
st, p = call("POST", "/api/census-transect/groups",
             {"survey_period": "2026年第二期", "transect_ids": [1, 1, 2, 3]})
check("请求内重复选中被拦截", p["ok"] is False and "重复" in p["message"], p["message"])

# ── 3. 选中北南东三条创建确认单 ──
st, p = call("POST", "/api/census-transect/groups",
             {"survey_period": "2026年第二期", "transect_ids": [1, 2, 3]})
check("确认单创建成功", p["ok"], p.get("message"))
gid = p["data"]["id"]
check("确认单含3条样带", len(p["data"]["样带ID列表"]) == 3)

# 重送已被占用的样带到新确认单
st, p2 = call("POST", "/api/census-transect/groups",
              {"survey_period": "2026年第二期", "transect_ids": [1]})
check("跨确认单重送同一样带被拦截", p2["ok"] is False and "只能贡献一次" in p2["message"], p2["message"])

# ── 4. 成组确认：仅北南合格 → 有限范围，不能出完整估计 ──
st, p = call("POST", f"/api/census-transect/groups/{gid}/confirm")
check("有限范围确认成功", p["ok"], p.get("message"))
d = p["data"]
check("合格样带数=2", d["合格样带数"] == 2, d["合格样带数"])
check("合计30只(18+12)", d["确认合计只数"] == 30, d["确认合计只数"])
check("不能出具完整区域估计", d["可出具完整区域估计"] is False)
check("状态=已确认-有限范围", d["确认状态"] == "已确认-有限范围")
check("欠样样带含东段", [x["实际样带"] for x in d["欠样样带"]] == ["东段"], d["欠样样带"])
check("结论说明覆盖东段缺失", "东段" in d["结论说明"])
check("确认清单保留各条调查依据",
      all("普查记录#" in i["调查依据"] for i in d["确认清单"] if i["合格"]))

# ── 5. 年度采用有限范围（年度报告#5，编制中、未发布）──
st, p = call("POST", "/api/census-transect/adoptions",
             {"annual_report_id": 5, "group_id": gid, "scope_note": "年度审核先采用北南有限范围"})
check("有限范围被年度采用", p["ok"], p.get("message"))
adoption = p["data"]
check("采用快照为有限范围", adoption["采用范围"] == "有限范围")
check("采用时合计30只", adoption["采用时合计只数"] == 30)
check("有限范围未覆盖东段", adoption["是否覆盖东段"] is False)

# 重复采用拦截
st, p = call("POST", "/api/census-transect/adoptions",
             {"annual_report_id": 5, "group_id": gid})
check("重复采用被拦截", p["ok"] is False, p["message"])

# 年度区域视图：审核员能看到当时可用依据
st, p = call("GET", "/api/census-transect/annual/5/region")
check("区域视图可打开", p["ok"], p.get("message"))
rv = p["data"]
basis_names = [b["实际样带"] for r in rv["已采用范围"] for b in r["审核依据样带"]]
check("区域视图列出北、南依据", set(basis_names) == {"北段", "南段"}, basis_names)
check("区域视图未列东段", "东段" not in basis_names)
check("区域视图提示不得表述覆盖东段", "东段" in rv["提示"])

# ── 6. 南段撤销更正（限期复验），保留前后现场结论 ──
st, p = call("POST", "/api/census-transect/transects/revoke",
             {"transect_id": 2, "reason": "南段样线疑点，限期复验"})
check("南段撤销成功", p["ok"], p.get("message"))
check("撤销后南段不合格", p["data"]["合格"] is False)
corrections = p["data"]["更正记录"]
check("更正记录保存撤销前结论(12只)",
      corrections[-1]["撤销前现场结论"]["生效只数"] == 12)
check("更正记录保存撤销后结论", corrections[-1]["撤销后现场结论"]["样带状态"] == "已撤销")

# 已采用的事实仍在，不受撤销影响
st, p = call("GET", "/api/census-transect/annual/5/region")
rv = p["data"]
south = [b for r in rv["已采用范围"] for b in r["审核依据样带"] if b["实际样带"] == "南段"][0]
check("撤销后采用事实仍在", south["采用事实保留"] is True and south["采用时只数"] == 12)
check("撤销后南段当前不合格", south["当前是否合格"] is False)
check("区域审核已不能继续", rv["可否继续区域审核"] is False)

# ── 7. 从尚未公开的年度报告发起追核：独立回执 ──
st, p = call("POST", "/api/census-transect/annual/5/recheck")
check("追核有回执", p["ok"], p.get("message"))
rc = p["data"]
check("追核判定暂不可发布", rc["是否仍可发布"] is False, rc["回执说明"])
receipt = rc["回执明细"][0]
check("追核保留采用事实", receipt["采用事实仍在"] is True)
check("追核显示仅北段仍合格", receipt["当前合格样带"] == ["北段"], receipt["当前合格样带"])
check("有限范围不能声称覆盖东段", receipt["能否声称覆盖东段"] is False)
check("追核说明禁止把有限范围称覆盖东段", "东段" in receipt["说明"])

# 无采用的报告追核应报错
st, p = call("POST", "/api/census-transect/annual/4/recheck")
check("无采用范围追核被拒", p["ok"] is False, p["message"])

# ── 8. 普查员去栖息地完成东段复查，再回普查续办 ──
st, p = action("habitat_survey", 10, "完成复查")
check("栖息地东段复查完成", p["ok"], p.get("message"))
st, p = call("GET", "/api/census-transect/transects/3")
check("栖息地复查后东段仍不合格(无有效数量)", p["data"]["合格"] is False
      and p["data"]["栖息地状态"] == "已报告", p["data"]["不合格原因"])

# 补查前先尝试确认：仍只有北合格（南撤销、东无数量）→ 仍是有限范围
st, p = call("POST", f"/api/census-transect/groups/{gid}/confirm")
check("补查前确认仍为有限范围", p["data"]["确认状态"] == "已确认-有限范围"
      and p["data"]["合格样带数"] == 1, (p["data"]["确认状态"], p["data"]["合格样带数"]))

# 东段补查8只并取得资格
st, p = call("POST", "/api/census-transect/transects/supplement",
             {"transect_id": 3, "count": 8, "basis": "东段补查样线复测，目击藏羚羊8只"})
check("东段补查登记成功", p["ok"], p.get("message"))
check("补查后东段合格且生效8只", p["data"]["合格"] is True and p["data"]["生效只数"] == 8)

# 南段复验：先登记复验结论（此时可恢复），再补查新数量
st, p = call("POST", "/api/census-transect/transects/reverify",
             {"transect_id": 2, "conclusion": "南段现场复验样线有效"})
check("南段复验登记成功", p["ok"], p.get("message"))
st, p = call("POST", "/api/census-transect/transects/supplement",
             {"transect_id": 2, "count": 12, "basis": "南段复验后重新计数12只"})
check("南段补查恢复资格", p["ok"] and p["data"]["合格"] is True, p.get("message"))

# ── 9. 回到原确认单续办：三条合格 → 完整估计，合计38，每条只用一次 ──
st, p = call("POST", f"/api/census-transect/groups/{gid}/confirm")
check("完整估计确认成功", p["ok"], p.get("message"))
d = p["data"]
check("完整估计状态", d["确认状态"] == "已确认-完整估计")
check("合格样带数=3", d["合格样带数"] == 3)
check("完整估计合计38只(18+12+8)", d["确认合计只数"] == 38, d["确认合计只数"])
check("可出具完整区域估计", d["可出具完整区域估计"] is True)
ids = [i["id"] for i in d["确认清单"]]
check("每条样带仅出现一次", len(ids) == len(set(ids)) == 3, ids)
counts = {i["实际样带"]: i["生效只数"] for i in d["确认清单"]}
check("只数分别为北18南12东8", counts == {"北段": 18, "南段": 12, "东段": 8}, counts)
check("无欠样样带", d["欠样样带"] == [])

# ── 10. 已采用快照不可变：原有限范围采用记录仍是30只、未覆盖东段 ──
st, p = call("GET", "/api/census-transect/adoptions?annual_report_id=5")
ad = p["data"][0]
check("已采用快照合计仍为30", ad["采用时合计只数"] == 30)
check("已采用快照仍未覆盖东段", ad["是否覆盖东段"] is False)
check("快照标记不可变", ad["不可变快照"] is True)

# 再次追核：南段恢复后，原有限范围已可发布，但仍不得称覆盖东段
st, p = call("POST", "/api/census-transect/annual/5/recheck")
rc = p["data"]
check("南段恢复后追核可发布", rc["是否仍可发布"] is True, rc["回执说明"])
check("追核仍标明有限范围不覆盖东段",
      all(r["能否声称覆盖东段"] is False for r in rc["回执明细"]))

# 新报告采用完整估计范围
st, p = call("POST", "/api/census-transect/adoptions",
             {"annual_report_id": 4, "group_id": gid, "scope_note": "新报告采用完整估计"})
check("新报告可采用完整估计", p["ok"] and p["data"]["采用范围"] == "完整区域估计", p.get("message"))

# 撤销缺失原因校验
st, p = call("POST", "/api/census-transect/transects/revoke",
             {"transect_id": 1, "reason": "  "})
check("撤销原因必填校验", p["ok"] is False)

# 跨调查期混入拦截
st, p = call("POST", "/api/census-transect/groups",
             {"survey_period": "2026年第三期", "transect_ids": [1]})
check("跨调查期选样带被拦截", p["ok"] is False and "不属于调查期" in p["message"], p["message"])

print(f"\n==== 通过 {len(PASS)} 条，失败 {len(FAIL)} 条 ====")
if FAIL:
    print("失败项：", FAIL)
    sys.exit(1)
