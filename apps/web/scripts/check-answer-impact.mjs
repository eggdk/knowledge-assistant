// Run the real TypeScript request helpers without a browser, backend or model.
import assert from 'node:assert/strict'
import { createServer } from 'vite'

const vite = await createServer({
  configFile: false, server: { middlewareMode: true, hmr: false, watch: null },
  optimizeDeps: { noDiscovery: true },
})
const originalWindow = globalThis.window
const originalFetch = globalThis.fetch
try {
  const root = '/src/features/file-management/'
  const api = await vite.ssrLoadModule(root + 'impact-api.ts')
  const model = await vite.ssrLoadModule(root + 'impact-model.ts')
  const signal = new AbortController().signal
  const date = '2026-12-12T10:00:00Z'
  const source = { relative_path: 'a.md', version_no: 1, start_line: 1, end_line: 2, heading: '分页', content: '20 条' }
  const answer = { answer_id: 'a/1', answer: '20 条', answer_status: 'generated', model: null, citations: [{ ...source, label: 'S1' }] }
  const replay = {
    old_response: answer, new_response: { ...answer, answer_id: null, answer_status: 'needs_clarification', citations: [] },
    review_id: 'r#1', review_comment: null, review_status: 'pending', is_current: true,
    created_at: date, reviewed_at: null, context_available: false, page_context: null, usage: null,
  }
  const entry = {
    record: { answer_id: 'a/1', question: '每页几条？', response: answer, created_at: date, history: [] },
    status: 'needs_review', priority: 'medium', reasons: ['retrieval_changed'], citation_changes: [],
    latest_revalidation: replay, current_matches: [source], page_context: null,
  }
  let payload, sent
  globalThis.window = globalThis
  globalThis.fetch = async (url, init) => {
    sent = { url, method: init.method ?? 'GET', data: init.body && JSON.parse(init.body) }
    return Response.json(payload)
  }
  const base = '/api/knowledge-bases/kb%2Fa'
  payload = {
    total: 1, knowledge_revision: 'v1', scanned_at: date, counts: { high: 0, medium: 1, none: 0, unknown: 0 },
    current_review_counts: { not_reviewed: 0, pending: 1, approved: 0, rejected: 0, stale: 0 },
  }
  assert.equal((await api.getImpactSummary('kb/a', signal)).total, 1)
  assert.equal(sent.url, base + '/answer-impact/summary')
  delete payload.counts.medium
  await assert.rejects(api.getImpactSummary('kb/a', signal), /格式异常/)
  payload = [entry]
  assert.deepEqual(await api.listImpacts('kb/a', 20, 40, signal), payload)
  assert.equal(sent.url, base + '/answer-impact?limit=20&offset=40')
  const high = { ...entry, priority: 'high', latest_revalidation: null }
  const list = [entry, high, { ...entry, priority: 'none', status: 'same_evidence' }]
  assert.deepEqual(model.filterImpacts(list, 'needs_review', '', true), [high, entry])
  assert.deepEqual(model.filterImpacts(list, 'medium', 'pending', true), [entry])
  assert.equal(model.reviewState(null), 'not_reviewed')
  assert.equal(model.reviewState({ ...replay, is_current: false }), 'stale')
  assert.ok(model.canReview(replay))
  assert.ok(!model.canReview({ ...replay, review_status: 'approved' }))
  assert.ok(!model.canReview({ ...replay, is_current: false }))
  assert.equal(model.usageText(null), '')
  payload = [{ ...entry, priority: 'invalid' }]
  await assert.rejects(api.listImpacts('kb/a', 10, 0, signal), /格式异常/)
  payload = replay
  await api.revalidate('kb/a', 'a/1')
  assert.deepEqual(sent, { url: base + '/answers/a%2F1/revalidate', method: 'POST', data: undefined })
  payload = [replay]
  await api.listReplays('kb/a', 'a/1', 11, 10, signal)
  assert.equal(sent.url, base + '/answers/a%2F1/revalidations?limit=11&offset=10')
  await assert.rejects(api.listReplays('kb/a', 'another', 11, 0, signal), /格式异常/)
  payload = { ...replay, review_status: 'approved', reviewed_at: date }
  await api.reviewReplay('kb/a', 'a/1', 'r#1', 'approved', ' 确认 ')
  assert.deepEqual(sent, { url: base + '/answers/a%2F1/revalidations/r%231/review', method: 'PUT',
    data: { decision: 'approved', comment: '确认' } })
  await assert.rejects(api.reviewReplay('kb/a', 'a/1', 'r#1', 'rejected', ''), /格式异常/)
  const ids = Array.from({ length: 20 }, (_, i) => 'a/' + (i + 1))
  for (const invalid of [[], [...ids, 'extra'], ['a', 'a']]) {
    await assert.rejects(api.revalidateBatch('kb/a', invalid, true), /1 至 20/)
  }
  payload = { usage: {}, items: ids.map(answer_id => ({ answer_id, status: 'failed', error_code: 409, error: 'changed' })) }
  payload.items[0] = { answer_id: 'a/1', status: 'reused', result: replay }
  await api.revalidateBatch('kb/a', ids, true)
  assert.deepEqual(sent, { url: base + '/answer-revalidations/batch', method: 'POST',
    data: { answer_ids: ids, reuse_current: true } })
  payload.items.reverse()
  await assert.rejects(api.revalidateBatch('kb/a', ids, false), /格式异常/)
  for (const [code, hint] of [[404, /刷新/], [409, /变化/], [422, /参数/], [502, /重试/], [503, /模型未配置/]]) {
    globalThis.fetch = async () => new Response('{}', { status: code })
    await assert.rejects(api.revalidate('kb', 'a'), error => hint.test(api.impactError(error)))
  }
  console.log('历史回答核验检查通过：六个接口、筛选排序、审核权限、批量边界、响应校验与错误提示')
} finally {
  globalThis.fetch = originalFetch
  if (originalWindow === undefined) delete globalThis.window
  else globalThis.window = originalWindow
  await vite.close()
}
