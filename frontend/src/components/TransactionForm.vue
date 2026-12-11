<script setup>
import { ArrowDownLeft, ArrowUpRight, X } from '@lucide/vue'
import { computed, onMounted, reactive, ref } from 'vue'
import { kinds, localDay } from '../ledger.js'

const props = defineProps({
  record: { type: Object, default: null },
  month: { type: String, required: true },
  categories: { type: Object, required: true },
  saving: Boolean,
  error: { type: String, default: '' },
})
const emit = defineEmits(['close', 'save'])

const dialog = ref(null)
const today = localDay()
const form = reactive({
  kind: props.record?.kind ?? 'expense',
  title: props.record?.title ?? '',
  amount: props.record ? (props.record.amount_cents / 100).toFixed(2) : '',
  category: props.record?.category ?? '',
  occurred_on: props.record?.occurred_on ?? (today.startsWith(props.month) ? today : `${props.month}-01`),
  note: props.record?.note ?? '',
})
const options = computed(() => props.categories[form.kind])

function changeKind(kind) {
  if (form.kind === kind) return
  form.kind = kind
  form.category = ''
}

function close() {
  if (!props.saving) emit('close')
}

function save() {
  emit('save', { ...form, title: form.title.trim(), amount: String(form.amount) })
}

onMounted(() => dialog.value.showModal())
</script>

<template>
  <dialog ref="dialog" class="dialog" aria-labelledby="form-heading" @cancel.prevent="close">
    <form class="dialog-body" @submit.prevent="save">
      <div class="dialog-heading">
        <h2 id="form-heading">{{ record ? '编辑流水' : '记一笔' }}</h2>
        <button type="button" class="icon-button" aria-label="关闭" :disabled="saving" @click="close">
          <X :size="20" />
        </button>
      </div>

      <div class="form-fields">
        <div class="kind-picker" aria-label="收支类型" role="group">
          <button v-for="(label, value) in kinds" :key="value" type="button"
            :class="{ selected: form.kind === value }" :aria-pressed="form.kind === value"
            :disabled="saving" @click="changeKind(value)">
            <component :is="value === 'expense' ? ArrowUpRight : ArrowDownLeft" :size="17" />
            {{ label }}
          </button>
        </div>

        <label class="form-field">
          <span>流水名称</span>
          <input v-model="form.title" placeholder="例如：工作日午餐" maxlength="60" required autofocus />
        </label>

        <div class="form-grid">
          <label class="form-field">
            <span>金额（元）</span>
            <input v-model="form.amount" type="number" min="0.01" max="99999999.99" step="0.01"
              inputmode="decimal" placeholder="0.01" required />
          </label>
          <label class="form-field">
            <span>日期</span>
            <input v-model="form.occurred_on" type="date" min="1000-01-01" max="9999-12-31" required />
          </label>
        </div>

        <label class="form-field">
          <span>分类</span>
          <select v-model="form.category" required>
            <option value="" disabled>请选择分类</option>
            <option v-for="(label, value) in options" :key="value" :value="value">{{ label }}</option>
          </select>
        </label>

        <label class="form-field">
          <span>备注 <span class="optional">选填</span></span>
          <textarea v-model="form.note" rows="2" maxlength="200" placeholder="记下这笔收支的相关信息" />
        </label>
      </div>
      <p v-if="error" class="form-error" role="alert">{{ error }}</p>

      <div class="dialog-actions">
        <button type="button" class="button button-secondary" :disabled="saving" @click="close">取消</button>
        <button type="submit" class="button button-primary" :disabled="saving">{{ saving ? '保存中…' : '保存流水' }}</button>
      </div>
    </form>
  </dialog>
</template>
