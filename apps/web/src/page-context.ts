export const pageLabels = {
  trace: '链路追踪',
  experiments: '实验',
  general: '全库',
} as const

export type PageContext = keyof typeof pageLabels

export function isPageContext(value: unknown): value is PageContext {
  return value === 'trace' || value === 'experiments' || value === 'general'
}
