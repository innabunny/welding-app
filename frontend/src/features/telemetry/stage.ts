import type { Post } from './posts'

/** Достоверное состояние дуги и прохода для таблицы оборудования. */
export interface ArcStage {
  label: string
  /** Указывается только номер прохода ТЕКУЩЕЙ дуги, подтверждённый сервером. */
  pass: { no: number; total: number } | null
  live: boolean
  /** Есть карта, но активный участок к её проходу пока не привязан. */
  passUnassigned: boolean
}

/**
 * Состояние дуги берём из уже рассчитанного статуса оборудования.
 * Важно не выдавать старую привязку currentPass за текущий проход:
 * currentPass — последний сопоставленный проход, он может быть не текущим.
 * Если нет свежей телеметрии, паузу в дуге подтвердить невозможно.
 */
export function describeArcStage(post: Pick<Post, 'session' | 'status'>): ArcStage | null {
  const session = post.session
  if (!session) return null

  const live = post.status === 'arc'
  const plannedPass = live && session.cardId !== null && session.currentPlannedPassId !== null
    ? session.passPlan.find((pass) => pass.id === session.currentPlannedPassId)
    : undefined
  const pass = plannedPass
    ? { no: plannedPass.no, total: session.passPlan.length }
    : null

  let label: string
  if (post.status === 'offline') label = 'Нет связи'
  else if (post.status === 'no-node') label = 'Узел не заведён'
  else if (post.status === 'session') label = 'Нет свежих данных'
  else if (live) label = 'Дуга'
  else if (session.arcsCount > 0 || session.arcSeconds > 0) label = 'Пауза'
  else label = 'Ожидание дуги'

  return {
    label,
    pass,
    live,
    passUnassigned: live && session.cardId !== null && pass === null,
  }
}
