// Exercise the real view model and request helpers without adding a test framework.
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { transformWithOxc } from 'vite'

async function moduleUrl(source) {
  const { code } = await transformWithOxc(source, 'check.ts')
  return `data:text/javascript;base64,${Buffer.from(code).toString('base64')}`
}

const root = new URL('../src/features/file-management/', import.meta.url)
const modelUrl = await moduleUrl(await readFile(new URL('model.ts', root), 'utf8'))
const model = await import(modelUrl)
const api = await import(
  await moduleUrl(
    (await readFile(new URL('api.ts', root), 'utf8')).replace("from './model'", `from '${modelUrl}'`),
  )
)
const candidate = (path, size = 10) => ({
  id: path,
  path,
  size,
  selected: true,
  file: new File(['test'], path.split('/').pop()),
})

assert.equal(model.FILE_ACCEPT, '.md,.txt,.docx,.pdf,.xlsx')
for (const path of ['guide.MD', 'notes.txt', 'nested/manual.DOCX', 'table.XLSX', 'text.PDF']) {
  const file = candidate(path, model.MAX_BYTES)
  assert.equal(model.candidateError(file, [file]), null, path)
}
for (const path of ['old.xls', 'old.doc', 'image.png', '../unsafe.md', 'a\\b.txt', 'a//b.pdf']) {
  const file = candidate(path)
  assert.ok(model.candidateError(file, [file]), path)
}
const oversized = candidate('large.docx', model.MAX_BYTES + 1)
assert.ok(model.candidateError(oversized, [oversized]))
const repeated = [candidate('repeat.pdf'), { ...candidate('repeat.pdf'), id: 'second' }]
assert.ok(model.candidateError(repeated[0], repeated))

const originalFetch = globalThis.fetch
const originalWindow = globalThis.window
globalThis.window = globalThis
try {
  let sent
  globalThis.fetch = async (path, options) => {
    sent = { path, options }
    return new Response(null, { status: 204 })
  }
  await api.deleteDocument('kb/a', 'doc?b')
  assert.equal(sent.path, '/api/knowledge-bases/kb%2Fa/documents/doc%3Fb')
  assert.equal(sent.options.method, 'DELETE')
  assert.equal(sent.options.body, undefined)

  for (const [status, expected] of [
    [200, /数据格式异常/],
    [404, /文件或知识库不存在/],
    [500, /后端暂时不可用/],
  ]) {
    globalThis.fetch = async () => new Response('{}', { status })
    await assert.rejects(api.deleteDocument('kb', 'doc'), expected)
  }
  globalThis.fetch = async () => {
    throw new TypeError('offline')
  }
  await assert.rejects(api.deleteDocument('kb', 'doc'), /无法连接本地后端/)

  const controller = new AbortController()
  const document = { id: 'doc?b', kbId: 'kb/a' }
  const detail = {
    id: document.id,
    relative_path: 'manual.txt',
    version_no: 2,
    imported_at: '2026-11-18T09:00:00+00:00',
    sha256: 'digest',
    content: '提取文本',
    original_available: false,
    original_size_bytes: null,
  }
  globalThis.fetch = async (path, options) => {
    sent = { path, options }
    return Response.json(detail)
  }
  const current = await api.getDocumentDetail(document, null, controller.signal)
  assert.equal(sent.path, '/api/knowledge-bases/kb%2Fa/documents/doc%3Fb')
  assert.equal(current.content, detail.content)
  assert.equal(current.originalAvailable, false)
  await assert.rejects(api.getDocumentDetail(document, 1, controller.signal), /数据格式异常/)
  assert.ok(sent.path.endsWith('?version_no=1'))

  globalThis.fetch = async (path, options) => {
    sent = { path, options }
    return new Response('original', { headers: { 'Content-Type': 'application/octet-stream' } })
  }
  const original = await api.downloadDocument(document, 2, controller.signal)
  assert.ok(sent.path.endsWith('/download?version_no=2'))
  assert.equal(await original.text(), 'original')
  globalThis.fetch = async () => new Response('<html>', { headers: { 'Content-Type': 'text/html' } })
  await assert.rejects(api.downloadDocument(document, 2, controller.signal), /数据格式异常/)

  globalThis.fetch = async (path, options) => {
    sent = { path, options }
    return Response.json({ status: 'created', document_id: 'qa_doc', searchable: true }, { status: 201 })
  }
  assert.equal(await api.createQaPair('kb/a', '问题', '答案'), true)
  assert.equal(sent.path, '/api/knowledge-bases/kb%2Fa/qa-pairs')
  assert.equal(sent.options.method, 'POST')
  assert.deepEqual(JSON.parse(sent.options.body), { question: '问题', answer: '答案' })

  const qaFile = { ...document, id: 'qa/doc' }
  const qa = { document_id: qaFile.id, version_no: 2, question: '原问题', answer: '原答案' }
  globalThis.fetch = async (path, options) => {
    sent = { path, options }
    return Response.json(qa)
  }
  const entry = await api.getQaPair(qaFile, controller.signal)
  assert.equal(sent.path, '/api/knowledge-bases/kb%2Fa/qa-pairs/qa%2Fdoc')
  assert.deepEqual(entry, { question: qa.question, answer: qa.answer, versionNo: 2 })
  assert.deepEqual(await api.getQaPair(qaFile, controller.signal, 2), entry)
  assert.equal(sent.path, '/api/knowledge-bases/kb%2Fa/qa-pairs/qa%2Fdoc?version_no=2')
  await assert.rejects(api.getQaPair(qaFile, controller.signal, 1), /数据格式异常/)

  for (const status of ['updated', 'unchanged']) {
    globalThis.fetch = async (path, options) => {
      sent = { path, options }
      return Response.json({ ...qa, status, searchable: true })
    }
    const result = await api.updateQaPair(qaFile, { question: '原问题', answer: '新版答案' }, entry.versionNo)
    assert.equal(sent.path, '/api/knowledge-bases/kb%2Fa/qa-pairs/qa%2Fdoc')
    assert.equal(sent.options.method, 'PUT')
    assert.deepEqual(JSON.parse(sent.options.body), { question: '原问题', answer: '新版答案', expected_version_no: 2 })
    assert.deepEqual(result, { status, searchable: true })
  }
  globalThis.fetch = async () => Response.json({ detail: { current_version_no: 3 } }, { status: 409 })
  await assert.rejects(api.updateQaPair(qaFile, qa, 2), (error) => api.getConflictVersion(error) === 3)
  globalThis.fetch = async () => Response.json({ detail: 'not found' }, { status: 404 })
  await assert.rejects(api.getQaPair(qaFile, controller.signal), /刷新文件列表/)

  globalThis.fetch = async (path, options) => {
    sent = { path, options }
    return Response.json([{
      answer_id: 'ans_1', question: '原问题', created_at: detail.imported_at,
      rating: 'unhelpful', comment: '备注',
      response: { answer: '历史回答', answer_status: 'generated', citations: [{
        label: 'S1', relative_path: 'manual.txt', version_no: 1, start_line: 1, end_line: 2,
        content: '引用原文',
      }] },
    }])
  }
  const [record] = await api.listReviewRecords('kb/a', 11, 10, controller.signal)
  assert.equal(sent.path, '/api/knowledge-bases/kb%2Fa/answer-records?needs_review=true&limit=11&offset=10')
  assert.equal(record.rating, 'unhelpful')
  assert.equal(record.citations[0].version, 1)
  assert.equal(record.comment, '备注')

  const upload = candidate('folder/nested/manual.docx')
  globalThis.fetch = async (path, options) => {
    sent = { path, options }
    return Response.json({
      files: [{ relative_path: upload.path, status: 'unchanged', version_no: 2, searchable: true }],
      failed: 0,
    })
  }
  const results = await api.uploadDocuments('kb', [upload])
  assert.equal(sent.options.body.get('files').name, 'manual.docx')
  assert.equal(await sent.options.body.get('files').text(), 'test')
  assert.equal(sent.options.body.get('relative_paths'), upload.path)
  assert.equal(results[0].status, 'unchanged')
  assert.equal(results[0].versionNo, 2)

  const broken = candidate('broken.docx')
  globalThis.fetch = async () => Response.json({
    files: [
      { relative_path: upload.path, status: 'created', version_no: 1, searchable: true },
      {
        relative_path: broken.path,
        status: 'failed',
        version_no: null,
        searchable: false,
        error: 'Cannot parse DOCX',
      },
    ],
    failed: 1,
  })
  const partial = await api.uploadDocuments('kb', [upload, broken])
  assert.deepEqual(partial.map((file) => file.status), ['created', 'failed'])
  assert.equal(partial[1].reason, 'Cannot parse DOCX')
  globalThis.fetch = async () => Response.json({ files: [], failed: 0 })
  await assert.rejects(api.uploadDocuments('kb', [upload]), /数据格式异常/)
} finally {
  globalThis.fetch = originalFetch
  if (originalWindow === undefined) delete globalThis.window
  else globalThis.window = originalWindow
}
console.log('文件管理回归检查通过：导入与删除、版本详情与下载、问答对和待补充问题')
