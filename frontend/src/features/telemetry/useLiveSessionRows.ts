import { useEffect, useState } from 'react'
import type { ChartRow } from './chart'
import type { ReceivedTick } from './useTelemetrySocket'

// Точки из WebSocket нужны только пока они ещё не попали в HTTP-историю.
// Ограничение защищает браузер при длительной сварке или сбое API.
const MAX_LIVE_ROWS = 1000
const MAX_CLOCK_SKEW_MS = 60_000
// Если узел замолчал надолго, неизвестный промежуток не соединяем линией.
const LIVE_GAP_MS = 10_000

/** Пустая строка явно разрывает линию при выключении дуги. */
function gapAt(t: number): ChartRow {
  return { t, i: null, band: null, u: null, uBand: null, iTol: null, uTol: null, passNo: null, arcId: null }
}

/**
 * В WebSocket приходит время замера (ts), но у узла часы могут быть не
 * синхронизированы. При явном расхождении используем время получения браузером.
 */
function pointTime(tick: ReceivedTick): number {
  return tick.ts !== null && Number.isFinite(tick.ts) &&
    Math.abs(tick.ts - tick.receivedAt) <= MAX_CLOCK_SKEW_MS
    ? tick.ts
    : tick.receivedAt
}

/**
 * Неподтверждённый оперативный хвост графика.
 *
 * Обрабатываем только сообщения конкретного сеанса: sid узла должен точно
 * совпадать с externalId, полученным из API. По времени и оборудованию
 * сопоставлять недостаточно: подряд могут идти разные сварочные сеансы.
 *
 * Массив сбрасывается при смене SessionView (у него key=session.id).
 * Архивные замеры остаются в ClickHouse, этот буфер не является хранилищем.
 */
export function useLiveSessionRows(
  externalId: string | null,
  open: boolean,
  tick: ReceivedTick | null,
): ChartRow[] {
  const [rows, setRows] = useState<ChartRow[]>([])

  useEffect(() => {
    if (!open || !externalId || !tick || tick.sid !== externalId) return
    const t = pointTime(tick)

    if (!tick.arc || tick.sourceOn === false || tick.sampleValid === false) {
      // Одна пустая точка на погасшую дугу, а не поток нулей в график.
      setRows((prev) => {
        const last = prev.at(-1)
        if (last?.i === null || (last && t <= last.t)) return prev
        return [...prev, gapAt(t)].slice(-MAX_LIVE_ROWS)
      })
      return
    }

    const { i, u } = tick
    if (i === null || u === null || !Number.isFinite(i) || !Number.isFinite(u)) return

    setRows((prev) => {
      // При повторном рендере старую точку повторно не добавляем.
      const last = prev.at(-1)
      if (last && t <= last.t) return prev
      const row: ChartRow = {
        t,
        i,
        // В отличие от агрегированного ClickHouse, это один живой замер:
        // его минимальное и максимальное значения совпадают.
        band: [i, i],
        u,
        uBand: null,
        // Во время горения дуги привязка к проходу может ещё отсутствовать.
        iTol: null,
        uTol: null,
        passNo: null,
        arcId: null,
      }
      const withGap = last?.i !== null && last !== undefined && t - last.t > LIVE_GAP_MS
        ? [...prev, gapAt(last.t + 1), row]
        : [...prev, row]
      return withGap.slice(-MAX_LIVE_ROWS)
    })
  }, [externalId, open, tick])

  return rows
}
