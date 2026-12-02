/** 样带成组确认工作流接口封装。 */
import { request } from './client'

export type WorkflowResult<T> = {
  ok: boolean
  message: string
  data: T | null
}

export type TransectView = {
  id: number
  实际样带: string
  调查期: string
  普查区域: string
  样带状态: string
  复查要求: string
  目击数量: number | null
  补查数量: number | null
  生效只数: number
  合格: boolean
  不合格原因: string
  栖息地调查ID: number
  栖息地状态: string
  普查依据ID: number
  普查依据状态: string
  普查依据摘要: string
  更正记录: CorrectionRecord[]
  更新时间: string
}

export type CorrectionRecord = {
  时间: string
  动作: string
  原因?: string
  复验结论?: string
  补查只数?: number
  补查依据?: string
  撤销前现场结论?: Record<string, unknown>
  撤销后现场结论?: Record<string, unknown>
  复验前现场结论?: Record<string, unknown>
  复验后现场结论?: Record<string, unknown>
  补查前现场结论?: Record<string, unknown>
  补查后现场结论?: Record<string, unknown>
}

export type ChecklistItem = {
  id: number
  实际样带: string
  普查区域?: string
  样带状态?: string
  合格: boolean
  不合格原因: string
  目击数量?: number | null
  补查数量?: number | null
  生效只数: number
  栖息地调查ID?: number
  栖息地状态?: string
  普查依据ID?: number
  调查依据: string
}

export type GroupDetail = {
  id: number
  调查期: string
  样带ID列表: number[]
  确认状态: string
  估计范围: string
  合格样带数: number
  欠样样带: { 样带ID: number; 实际样带: string; 原因: string }[]
  确认合计只数: number
  可出具完整区域估计: boolean
  结论说明: string
  备注: string
  确认清单: ChecklistItem[]
  当前合格合计只数: number
  已被年度采用: boolean
  采用记录: { 采用ID: number; 年度报告ID: number; 采用范围: string; 采用时间: string }[]
  操作记录: { 时间: string; 动作: string; 明细: string }[]
  创建时间: string
  更新时间: string
}

export type Adoption = {
  id: number
  年度报告ID: number
  确认单ID: number
  调查期: string
  采用时间: string
  采用范围: string
  是否有限范围: boolean
  采用时合格样带: { 样带ID: number; 实际样带: string; 生效只数: number; 调查依据: string }[]
  采用时样带ID: number[]
  采用时合计只数: number
  采用时结论: string
  是否覆盖东段: boolean
  范围备注: string
  不可变快照: boolean
}

export type RegionView = {
  年度报告ID: number
  报告状态: string
  已采用范围: {
    采用ID: number
    调查期: string
    采用范围: string
    是否有限范围: boolean
    采用时合计只数: number
    是否覆盖东段: boolean
    审核依据样带: {
      实际样带: string
      采用时只数: number
      采用时调查依据: string
      采用事实保留: boolean
      当前状态: string
      当前是否合格: boolean
    }[]
  }[]
  可否继续区域审核: boolean
  提示: string
}

export type RecheckReceipt = {
  年度报告ID: number
  报告状态: string
  报告是否已发布: boolean
  追核时间: string
  是否仍可发布: boolean
  是否存在完整估计范围: boolean
  回执说明: string
  回执明细: {
    采用ID: number
    确认单ID: number
    采用范围: string
    采用时合计只数: number
    采用事实仍在: boolean
    当前仍合格样带数: number
    当前合格样带: string[]
    是否有限范围: boolean
    能否声称覆盖东段: boolean
    追核明细: {
      样带ID: number
      实际样带: string
      采用时只数: number
      采用事实保留: boolean
      当前是否合格: boolean
      当前状态: string
      当前不合格原因: string | null
      撤销后是否可用于新报告: boolean
    }[]
    本范围是否仍可发布: boolean
    说明: string
  }[]
}

async function workflowFetch<T>(path: string, init?: RequestInit): Promise<WorkflowResult<T>> {
  const response = await request(path, init)
  return (await response.json()) as WorkflowResult<T>
}

export function listTransects(surveyPeriod?: string): Promise<WorkflowResult<TransectView[]>> {
  const query = surveyPeriod ? `?survey_period=${encodeURIComponent(surveyPeriod)}` : ''
  return workflowFetch(`/api/census-transect/transects${query}`)
}

export function listGroups(surveyPeriod?: string): Promise<WorkflowResult<GroupDetail[]>> {
  const query = surveyPeriod ? `?survey_period=${encodeURIComponent(surveyPeriod)}` : ''
  return workflowFetch(`/api/census-transect/groups${query}`)
}

export function getGroup(groupId: number): Promise<WorkflowResult<GroupDetail>> {
  return workflowFetch(`/api/census-transect/groups/${groupId}`)
}

export function createGroup(
  surveyPeriod: string,
  transectIds: number[],
  remark = '',
): Promise<WorkflowResult<GroupDetail>> {
  return workflowFetch('/api/census-transect/groups', {
    method: 'POST',
    body: JSON.stringify({ survey_period: surveyPeriod, transect_ids: transectIds, remark }),
  })
}

export function confirmGroup(groupId: number): Promise<WorkflowResult<GroupDetail>> {
  return workflowFetch(`/api/census-transect/groups/${groupId}/confirm`, { method: 'POST' })
}

export function addTransectToGroup(
  groupId: number,
  transectId: number,
): Promise<WorkflowResult<GroupDetail>> {
  return workflowFetch(`/api/census-transect/groups/${groupId}/transects`, {
    method: 'POST',
    body: JSON.stringify({ transect_id: transectId }),
  })
}

export function revokeTransect(
  transectId: number,
  reason: string,
): Promise<WorkflowResult<TransectView>> {
  return workflowFetch('/api/census-transect/transects/revoke', {
    method: 'POST',
    body: JSON.stringify({ transect_id: transectId, reason }),
  })
}

export function reverifyTransect(
  transectId: number,
  conclusion: string,
): Promise<WorkflowResult<TransectView>> {
  return workflowFetch('/api/census-transect/transects/reverify', {
    method: 'POST',
    body: JSON.stringify({ transect_id: transectId, conclusion }),
  })
}

export function supplementTransect(
  transectId: number,
  count: number,
  basis: string,
): Promise<WorkflowResult<TransectView>> {
  return workflowFetch('/api/census-transect/transects/supplement', {
    method: 'POST',
    body: JSON.stringify({ transect_id: transectId, count, basis }),
  })
}

export function adoptForAnnual(
  annualReportId: number,
  groupId: number,
  scopeNote = '',
): Promise<WorkflowResult<Adoption>> {
  return workflowFetch('/api/census-transect/adoptions', {
    method: 'POST',
    body: JSON.stringify({
      annual_report_id: annualReportId,
      group_id: groupId,
      scope_note: scopeNote,
    }),
  })
}

export function listAdoptions(annualReportId?: number): Promise<WorkflowResult<Adoption[]>> {
  const query = annualReportId !== undefined ? `?annual_report_id=${annualReportId}` : ''
  return workflowFetch(`/api/census-transect/adoptions${query}`)
}

export function getAnnualRegion(annualReportId: number): Promise<WorkflowResult<RegionView>> {
  return workflowFetch(`/api/census-transect/annual/${annualReportId}/region`)
}

export function recheckAdoption(annualReportId: number): Promise<WorkflowResult<RecheckReceipt>> {
  return workflowFetch(`/api/census-transect/annual/${annualReportId}/recheck`, {
    method: 'POST',
  })
}
