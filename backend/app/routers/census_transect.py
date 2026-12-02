"""样带成组确认工作流路由。

普查员侧：样带台账、成组确认单、撤销更正、复验补查。
年度审核侧：采用确认范围、区域审核视图、独立追核回执。
动作接口统一返回 {ok, message, data}，业务规则不满足时返回 400。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.services.census_transect import (
    WorkflowError,
    census_transect_service as service,
)

router = APIRouter(prefix="/api/census-transect", tags=["样带成组确认"])


class WorkflowResult(BaseModel):
    ok: bool
    message: str
    data: Any | None = None


class GroupCreatePayload(BaseModel):
    survey_period: str = Field(description="调查期，如 2026年第二期")
    transect_ids: list[int] = Field(default_factory=list)
    remark: str = ""


class TransectIdPayload(BaseModel):
    transect_id: int


class RevokePayload(BaseModel):
    transect_id: int
    reason: str


class ReverifyPayload(BaseModel):
    transect_id: int
    conclusion: str


class SupplementPayload(BaseModel):
    transect_id: int
    count: int
    basis: str


class AdoptPayload(BaseModel):
    annual_report_id: int
    group_id: int
    scope_note: str = ""


class AnnualReportPayload(BaseModel):
    annual_report_id: int


def _run(action, *args):
    try:
        data = action(*args)
    except WorkflowError as exc:
        return WorkflowResult(ok=False, message=str(exc), data=None)
    return WorkflowResult(ok=True, message="操作成功", data=data)


# ── 普查员：样带台账 ──

@router.get("/transects", response_model=WorkflowResult)
def list_transects(survey_period: str | None = None) -> WorkflowResult:
    return WorkflowResult(ok=True, message="ok",
                          data=service.list_transects(survey_period))


@router.get("/transects/{transect_id}", response_model=WorkflowResult)
def get_transect(transect_id: int) -> WorkflowResult:
    return _run(service.get_transect, transect_id)


# ── 普查员：成组确认单 ──

@router.get("/groups", response_model=WorkflowResult)
def list_groups(survey_period: str | None = None) -> WorkflowResult:
    return WorkflowResult(ok=True, message="ok",
                          data=service.list_groups(survey_period))


@router.get("/groups/{group_id}", response_model=WorkflowResult)
def get_group(group_id: int) -> WorkflowResult:
    return _run(service.group_detail, group_id)


@router.post("/groups", response_model=WorkflowResult)
def create_group(payload: GroupCreatePayload) -> WorkflowResult:
    return _run(service.create_group, payload.survey_period,
                payload.transect_ids, payload.remark)


@router.post("/groups/{group_id}/confirm", response_model=WorkflowResult)
def confirm_group(group_id: int) -> WorkflowResult:
    return _run(service.confirm_group, group_id)


@router.post("/groups/{group_id}/transects", response_model=WorkflowResult)
def add_transect(group_id: int, payload: TransectIdPayload) -> WorkflowResult:
    return _run(service.add_transect, group_id, payload.transect_id)


# ── 普查员：撤销更正 / 复验 / 补查 ──

@router.post("/transects/revoke", response_model=WorkflowResult)
def revoke_transect(payload: RevokePayload) -> WorkflowResult:
    return _run(service.revoke_transect, payload.transect_id, payload.reason)


@router.post("/transects/reverify", response_model=WorkflowResult)
def reverify_transect(payload: ReverifyPayload) -> WorkflowResult:
    return _run(service.reverify_transect, payload.transect_id, payload.conclusion)


@router.post("/transects/supplement", response_model=WorkflowResult)
def supplement_transect(payload: SupplementPayload) -> WorkflowResult:
    return _run(service.supplement_transect, payload.transect_id,
                payload.count, payload.basis)


# ── 年度审核员：采用 / 区域视图 / 追核 ──

@router.post("/adoptions", response_model=WorkflowResult)
def adopt_for_annual(payload: AdoptPayload) -> WorkflowResult:
    return _run(service.adopt_for_annual, payload.annual_report_id,
                payload.group_id, payload.scope_note)


@router.get("/adoptions", response_model=WorkflowResult)
def list_adoptions(annual_report_id: int | None = None) -> WorkflowResult:
    return WorkflowResult(ok=True, message="ok",
                          data=service.list_adoptions(annual_report_id))


@router.get("/annual/{annual_report_id}/region", response_model=WorkflowResult)
def annual_region_view(annual_report_id: int) -> WorkflowResult:
    return _run(service.annual_region_view, annual_report_id)


@router.post("/annual/{annual_report_id}/recheck", response_model=WorkflowResult)
def recheck_adoption(annual_report_id: int) -> WorkflowResult:
    return _run(service.recheck_adoption, annual_report_id)
