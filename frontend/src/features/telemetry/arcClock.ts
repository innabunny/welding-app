/**
 * Оперативный счётчик времени дуги для списка оборудования.
 * Сервер остаётся источником итогового времени; между запросами прибавляем
 * только наблюдаемые через WebSocket участки дуги, а не весь сеанс.
 */
export const ARC_SIGNAL_GAP_MS = 6_000

export interface ArcClock {
  sessionId: number
  fetchedAt: number
  serverSeconds: number
  observedSeconds: number
  liveSince: number | null
  lastTickAt: number | null
}

export interface ArcClockInput {
  sessionId: number
  serverSeconds: number
  fetchedAt: number
  tickAt: number | null
  arc: boolean
}

export function arcClockSeconds(clock: ArcClock, now: number): number {
  const activeUntil = clock.lastTickAt === null
    ? now
    : Math.min(now, clock.lastTickAt + ARC_SIGNAL_GAP_MS)
  const active = clock.liveSince === null ? 0 : Math.max(0, activeUntil - clock.liveSince) / 1000
  return Math.max(0, clock.serverSeconds + clock.observedSeconds + active)
}

/** Чистая функция: пересчитываем состояние только при новых данных сервера или узла. */
export function updateArcClock(previous: ArcClock | null, input: ArcClockInput): ArcClock {
  const { sessionId, serverSeconds, fetchedAt, tickAt, arc } = input
  if (!previous || previous.sessionId !== sessionId) {
    return {
      sessionId, fetchedAt, serverSeconds: Math.max(0, serverSeconds), observedSeconds: 0,
      liveSince: arc && tickAt !== null ? tickAt : null,
      lastTickAt: tickAt,
    }
  }

  // Ответ Django включает время открытой дуги на момент запроса.
  // При получении нового ответа убираем локальную прибавку, чтобы не считать дважды.
  if (fetchedAt !== previous.fetchedAt) {
    return {
      sessionId, fetchedAt,
      serverSeconds: Math.max(serverSeconds, arcClockSeconds(previous, fetchedAt)),
      observedSeconds: 0,
      liveSince: arc && tickAt !== null ? Math.max(fetchedAt, tickAt) : null,
      lastTickAt: tickAt,
    }
  }

  if (tickAt === null || (previous.lastTickAt !== null && tickAt <= previous.lastTickAt)) {
    return previous
  }
  let { observedSeconds, liveSince } = previous
  // В промежутке, когда узел молчал дольше порога свежести, не знаем,
  // горела ли дуга: не прибавляем весь пропущенный интервал.
  if (liveSince !== null && previous.lastTickAt !== null && tickAt - previous.lastTickAt > ARC_SIGNAL_GAP_MS) {
    observedSeconds += Math.max(0, previous.lastTickAt + ARC_SIGNAL_GAP_MS - liveSince) / 1000
    liveSince = null
  }
  if (arc) {
    if (liveSince === null) liveSince = tickAt
  } else if (liveSince !== null) {
    observedSeconds += Math.max(0, tickAt - liveSince) / 1000
    liveSince = null
  }
  return { ...previous, observedSeconds, liveSince, lastTickAt: tickAt }
}
