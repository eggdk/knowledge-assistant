import live from '../../../../../evals/agent_insight/live_impact_results.json'
import { Modal } from './components'
import { priorityLabels } from './impact-model'

// Fixed development-set results in docs/创新功能实施与前端对接说明.md §§11–12.
// Reproduce with python -m app.impact_evaluation, without a model key.
const methods = [
  { name: '全量复核', count: 40, hits: 25 },
  { name: '按文件版本', count: 25, hits: 15 },
  { name: '引用与检索快照', count: 33, hits: 25 },
  { name: '仅高优先级', count: 25, hits: 25 },
]
const percent = (fraction: number) => fraction.toLocaleString('zh-CN', { style: 'percent', maximumFractionDigits: 2 })
const number = (value: number) => value.toLocaleString('zh-CN')
const high = live.records.filter(row => row.impact.priority === 'high')
const total = live.records.reduce((sum, row) => sum + row.old_usage.total_tokens + row.new_usage.total_tokens, 0)
const allNew = live.records.reduce((sum, row) => sum + row.new_usage.total_tokens, 0)
const highNew = high.reduce((sum, row) => sum + row.new_usage.total_tokens, 0)
const seconds = live.records.reduce((sum, row) => sum + row.old_seconds + row.new_seconds, 0)

export function ExperimentDialog({ onClose }: { onClose: () => void }) {
  return (
    <Modal title="对照实验" wide description="项目固定样本 · 与当前知识库的实时统计分开展示" onClose={onClose}>
      <div className="fm-dialog-body fm-impact-experiment">
        <h3>模拟变更 · 40 题中有 25 题受影响</h3>
        <table className="fm-table">
          <thead><tr>{['筛选方法', '选中', '误报', '漏检', '查准率', '查全率', '预计少调用'].map(label =>
            <th scope="col" key={label}>{label}</th>)}</tr></thead>
          <tbody>{methods.map(({ name, count, hits }) => (
            <tr key={name}><td>{name}</td><td>{count}</td><td>{count - hits}</td><td>{25 - hits}</td>
              <td>{percent(hits / count)}</td><td>{percent(hits / 25)}</td><td>{40 - count} 次</td></tr>
          ))}</tbody>
        </table>
        <p>开发集未调用模型，调用次数按每题生成一次估算。风险分级参考了这组样本，实际复核时仍应检查常规项。</p>
        <h3>真实模型 · {live.records.length} 题新旧答案对照</h3>
        <p>在 Agent Insight 公开文档上模拟变更，使用 {live.model} 完成 {live.calls} 次请求，
          共 {number(total)} Token，逐次耗时合计 {seconds.toFixed(1)} 秒。</p>
        <table className="fm-table">
          <thead><tr>{['问题', '原答案要点', '新答案要点', '优先级', '新版 Token'].map(label =>
            <th scope="col" key={label}>{label}</th>)}</tr></thead>
          <tbody>{live.records.map(row => (
            <tr key={row.id}>
              <td>{row.question}</td><td>{row.before || '资料不足'}</td><td>{row.after || '资料不足'}</td>
              <td>{priorityLabels[row.impact.priority as keyof typeof priorityLabels]}</td>
              <td>{number(row.new_usage.total_tokens)}</td>
            </tr>
          ))}</tbody>
        </table>
        <p>实际全量生成新版答案使用 {number(allNew)} Token，其中 {high.length} 道高优先级题使用 {number(highNew)} Token。
          若仅生成高优先级题，按本次用量推算可减少 {percent(1 - highNew / allNew)}。小样本结果仅供参考。</p>
      </div>
      <footer className="fm-dialog-footer"><button className="fm-button" onClick={onClose}>关闭</button></footer>
    </Modal>
  )
}
