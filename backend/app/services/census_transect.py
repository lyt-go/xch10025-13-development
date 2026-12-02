"""样带成组确认领域服务。

支撑种群普查页的「样带成组确认」工作流，并为年度总结提供有限范围采用与追核：

- 同一调查期内按栖息地复查状态核算可用（合格）样带，成组确认并出具确认清单；
- 同一实际样带在同一调查期的所有确认单中只能贡献一次（跨组去重）；
- 合格样带不足 3 条时只能出具有限范围结果，不能出具完整区域估计；
- 年度采用后形成不可变快照，普查侧撤销/复验不能改掉已采用的事实；
- 撤销更正保留前后现场结论，年度追核独立回执是否仍可发布。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.store import store

TRANSECT_MODULE = "census_transect"
GROUP_MODULE = "census_transect_group"
ADOPTION_MODULE = "census_adoption"

# 出具完整区域估计所需的合格样带数。
FULL_ESTIMATE_REQUIRED = 3

# 样带台账状态
TRANSECT_STATUSES = ("待确认", "复查中", "已撤销", "复验通过")
# 确认单状态
GROUP_STATUSES = ("待确认", "已确认-有限范围", "已确认-完整估计")


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class WorkflowError(Exception):
    """业务规则不满足时抛出，路由层转成 400 回执。"""


class CensusTransectService:
    # ───────────────────────── 读取与核算 ─────────────────────────

    def list_transects(self, survey_period: str | None = None) -> list[dict[str, Any]]:
        rows = store.rows(TRANSECT_MODULE)
        if survey_period:
            rows = [r for r in rows if r.get("调查期") == survey_period]
        return [self._transect_view(r) for r in rows]

    def get_transect(self, transect_id: int) -> dict[str, Any]:
        row = store.find(TRANSECT_MODULE, transect_id)
        if row is None:
            raise WorkflowError(f"样带 {transect_id} 不存在")
        return self._transect_view(row)

    def list_groups(self, survey_period: str | None = None) -> list[dict[str, Any]]:
        rows = store.rows(GROUP_MODULE)
        if survey_period:
            rows = [r for r in rows if r.get("调查期") == survey_period]
        return [self.group_detail(int(r["id"])) for r in rows]

    def list_adoptions(self, annual_report_id: int | None = None) -> list[dict[str, Any]]:
        rows = store.rows(ADOPTION_MODULE)
        if annual_report_id is not None:
            rows = [r for r in rows if r.get("年度报告ID") == annual_report_id]
        return [dict(r) for r in rows]

    def _habitat(self, habitat_id: int) -> dict[str, Any] | None:
        return store.find("habitat_survey", habitat_id)

    def _census(self, census_id: int) -> dict[str, Any] | None:
        return store.find("population_census", census_id)

    def _raw_transect(self, transect_id: int) -> dict[str, Any]:
        row = store.find(TRANSECT_MODULE, transect_id)
        if row is None:
            raise WorkflowError(f"样带 {transect_id} 不存在")
        return row

    @staticmethod
    def _effective_count(row: dict[str, Any]) -> int:
        """样带当前生效的只数：补查通过后以补查数量为准，否则取普查只数。"""
        if row.get("补查数量") is not None:
            return int(row["补查数量"])
        return int(row.get("目击数量") or 0)

    def _is_eligible(self, row: dict[str, Any]) -> tuple[bool, str]:
        """按栖息地复查状态与现场结论核算样带是否可作为本期有效样带。"""
        status = str(row.get("样带状态", ""))
        if status == "已撤销":
            return False, "样带已撤销，需限期复验后才可重新计入"
        habitat = self._habitat(int(row.get("栖息地调查ID", 0)))
        if habitat is None:
            return False, "缺少对应的栖息地调查记录"
        if habitat.get("status") == "需复查":
            return False, "栖息地调查处于「需复查」，复查完成前不能计为有效样带"
        if habitat.get("status") in ("待调查", "调查中"):
            return False, f"栖息地调查状态为「{habitat.get('status')}」，尚未完成复查"
        if status == "复查中":
            return False, str(row.get("复查要求") or "栖息地复查未完成，暂不计入有效样带")
        census = self._census(int(row.get("普查依据ID", 0)))
        if census is None:
            return False, "缺少对应的种群普查调查依据"
        if self._effective_count(row) <= 0:
            return False, "目击/补查数量为 0，暂无有效调查结论"
        return True, "合格"

    def _transect_view(self, row: dict[str, Any]) -> dict[str, Any]:
        eligible, reason = self._is_eligible(row)
        habitat = self._habitat(int(row.get("栖息地调查ID", 0)))
        census = self._census(int(row.get("普查依据ID", 0)))
        return {
            "id": row["id"],
            "实际样带": row.get("实际样带"),
            "调查期": row.get("调查期"),
            "普查区域": row.get("普查区域"),
            "样带状态": row.get("样带状态"),
            "复查要求": row.get("复查要求", ""),
            "目击数量": row.get("目击数量"),
            "补查数量": row.get("补查数量"),
            "生效只数": self._effective_count(row),
            "合格": eligible,
            "不合格原因": reason,
            "栖息地调查ID": row.get("栖息地调查ID"),
            "栖息地状态": habitat.get("status") if habitat else "缺失",
            "普查依据ID": row.get("普查依据ID"),
            "普查依据状态": census.get("status") if census else "缺失",
            "普查依据摘要": self._census_basis(census),
            "更正记录": list(row.get("更正记录", [])),
            "更新时间": row.get("更新时间"),
        }

    @staticmethod
    def _census_basis(census: dict[str, Any] | None) -> str:
        if census is None:
            return "缺少普查依据"
        return (
            f"普查记录#{census['id']}｜{census.get('普查区域', '')}｜"
            f"{census.get('调查方法', '')}｜目击{census.get('目击数量', 0)}只｜"
            f"普查人{census.get('普查人', '')}｜{census.get('普查日期', '')}"
        )

    # ───────────────────────── 成组确认单 ─────────────────────────

    def create_group(self, survey_period: str, transect_ids: list[int],
                     remark: str = "") -> dict[str, Any]:
        with store.edit(GROUP_MODULE):
            return self._create_group(survey_period, transect_ids, remark)

    def _create_group(self, survey_period: str, transect_ids: list[int],
                      remark: str) -> dict[str, Any]:
        period = (survey_period or "").strip()
        if not period:
            raise WorkflowError("请选择调查期")
        if not transect_ids:
            raise WorkflowError("请至少选择一条样带")

        # 同一期同一实际样带重复选中：请求内去重，只贡献一次。
        unique_ids = list(dict.fromkeys(int(i) for i in transect_ids))
        if len(unique_ids) != len(transect_ids):
            raise WorkflowError("同一实际样带在同一调查期重复选中，只能贡献一次，已拦截重复选择")

        rows = store.rows(TRANSECT_MODULE)
        selected = []
        for tid in unique_ids:
            row = next((r for r in rows if int(r["id"]) == tid), None)
            if row is None:
                raise WorkflowError(f"样带 {tid} 不存在")
            if row.get("调查期") != period:
                raise WorkflowError(
                    f"样带「{row.get('实际样带')}」不属于调查期「{period}」，不能混入本组")
            selected.append(row)

        # 跨确认单去重：同一期同一样带被其他确认单重送只能贡献一次。
        duplicate = self._find_duplicate_in_other_groups(period, unique_ids, exclude_group=None)
        if duplicate:
            raise WorkflowError(
                f"样带「{duplicate[1]}」已在确认单 #{duplicate[0]} 中确认，"
                "同一调查期同一样带只能贡献一次，请在原确认单上续办")

        groups = store.rows(GROUP_MODULE)
        group = {
            "id": max((int(r.get("id", 0)) for r in groups), default=0) + 1,
            "调查期": period,
            "样带ID列表": unique_ids,
            "确认状态": "待确认",
            "估计范围": "未确认",
            "合格样带数": 0,
            "欠样样带": [],
            "确认合计只数": 0,
            "可出具完整区域估计": False,
            "结论说明": "",
            "备注": remark,
            "操作记录": [{"时间": _now(), "动作": "创建确认单",
                          "明细": f"选中样带：{'、'.join(str(r.get('实际样带')) for r in selected)}"}],
            "创建时间": _now(),
            "更新时间": _now(),
        }
        groups.append(group)
        return self.group_detail(int(group["id"]))

    def confirm_group(self, group_id: int) -> dict[str, Any]:
        with store.edit(GROUP_MODULE):
            group = self._find_group(group_id)
            checklist = self._build_checklist(group)
            qualified = [item for item in checklist if item["合格"]]
            missing = [item for item in checklist if not item["合格"]]

            if not qualified:
                raise WorkflowError("本组没有任何合格样带，不能出具确认结果，请先完成复查/补查")

            total = sum(int(item["生效只数"]) for item in qualified)
            full = len(qualified) >= FULL_ESTIMATE_REQUIRED
            group["合格样带数"] = len(qualified)
            group["欠样样带"] = [
                {"样带ID": item["id"], "实际样带": item["实际样带"], "原因": item["不合格原因"]}
                for item in missing
            ]
            group["确认合计只数"] = total
            group["可出具完整区域估计"] = full
            if full:
                group["确认状态"] = "已确认-完整估计"
                group["估计范围"] = "完整区域估计"
                group["结论说明"] = (
                    f"合格样带 {len(qualified)} 条，满足 {FULL_ESTIMATE_REQUIRED} 条要求，"
                    f"可出具完整区域估计，合计 {total} 只；每条实际样带仅计一次。")
            else:
                group["确认状态"] = "已确认-有限范围"
                group["估计范围"] = "有限范围"
                group["结论说明"] = (
                    f"仅 {len(qualified)} 条合格样带，不足 {FULL_ESTIMATE_REQUIRED} 条，"
                    f"只能出具有限范围结果（合计 {total} 只），不能出具完整区域估计；"
                    f"尚欠样带：{'、'.join(i['实际样带'] for i in missing) or '无'}。")
            group["更新时间"] = _now()
            group["操作记录"].append({
                "时间": _now(),
                "动作": "成组确认",
                "明细": group["结论说明"],
                "确认清单": checklist,
            })
            return self.group_detail(group_id)

    def add_transect(self, group_id: int, transect_id: int) -> dict[str, Any]:
        with store.edit(GROUP_MODULE):
            group = self._find_group(group_id)
            row = self._raw_transect(transect_id)
            if row.get("调查期") != group.get("调查期"):
                raise WorkflowError(
                    f"样带「{row.get('实际样带')}」不属于本确认单调查期「{group.get('调查期')}」")
            if transect_id in group["样带ID列表"]:
                raise WorkflowError(
                    f"样带「{row.get('实际样带')}」已在本组内，同一实际样带重复重送只能贡献一次")
            duplicate = self._find_duplicate_in_other_groups(
                str(group["调查期"]), [transect_id], exclude_group=group_id)
            if duplicate:
                raise WorkflowError(
                    f"样带「{row.get('实际样带')}」已在确认单 #{duplicate[0]} 中确认，不能重复贡献")

            group["样带ID列表"].append(transect_id)
            # 新增样带后需要重新核算，确认单回到待确认状态（历史确认记录仍保留在操作记录里）。
            group["确认状态"] = "待确认"
            group["估计范围"] = "未确认"
            group["更新时间"] = _now()
            group["操作记录"].append({
                "时间": _now(),
                "动作": "加入样带",
                "明细": f"补入样带「{row.get('实际样带')}」，等待重新成组确认",
            })
            return self.group_detail(group_id)

    def group_detail(self, group_id: int) -> dict[str, Any]:
        group = self._find_group(group_id)
        checklist = self._build_checklist(group)
        qualified = [item for item in checklist if item["合格"]]
        # 已被年度采用的情况（采用事实不可变，独立展示）。
        adoptions = [a for a in store.rows(ADOPTION_MODULE)
                     if int(a.get("确认单ID", -1)) == group_id]
        return {
            "id": group["id"],
            "调查期": group.get("调查期"),
            "样带ID列表": list(group.get("样带ID列表", [])),
            "确认状态": group.get("确认状态"),
            "估计范围": group.get("估计范围"),
            "合格样带数": group.get("合格样带数", 0),
            "欠样样带": list(group.get("欠样样带", [])),
            "确认合计只数": group.get("确认合计只数", 0),
            "可出具完整区域估计": group.get("可出具完整区域估计", False),
            "结论说明": group.get("结论说明", ""),
            "备注": group.get("备注", ""),
            "确认清单": checklist,
            "当前合格合计只数": sum(int(i["生效只数"]) for i in qualified),
            "已被年度采用": bool(adoptions),
            "采用记录": [{"采用ID": a["id"], "年度报告ID": a["年度报告ID"],
                          "采用范围": a["采用范围"], "采用时间": a["采用时间"]}
                         for a in adoptions],
            "操作记录": list(group.get("操作记录", [])),
            "创建时间": group.get("创建时间"),
            "更新时间": group.get("更新时间"),
        }

    def _find_group(self, group_id: int) -> dict[str, Any]:
        group = store.find(GROUP_MODULE, group_id)
        if group is None:
            raise WorkflowError(f"确认单 {group_id} 不存在")
        return group

    def _build_checklist(self, group: dict[str, Any]) -> list[dict[str, Any]]:
        rows = store.rows(TRANSECT_MODULE)
        checklist = []
        for tid in group.get("样带ID列表", []):
            row = next((r for r in rows if int(r["id"]) == int(tid)), None)
            if row is None:
                checklist.append({"id": tid, "实际样带": f"#{tid}", "合格": False,
                                  "不合格原因": "样带台账缺失", "生效只数": 0,
                                  "调查依据": "缺失", "栖息地状态": "缺失"})
                continue
            eligible, reason = self._is_eligible(row)
            census = self._census(int(row.get("普查依据ID", 0)))
            checklist.append({
                "id": row["id"],
                "实际样带": row.get("实际样带"),
                "普查区域": row.get("普查区域"),
                "样带状态": row.get("样带状态"),
                "合格": eligible,
                "不合格原因": reason,
                "目击数量": row.get("目击数量"),
                "补查数量": row.get("补查数量"),
                "生效只数": self._effective_count(row),
                "栖息地调查ID": row.get("栖息地调查ID"),
                "栖息地状态": (self._habitat(int(row["栖息地调查ID"])) or {}).get("status", "缺失"),
                "普查依据ID": row.get("普查依据ID"),
                "调查依据": self._census_basis(census),
            })
        return checklist

    def _find_duplicate_in_other_groups(self, period: str, transect_ids: list[int],
                                        exclude_group: int | None) -> tuple[int, str] | None:
        """返回 (确认单ID, 样带名) 若同期同一样带已被别的确认单占用。"""
        rows = store.rows(TRANSECT_MODULE)
        name_of = {int(r["id"]): str(r.get("实际样带")) for r in rows}
        for group in store.rows(GROUP_MODULE):
            if exclude_group is not None and int(group["id"]) == exclude_group:
                continue
            if group.get("调查期") != period:
                continue
            for tid in transect_ids:
                if tid in group.get("样带ID列表", []):
                    return int(group["id"]), name_of.get(tid, f"#{tid}")
        return None

    # ───────────────────────── 撤销更正与复验补查 ─────────────────────────

    def revoke_transect(self, transect_id: int, reason: str) -> dict[str, Any]:
        reason = (reason or "").strip()
        if not reason:
            raise WorkflowError("撤销更正必须填写限期复验原因")
        with store.edit(TRANSECT_MODULE):
            row = self._raw_transect(transect_id)
            before = self._transect_view(row)
            if row.get("样带状态") == "已撤销":
                raise WorkflowError(f"样带「{row.get('实际样带')}」已是撤销状态，请勿重复撤销")
            row["样带状态"] = "已撤销"
            row["复查要求"] = reason
            row["更新时间"] = _now()
            row["更正记录"].append({
                "时间": _now(),
                "动作": "撤销更正",
                "原因": reason,
                "撤销前现场结论": {
                    "样带状态": before["样带状态"],
                    "生效只数": before["生效只数"],
                    "目击数量": before["目击数量"],
                    "补查数量": before["补查数量"],
                    "栖息地状态": before["栖息地状态"],
                    "普查依据": before["普查依据摘要"],
                },
                "撤销后现场结论": {
                    "样带状态": "已撤销",
                    "生效只数": 0,
                    "说明": "撤销后不再贡献有效样带，限期复验通过前不可用于新的报告",
                },
            })
            return self._transect_view(row)

    def reverify_transect(self, transect_id: int, conclusion: str) -> dict[str, Any]:
        conclusion = (conclusion or "").strip()
        if not conclusion:
            raise WorkflowError("复验必须填写现场复验结论")
        with store.edit(TRANSECT_MODULE):
            row = self._raw_transect(transect_id)
            before = self._transect_view(row)
            if row.get("样带状态") != "已撤销":
                raise WorkflowError("只有已撤销的样带才能登记限期复验结论")
            # 复验只恢复样带资格；若栖息地仍处于需复查，资格依旧不成立。
            habitat = self._habitat(int(row.get("栖息地调查ID", 0)))
            habitat_blocked = bool(habitat and habitat.get("status") == "需复查")
            row["样带状态"] = "复查中" if habitat_blocked else "复验通过"
            row["复查要求"] = ("栖息地仍处「需复查」，待栖息地复查完成后恢复合格"
                              if habitat_blocked else "")
            row["更新时间"] = _now()
            row["更正记录"].append({
                "时间": _now(),
                "动作": "限期复验",
                "复验结论": conclusion,
                "复验前现场结论": {
                    "样带状态": before["样带状态"],
                    "生效只数": before["生效只数"],
                },
                "复验后现场结论": {
                    "样带状态": row["样带状态"],
                    "栖息地状态": habitat.get("status") if habitat else "缺失",
                    "说明": "复验记录已保存；栖息地复查通过且数量有效后才重新计为合格样带",
                },
            })
            return self._transect_view(row)

    def supplement_transect(self, transect_id: int, count: int, basis: str) -> dict[str, Any]:
        basis = (basis or "").strip()
        if not basis:
            raise WorkflowError("补查必须填写补查调查依据")
        try:
            count = int(count)
        except (TypeError, ValueError):
            raise WorkflowError("补查只数必须是整数")
        if count <= 0:
            raise WorkflowError("补查只数必须大于 0 才能取得样带资格")
        with store.edit(TRANSECT_MODULE):
            row = self._raw_transect(transect_id)
            before = self._transect_view(row)
            habitat = self._habitat(int(row.get("栖息地调查ID", 0)))
            if habitat is None:
                raise WorkflowError("缺少栖息地调查记录，无法登记补查")
            if habitat.get("status") == "需复查":
                raise WorkflowError(
                    "栖息地调查仍为「需复查」，请先在栖息地调查完成复查，再回来续办补查")
            row["补查数量"] = count
            row["复查要求"] = ""
            row["样带状态"] = "复验通过"
            row["更新时间"] = _now()
            row["更正记录"].append({
                "时间": _now(),
                "动作": "补查登记",
                "补查只数": count,
                "补查依据": basis,
                "补查前现场结论": {
                    "样带状态": before["样带状态"],
                    "生效只数": before["生效只数"],
                    "目击数量": before["目击数量"],
                },
                "补查后现场结论": {
                    "样带状态": "复验通过",
                    "生效只数": count,
                    "说明": "补查取得资格，生效只数以补查数量为准",
                },
            })
            # 同步普查依据记录，保证组内「调查依据」可回查。
            census = self._census(int(row.get("普查依据ID", 0)))
            if census is not None:
                census["目击数量"] = count
                census["置信区间"] = str(census.get("置信区间") or "90%")
                census["状态备注"] = f"补查登记：{basis}"
                census["备注说明"] = f"{census.get('备注说明', '')}（补查 {count} 只：{basis}）".strip()
            return self._transect_view(row)

    # ───────────────────────── 年度采用与追核 ─────────────────────────

    def adopt_for_annual(self, annual_report_id: int, group_id: int,
                         scope_note: str = "") -> dict[str, Any]:
        with store.edit(ADOPTION_MODULE):
            report = store.find("annual_summary", annual_report_id)
            if report is None:
                raise WorkflowError(f"年度报告 {annual_report_id} 不存在")
            if report.get("status") == "已发布":
                raise WorkflowError("报告已发布，不能再变更采用范围")
            group = self._find_group(group_id)
            if not str(group.get("确认状态", "")).startswith("已确认"):
                raise WorkflowError("确认单尚未完成成组确认，不能被年度审核采用")

            rows = store.rows(ADOPTION_MODULE)
            if any(int(a.get("年度报告ID", -1)) == annual_report_id
                   and int(a.get("确认单ID", -2)) == group_id
                   for a in rows):
                raise WorkflowError("该确认单已被本年度报告采用，采用事实不可重复登记")

            snapshot_items = []
            for item in self._build_checklist(group):
                if item["合格"]:
                    snapshot_items.append({
                        "样带ID": item["id"],
                        "实际样带": item["实际样带"],
                        "生效只数": item["生效只数"],
                        "调查依据": item["调查依据"],
                    })
            snapshot_total = sum(int(i["生效只数"]) for i in snapshot_items)
            limited = not group.get("可出具完整区域估计", False)
            adoption = {
                "id": max((int(r.get("id", 0)) for r in rows), default=0) + 1,
                "年度报告ID": annual_report_id,
                "确认单ID": group_id,
                "调查期": group.get("调查期"),
                "采用时间": _now(),
                "采用范围": group.get("估计范围"),
                "是否有限范围": limited,
                "采用时合格样带": snapshot_items,
                "采用时样带ID": [i["样带ID"] for i in snapshot_items],
                "采用时合计只数": snapshot_total,
                "采用时结论": group.get("结论说明"),
                "是否覆盖东段": any("东" in str(i["实际样带"]) for i in snapshot_items),
                "范围备注": scope_note,
                "不可变快照": True,
            }
            rows.append(adoption)
            return dict(adoption)

    def recheck_adoption(self, annual_report_id: int) -> dict[str, Any]:
        """年度审核员对已采用范围发起追核：独立回执当前是否还可发布。

        采用快照本身不可变；追核只对照普查侧现状重新核算，并明确有限范围
        不得被描述成已覆盖东段。
        """
        with store.edit(ADOPTION_MODULE):
            adoptions = [a for a in store.rows(ADOPTION_MODULE)
                         if int(a.get("年度报告ID", -1)) == annual_report_id]
            if not adoptions:
                raise WorkflowError("该年度报告尚未采用任何样带确认范围，无对象可追核")
            report = store.find("annual_summary", annual_report_id)
            receipts = []
            any_full = False
            for adoption in adoptions:
                current_views = {
                    int(t["id"]): self._transect_view(t)
                    for t in store.rows(TRANSECT_MODULE)
                }
                adopted_items = adoption.get("采用时合格样带", [])
                detail = []
                still_valid = 0
                for item in adopted_items:
                    tid = int(item["样带ID"])
                    view = current_views.get(tid)
                    now_eligible = bool(view and view["合格"])
                    if now_eligible:
                        still_valid += 1
                    detail.append({
                        "样带ID": tid,
                        "实际样带": item["实际样带"],
                        "采用时只数": item["生效只数"],
                        "采用事实保留": True,
                        "当前是否合格": now_eligible,
                        "当前状态": view["样带状态"] if view else "台账缺失",
                        "当前不合格原因": None if now_eligible else (view or {}).get("不合格原因"),
                        "撤销后是否可用于新报告": now_eligible,
                    })
                limited = bool(adoption.get("是否有限范围"))
                # 发布门槛：采用时的每条样带当前仍合格；有限范围永远不能宣称覆盖东段。
                publishable = all(d["当前是否合格"] for d in detail)
                if not limited and still_valid >= FULL_ESTIMATE_REQUIRED:
                    any_full = True
                receipts.append({
                    "采用ID": adoption["id"],
                    "确认单ID": adoption["确认单ID"],
                    "采用范围": adoption["采用范围"],
                    "采用时合计只数": adoption.get("采用时合计只数"),
                    "采用事实仍在": True,
                    "当前仍合格样带数": still_valid,
                    "当前合格样带": [d["实际样带"] for d in detail if d["当前是否合格"]],
                    "是否有限范围": limited,
                    "能否声称覆盖东段": bool(adoption.get("是否覆盖东段")),
                    "追核明细": detail,
                    "本范围是否仍可发布": publishable,
                    "说明": (
                        "有限范围采用事实保留，但不得在任何追核/发布结论中表述为已覆盖东段"
                        if limited else "完整区域估计范围，按当前样带资格复核可发布性"),
                })
            overall = all(r["本范围是否仍可发布"] for r in receipts)
            return {
                "年度报告ID": annual_report_id,
                "报告状态": report.get("status") if report else "缺失",
                "报告是否已发布": bool(report and report.get("status") == "已发布"),
                "追核时间": _now(),
                "是否仍可发布": overall,
                "是否存在完整估计范围": any_full,
                "回执说明": (
                    "所有已采用样带当前仍合格，可按原采用范围继续审核"
                    if overall else
                    "存在已采用样带当前不合格（如撤销待复验），原采用事实保留但本报告暂不可发布，"
                    "须等待限期复验通过后方可用于新的报告"),
                "回执明细": receipts,
            }

    def annual_region_view(self, annual_report_id: int) -> dict[str, Any]:
        """年度审核员从年度总结打开区域：看出当时实际可作为审核依据的样带。"""
        report = store.find("annual_summary", annual_report_id)
        if report is None:
            raise WorkflowError(f"年度报告 {annual_report_id} 不存在")
        adoptions = [a for a in store.rows(ADOPTION_MODULE)
                     if int(a.get("年度报告ID", -1)) == annual_report_id]
        if not adoptions:
            return {
                "年度报告ID": annual_report_id,
                "报告状态": report.get("status"),
                "已采用范围": [],
                "可否继续区域审核": False,
                "提示": "该报告尚未采用任何样带确认范围，区域审核还不能继续，请先在种群普查完成成组确认",
            }
        ranges = []
        for adoption in adoptions:
            current_views = {int(t["id"]): self._transect_view(t)
                             for t in store.rows(TRANSECT_MODULE)}
            basis = []
            for item in adoption.get("采用时合格样带", []):
                view = current_views.get(int(item["样带ID"]))
                basis.append({
                    "实际样带": item["实际样带"],
                    "采用时只数": item["生效只数"],
                    "采用时调查依据": item["调查依据"],
                    "采用事实保留": True,
                    "当前状态": view["样带状态"] if view else "台账缺失",
                    "当前是否合格": bool(view and view["合格"]),
                })
            ranges.append({
                "采用ID": adoption["id"],
                "调查期": adoption.get("调查期"),
                "采用范围": adoption.get("采用范围"),
                "是否有限范围": adoption.get("是否有限范围"),
                "采用时合计只数": adoption.get("采用时合计只数"),
                "是否覆盖东段": adoption.get("是否覆盖东段"),
                "审核依据样带": basis,
            })
        all_good = all(all(b["当前是否合格"] for b in r["审核依据样带"]) for r in ranges)
        return {
            "年度报告ID": annual_report_id,
            "报告状态": report.get("status"),
            "已采用范围": ranges,
            "可否继续区域审核": all_good,
            "提示": (
                "以下样带为本次审核实际可用依据；有限范围不包含东段，不得表述为已覆盖东段"
                if all_good else
                "部分已采用样带当前已不合格，区域审核不能继续，需等待限期复验并重新追核"),
        }


census_transect_service = CensusTransectService()
