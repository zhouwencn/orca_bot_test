<script setup>
import { ChartPie } from '@lucide/vue'
import { computed } from 'vue'
import { categoryStyle, money } from '../ledger.js'

const props = defineProps({
  expense: { type: Number, required: true },
  breakdown: { type: Array, required: true },
  labels: { type: Object, required: true },
})

const chart = computed(() => {
  let start = 0
  const segments = []
  for (const item of props.breakdown) {
    const end = start + (props.expense ? item.amount_cents / props.expense * 100 : 0)
    if (end > start) segments.push(`${categoryStyle(item.category).chart} ${start}% ${end}%`)
    start = end
  }
  if (start < 100) segments.push(`#ece8f2 ${start}% 100%`)
  return `conic-gradient(${segments.join(', ')})`
})
</script>

<template>
  <aside class="panel spending-panel" aria-labelledby="spending-heading">
    <div class="spending-heading">
      <span class="spending-icon"><ChartPie :size="18" /></span>
      <h2 id="spending-heading">支出构成</h2>
    </div>

    <div class="donut" :style="{ background: chart }">
      <div class="donut-center">
        <span>支出总计</span>
        <strong>{{ money(expense) }}</strong>
      </div>
    </div>

    <ul v-if="breakdown.length" class="spending-legend">
      <li v-for="item in breakdown" :key="item.category">
        <span class="legend-dot" :style="{ background: categoryStyle(item.category).chart }" />
        <span>{{ labels[item.category] }}</span>
        <strong>{{ money(item.amount_cents) }}</strong>
      </li>
    </ul>
    <p v-else class="empty-chart">这个月暂无分类支出</p>
  </aside>
</template>
