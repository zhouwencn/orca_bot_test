import assert from 'node:assert/strict'
import { setTimeout as delay } from 'node:timers/promises'
import { test } from 'node:test'
import vue from '@vitejs/plugin-vue'
import { build } from 'vite'

const apiUrl = process.env.LEDGER_API_URL || 'http://127.0.0.1:8000'
const [bundle] = await build({
  configFile: false,
  logLevel: 'warn',
  plugins: [vue({ template: { compilerOptions: { hoistStatic: false } } }), {
    name: 'ledger-component-test',
    resolveId: id => id.endsWith('/ledger-component-test') ? '\0ledger-component-test' : null,
    load: id => id === '\0ledger-component-test' ? `
      export { default as App } from '/src/App.vue'
      export { createRenderer, nextTick } from 'vue'
    ` : null,
  }],
  build: {
    lib: { entry: 'ledger-component-test', formats: ['es'] },
    minify: false,
    write: false,
  },
})
const code = Buffer.from(bundle.output[0].code).toString('base64')
const { App, createRenderer, nextTick } = await import(`data:text/javascript;base64,${code}`)

class Element extends EventTarget {
  constructor(tag, text = '') {
    super()
    this.tag = tag
    this.text = text
    this.children = []
  }

  get options() { return this.children.filter(child => child.tag === 'option') }
  getRootNode() { return {} }
}

function remove(node) {
  if (!node.parent) return
  const siblings = node.parent.children
  siblings.splice(siblings.indexOf(node), 1)
  node.parent = null
}

const renderer = createRenderer({
  createElement: tag => new Element(tag),
  createText: text => new Element('#text', text),
  createComment: text => new Element('#comment', text),
  setText: (node, text) => { node.text = text },
  setElementText(node, text) {
    node.text = text
    node.children = []
  },
  parentNode: node => node.parent,
  nextSibling: node => node.parent?.children[node.parent.children.indexOf(node) + 1],
  patchProp: (node, key, _previous, value) => { node[key] = value },
  insert(node, parent, anchor) {
    remove(node)
    parent.children.splice(anchor ? parent.children.indexOf(anchor) : parent.children.length, 0, node)
    node.parent = parent
  },
  remove,
})

function find(node, match) {
  if (match(node)) return node
  for (const child of node.children) {
    const result = find(child, match)
    if (result) return result
  }
}

async function until(check) {
  const deadline = Date.now() + 3000
  while (!check() && Date.now() < deadline) await delay(10)
  assert.ok(check(), 'component state did not settle')
}

test('transaction filters against the demo ledger API', async t => {
  const root = new Element('root')
  const byLabel = label => find(root, node => node['aria-label'] === label)
  const resetButton = () => find(root, node => node.class === 'reset-button')
  const input = () => byLabel('搜索名称或备注')
  const footer = () => find(root, node => node.class === 'table-footer')
  const pagination = () => byLabel('流水分页').children[1].text
  const rowCount = () => find(root, node => node.tag === 'tbody').children.filter(node => node.tag === 'tr').length
  const listIdle = () => !find(root, node => node.class === 'table-scroll')['aria-busy']
  const requests = []
  const originalFetch = globalThis.fetch
  let holdNextSearch
  t.mock.method(globalThis, 'fetch', async (path, options) => {
    const url = new URL(path, apiUrl)
    if (url.pathname === '/api/transactions') {
      const query = Object.fromEntries(url.searchParams)
      requests.push(query)
      if (holdNextSearch && query.q) {
        const held = holdNextSearch
        holdNextSearch = undefined
        held.signal = options.signal
        // Deliver the real API result even after the component aborts this request.
        const response = await originalFetch(url)
        held.data = await response.json()
        await new Promise(resolve => { held.release = resolve })
        return { ok: response.ok, status: response.status, json: async () => held.data }
      }
    }
    return originalFetch(url, options)
  })
  globalThis.window = {
    location: { hash: '#transactions' },
    addEventListener() {},
    removeEventListener() {},
    setTimeout,
    clearTimeout,
  }
  globalThis.Document = class {}
  globalThis.ShadowRoot = class {}
  const app = renderer.createApp(App)
  app.mount(root)
  t.after(() => app.unmount())

  const setQuery = value => {
    input().value = value
    input().dispatchEvent(new Event('input'))
  }
  const reset = async () => {
    resetButton().onClick()
    await nextTick()
    await until(listIdle)
  }
  const snapshot = () => ({
    input: input().value,
    query: requests.at(-1),
    total: footer().children[0].text,
    page: pagination(),
    rows: rowCount(),
    reset: Boolean(resetButton()),
  })
  await until(listIdle)
  const currentMonth = { month: requests[0].month, page: '1', page_size: '8' }
  const unfiltered = query => ({ input: '', query, total: '共 12 笔', page: '1 / 2', rows: 8, reset: false })
  const keyword = '工作日午餐'

  await t.test('reset an applied search from 12 to 1 to 12 transactions', async t => {
    t.diagnostic(`initial ${JSON.stringify(snapshot())}`)
    assert.deepEqual(snapshot(), unfiltered(currentMonth))

    setQuery(keyword)
    await until(() => listIdle() && footer()?.children[0].text === '共 1 笔')
    t.diagnostic(`search ${JSON.stringify(snapshot())}`)
    assert.deepEqual(snapshot(), {
      input: keyword, query: { ...currentMonth, q: keyword }, total: '共 1 笔', page: '1 / 1', rows: 1, reset: true,
    })

    const requestCount = requests.length
    await reset()
    t.diagnostic(`reset (${requests.length - requestCount} new requests) ${JSON.stringify(snapshot())}`)
    assert.equal(requests.length, requestCount + 1)
    assert.deepEqual(snapshot(), unfiltered(currentMonth))
  })

  await t.test('reset a search before its debounce fires', async () => {
    const requestCount = requests.length
    setQuery(keyword)
    await nextTick()
    assert.equal(input().value, keyword)
    assert.equal(requests.length, requestCount)
    await reset()
    assert.deepEqual(snapshot(), unfiltered(currentMonth))
    await delay(350)
    assert.equal(requests.length, requestCount)
    assert.deepEqual(snapshot(), unfiltered(currentMonth))
  })

  await t.test('a late filtered response cannot overwrite the reset list', async t => {
    const held = {}
    t.after(() => held.release?.())
    holdNextSearch = held
    setQuery(keyword)
    await until(() => held.release)
    assert.equal(held.data.total, 1)
    await reset()
    assert.equal(held.signal.aborted, true)
    assert.deepEqual(snapshot(), unfiltered(currentMonth))
    held.release()
    await delay(0)
    assert.deepEqual(snapshot(), unfiltered(currentMonth))
  })

  await t.test('reset category, type and page while keeping the selected month', async () => {
    byLabel('上个月').onClick()
    await nextTick()
    await until(listIdle)
    const previousMonth = requests.at(-1)
    assert.notEqual(previousMonth.month, currentMonth.month)
    assert.deepEqual(snapshot(), unfiltered(previousMonth))

    const kindButton = text => find(root, node => node.tag === 'button' && node.text === text)
    const categories = byLabel('筛选分类')
    kindButton('支出').onClick()
    await nextTick()
    await until(listIdle)
    categories.options.find(option => option.value === 'food').selected = true
    categories.dispatchEvent(new Event('change'))
    await nextTick()
    await until(listIdle)
    assert.deepEqual(requests.at(-1), { ...previousMonth, kind: 'expense', category: 'food' })
    assert.equal(footer().children[0].text, '共 3 笔')
    await reset()
    assert.equal(kindButton('全部')['aria-pressed'], true)
    assert.equal(categories.options[categories.selectedIndex].value, '')
    assert.deepEqual(snapshot(), unfiltered(previousMonth))

    kindButton('支出').onClick()
    await nextTick()
    await until(listIdle)
    assert.equal(byLabel('下一页').disabled, false)
    byLabel('下一页').onClick()
    await nextTick()
    await until(listIdle)
    assert.deepEqual(requests.at(-1), { ...previousMonth, kind: 'expense', page: '2' })
    assert.equal(pagination(), '2 / 2')
    assert.equal(footer().children[0].text, '共 10 笔')
    assert.equal(rowCount(), 2)
    await reset()
    assert.deepEqual(snapshot(), unfiltered(previousMonth))
  })
})
