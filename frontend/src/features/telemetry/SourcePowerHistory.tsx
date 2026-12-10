import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import { formatNumber } from '@/shared/lib/format'
import { ErrorState, SkeletonRows } from '@/shared/ui/States'
import { fmtSpan, formatDay, formatTime } from './format'

type EndReason = '' | 'off' | 'unknown' | 'gap' | 'restart' | 'stopped'
interface Period {
  id: number
  startedAt: string
  finishedAt: string | null
  lastObservedAt: string
  startObserved: boolean
  endReason: EndReason
}
interface Segment {
  startedAt: string
  finishedAt: string
  seconds: number
  arc: boolean
  allowed: boolean | null
}
interface Analysis extends Period {
  totalSeconds: number
  arcSeconds: number
  unauthorizedSeconds: number
  authorizationUnknownSeconds: number
  arcShare: number | null
  segments: Segment[]
  sessions: { id: number; startedAt: string; finishedAt: string | null; welderName: string }[]
}
const endLabels: Record<EndReason, string> = {
  '': 'Источник включён по последнему ответу', off: 'Выключение зарегистрировано', unknown: 'Состояние источника неизвестно',
  gap: 'Пропадание данных', restart: 'Перезапуск приёмника', stopped: 'Остановка опроса',
}
const legend = [
  { className: 'bg-arc', text: 'Зарегистрированная дуга' },
  { className: 'bg-warn', text: 'Допуск, без дуги' },
  { className: 'bg-muted', text: 'Без допуска и дуги' },
  { className: 'bg-panel2 ring-1 ring-line', text: 'Допуск неизвестен, без дуги' },
]
const segmentColor = (s: Segment) => s.arc ? 'bg-arc' : s.allowed === true ? 'bg-warn' : s.allowed === false ? 'bg-muted' : 'bg-panel2 ring-1 ring-line'
const segmentLabel = (s: Segment) => `${s.arc ? 'Дуга' : 'Без дуги'} · ${s.allowed === true ? 'допуск есть' : s.allowed === false ? 'без авторизации' : 'допуск неизвестен'}`

interface Props {
  equipmentId: number
  selectedPeriodId: number | null
  onSelectPeriod: (id: number) => void
  onSelectSession: (id: number, periodId: number) => void
  now: number
}

export function SourcePowerHistory({ equipmentId, selectedPeriodId, onSelectPeriod, onSelectSession, now }: Props) {
  const history = useQuery({
    queryKey: ['source-periods', equipmentId],
    queryFn: async () => (await api.get<Period[]>(`/equipment/${equipmentId}/source-periods/`)).data,
    refetchInterval: 5000,
  })
  const periods = history.data ?? []
  const periodId = periods.find((p) => p.id === selectedPeriodId)?.id ?? periods[0]?.id ?? null
  const query = useQuery({
    queryKey: ['source-period', equipmentId, periodId],
    queryFn: async () => (await api.get<Analysis>(`/equipment/${equipmentId}/source-periods/${periodId}/`)).data,
    enabled: periodId !== null,
    refetchInterval: 5000,
  })
  const data = query.data
  const end = data?.finishedAt ?? data?.lastObservedAt
  const stale = data && data.finishedAt === null && now - Date.parse(data.lastObservedAt) > 10_000
  return (
    <section className="flex flex-col gap-4 rounded-[8px] bg-panel p-5 ring-1 ring-line">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="font-cond text-xl font-semibold text-fg">История работы источника</h2>
        {periodId !== null && <label className="flex flex-wrap items-center gap-2 text-sm text-fg2">
          Период включения
          <select className="min-w-0 max-w-full rounded-[6px] bg-panel2 px-3 py-2 text-fg ring-1 ring-line" value={periodId} onChange={(e) => onSelectPeriod(Number(e.target.value))}>
            {periods.map((p) => <option key={p.id} value={p.id}>{formatDay(p.startedAt)} — {p.finishedAt ? formatDay(p.finishedAt) : 'последнее наблюдение'}{!p.startObserved || (p.finishedAt && p.endReason !== 'off') ? ' · неполный' : ''}</option>)}
          </select>
        </label>}
      </div>
      {history.isPending ? <SkeletonRows rows={2} /> : history.isError && !history.data ? <ErrorState error={history.error} onRetry={() => void history.refetch()} /> : periodId === null ? (
        <p className="text-sm text-muted">Пока нет зарегистрированных периодов. История начнёт формироваться при получении состояния включённого источника от узла.</p>
      ) : query.isPending ? <SkeletonRows rows={3} /> : query.isError && !data ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : data && <>
        {(history.isError || query.isError) && <p role="alert" className="text-sm text-warn">Не удалось обновить историю. Показаны предыдущие данные.</p>}
        <div className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-fg2">
          <span>{formatDay(data.startedAt)} — {formatDay(end)}</span>
          <span>{stale ? 'Нет свежих наблюдений' : endLabels[data.endReason]}</span>
          {(!data.startObserved || (data.finishedAt !== null && data.endReason !== 'off')) && <span className="text-warn">Границы периода неполные</span>}
          {query.isFetching && <span className="text-muted">Обновление…</span>}
        </div>
        <dl className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          {[
            ['Наблюдаемое время работы', fmtSpan(data.totalSeconds)],
            ['Время работы источника без авторизации', fmtSpan(data.unauthorizedSeconds)],
            ['Состояние допуска неизвестно', fmtSpan(data.authorizationUnknownSeconds)],
            ['Зарегистрированное горение дуги', fmtSpan(data.arcSeconds)],
            ['Доля дуги за наблюдаемый период', data.arcShare === null ? '—' : `${formatNumber(data.arcShare, 1)} %`],
          ].map(([label, value]) => <div key={label} className="rounded-[6px] bg-panel2 p-3"><dt className="text-sm text-muted">{label}</dt><dd className="mt-1 font-mono text-lg font-semibold text-fg">{value}</dd></div>)}
        </dl>
        {data.totalSeconds > 0 && <div>
          <div className="flex h-9 overflow-hidden rounded-[6px] bg-panel2 ring-1 ring-line" role="img" aria-label="Распределение наблюдаемого времени работы источника">
            {data.segments.map((s) => <div key={s.startedAt} title={`${segmentLabel(s)} · ${fmtSpan(s.seconds)}`} className={`min-w-0 ${segmentColor(s)} border-r border-panel last:border-r-0`} style={{ width: `${s.seconds / data.totalSeconds * 100}%` }} />)}
          </div>
          <div className="mt-2 flex justify-between text-xs text-muted"><span>{formatTime(data.startedAt, true)}</span><span>{formatTime(end, true)}</span></div>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-fg2">
            {legend.map((l) => <span key={l.text} className="inline-flex items-center gap-2"><span className={`size-2.5 rounded-sm ${l.className}`} />{l.text}</span>)}
          </div>
        </div>}
        {data.sessions.length > 0 && <div className="flex flex-col gap-2">
          <h3 className="font-medium text-fg">Сеансы в наблюдаемом периоде</h3>
          {data.sessions.map((s) => <button key={s.id} type="button" className="flex flex-wrap justify-between gap-2 rounded-[6px] bg-panel2 px-3 py-2 text-left text-sm text-fg hover:ring-1 hover:ring-line" onClick={() => onSelectSession(s.id, data.id)}>
            <span>Сеанс №{s.id} · {s.welderName || 'Сварщик не определён'}</span><span className="text-fg2">{formatDay(s.startedAt)}</span>
          </button>)}
        </div>}
        <p className="text-sm text-muted">Показаны только наблюдаемые интервалы включения (последние 50). Границы определяются с точностью опроса. Длительные разрывы наблюдения не считаются выключением. Время без авторизации может включать сварку. Показатели дуги предварительные до уточнения детектора.</p>
      </>}
    </section>
  )
}
