// Точки графика в том виде, который нужен recharts.

import { range, type Range } from './plan'
import type { PassPlan } from '@/shared/types/telemetry'
import { siteUtcOffsetMs } from '@/shared/lib/siteDateTime'

/** Общее у точек сеанса и точек одного участка */
export interface SamplePointLike {
  t: number
  i: number
  iMin: number
  iMax: number
  u: number
  uMin?: number
  uMax?: number
  arcId?: number
}

export interface ChartRow {
  /** начало корзины, мс */
  t: number
  /** среднее по корзине; null — разрыв, линия здесь не рисуется */
  i: number | null
  /** разброс тока внутри корзины [min, max] */
  band: Range | null
  u: number | null
  /** разброс напряжения; есть только у графика одного участка */
  uBand: Range | null
  /** допуск по току из карты для прохода этой точки */
  iTol: Range | null
  /** допуск по напряжению из карты */
  uTol: Range | null
  /** номер прохода по карте — для подписи «Проход N» над графиком */
  passNo: number | null
  arcId: number | null
}

const GAP: Omit<ChartRow, 't'> = { i: null, band: null, u: null, uBand: null, iTol: null, uTol: null, passNo: null, arcId: null }

/**
 * Внутри одного участка дуги провал в данных дольше этого — тоже
 * разрыв линии: дуга горела, но что было, неизвестно. Короче — линия
 * идёт через провал. Узел подвисает на ~3,4 с каждые несколько секунд;
 * рвать линию на каждом подвисании — получается пунктир вместо графика.
 */
const ARC_HOLE_MS = 10_000

/**
 * Пустые корзины сервер не присылает: между проходами просто нет точек.
 * Без вставки recharts соединил бы проходы прямой. Разрыв ставим там,
 * где сменился участок дуги — это и есть пауза: дуга погасла. Внутри
 * участка — только на провале дольше ARC_HOLE_MS. Если участок у точки
 * неизвестен — по-старому: промежуток больше двух ширин корзины.
 * Пустые корзины с сервера не запрашиваем: между проходами деталь
 * крутят минутами, это тысячи бесполезных точек.
 *
 * passFor — проход по карте для точки (по её участку дуги). Коридор
 * допуска рисуется по проходу, а не один на весь сеанс.
 */
export function toChartRows(
  points: SamplePointLike[],
  stepMs: number,
  passFor: (p: SamplePointLike) => PassPlan | null = () => null,
): ChartRow[] {
  const rows: ChartRow[] = []
  let prev: SamplePointLike | undefined
  for (const p of points) {
    if (prev && isBreak(prev, p, stepMs)) rows.push({ t: prev.t + Math.max(stepMs, 1), ...GAP })
    const pass = passFor(p)
    rows.push({
      t: p.t,
      i: p.i,
      band: [p.iMin, p.iMax],
      u: p.u,
      uBand: p.uMin !== undefined && p.uMax !== undefined ? [p.uMin, p.uMax] : null,
      iTol: pass ? range(pass.currentMin, pass.currentMax) : null,
      uTol: pass ? range(pass.voltageMin, pass.voltageMax) : null,
      passNo: pass?.no ?? null,
      arcId: p.arcId ?? null,
    })
    prev = p
  }
  return rows
}

function isBreak(prev: SamplePointLike, p: SamplePointLike, stepMs: number): boolean {
  const gap = p.t - prev.t
  if (prev.arcId != null && p.arcId != null) return prev.arcId !== p.arcId || gap > ARC_HOLE_MS
  return stepMs > 0 && gap > 2 * stepMs
}

export function isChartRow(v: unknown): v is ChartRow {
  return typeof v === 'object' && v !== null && 't' in v && 'i' in v && 'u' in v
}

const MINUTE = 60_000
const SECOND = 1_000
// для графика одного участка шкала мельче минуты
const TICK_STEPS_MS = [10, 15, 30].map((s) => s * SECOND).concat([1, 2, 5, 10, 15, 30, 60, 120].map((m) => m * MINUTE))

/** Ровные метки времени на оси: 13:15, 13:20, 13:25… — около target штук */
export function timeTicks(from: number, to: number, target = 8): number[] {
  if (!(to > from)) return []
  const span = to - from
  const step = TICK_STEPS_MS.find((s) => span / s <= target) ?? 240 * MINUTE
  // Метки ровные по времени предприятия, независимо от часового пояса браузера.
  // При смене часового пояса (DST) проверяем выравнивание каждого деления.
  const offset = siteUtcOffsetMs(from)
  const ticks: number[] = []
  for (let t = Math.ceil((from + offset) / step) * step - offset; t <= to; t += step) {
    if ((t + siteUtcOffsetMs(t)) % step === 0) ticks.push(t)
  }
  return ticks
}

/** Отрезки времени, отнесённые к проходам: подписи «Проход N» над графиком */
export function passSpans(rows: ChartRow[]): { no: number; from: number; to: number }[] {
  const spans = new Map<number, { no: number; from: number; to: number }>()
  for (const r of rows) {
    if (r.passNo === null) continue
    const s = spans.get(r.passNo)
    if (s) s.to = r.t
    else spans.set(r.passNo, { no: r.passNo, from: r.t, to: r.t })
  }
  return [...spans.values()]
}
