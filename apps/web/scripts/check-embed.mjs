import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import vm from 'node:vm'

const code = readFileSync(new URL('../public/embed.js', import.meta.url), 'utf8')
const listeners = {}
const elements = new Map()
const sent = []
const frameWindow = { postMessage: (...args) => sent.push(args) }
const makeElement = (tag) => ({
  tag, children: [], attributes: new Set(), style: { values: {}, setProperty(name, value) { this.values[name] = value } },
  append(...children) { this.children.push(...children) },
  attachShadow() { this.shadowRoot = makeElement('shadow'); return this.shadowRoot },
  toggleAttribute(name, value) { value ? this.attributes.add(name) : this.attributes.delete(name) },
  addEventListener(type, callback) { this['on' + type] = callback },
  remove() { elements.delete(this.id) },
  ...(tag === 'iframe' ? { contentWindow: frameWindow } : {}),
})
const document = {
  currentScript: {
    src: 'https://widget.example/subpath/embed.js',
    dataset: { kbId: 'kb_0123456789abcdef0123456789abcdef' },
  },
  readyState: 'complete',
  createElement: makeElement,
  getElementById: (id) => elements.get(id),
  body: { appendChild(element) { elements.set(element.id, element) } },
}
const window = {
  location: { origin: 'https://host.example', protocol: 'https:' },
  addEventListener(type, callback) { listeners[type] = callback },
  removeEventListener(type, callback) { if (listeners[type] === callback) delete listeners[type] },
}
let pageObserver
class MutationObserver {
  constructor(callback) { pageObserver = this; this.callback = callback }
  observe(element, options) { this.element = element; this.options = options }
  disconnect() { this.disconnected = true }
}
const context = vm.createContext({ document, window, URL, Object, MutationObserver })
vm.runInContext(code, context)
vm.runInContext(code, context)
assert.equal(elements.size, 1, '重复加载只创建一个实例')
const host = elements.get('knowledge-assistant-embed')
const frame = host.shadowRoot.children.find((child) => child.tag === 'iframe')
const url = new URL(frame.src)
assert.equal(url.href, 'https://widget.example/subpath/widget.html?hostOrigin=https%3A%2F%2Fhost.example&kbId=kb_0123456789abcdef0123456789abcdef')
frame.onload()
assert.equal(sent[0][1], 'https://widget.example')
const valid = { origin: 'https://widget.example', source: frameWindow, data: { type: 'knowledge-assistant:state', open: true } }
for (const invalid of [
  { ...valid, origin: 'https://attacker.example' },
  { ...valid, source: {} },
  { ...valid, data: { type: 'knowledge-assistant:state', open: 'true' } },
  { ...valid, data: { type: 'other', open: true } },
]) {
  listeners.message(invalid)
  assert.equal(host.attributes.has('data-open'), false, '拒绝无效消息')
}
listeners.message(valid)
assert.equal(host.attributes.has('data-open'), true, '接受有效展开消息')
listeners.message({ ...valid, data: { ...valid.data, open: false } })
assert.equal(host.attributes.has('data-open'), false, '接受有效收起消息')
assert.equal(host.style.values.width, '64px')
host['onknowledge-assistant:dispose']()
assert.equal(elements.size, 0, '卸载后移除插件')
assert.equal(listeners.message, undefined, '卸载后移除消息监听')
vm.runInContext(code, context)
assert.equal(elements.size, 1, '卸载后可重新加载')
const remountedFrame = elements.get('knowledge-assistant-embed').shadowRoot.children.find((child) => child.tag === 'iframe')
assert.equal(new URL(remountedFrame.src).searchParams.get('kbId'), 'kb_0123456789abcdef0123456789abcdef')
remountedFrame['onload']()
elements.get('knowledge-assistant-embed')['onknowledge-assistant:dispose']()
document.currentScript.dataset.kbId = ''
vm.runInContext(code, context)
const unconfiguredFrame = elements.get('knowledge-assistant-embed').shadowRoot.children.find((child) => child.tag === 'iframe')
assert.equal(new URL(unconfiguredFrame.src).searchParams.has('kbId'), false, '未配置时不伪造知识库 ID')
elements.get('knowledge-assistant-embed')['onknowledge-assistant:dispose']()

let mountedInContainer
const container = {
  dataset: { knowledgePage: 'trace' },
  appendChild(element) {
    mountedInContainer = element
    elements.set(element.id, element)
  },
}
Object.assign(document.currentScript, { parentElement: container, isConnected: true })
document.currentScript.dataset.mountInParent = 'true'
vm.runInContext(code, context)
assert.ok(mountedInContainer, '宿主可把插件挂载在专用容器中')
assert.equal(elements.get('knowledge-assistant-embed'), mountedInContainer)
const scopedFrame = mountedInContainer.shadowRoot.children.find((child) => child.tag === 'iframe')
scopedFrame.onload()
assert.equal(sent.at(-1)[0].page, 'trace', '加载时同步当前页面')
assert.equal(sent.at(-1)[1], 'https://widget.example')
container.dataset.knowledgePage = 'experiments'
pageObserver.callback()
assert.equal(sent.at(-1)[0].page, 'experiments', '切换页面时更新当前 iframe')
container.dataset.knowledgePage = 'other'
pageObserver.callback()
assert.equal(sent.at(-1)[0].page, 'general', '离开支持的页面会清除旧范围')
mountedInContainer['onknowledge-assistant:dispose']()
assert.equal(pageObserver.disconnected, true, '卸载时停止监听页面变化')

let onDocumentReady
document.readyState = 'loading'
document.addEventListener = (type, callback) => {
  assert.equal(type, 'DOMContentLoaded')
  onDocumentReady = callback
}
vm.runInContext(code, context)
document.currentScript.isConnected = false
onDocumentReady()
assert.equal(elements.size, 0, '离开宿主后，延迟回调不能重新挂载插件')
assert.equal(listeners.message, undefined)
console.log('embed 边界检查通过')
