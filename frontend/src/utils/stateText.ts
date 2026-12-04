/** 业务状态文案映射：规范 v1.0 */
const UNIT_STATE: Record<string, string> = {
  pending: '待过站',
  passed: '在制',
  station_done: '待装箱',
  failed: '不良',
  rework: '返修中',
  packed: '已装箱',
  replaced: '已替换',
}

const WO_STATUS: Record<string, string> = {
  draft: '待开始',
  released: '进行中',
  running: '进行中',
  finished: '已完成',
  closed: '已暂停',
}

const RESULT: Record<string, string> = {
  pass: '已通过',
  fail: '不良',
  rework: '返修',
  replace: '替换',
}

export function unitStateText(state: string): string {
  return UNIT_STATE[state] || state || '—'
}

export function woStatusText(status: string): string {
  return WO_STATUS[status] || status || '—'
}

export function resultText(result: string): string {
  return RESULT[result] || result || '—'
}
