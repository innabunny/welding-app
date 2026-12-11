import { formatNumber } from '@/shared/lib/format'
import type { Deviation } from '@/shared/types/deviations'
import type { ArcRun } from '@/shared/types/telemetry'
import type { WeldingSession } from '@/shared/types/welding'
import { ErrorState, Skeleton } from '@/shared/ui/States'
import { toChartRows, type ChartRow } from './chart'
import { useLiveSessionRows } from './useLiveSessionRows'
import type { ReceivedTick } from './useTelemetrySocket'
import type { PlanIndex } from './plan'
import { useSessionSamples } from './queries'
import { TelemetryChart } from './TelemetryChart'

interface Props {
  session: WeldingSession
  arcs: ArcRun[]
  plan: PlanIndex
  deviations: Deviation[]
  tick: ReceivedTick | null
  onOpenArc?: ((id: number) => void) | undefined
}

/** «Ток и напряжение за сеанс»: история из ClickHouse + оперативный WebSocket-хвост. */
export function SessionChartPanel({ session, arcs, plan, deviations, tick, onOpenArc }: Props) {
  const open = session.finishedAt === null
  const samples = useSessionSamples(session.id, 2000, open)
  const liveRows = useLiveSessionRows(session.externalId, open, tick)

  // HTTP-срез может отставать на интервал опроса и задержку записи в ClickHouse.
  // Уже сохранённые точки не дублируем: после очередного HTTP-обновления
  // они вытесняют временные оперативные точки из отображаемого ряда.
  const archive = samples.data
  const history = archive
    ? toChartRows(archive.points, archive.stepMs, (p) => plan.passForArc(p.arcId))
    : []
  const persistedUntil = archive?.to ?? history.at(-1)?.t ?? -Infinity
  const tail = liveRows.filter((row) => row.t > persistedUntil)
  // При открытии страницы внутри второго прохода мы могли пропустить
  // сообщение «дуга погасла». Длинный необъяснённый промежуток не соединяем.
  const lastHistory = history.at(-1)
  const firstLive = tail[0]
  const needsGap = lastHistory?.i !== null && lastHistory !== undefined &&
    firstLive?.i !== null && firstLive !== undefined && firstLive.t - lastHistory.t > 10_000
  const joinGap: ChartRow[] = needsGap
    ? [{ t: lastHistory.t + 1, i: null, band: null, u: null, uBand: null,
      iTol: null, uTol: null, passNo: null, arcId: null }]
    : []
  const rows = [...history, ...joinGap, ...tail]
  const hasMeasurements = rows.some((row) => row.i !== null)

  let body
  if (samples.isPending && !hasMeasurements) {
    body = <Skeleton className="h-[340px] sm:h-[400px]" />
  } else if (samples.isError && !hasMeasurements) {
    body = <ErrorState error={samples.error} onRetry={() => void samples.refetch()} />
  } else if (!hasMeasurements) {
    body = <p className="text-fg2">Данных графика нет.</p>
  } else {
    const from = archive?.from ?? rows[0]?.t ?? 0
    const to = Math.max(archive?.to ?? 0, rows.at(-1)?.t ?? 0)
    const domain: [number, number] = [from, to]
    const liveCount = tail.filter((row) => row.i !== null).length

    body = (
      <>
        <TelemetryChart rows={rows} domain={domain} arcs={arcs} plan={plan} deviations={deviations} open={open} onOpenArc={onOpenArc} />
        <p className="tnum text-xs text-muted">
          {formatNumber(archive?.total ?? 0, 0)} сохранённых замеров
          {liveCount > 0 && ` · ${formatNumber(liveCount, 0)} оперативных точек`}
        </p>
        {samples.isError && (
          <div className="flex items-center gap-2 text-sm text-muted" role="status">
            История временно недоступна, новые показания продолжают поступать.
            <button type="button" className="text-primary underline" onClick={() => void samples.refetch()}>
              Повторить
            </button>
          </div>
        )}
      </>
    )
  }

  return (
    <section aria-label="График сеанса" className="flex flex-col gap-3 rounded-[8px] bg-panel px-4 py-4 ring-1 ring-line sm:px-5">
      <h2 className="label text-[16px] text-fg">Ток и напряжение за сеанс</h2>
      {body}
    </section>
  )
}
