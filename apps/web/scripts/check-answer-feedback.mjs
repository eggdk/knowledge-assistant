import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { transformWithOxc } from 'vite'

const source = await readFile(new URL('../src/feedback-api.ts', import.meta.url), 'utf8')
const { code } = await transformWithOxc(source, 'feedback-api.ts')
const { putAnswerFeedback } = await import(`data:text/javascript;base64,${Buffer.from(code).toString('base64')}`)
const originalFetch = globalThis.fetch
const ratingOnly = { rating: 'unhelpful', comment: '' }
try {
  let sent
  globalThis.fetch = async (path, options) => {
    sent = { path, options }
    return new Response(null, { status: 204 })
  }
  await putAnswerFeedback('kb/a', 'ans?b', ratingOnly)
  assert.equal(sent.path, '/api/knowledge-bases/kb%2Fa/answers/ans%3Fb/feedback')
  assert.equal(sent.options.method, 'PUT')
  assert.deepEqual(JSON.parse(sent.options.body), { rating: 'unhelpful' })
  assert.ok(sent.options.signal instanceof AbortSignal)

  const withComment = { rating: 'helpful', comment: '请补充巡检步骤。' }
  await putAnswerFeedback('kb', 'ans', withComment)
  assert.deepEqual(JSON.parse(sent.options.body), withComment)

  for (const [status, message] of [[404, /找不到这条回答/], [200, /保存失败/], [500, /保存失败/]]) {
    globalThis.fetch = async () => new Response('{}', { status })
    await assert.rejects(putAnswerFeedback('kb', 'ans', ratingOnly), message)
  }
  globalThis.fetch = async () => { throw new TypeError('offline') }
  await assert.rejects(putAnswerFeedback('kb', 'ans', ratingOnly), TypeError)
} finally {
  globalThis.fetch = originalFetch
}
console.log('回答反馈检查通过：请求编码、直接评价、附备注、204 空响应、错误状态和断网失败')
