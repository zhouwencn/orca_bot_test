<script setup>
import {
  ArrowDownLeft, ArrowUpRight, ChevronLeft, ChevronRight,
  CircleAlert, LayoutGrid, List, Pencil, Plus, ReceiptText, Search, Trash2, Wallet,
} from '@lucide/vue'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { request } from './api.js'
import SpendingChart from './components/SpendingChart.vue'
import TransactionForm from './components/TransactionForm.vue'
import { categoryStyle, kinds, localDay, money, monthName } from './ledger.js'

const defaultSummary = { income_cents: 0, expense_cents: 0, balance_cents: 0, expense_by_category: [] }
const pageSize = 8
const view = ref(activeView())
const month = ref(localDay().slice(0, 7))
const categories = ref({})
const summary = ref(defaultSummary)
const records = ref([])
const listLoading = ref(true)
const listError = ref('')
const setupError = ref('')
const summaryError = ref('')
const total = ref(0)
const page = ref(1)
const kind = ref('')
const category = ref('')
const search = ref('')
const searchQuery = ref('')
const refresh = ref(0)
const editorOpen = ref(false)
const editedRecord = ref(null)
const saving = ref(false)
const formError = ref('')
const deleteDialog = ref(null)
const recordToDelete = ref(null)
const removing = ref(false)
const deleteError = ref('')
const notice = ref('')
let noticeTimer

const categoryLabels = computed(() => ({ ...categories.value.expense, ...categories.value.income }))
const filterOptions = computed(() => kind.value ? categories.value[kind.value] : categoryLabels.value)
const hasFilters = computed(() => Boolean(kind.value || category.value || search.value))
const pageCount = computed(() => Math.max(1, Math.ceil(total.value / pageSize)))
const overview = computed(() => view.value === 'overview')
const dashboardCards = computed(() => [
  { label: '本月结余', amount: summary.value.balance_cents, icon: Wallet, style: 'balance' },
  { label: '本月收入', amount: summary.value.income_cents, icon: ArrowDownLeft, style: 'income' },
  { label: '本月支出', amount: summary.value.expense_cents, icon: ArrowUpRight, style: 'expense' },
])

function activeView() {
  return window.location.hash === '#transactions' ? 'transactions' : 'overview'
}

function syncView() {
  view.value = activeView()
}

function moveMonth(offset) {
  const [year, number] = month.value.split('-').map(Number)
  const date = new Date(year, number - 1 + offset, 1)
  if (date.getFullYear() >= 1000 && date.getFullYear() <= 9999) {
    month.value = localDay(date).slice(0, 7)
  }
}

function selectKind(value) {
  kind.value = value
  if (value && !categories.value[value]?.[category.value]) category.value = ''
}

function clearFilters() {
  kind.value = ''
  category.value = ''
  search.value = ''
  page.value = 1
}

async function loadCategories() {
  setupError.value = ''
  try {
    categories.value = await request('/categories')
  } catch (error) {
    setupError.value = `分类加载失败。${error.message}`
  }
}

function reload() {
  if (setupError.value) loadCategories()
  refresh.value += 1
}

watch(search, (value, _previous, onCleanup) => {
  if (!value) {
    searchQuery.value = ''
    return
  }
  const timer = window.setTimeout(() => { searchQuery.value = value }, 250)
  onCleanup(() => window.clearTimeout(timer))
}, { flush: 'sync' })

watch([month, kind, category, searchQuery], () => { page.value = 1 }, { flush: 'sync' })

watch([month, refresh], async ([selectedMonth], _previous, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  summaryError.value = ''
  try {
    summary.value = await request(`/summary?month=${selectedMonth}`, { signal: controller.signal })
  } catch (error) {
    if (!controller.signal.aborted) summaryError.value = `统计加载失败。${error.message}`
  }
}, { immediate: true })

const listSources = [month, kind, category, searchQuery, page, refresh]
watch(listSources, async (values, _previous, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  // Vue batches watcher updates, so the query can change before cleanup runs.
  const isCurrent = () => !controller.signal.aborted &&
    listSources.every((source, index) => source.value === values[index])
  const query = new URLSearchParams({ month: month.value, page: page.value, page_size: pageSize })
  if (kind.value) query.set('kind', kind.value)
  if (category.value) query.set('category', category.value)
  if (searchQuery.value) query.set('q', searchQuery.value)
  listLoading.value = true
  listError.value = ''

  try {
    const result = await request(`/transactions?${query}`, { signal: controller.signal })
    if (!isCurrent()) return
    total.value = result.total
    const lastPage = pageCount.value
    if (page.value > lastPage) {
      page.value = lastPage
      return
    }
    records.value = result.items
  } catch (error) {
    if (isCurrent()) listError.value = `流水加载失败。${error.message}`
  } finally {
    if (isCurrent()) listLoading.value = false
  }
}, { immediate: true })

function showNotice(message) {
  notice.value = message
  window.clearTimeout(noticeTimer)
  noticeTimer = window.setTimeout(() => { notice.value = '' }, 2800)
}

function openEditor(record = null) {
  editedRecord.value = record
  formError.value = ''
  editorOpen.value = true
}

async function saveTransaction(body) {
  const id = editedRecord.value?.id
  saving.value = true
  formError.value = ''
  try {
    const path = id ? `/transactions/${id}` : '/transactions'
    const record = await request(path, { body, method: id ? 'PUT' : 'POST' })
    if (!id || month.value !== record.occurred_on.slice(0, 7)) {
      month.value = record.occurred_on.slice(0, 7)
      clearFilters()
    }
    editorOpen.value = false
    refresh.value += 1
    showNotice(id ? '流水已更新' : '流水已保存')
  } catch (error) {
    formError.value = error.message
  } finally {
    saving.value = false
  }
}

function openDelete(record) {
  deleteError.value = ''
  recordToDelete.value = record
  deleteDialog.value.showModal()
}

function closeDelete() {
  if (!removing.value) deleteDialog.value.close()
}

async function deleteTransaction() {
  removing.value = true
  deleteError.value = ''
  try {
    await request(`/transactions/${recordToDelete.value.id}`, { method: 'DELETE' })
    deleteDialog.value.close()
    refresh.value += 1
    showNotice('流水已删除')
  } catch (error) {
    deleteError.value = error.message
  } finally {
    removing.value = false
  }
}

onMounted(() => {
  window.addEventListener('hashchange', syncView)
  loadCategories()
})
onUnmounted(() => {
  window.removeEventListener('hashchange', syncView)
  window.clearTimeout(noticeTimer)
})
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar">
      <a class="brand" href="#overview" aria-label="拾账，返回账本总览">
        <span class="brand-icon"><Wallet :size="21" :stroke-width="2.3" /></span>
        <span>拾账<small>POCKET LEDGER</small></span>
      </a>

      <nav class="nav" aria-label="账本导航">
        <a href="#overview" :aria-current="overview ? 'page' : undefined">
          <LayoutGrid :size="18" /> 账本总览
        </a>
        <a href="#transactions" :aria-current="!overview ? 'page' : undefined">
          <List :size="19" /> 收支流水
        </a>
      </nav>

      <div class="sidebar-footer">
        <span class="account-icon"><Wallet :size="17" /></span>
        <span>我的账本<small>人民币 · CNY</small></span>
      </div>
    </aside>

    <main class="workspace">
      <header class="page-heading">
        <h1>{{ overview ? '账本总览' : '收支流水' }}</h1>
        <div class="page-actions">
          <div class="month-switch" aria-label="账本月份" role="group">
            <button type="button" class="icon-button" aria-label="上个月" @click="moveMonth(-1)"><ChevronLeft :size="17" /></button>
            <span>{{ monthName(month) }}</span>
            <button type="button" class="icon-button" aria-label="下个月" @click="moveMonth(1)"><ChevronRight :size="17" /></button>
          </div>
          <button class="button button-primary add-button" :disabled="!categories.expense" @click="openEditor()">
            <Plus :size="19" /> 记一笔
          </button>
        </div>
      </header>

      <div v-if="setupError || summaryError || listError" class="error-banner" role="alert">
        <CircleAlert :size="19" />
        <span>{{ setupError || summaryError || listError }}</span>
        <button class="button button-secondary" @click="reload">重试</button>
      </div>

      <section v-if="overview" class="summary-grid" aria-label="月度收支统计">
        <article v-for="card in dashboardCards" :key="card.style" :class="['summary-card', card.style]">
          <div class="summary-title">
            <span class="summary-icon"><component :is="card.icon" :size="19" /></span>
            <h2>{{ card.label }}</h2>
          </div>
          <p class="summary-value">{{ money(card.amount) }}</p>
        </article>
      </section>

      <div :class="['details-layout', { 'with-chart': overview }]">
        <section class="panel transactions-panel" aria-labelledby="records-heading">
          <div class="records-heading">
            <div class="records-title">
              <span class="records-icon"><ReceiptText :size="18" /></span>
              <h2 id="records-heading">交易明细</h2>
            </div>
            <label class="search-box">
              <Search :size="16" />
              <input v-model="search" type="search" maxlength="100" aria-label="搜索名称或备注" placeholder="搜索名称或备注" />
            </label>
          </div>

          <div class="filters">
            <div class="kind-switch" role="group" aria-label="筛选收支类型">
              <button v-for="(label, value) in { '': '全部', ...kinds }" :key="value" type="button"
                :aria-pressed="kind === value" @click="selectKind(value)">{{ label }}</button>
            </div>
            <div class="category-filter">
              <button v-if="hasFilters" class="reset-button" @click="clearFilters">重置筛选</button>
              <select v-model="category" aria-label="筛选分类">
                <option value="">全部分类</option>
                <option v-for="(label, value) in filterOptions" :key="value" :value="value">{{ label }}</option>
              </select>
            </div>
          </div>

          <div class="table-scroll" :aria-busy="listLoading">
            <table class="records-table">
              <thead>
                <tr>
                  <th scope="col">流水名称</th>
                  <th scope="col" class="category-column">分类</th>
                  <th scope="col" class="date-column">日期</th>
                  <th scope="col" class="amount-column">金额</th>
                  <th scope="col" class="actions-column">操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="record in listError ? [] : records" :key="record.id">
                  <td>
                    <div class="record-name">
                      <span class="category-icon" :style="{ color: categoryStyle(record.category).color, background: categoryStyle(record.category).background }">
                        <component :is="categoryStyle(record.category).icon" :size="17" />
                      </span>
                      <div class="name-text">
                        <strong :title="record.title">{{ record.title }}</strong>
                        <small v-if="record.note" :title="record.note">{{ record.note }}</small>
                        <small class="record-meta">
                          {{ categoryLabels[record.category] || record.category }} ·
                          <time :datetime="record.occurred_on">{{ record.occurred_on }}</time>
                        </small>
                      </div>
                    </div>
                  </td>
                  <td class="category-column"><span class="category-tag">{{ categoryLabels[record.category] || record.category }}</span></td>
                  <td class="date-column"><time :datetime="record.occurred_on">{{ record.occurred_on }}</time></td>
                  <td :class="['amount-column', 'record-amount', record.kind]">{{ record.kind === 'income' ? '+' : '−' }}{{ money(record.amount_cents) }}</td>
                  <td class="actions-column">
                    <div class="row-actions">
                      <button type="button" class="icon-button" :aria-label="`编辑 ${record.title}`" title="编辑"
                        :disabled="!categories.expense" @click="openEditor(record)"><Pencil :size="15" /></button>
                      <button type="button" class="icon-button remove-button" :aria-label="`删除 ${record.title}`" title="删除"
                        @click="openDelete(record)"><Trash2 :size="15" /></button>
                    </div>
                  </td>
                </tr>
                <tr v-if="listError || !records.length">
                  <td colspan="5" class="table-empty">
                    <ReceiptText :size="27" />
                    <span>{{ listLoading ? '正在加载流水…' : listError ? '暂时无法显示流水' : hasFilters ? '没有符合条件的流水' : '这个月还没有流水' }}</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div v-if="!listError" class="table-footer">
            <span>共 {{ total }} 笔</span>
            <div class="pagination" aria-label="流水分页" role="group">
              <button type="button" class="icon-button" aria-label="上一页" :disabled="page <= 1 || listLoading" @click="page -= 1"><ChevronLeft :size="17" /></button>
              <span>{{ page }} / {{ pageCount }}</span>
              <button type="button" class="icon-button" aria-label="下一页" :disabled="page >= pageCount || listLoading" @click="page += 1"><ChevronRight :size="17" /></button>
            </div>
          </div>
        </section>

        <SpendingChart v-if="overview" :expense="summary.expense_cents"
          :breakdown="summary.expense_by_category" :labels="categoryLabels" />
      </div>
    </main>

    <TransactionForm v-if="editorOpen" :record="editedRecord" :month="month" :categories="categories"
      :saving="saving" :error="formError" @close="editorOpen = false" @save="saveTransaction" />

    <dialog ref="deleteDialog" class="dialog delete-dialog" aria-labelledby="delete-heading" @cancel.prevent="closeDelete">
      <div class="dialog-body">
        <div class="dialog-heading"><h2 id="delete-heading">删除流水</h2></div>
        <p class="delete-message">确定删除「{{ recordToDelete?.title }}」？</p>
        <p v-if="deleteError" class="form-error" role="alert">{{ deleteError }}</p>
        <div class="dialog-actions">
          <button type="button" class="button button-secondary" :disabled="removing" autofocus @click="closeDelete">取消</button>
          <button type="button" class="button button-danger" :disabled="removing" @click="deleteTransaction">{{ removing ? '删除中…' : '确认删除' }}</button>
        </div>
      </div>
    </dialog>

    <div v-if="notice" class="toast" role="status">{{ notice }}</div>
  </div>
</template>
