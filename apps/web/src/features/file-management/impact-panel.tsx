import { useEffect, useState } from 'react'
import { Icon } from './components'
import { formatTime, PAGE_SIZE } from './model'
import { getImpactSummary, impactError, listImpacts } from './impact-api'
import { filterImpacts, impactLabels, priorityLabels, reasonLabels, reviewLabels, reviewState } from './impact-model'
import type { Impact, ImpactSummary, Priority, ReviewState } from './impact-model'
import { ImpactDetail } from './impact-detail'
import { BatchDialog } from './impact-batch'
import { ExperimentDialog } from './impact-experiment'
import type { FileRecord } from './types'

const stats = [
  ['total', '历史回答', 'files', 'blue'],
  ['high', '高优先级', 'alert', 'red'],
  ['medium', '常规复核', 'book', 'amber'],
  ['none', '证据未变化', 'check', 'green'],
  ['unknown', '历史数据不足', 'info', 'gray'],
] as const

function Summary({ data }: { data: ImpactSummary | null }) {
  return (
    <section className="fm-stats fm-impact-stats" aria-label="全库影响汇总">
      {stats.map(([key, label, icon, color]) => (
        <div className="fm-stat" key={key}>
          <span className={`fm-stat-icon fm-stat-${color}`}><Icon name={icon} size={22} /></span>
          <div>
            <span className="fm-stat-label">{label}</span>
            <strong>{data ? (key === 'total' ? data.total : data.counts[key]).toString().padStart(2, '0') : '—'}</strong>
          </div>
        </div>
      ))}
    </section>
  )
}

export function ImpactPanel({ kbId, files, onVersion, onRecord }: {
  kbId: string
  files: FileRecord[]
  onVersion: (file: FileRecord, version: number) => void
  onRecord: (question: string, answer: string) => void
}) {
  const [page, setPage] = useState(1)
  const [limit, setLimit] = useState(PAGE_SIZE)
  const [reload, setReload] = useState(0)
  const [summary, setSummary] = useState<ImpactSummary | null>(null)
  const [summaryError, setSummaryError] = useState('')
  const [records, setRecords] = useState<Impact[] | null>(null)
  const [error, setError] = useState('')
  const [risk, setRisk] = useState('')
  const [state, setState] = useState('')
  const [byRisk, setByRisk] = useState(false)
  const [selected, setSelected] = useState<string[]>([])
  const [active, setActive] = useState<Impact | null>(null)
  const [batch, setBatch] = useState<Impact[] | null>(null)
  const [experiment, setExperiment] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    getImpactSummary(kbId, signal)
      .then(data => { if (!signal.aborted) setSummary(data) })
      .catch(reason => { if (!signal.aborted) setSummaryError(impactError(reason)) })
    return () => controller.abort()
  }, [kbId, reload])

  useEffect(() => {
    const controller = new AbortController()
    const { signal } = controller
    listImpacts(kbId, limit, (page - 1) * limit, signal)
      .then(data => {
        if (signal.aborted) return
        setRecords(data)
        setActive(previous => previous && (data.find(item => item.record.answer_id === previous.record.answer_id) ?? previous))
      })
      .catch(reason => { if (!signal.aborted) setError(impactError(reason)) })
    return () => controller.abort()
  }, [kbId, page, limit, reload])

  function goToPage(next: number) {
    setSelected([])
    setError('')
    setRecords(null)
    setPage(next)
  }
  function refresh() {
    goToPage(page)
    setSummary(null)
    setSummaryError('')
    setReload(value => value + 1)
  }

  const loading = !records && !error
  const visible = filterImpacts(records ?? [], risk, state, byRisk)
  const all = !!visible.length && selected.length === visible.length
  const pageCount = summary && Math.max(1, Math.ceil(summary.total / limit))
  const hasNext = records?.length === limit && (pageCount === null || page < pageCount)

  return (
    <>
      <Summary data={summary} />
      <section className="fm-list-card fm-impact" aria-labelledby="impact-title" aria-busy={loading}>
        <div className="fm-list-heading">
          <div>
            <h2 id="impact-title">历史回答核验 <span>全库</span></h2>
            <div className="fm-impact-counts" aria-live="polite">
              {summary && (Object.keys(reviewLabels) as ReviewState[]).map(key => (
                <span key={key}>{reviewLabels[key]} <b>{summary.current_review_counts[key]}</b></span>
              ))}
              {!summary && !summaryError && '正在汇总全库记录…'}
              {summaryError && <span role="alert" className="fm-error-text">汇总失败，{summaryError}</span>}
            </div>
          </div>
          <div className="fm-impact-tools">
            {summary && <span>扫描于 {formatTime(summary.scanned_at)}</span>}
            <button className="fm-text-button" onClick={() => setExperiment(true)}>对照实验</button>
            <button className="fm-button" onClick={refresh} disabled={loading}>
              <Icon name="refresh" size={15} />刷新检查
            </button>
          </div>
        </div>
        <div className="fm-filters">
          <span className="fm-impact-muted">本页筛选</span>
          <label className="fm-select-filter">风险
            <select aria-label="本页风险等级" value={risk} onChange={event => {
              setRisk(event.target.value)
              setSelected([])
            }}>
              <option value="">全部等级</option>
              <option value="needs_review">全部需核验</option>
              {(Object.keys(priorityLabels) as Priority[]).map(key =>
                <option key={key} value={key}>{priorityLabels[key]}</option>)}
            </select>
          </label>
          <label className="fm-select-filter">审核
            <select aria-label="本页审核状态" value={state} onChange={event => {
              setState(event.target.value)
              setSelected([])
            }}>
              <option value="">全部状态</option>
              {(Object.keys(reviewLabels) as ReviewState[]).map(key =>
                <option key={key} value={key}>{reviewLabels[key]}</option>)}
            </select>
          </label>
          <label className="fm-select-filter">排序
            <select aria-label="本页排序" value={byRisk ? 'risk' : 'time'} onChange={e => setByRisk(e.target.value === 'risk')}>
              <option value="time">最新回答优先</option>
              <option value="risk">高风险优先</option>
            </select>
          </label>
          {(risk || state) && <button className="fm-text-button" onClick={() => {
            setRisk('')
            setState('')
            setSelected([])
          }}>清除筛选</button>}
          <button className="fm-button fm-primary fm-add-button" disabled={!selected.length}
            onClick={() => setBatch(visible.filter(item => selected.includes(item.record.answer_id)))}>
            批量核验{selected.length > 0 && `（${selected.length}）`}
          </button>
        </div>
        <table className="fm-table fm-impact-table">
          <colgroup>
            <col style={{ width: 52 }} /><col /><col style={{ width: '14%' }} /><col style={{ width: '17%' }} />
            <col style={{ width: '12%' }} /><col style={{ width: '15%' }} /><col style={{ width: 84 }} />
          </colgroup>
          <thead>
            <tr>
              <th scope="col"><input type="checkbox" aria-label="全选本页可见回答" disabled={!visible.length}
                ref={input => { if (input) input.indeterminate = selected.length > 0 && !all }}
                checked={all} onChange={() => setSelected(all ? [] : visible.map(item => item.record.answer_id))} /></th>
              {['问题 / 原回答', '风险等级', '影响原因', '审核状态', '回答时间', '操作'].map(label =>
                <th scope="col" key={label}>{label}</th>)}
            </tr>
          </thead>
          <tbody>
            {visible.map(item => {
              const { record, priority, reasons } = item
              const id = record.answer_id
              const review = reviewState(item.latest_revalidation)
              const checked = selected.includes(id)
              return (
                <tr key={id} className={checked ? 'fm-impact-checked' : undefined}>
                  <td><input type="checkbox" aria-label={`选择 ${record.question}`} checked={checked}
                    onChange={() => setSelected(checked ? selected.filter(key => key !== id) : [...selected, id])} /></td>
                  <td><div className="fm-file-copy">
                    <button className="fm-filename" title={record.question} onClick={() => setActive(item)}>{record.question}</button>
                    <span className="fm-path" title={record.response.answer}>{record.response.answer}</span>
                  </div></td>
                  <td>
                    <span className={`fm-status fm-impact-${priority}`}><span />{priorityLabels[priority]}</span>
                    {item.status === 'needs_review' && <span className="fm-impact-sub">{impactLabels[item.status]}</span>}
                  </td>
                  <td className="fm-impact-reasons">{reasons.length
                    ? reasons.map(reason => <div key={reason}>{reasonLabels[reason]}</div>) : '—'}</td>
                  <td><span className={`fm-status fm-impact-${review}`}>{reviewLabels[review]}</span>
                    {review === 'stale' && <span className="fm-impact-sub">需重新核验</span>}</td>
                  <td className="fm-cell-muted fm-time">{formatTime(record.created_at)}</td>
                  <td><button className="fm-text-button" onClick={() => setActive(item)}
                    aria-label={`查看详情 ${record.question}`}>查看详情</button></td>
                </tr>
              )
            })}
          </tbody>
        </table>
        {!visible.length && <div className="fm-empty" role={error ? 'alert' : 'status'}>
          <span className="fm-empty-icon"><Icon name={error ? 'alert' : 'search'} size={28} /></span>
          <h3>{loading ? '正在检查历史回答…' : error ? '检查失败' : records?.length ? '本页没有匹配的回答'
            : page > 1 ? '没有更多回答' : '还没有历史回答'}</h3>
          <p>{error || (loading ? '仅检查引用与检索结果，不调用模型。' : records?.length || page > 1
            ? '请切换页码或清除筛选。' : '在问答演示中提问后，回到这里刷新检查。')}</p>
          {error && <button className="fm-button" onClick={refresh}>重试</button>}
        </div>}
        <footer className="fm-list-footer">
          <span aria-live="polite">{records && `本页显示 ${visible.length} / ${records.length} 条 · 已选 ${selected.length} 条`}</span>
          <nav className="fm-pagination" aria-label="历史回答分页">
            <select aria-label="每页回答数量" value={limit} onChange={event => {
              setLimit(Number(event.target.value))
              goToPage(1)
            }}>
              <option value="10">10 条 / 页</option><option value="20">20 条 / 页</option>
            </select>
            <button className="fm-page-arrow" aria-label="上一页" disabled={page <= 1 || loading} onClick={() => goToPage(page - 1)}>
              <span className="fm-rotate"><Icon name="chevron" size={15} /></span>
            </button>
            <span className="fm-page-number" aria-current="page">{page}</span>
            {pageCount && <span className="fm-page-total">/ {pageCount}</span>}
            <button className="fm-page-arrow" aria-label="下一页" disabled={!hasNext} onClick={() => goToPage(page + 1)}>
              <Icon name="chevron" size={15} />
            </button>
          </nav>
        </footer>
      </section>
      <p className="fm-bottom-note"><Icon name="info" size={14} />
        刷新检查只比对证据。风险等级用于安排复核顺序，回答是否正确仍需人工确认。
      </p>
      {active && <ImpactDetail kbId={kbId} item={active} files={files} onVersion={onVersion}
        onRecord={onRecord} onChange={refresh} onClose={() => setActive(null)} />}
      {batch && <BatchDialog kbId={kbId} items={batch} onChange={refresh}
        onClose={() => setBatch(null)} onView={item => { setBatch(null); setActive(item) }} />}
      {experiment && <ExperimentDialog onClose={() => setExperiment(false)} />}
    </>
  )
}
