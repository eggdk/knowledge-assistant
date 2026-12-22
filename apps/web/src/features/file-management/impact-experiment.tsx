import live from '../../../../../evals/agent_insight/live_impact_results.json'
import { Modal } from './components'

// Fixed development-set results in docs/创新功能实施与前端对接说明.md §§11–12.
// Reproduce offline with python -m app.impact_evaluation; no model key is needed.
const methods = [
  { name: '全量复核', count: 40, hits: 25 },
  { name: '按文件版本', count: 25, hits: 15 },
  { name: '引用与检索快照', count: 33, hits: 25 },
  { name: '仅高优先级', count: 25, hits: 25 },
]
const percent = (fraction: number) => fraction.toLocaleString('zh-CN', { style: 'percent', maximumFractionDigits: 2 })
const number = (value: number) => value.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
const scenarioNames: Record<string, string> = {
  R1: '数值 / 统计 / 导出',
  R2: '权限 / 字段 / 版本分析',
  R3: '删除文档 + 新增证据',
}

export function ExperimentDialog({ onClose }: { onClose: () => void }) {
  const o = live.overall
  const tokens = live.token_usage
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
        <h3>真实模型扩展验证 · {live.questions} 题 × {live.scenario_count} 个独立修订场景</h3>
        <p>在四篇 Agent Insight 公开文档上设计 50 道题（42 道有答案、8 道无答案），得到 {live.pair_count} 组新旧配对；
          使用 {live.model} 完成 {live.successful_model_calls} 次有效调用，共 {number(tokens.all_retained_tokens)} Token。
          另有 {live.call_accounting.discarded_successful_calls} 次修订重跑未计入，节省为按实测新版用量推算。</p>
        <p><strong>口径：</strong>这是看到初版错误后只改本地规则、在同一批 150 组上重分类的结果，不是独立留出验证。
          初版高风险 43 个（TP 31 / FP 12），查准率 72.09%；降噪后高风险 33 个、误报 2 个，剩余误报来自引用段落被修订但旧答案仍对。</p>
        <table className="fm-table">
          <thead><tr>{['修订场景', '预期受影响', '高风险候选', '命中 TP', '误报 FP', '查准率', '查全率'].map(label =>
            <th scope="col" key={label}>{label}</th>)}</tr></thead>
          <tbody>{live.scenarios.map(row => (
            <tr key={row.id}>
              <td>{row.id} · {scenarioNames[row.id] ?? row.name}</td>
              <td>{row.expected_affected}</td><td>{row.high_flagged}</td><td>{row.true_positive}</td>
              <td>{row.false_positive}</td><td>{percent(row.precision)}</td><td>{percent(row.recall)}</td>
            </tr>
          ))}</tbody>
          <tfoot><tr>
            <td>合计（150 组配对）</td><td>{o.expected_affected}</td><td>{o.high_flagged}</td>
            <td>{o.true_positive}</td><td>{o.false_positive}</td><td>{percent(o.precision)}</td><td>{percent(o.recall)}</td>
          </tr></tfoot>
        </table>
        <p>高风险召回 {o.true_positive}/{o.expected_affected}（零漏检），但高风险候选中有 {o.false_positive} 个误报，查准率 {percent(o.precision)}。
          若只生成高风险候选，按实测新版用量可少 {number(tokens.all_150_new_answers - tokens.all_150_high_priority_new_answers)} Token（{percent(1 - tokens.all_150_high_priority_new_answers / tokens.all_150_new_answers)}）；
          实验实际仍生成全部 150 道新版，这是推算，不是实际账单下降。</p>
        <p>质量边界：31 道受影响题的新版回答中 30 道正确；X17@R3 在删除 model-registry 文档后错误拼接无关超时内容。
          新增格式校验会拒绝 X17 那种裸露 S1/S3 编号的输出，提示词也补了直接证据约束；但本轮未重新调用模型，所以仍记为 30/31，不改写成已纠正。
          基线 42/42 道有答案题正确、8/8 道无答案题拒答。扩展验证为单模型、单轮、模拟修订、同集降噪，结果仍受作者标签限制。</p>
        <p>旧 8 题 qwen3.7-plus pilot 的原始数据保留在 live_impact_results_qwen_pilot.json，不与扩展验证混算。
          下方不再逐条展开 150 行；逐题新旧回答、引用、Token 与耗时保存在 evals/agent_insight/live_impact_results.json，完整表格见正式测试与实验结果工作簿。</p>
      </div>
      <footer className="fm-dialog-footer"><button className="fm-button" onClick={onClose}>关闭</button></footer>
    </Modal>
  )
}
