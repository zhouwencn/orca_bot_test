import {
  Banknote, Briefcase, Clapperboard, Ellipsis, Gift, House, Landmark,
  Plus, ShoppingBag, TrainFront, Utensils,
} from '@lucide/vue'

export const kinds = { expense: '支出', income: '收入' }

const categories = {
  food: { icon: Utensils, color: '#a66438', background: '#fcf0e5', chart: '#f5a574' },
  transport: { icon: TrainFront, color: '#3f62af', background: '#eaf0fd', chart: '#89a9ed' },
  shopping: { icon: ShoppingBag, color: '#a74972', background: '#fbeaf2', chart: '#dd8caf' },
  housing: { icon: House, color: '#6845ba', background: '#f0e9fc', chart: '#8c6adb' },
  entertainment: { icon: Clapperboard, color: '#8e53a3', background: '#f7edf9', chart: '#c18ed6' },
  health: { icon: Plus, color: '#a74b53', background: '#fbecee', chart: '#e38b93' },
  salary: { icon: Briefcase, color: '#2b785c', background: '#e6f5ed' },
  freelance: { icon: Banknote, color: '#2c7775', background: '#e5f4f3' },
  bonus: { icon: Gift, color: '#a66832', background: '#fbf0e1' },
  'other-income': { icon: Landmark, color: '#2b785c', background: '#e6f5ed' },
}

const defaultCategory = { icon: Ellipsis, color: '#6c6479', background: '#f1eef5', chart: '#91b8ad' }

export function categoryStyle(key) {
  return categories[key] ?? defaultCategory
}

const currency = new Intl.NumberFormat('zh-CN', {
  style: 'currency', currency: 'CNY', currencyDisplay: 'narrowSymbol',
})

export function money(cents) {
  return currency.format(cents / 100)
}

export function localDay(date = new Date()) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

export function monthName(month) {
  const [year, number] = month.split('-')
  return `${year} 年 ${Number(number)} 月`
}
