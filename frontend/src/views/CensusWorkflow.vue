<template>
  <section class="page">
    <header class="page-head">
      <div>
        <h2>种群普查 · 样带成组确认</h2>
        <p class="page-desc">
          按栖息地复查状态核算同一调查期的可用样带，成组确认并取得样带确认清单；
          同一实际样带只能贡献一次，合格样带不足 3 条不能出具完整区域估计。
        </p>
      </div>
      <div class="page-actions">
        <a class="btn" href="#/population_census">返回普查记录</a>
        <a class="btn" href="#/habitat_survey">前往栖息地复查</a>
      </div>
    </header>

    <p v-if="message" :class="['workflow-banner', messageOk ? 'ok' : 'err']" data-testid="workflow-message">
      {{ message }}
    </p>

    <div class="stat-row">
      <article class="stat-card">
        <span class="stat-label">本期样带总数</span>
        <strong class="stat-value">{{ transects.length }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">当前合格样带</span>
        <strong class="stat-value">{{ eligibleCount }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">合格样带合计只数</span>
        <strong class="stat-value">{{ eligibleTotal }}</strong>
      </article>
      <article class="stat-card">
        <span class="stat-label">可否出具完整区域估计</span>
        <strong class="stat-value">{{ eligibleCount >= 3 ? '可以' : '不可以' }}</strong>
      </article>
    </div>

    <!-- 样带台账 -->
    <h3 class="section-title">① 样带台账（按栖息地复查状态核算资格）</h3>
    <div class="table-scroll">
      <table class="data-table" data-testid="transect-table">
        <thead>
          <tr>
            <th>选择</th>
            <th>实际样带</th>
            <th>调查期</th>
            <th>栖息地复查状态</th>
            <th>普查调查依据</th>
            <th>目击/补查只数</th>
            <th>样带状态</th>
            <th>资格核算</th>
            <th>现场操作</th>
            <th>更正前后结论</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in transects" :key="t.id" :data-testid="`transect-${t.id}`"
              :class="{ 'row-ineligible': !t.合格 }">
            <td>
              <input type="checkbox" :value="t.id" v-model="selectedIds"
                     :data-testid="`pick-${t.id}`" />
            </td>
            <td><strong>{{ t.实际样带 }}</strong><br /><span class="muted">{{ t.普查区域 }}</span></td>
            <td>{{ t.调查期 }}</td>
            <td>
              <span :class="['badge', habitatBadgeClass(t.栖息地状态)]">{{ t.栖息地状态 }}</span>
              <div v-if="t.复查要求" class="warn-text">{{ t.复查要求 }}</div>
            </td>
            <td class="basis-cell">
              <div>{{ t.普查依据摘要 }}</div>
              <div class="muted">依据状态：{{ t.普查依据状态 }}</div>
            </td>
            <td>
              目击 {{ t.目击数量 ?? '—' }}<br />
              补查 {{ t.补查数量 ?? '—' }}<br />
              <strong>生效 {{ t.生效只数 }} 只</strong>
            </td>
            <td><span class="badge">{{ t.样带状态 }}</span></td>
            <td>
              <span :class="['badge', t.合格 ? 'badge-ok' : 'badge-no']">
                {{ t.合格 ? '合格有效样带' : '不计入有效样带' }}
              </span>
              <div v-if="!t.合格" class="warn-text">{{ t.不合格原因 }}</div>
            </td>
            <td class="row-actions">
              <button class="link action-warn" type="button"
                      :data-testid="`revoke-${t.id}`" @click="openRevoke(t)">撤销更正</button>
              <button class="link" type="button" :disabled="t.样带状态 !== '已撤销'"
                      :data-testid="`reverify-${t.id}`" @click="openReverify(t)">限期复验</button>
              <button class="link" type="button"
                      :data-testid="`supplement-${t.id}`" @click="openSupplement(t)">补查登记</button>
            </td>
            <td>
              <button v-if="t.更正记录.length" class="link" type="button"
                      @click="correctionTransect = t">查看（{{ t.更正记录.length }} 条）</button>
              <span v-else class="muted">—</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 成组确认 -->
    <h3 class="section-title">② 样带成组确认</h3>
    <div class="group-bar">
      <label class="create-field">
        <span>调查期</span>
        <input v-model="surveyPeriod" data-testid="survey-period" placeholder="如 2026年第二期" />
      </label>
      <button class="btn primary" type="button" data-testid="create-group"
              :disabled="!selectedIds.length" @click="onCreateGroup">
        用选中的 {{ selectedIds.length }} 条样带新建确认单
      </button>
      <button v-if="activeGroup" class="btn" type="button" @click="activeGroup = null">
        取消聚焦确认单
      </button>
    </div>

    <div class="table-scroll">
      <table class="data-table" data-testid="group-table">
        <thead>
          <tr>
            <th>确认单</th>
            <th>调查期</th>
            <th>选中样带</th>
            <th>确认状态</th>
            <th>估计范围</th>
            <th>合格/合计只数</th>
            <th>还欠哪条样带</th>
            <th>年度采用</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="g in groups" :key="g.id" :data-testid="`group-${g.id}`"
              :class="{ 'group-active': activeGroup?.id === g.id }">
            <td>#{{ g.id }}</td>
            <td>{{ g.调查期 }}</td>
            <td>{{ g.样带ID列表.map((id) => transectName(id)).join('、') }}</td>
            <td><span class="badge">{{ g.确认状态 }}</span></td>
            <td>
              <span :class="['badge', g.可出具完整区域估计 ? 'badge-ok' : 'badge-limited']">
                {{ g.估计范围 }}
              </span>
            </td>
            <td>{{ g.合格样带数 }} 条 / {{ g.确认合计只数 }} 只</td>
            <td>
              <span v-if="g.欠样样带.length">{{ g.欠样样带.map((x) => x.实际样带).join('、') }}</span>
              <span v-else class="muted">无欠样</span>
            </td>
            <td>
              <span v-if="g.已被年度采用" class="badge badge-ok">
                已采用：{{ g.采用记录.map((a) => `报告#${a.年度报告ID}(${a.采用范围})`).join('；') }}
              </span>
              <span v-else class="muted">未采用</span>
            </td>
            <td class="row-actions">
              <button class="link" type="button" @click="activeGroup = g">查看清单</button>
              <button class="link primary-link" type="button"
                      :data-testid="`confirm-group-${g.id}`" @click="onConfirmGroup(g.id)">
                成组确认
              </button>
              <button class="link" type="button"
                      :disabled="!selectedIds.length"
                      :data-testid="`add-to-group-${g.id}`" @click="onAddToGroup(g)">加入样带</button>
            </td>
          </tr>
          <tr v-if="!groups.length">
            <td colspan="9" class="empty-state">还没有确认单，请在上方勾选同一调查期的样带后新建。</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 确认清单详情 -->
    <div v-if="activeGroup" class="detail-panel" data-testid="group-detail">
      <div class="detail-head">
        <h4>确认单 #{{ activeGroup.id }} 的样带确认清单</h4>
        <span :class="['badge', activeGroup.可出具完整区域估计 ? 'badge-ok' : 'badge-limited']">
          {{ activeGroup.确认状态 }}
        </span>
      </div>
      <p :class="activeGroup.可出具完整区域估计 ? 'ok-text' : 'warn-text'">
        {{ activeGroup.结论说明 || '尚未确认，确认后在此说明现有样带能否出具区域估计。' }}
      </p>
      <table class="data-table">
        <thead>
          <tr>
            <th>实际样带</th><th>资格</th><th>生效只数</th><th>栖息地状态</th><th>各自调查依据</th><th>不计入原因</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in activeGroup.确认清单" :key="item.id"
              :class="{ 'row-ineligible': !item.合格 }">
            <td>{{ item.实际样带 }}</td>
            <td>
              <span :class="['badge', item.合格 ? 'badge-ok' : 'badge-no']">
                {{ item.合格 ? '合格' : '不合格' }}
              </span>
            </td>
            <td>{{ item.生效只数 }}</td>
            <td>{{ item.栖息地状态 }}</td>
            <td class="basis-cell">{{ item.调查依据 }}</td>
            <td class="warn-text">{{ item.合格 ? '—' : item.不合格原因 }}</td>
          </tr>
        </tbody>
      </table>
      <p class="muted">
        当前合格合计 {{ activeGroup.当前合格合计只数 }} 只；每条实际样带在同一调查期只计一次。
      </p>
      <div v-if="activeGroup.操作记录.length" class="timeline">
        <div v-for="(log, i) in activeGroup.操作记录" :key="i" class="timeline-item">
          <span class="muted">{{ log.时间 }}</span>
          <strong>{{ log.动作 }}</strong>
          <span>{{ log.明细 }}</span>
        </div>
      </div>
    </div>

    <!-- 撤销弹窗 -->
    <div v-if="revokeForm" class="modal-backdrop" data-testid="revoke-modal">
      <form class="modal" @submit.prevent="submitRevoke">
        <h3>撤销更正 · {{ revokeForm.实际样带 }}</h3>
        <p class="muted">撤销后该样带不再贡献有效样带，系统会保留撤销前后的现场结论。</p>
        <label class="create-field">
          <span>限期复验原因（必填）</span>
          <input v-model="revokeReason" data-testid="revoke-reason" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="revokeForm = null">取消</button>
          <button class="btn primary" type="submit">保存撤销更正</button>
        </div>
      </form>
    </div>

    <!-- 复验弹窗 -->
    <div v-if="reverifyForm" class="modal-backdrop" data-testid="reverify-modal">
      <form class="modal" @submit.prevent="submitReverify">
        <h3>限期复验 · {{ reverifyForm.实际样带 }}</h3>
        <label class="create-field">
          <span>现场复验结论（必填）</span>
          <input v-model="reverifyConclusion" data-testid="reverify-conclusion" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="reverifyForm = null">取消</button>
          <button class="btn primary" type="submit">保存复验结论</button>
        </div>
      </form>
    </div>

    <!-- 补查弹窗 -->
    <div v-if="supplementForm" class="modal-backdrop" data-testid="supplement-modal">
      <form class="modal" @submit.prevent="submitSupplement">
        <h3>补查登记 · {{ supplementForm.实际样带 }}</h3>
        <p class="muted">栖息地复查通过且补查只数大于 0 后，样带重新取得资格，生效只数以补查数量为准。</p>
        <label class="create-field">
          <span>补查只数</span>
          <input v-model.number="supplementCount" data-testid="supplement-count" type="number" min="1" required />
        </label>
        <label class="create-field">
          <span>补查调查依据（必填）</span>
          <input v-model="supplementBasis" data-testid="supplement-basis" required />
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="supplementForm = null">取消</button>
          <button class="btn primary" type="submit">保存补查并取得资格</button>
        </div>
      </form>
    </div>

    <!-- 更正记录弹窗 -->
    <div v-if="correctionTransect" class="modal-backdrop" data-testid="correction-modal">
      <div class="modal modal-wide">
        <h3>{{ correctionTransect.实际样带 }} 的更正前后现场结论</h3>
        <div v-for="(c, i) in correctionTransect.更正记录" :key="i" class="correction-card">
          <div class="correction-head">
            <strong>{{ c.动作 }}</strong><span class="muted">{{ c.时间 }}</span>
          </div>
          <p v-if="c.原因" class="warn-text">原因：{{ c.原因 }}</p>
          <p v-if="c.复验结论">复验结论：{{ c.复验结论 }}</p>
          <p v-if="c.补查依据">补查依据：{{ c.补查依据 }}（{{ c.补查只数 }} 只）</p>
          <div class="correction-grid">
            <div v-if="c.撤销前现场结论">
              <h5>撤销前现场结论</h5>
              <pre>{{ JSON.stringify(c.撤销前现场结论, null, 2) }}</pre>
            </div>
            <div v-if="c.撤销后现场结论">
              <h5>撤销后现场结论</h5>
              <pre>{{ JSON.stringify(c.撤销后现场结论, null, 2) }}</pre>
            </div>
            <div v-if="c.复验前现场结论">
              <h5>复验前现场结论</h5>
              <pre>{{ JSON.stringify(c.复验前现场结论, null, 2) }}</pre>
            </div>
            <div v-if="c.复验后现场结论">
              <h5>复验后现场结论</h5>
              <pre>{{ JSON.stringify(c.复验后现场结论, null, 2) }}</pre>
            </div>
            <div v-if="c.补查前现场结论">
              <h5>补查前现场结论</h5>
              <pre>{{ JSON.stringify(c.补查前现场结论, null, 2) }}</pre>
            </div>
            <div v-if="c.补查后现场结论">
              <h5>补查后现场结论</h5>
              <pre>{{ JSON.stringify(c.补查后现场结论, null, 2) }}</pre>
            </div>
          </div>
        </div>
        <div class="page-actions">
          <button class="btn primary" type="button" @click="correctionTransect = null">关闭</button>
        </div>
      </div>
    </div>

    <footer class="page-foot">
      <span>样带 {{ transects.length }} 条 · 确认单 {{ groups.length }} 张</span>
    </footer>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  addTransectToGroup,
  confirmGroup,
  createGroup,
  listGroups,
  listTransects,
  reverifyTransect,
  revokeTransect,
  supplementTransect,
} from '@/api/census-workflow'
import type { GroupDetail, TransectView } from '@/api/census-workflow'

const transects = ref<TransectView[]>([])
const groups = ref<GroupDetail[]>([])
const selectedIds = ref<number[]>([])
const surveyPeriod = ref('2026年第二期')
const activeGroup = ref<GroupDetail | null>(null)
const message = ref('')
const messageOk = ref(true)

const revokeForm = ref<TransectView | null>(null)
const revokeReason = ref('')
const reverifyForm = ref<TransectView | null>(null)
const reverifyConclusion = ref('')
const supplementForm = ref<TransectView | null>(null)
const supplementCount = ref<number>(8)
const supplementBasis = ref('')
const correctionTransect = ref<TransectView | null>(null)

const eligibleTransects = computed(() => transects.value.filter((t) => t.合格))
const eligibleCount = computed(() => eligibleTransects.value.length)
const eligibleTotal = computed(() =>
  eligibleTransects.value.reduce((sum, t) => sum + t.生效只数, 0),
)

function transectName(id: number): string {
  return transects.value.find((t) => t.id === id)?.实际样带 ?? `#${id}`
}

function habitatBadgeClass(status: string): string {
  if (status === '需复查') return 'badge-no'
  if (status === '已报告') return 'badge-ok'
  return 'badge-limited'
}

function flash(ok: boolean, text: string) {
  messageOk.value = ok
  message.value = text
}

async function reload() {
  const period = surveyPeriod.value.trim()
  const [tRes, gRes] = await Promise.all([
    listTransects(period || undefined),
    listGroups(period || undefined),
  ])
  if (tRes.ok && tRes.data) transects.value = tRes.data
  if (gRes.ok && gRes.data) {
    groups.value = gRes.data
    if (activeGroup.value) {
      const updated = gRes.data.find((g) => g.id === activeGroup.value?.id)
      activeGroup.value = updated ?? null
    }
  }
}

async function onCreateGroup() {
  const res = await createGroup(surveyPeriod.value, [...selectedIds.value])
  if (!res.ok || !res.data) {
    flash(false, res.message)
    return
  }
  flash(true, `确认单 #${res.data.id} 已创建，请执行成组确认取得确认清单`)
  selectedIds.value = []
  activeGroup.value = res.data
  await reload()
}

async function onConfirmGroup(groupId: number) {
  const res = await confirmGroup(groupId)
  if (!res.ok || !res.data) {
    flash(false, res.message)
    return
  }
  flash(true, res.data.结论说明)
  activeGroup.value = res.data
  await reload()
}

function openRevoke(t: TransectView) {
  revokeForm.value = t
  revokeReason.value = ''
}

async function submitRevoke() {
  if (!revokeForm.value) return
  const res = await revokeTransect(revokeForm.value.id, revokeReason.value)
  if (!res.ok) {
    flash(false, res.message)
    return
  }
  flash(true, `样带「${revokeForm.value.实际样带}」已撤销，前后现场结论已保存`)
  revokeForm.value = null
  await reload()
}

function openReverify(t: TransectView) {
  reverifyForm.value = t
  reverifyConclusion.value = ''
}

async function submitReverify() {
  if (!reverifyForm.value) return
  const res = await reverifyTransect(reverifyForm.value.id, reverifyConclusion.value)
  if (!res.ok) {
    flash(false, res.message)
    return
  }
  flash(true, `样带「${reverifyForm.value.实际样带}」复验结论已保存`)
  reverifyForm.value = null
  await reload()
}

function openSupplement(t: TransectView) {
  supplementForm.value = t
  supplementCount.value = 8
  supplementBasis.value = ''
}

async function submitSupplement() {
  if (!supplementForm.value) return
  const res = await supplementTransect(
    supplementForm.value.id,
    Number(supplementCount.value),
    supplementBasis.value,
  )
  if (!res.ok) {
    flash(false, res.message)
    return
  }
  flash(true, `样带「${supplementForm.value.实际样带}」补查完成并取得资格`)
  supplementForm.value = null
  await reload()
}

// 供“加入样带”按钮把勾选样带补入当前确认单（重送会被后端拦截）。
async function onAddToGroup(group: GroupDetail) {
  const candidates = selectedIds.value.filter((id) => !group.样带ID列表.includes(id))
  if (!candidates.length) {
    flash(false, '没有可加入的新样带（勾选框中已是本组样带或未勾选）')
    return
  }
  let last: GroupDetail | null = null
  for (const id of candidates) {
    const res = await addTransectToGroup(group.id, id)
    if (!res.ok) {
      flash(false, res.message)
      return
    }
    last = res.data
  }
  if (last) {
    activeGroup.value = last
    flash(true, '样带已补入确认单，请重新执行成组确认')
    await reload()
  }
}

onMounted(reload)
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
.warn-text { color: #b45309; font-size: 12px; margin-top: 4px; }
.ok-text { color: #166534; font-size: 13px; }
.row-ineligible { background: #fff7f6; }
.group-active { outline: 2px solid #1f6feb; outline-offset: -2px; }
.basis-cell { max-width: 280px; font-size: 12px; line-height: 1.5; }
.group-bar {
  display: flex;
  gap: 12px;
  align-items: flex-end;
  background: #fff;
  border: 1px solid var(--border);
  padding: 14px;
  border-radius: 10px;
  margin: 10px 0;
  flex-wrap: wrap;
}
.detail-panel {
  margin: 16px 0;
  padding: 16px;
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 10px;
}
.detail-head { display: flex; justify-content: space-between; align-items: center; }
.timeline { margin-top: 10px; border-top: 1px solid var(--border); padding-top: 8px; }
.timeline-item {
  display: flex;
  gap: 10px;
  align-items: baseline;
  font-size: 12px;
  padding: 4px 0;
  border-bottom: 1px dashed #e2e8f0;
}
.primary-link { color: #175849; font-weight: 600; }
.modal-wide { width: min(820px, 100%); }
.correction-card {
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 10px;
  background: #fafbfc;
}
.correction-head { display: flex; justify-content: space-between; margin-bottom: 6px; }
.correction-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 10px;
}
.correction-grid h5 { margin: 6px 0; font-size: 12px; color: #173c32; }
.correction-grid pre {
  background: #1e293b;
  color: #e2e8f0;
  padding: 8px;
  border-radius: 6px;
  font-size: 11px;
  overflow-x: auto;
  margin: 0;
}
</style>
