import type { ArcRun } from '@/shared/types/telemetry'

/** Подтверждённая остановка дуги между двумя соседними участками. */
export interface ArcPause {
  from: number
  to: number
  durationSeconds: number
}

/**
 * Строим интервалы пауз по событиям начала/конца ArcRun, НЕ по отсутствию
 * измерений: пропажа связи с узлом не означает, что сварка остановилась.
 *
 * Незакрытый участок (finishedAt = null) не образует подтверждённую паузу.
 * Время хранится в UTC-миллисекундах, форматирует его общий siteTime().
 */
export function arcPauses(
  arcs: readonly Pick<ArcRun, 'startedAt' | 'finishedAt'>[],
): ArcPause[] {
  const sorted = arcs
    .map((arc) => ({
      started: Date.parse(arc.startedAt),
      ended: arc.finishedAt === null ? null : Date.parse(arc.finishedAt),
    }))
    .filter((arc) => Number.isFinite(arc.started))
    .sort((a, b) => a.started - b.started)

  const result: ArcPause[] = []
  for (let i = 0; i < sorted.length - 1; i += 1) {
    const current = sorted[i]
    const next = sorted[i + 1]
    if (!current || !next || current.ended === null || !Number.isFinite(current.ended)) continue
    if (current.ended < current.started || next.started <= current.ended) continue

    const from = current.ended
    const to = next.started
    result.push({ from, to, durationSeconds: (to - from) / 1000 })
  }
  return result
}
