<template>
  <section class="page">
    <header class="page-head">
      <div>
        <h2>年度总结 · 区域样带审核</h2>
        <p class="page-desc">
          从年度报告打开区域，查看当时实际可作为审核依据的样带；对已采用范围发起追核，
          取得是否仍可发布的独立回执。有限范围永远不能表述为已覆盖东段。
        </p>
      </div>
      <div class="page-actions">
        <a class="btn" href="#/annual_summary">返回年度总结</a>
        <a class="btn" href="#/census-transect">前往样带成组确认</a>
      </div>
    </header>

    <p v-if="message" :class="['workflow-banner', messageOk ? 'ok' : 'err']" data-testid="review-message">
      {{ message }}
    </p>

    <!-- 选择年度报告 -->
    <div class="filter-bar report-bar">
      <label class="filter-item">
        <span>选择正在处理的年度报告</span>
        <select v-model="reportId" data-testid="report-picker" @change="loadReport">
          <option v-for="r in reports" :key="r.id" :value="Number(r.id)">
            #{{ r.id }} {{ r.报告年份 }}（{{ r.status }}）
          </option>
        </select>
      </label>
      <button class="btn" type="button" @click="loadReports">刷新报告列表</button>
    </div>

    <template v-if="region">
      <div class="stat-row">
        <article class="stat-card">
          <span class="stat-label">报告状态</span>
          <strong class="stat-value">{{ region.报告状态 }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">已采用范围数</span>
          <strong class="stat-value">{{ region.已采用范围.length }}</strong>
        </article>
        <article class="stat-card">
          <span class="stat-label">区域审核能否继续</span>
          <strong class="stat-value" :class="region.可否继续区域审核 ? 'ok-text' : 'err-text'">
            {{ region.可否继续区域审核 ? '可以继续' : '不能继续' }}
          </strong>
        </article>
      </div>

      <p :class="region.可否继续区域审核 ? 'ok-text' : 'warn-text'" data-testid="region-tip">
        {{ region.提示 }}
      </p>

      <!-- 已采用范围（不可变采用事实） -->
      <div v-for="scope in region.已采用范围" :key="scope.采用ID" class="detail-panel"
           :data-testid="`scope-${scope.采用ID}`">
        <div class="detail-head">
          <h4>采用范围 #{{ scope.采用ID }} · {{ scope.调查期 }}</h4>
          <span :class="['badge', scope.是否有限范围 ? 'badge-limited' : 'badge-ok']">
            {{ scope.采用范围 }}
          </span>
        </div>
        <p class="muted">
          采用时合计 {{ scope.采用时合计只数 }} 只 ·
          <strong :class="scope.是否覆盖东段 ? 'ok-text' : 'warn-text'">
            {{ scope.是否覆盖东段 ? '该范围覆盖东段' : '该范围不包含东段，不得表述为已覆盖东段' }}
          </strong>
        </p>
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr>
                <th>实际样带</th>
                <th>采用时只数</th>
                <th>采用时调查依据</th>
                <th>采用事实</th>
                <th>当前状态</th>
                <th>当前资格</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="b in scope.审核依据样带" :key="b.实际样带"
                  :class="{ 'row-ineligible': !b.当前是否合格 }">
                <td><strong>{{ b.实际样带 }}</strong></td>
                <td>{{ b.采用时只数 }}</td>
                <td class="basis-cell">{{ b.采用时调查依据 }}</td>
                <td>
                  <span class="badge badge-ok">采用事实保留</span>
                </td>
                <td>{{ b.当前状态 }}</td>
                <td>
                  <span :class="['badge', b.当前是否合格 ? 'badge-ok' : 'badge-no']">
                    {{ b.当前是否合格 ? '当前合格' : '当前不合格（复验后才可用于新报告）' }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <div v-if="!region.已采用范围.length" class="detail-panel">
        <p class="muted">本报告尚未采用任何样带确认范围，可在下方选择一张已确认的确认单进行采用。</p>
      </div>

      <!-- 采用确认单 -->
      <h3 class="section-title">采用已确认的样带确认单</h3>
      <div class="table-scroll">
        <table class="data-table" data-testid="adopt-table">
          <thead>
            <tr>
              <th>确认单</th><th>调查期</th><th>确认状态</th><th>范围</th><th>合格样带/只数</th><th>结论</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="g in confirmableGroups" :key="g.id">
              <td>#{{ g.id }}</td>
              <td>{{ g.调查期 }}</td>
              <td><span class="badge">{{ g.确认状态 }}</span></td>
              <td>
                <span :class="['badge', g.可出具完整区域估计 ? 'badge-ok' : 'badge-limited']">
                  {{ g.估计范围 }}
                </span>
              </td>
              <td>{{ g.合格样带数 }} 条 / {{ g.确认合计只数 }} 只</td>
              <td class="basis-cell">{{ g.结论说明 }}</td>
              <td class="row-actions">
                <button class="link primary-link" type="button"
                        :data-testid="`adopt-${g.id}`" @click="onAdopt(g.id)">
                  采用到本报告
                </button>
              </td>
            </tr>
            <tr v-if="!confirmableGroups.length">
              <td colspan="7" class="empty-state">暂无可采用的已确认确认单，请先到样带成组确认页完成确认。</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 追核 -->
      <div class="recheck-bar">
        <button class="btn primary" type="button" data-testid="recheck"
                :disabled="!region.已采用范围.length" @click="onRecheck">
          对已采用范围发起追核
        </button>
      </div>

      <!-- 追核回执 -->
      <div v-if="receipt" class="detail-panel receipt" data-testid="receipt">
        <div class="detail-head">
          <h4>独立追核回执 · {{ receipt.追核时间 }}</h4>
          <span :class="['badge', receipt.是否仍可发布 ? 'badge-ok' : 'badge-no']">
            {{ receipt.是否仍可发布 ? '仍可发布' : '暂不可发布' }}
          </span>
        </div>
        <p :class="receipt.是否仍可发布 ? 'ok-text' : 'warn-text'">{{ receipt.回执说明 }}</p>
        <p class="muted">
          报告状态：{{ receipt.报告状态 }}{{ receipt.报告是否已发布 ? '（已发布）' : '（尚未公开）' }}
        </p>
        <div v-for="r in receipt.回执明细" :key="r.采用ID" class="receipt-scope">
          <div class="detail-head">
            <h5>采用 #{{ r.采用ID }}（确认单 #{{ r.确认单ID }}）· {{ r.采用范围 }}</h5>
            <span :class="['badge', r.本范围是否仍可发布 ? 'badge-ok' : 'badge-no']">
              {{ r.本范围是否仍可发布 ? '可发布' : '不可发布' }}
            </span>
          </div>
          <p class="muted">{{ r.说明 }}</p>
          <ul class="receipt-list">
            <li v-for="d in r.追核明细" :key="d.样带ID"
                :class="{ invalid: !d.当前是否合格 }">
              <strong>{{ d.实际样带 }}</strong>：
              采用时 {{ d.采用时只数 }} 只，采用事实 {{ d.采用事实保留 ? '仍在' : '缺失' }}；
              当前状态「{{ d.当前状态 }}」，
              <template v-if="d.当前是否合格">当前合格</template>
              <template v-else>当前不合格（{{ d.当前不合格原因 }}），复验通过前不可用于新报告</template>
            </li>
          </ul>
          <p class="warn-text" v-if="r.是否有限范围">
            本范围为有限范围，追核与发布均不能把它称为已经覆盖东段（能否声称覆盖东段：{{ r.能否声称覆盖东段 ? '是' : '否' }}）。
          </p>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { listEntries } from '@/api/backend-service'
import {
  adoptForAnnual,
  getAnnualRegion,
  listGroups,
  recheckAdoption,
} from '@/api/census-workflow'
import type {
  GroupDetail,
  RecheckReceipt,
  RegionView,
} from '@/api/census-workflow'
import type { EntryRow } from '@/data/types'

const reports = ref<EntryRow[]>([])
const reportId = ref<number | null>(null)
const region = ref<RegionView | null>(null)
const groups = ref<GroupDetail[]>([])
const receipt = ref<RecheckReceipt | null>(null)
const message = ref('')
const messageOk = ref(true)

const confirmableGroups = computed(() =>
  groups.value.filter((g) => String(g.确认状态).startsWith('已确认')),
)

function flash(ok: boolean, text: string) {
  messageOk.value = ok
  message.value = text
}

async function loadReports() {
  const payload = await listEntries('annual_summary', {})
  reports.value = payload.items
  if (!reportId.value && reports.value.length) {
    // 默认选中尚未发布的区域审核报告（种子数据 #5）。
    const preferred = reports.value.find((r) => r.status !== '已发布')
    reportId.value = Number((preferred ?? reports.value[0]).id)
  }
  await loadReport()
}

async function loadReport() {
  receipt.value = null
  if (reportId.value === null) return
  const [regionRes, groupRes] = await Promise.all([
    getAnnualRegion(reportId.value),
    listGroups(),
  ])
  if (regionRes.ok && regionRes.data) region.value = regionRes.data
  else flash(false, regionRes.message)
  if (groupRes.ok && groupRes.data) groups.value = groupRes.data
}

async function onAdopt(groupId: number) {
  if (reportId.value === null) return
  const res = await adoptForAnnual(reportId.value, groupId)
  if (!res.ok) {
    flash(false, res.message)
    return
  }
  flash(true, `确认单 #${groupId} 已采用到报告 #${reportId.value}，采用快照不可变`)
  await loadReport()
}

async function onRecheck() {
  if (reportId.value === null) return
  const res = await recheckAdoption(reportId.value)
  if (!res.ok || !res.data) {
    flash(false, res.message)
    receipt.value = null
    return
  }
  receipt.value = res.data
  flash(true, '追核完成，请查看独立回执')
  await loadReport()
}

onMounted(loadReports)
</script>

<style scoped>
.section-title {
  margin: 22px 0 10px;
  font-size: 16px;
  color: #173c32;
}
.workflow-banner {
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 13px;
  margin: 8px 0;
}
.workflow-banner.ok { background: #dcfce7; color: #166534; border: 1px solid #86efac; }
.workflow-banner.err { background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }
.badge {
  display: inline-block;
  padding: 2px 8px;
  border-radius: 10px;
  font-size: 12px;
  background: #e2e8f0;
  color: #334155;
  white-space: nowrap;
}
.badge-ok { background: #dcfce7; color: #166534; }
.badge-no { background: #fee2e2; color: #991b1b; }
.badge-limited { background: #fef3c7; color: #92400e; }
.muted { color: #64748b; font-size: 12px; }
.warn-text { color: #b45309; font-size: 13px; }
.ok-text { color: #166534; }
.err-text { color: #991b1b; }
.row-ineligible { background: #fff7f6; }
.basis-cell { max-width: 320px; font-size: 12px; line-height: 1.5; }
.report-bar { align-items: flex-end; }
.report-bar select {
  padding: 8px 10px;
  border: 1px solid #9eafa4;
  border-radius: 6px;
  font-size: 13px;
  min-width: 280px;
}
.detail-panel {
  margin: 14px 0;
  padding: 16px;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
}
.detail-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.primary-link { color: #175849; font-weight: 600; }
.recheck-bar { margin: 16px 0; }
.receipt { border-left: 4px solid #175849; }
.receipt-scope {
  border-top: 1px dashed var(--border);
  margin-top: 12px;
  padding-top: 10px;
}
.receipt-list { margin: 8px 0 0; padding-left: 18px; font-size: 13px; line-height: 1.9; }
.receipt-list li.invalid { color: #991b1b; }
</style>