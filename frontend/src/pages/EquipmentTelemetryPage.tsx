import { ArcAnalysis } from '@/features/telemetry/ArcAnalysis'
import { Activity, ArrowLeft, ChevronRight, CircleAlert, CirclePause, IdCard, Power, Radio, UserRound, Wifi, WifiOff } from 'lucide-react'
import { Link, useParams, useSearchParams } from 'react-router'
import { useEquipment } from '@/features/equipment/queries'
import { LivePanel } from '@/features/telemetry/LivePanel'
import { buildPosts, isFresh } from '@/features/telemetry/posts'
import { useEquipmentSessions, useNodes, useSessionArcs } from '@/features/telemetry/queries'
import { SourcePowerHistory } from '@/features/telemetry/SourcePowerHistory'
import { SessionAnalysis } from '@/features/telemetry/SessionAnalysis'
import { SessionView } from '@/features/telemetry/SessionView'
import { formatDay, formatTime } from '@/features/telemetry/format'
import { cardTapsPath } from '@/features/telemetry/routes'
import { SessionList } from '@/features/telemetry/SessionList'
import { currentSession, sourceState } from '@/features/telemetry/sourceState'
import { useNow } from '@/features/telemetry/useNow'
import { useTelemetrySocket } from '@/features/telemetry/useTelemetrySocket'
import { paths } from '@/layouts/navigation'
import type { WeldingSession } from '@/shared/types/welding'
import { cn } from '@/shared/lib/cn'
import { ErrorState, SkeletonRows } from '@/shared/ui/States'

const tabs = [
  ['telemetry', 'Телеметрия'],
  ['sessions', 'История сеансов'],
  ['history', 'История работы источника'],
] as const
const action = 'inline-flex w-fit items-center gap-2 rounded-[6px] px-3 py-1.5 text-sm text-fg2 ring-1 ring-line hover:bg-panel2 hover:text-fg focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary'
const newestFirst = (a: WeldingSession, b: WeldingSession) => Date.parse(b.startedAt) - Date.parse(a.startedAt)

export function EquipmentTelemetryPage() {
  const params = useParams()
  const [search, setSearch] = useSearchParams()
  const rawTab = search.get('tab')
  const tab = rawTab === 'analysis' ? 'sessions' : tabs.find(([value]) => value === rawTab)?.[0] ?? 'telemetry'
  const equipmentId = Number(params.id) || null
  const now = useNow()
  const equipment = useEquipment(equipmentId)
  const nodes = useNodes()
  const sessions = useEquipmentSessions(equipmentId)
  const socket = useTelemetrySocket(equipment.data?.nodeId ?? undefined)
  const list = [...(sessions.data ?? [])].sort(newestFirst)
  const e = equipment.data
  const received = e?.nodeId ? socket.ticks[e.nodeId] : null
  const tick = socket.status === 'open' && isFresh(received, now) ? received : null
  const current = currentSession(list, tick)
  const arcs = useSessionArcs(tab === 'telemetry' ? current?.id ?? null : null, tab === 'telemetry' && current !== null)
  const requested = Number(search.get('session')) || null
  const arcId = Number(search.get('arc')) || null
  const selected = tab === 'sessions' && requested !== null ? list.find((s) => s.id === requested) ?? null : null

  const tabSearch = (value: typeof tabs[number][0]) => {
    const next = new URLSearchParams(search)
    if (value === 'telemetry') next.delete('tab')
    else next.set('tab', value)
    next.delete('session')
    next.delete('arc')
    return next
  }
  const openSession = (id: number, periodId?: number) => {
    setSearch((prev) => {
      const next = new URLSearchParams(prev)
      next.set('tab', 'sessions')
      next.set('session', String(id))
      next.delete('arc')
      if (periodId !== undefined) next.set('period', String(periodId))
      return next
    })
  }
  const openArc = (id: number) => {
    setSearch(prev => { const next = new URLSearchParams(prev); next.set('arc', String(id)); return next })
  }
  const backToSession = new URLSearchParams(search)
  backToSession.delete('arc')
  const selectPeriod = (id: number) => {
    setSearch((prev) => {
      const next = new URLSearchParams(prev)
      next.set('period', String(id))
      return next
    }, { replace: true })
  }

  if (equipment.isError) return <ErrorState error={equipment.error} onRetry={() => void equipment.refetch()} />
  if (!e) return <SkeletonRows rows={5} />
  const post = buildPosts({
    equipment: [e], nodes: nodes.data ?? [], sessions: current ? [current] : [],
    ticks: tick && e.nodeId ? { [e.nodeId]: tick } : {}, pending: [], now,
  })[0]
  const state = sourceState(tick, current)
  const nodeLabel = !e.nodeId ? 'Не подключён' : tick ? 'На связи' : nodes.isError ? 'Ошибка данных' : post?.node?.isOnline === false ? 'Не в сети' : post?.node?.isOnline ? 'Нет свежих данных' : 'Нет данных'
  const statuses = [
    { label: 'Связь с узлом', value: nodeLabel, icon: tick ? Wifi : nodes.isError ? CircleAlert : WifiOff, color: tick ? 'text-ok' : nodes.isError ? 'text-crit' : 'text-muted', detail: null },
    { label: 'Источник питания', value: state.power, icon: Power, color: tick?.sourceOn === true ? 'text-ok' : 'text-muted', detail: null },
    { label: 'Состояние процесса', value: state.process, icon: tick?.sampleValid === false && tick.sourceOn !== false ? CircleAlert : tick?.arc && tick.sourceOn !== false ? Activity : tick ? CirclePause : Radio, color: !tick || tick.sourceOn === false ? 'text-muted' : tick.sampleValid === false ? 'text-crit' : tick.arc ? 'text-arc' : 'text-fg2', detail: null },
    { label: 'Авторизация', value: state.authorization, icon: UserRound, color: tick?.allowed === true ? 'text-ok' : 'text-muted', detail: state.welder },
  ]
  const burning = tick?.arc && tick.sampleValid !== false ? arcs.data?.find((a) => a.finishedAt === null) ?? null : null
  const sessionError = sessions.isError && !sessions.data
  return (
    <div className="flex flex-col gap-4">
      <header className="flex flex-col gap-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1">
            <Link to={paths.telemetry} className={cn(action, 'px-2')} title="Назад к телеметрии" aria-label="Назад к телеметрии"><ArrowLeft className="size-5" aria-hidden /></Link>
            <h1 className="font-cond text-[28px] font-semibold leading-tight text-fg sm:text-[32px]">{e.name}</h1>
            {e.nodeId && <span className="font-mono text-xs text-muted">{e.nodeId}</span>}
          </div>
          {e.nodeId && <Link to={cardTapsPath({ equipment: e.id })} className={action}><IdCard className="size-4" aria-hidden />Журнал карт</Link>}
        </div>
        <section aria-label="Состояние источника" className="rounded-[8px] bg-panel px-3 py-2 ring-1 ring-line">
          <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            {statuses.map(({label, value, color, icon: Icon, detail}) => <div key={label} className="flex min-w-0 items-center gap-2">
              <span className={cn('flex size-9 shrink-0 items-center justify-center rounded-[6px] bg-panel2', color)}><Icon className="size-5" aria-hidden /></span>
              <div className="min-w-0"><dt className="text-xs leading-tight text-muted">{label}</dt><dd className={cn('mt-0.5 text-sm font-semibold leading-tight', color)}>{value}</dd>{detail && <dd className="mt-0.5 break-words text-xs text-fg2">{detail}</dd>}</div>
            </div>)}
          </dl>
        </section>
      </header>
      {e.nodeId && <nav aria-label="Разделы оборудования" className="flex flex-wrap gap-x-2 gap-y-1 rounded-[8px] bg-panel px-3 ring-1 ring-line sm:px-5">
        {tabs.map(([value, label]) => <Link key={value} to={{ search: tabSearch(value).toString() }} aria-current={tab === value ? 'page' : undefined}
          className={cn('border-b-2 px-3 py-3 text-sm font-semibold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary', tab === value ? 'border-primary text-primary' : 'border-transparent text-fg2 hover:text-fg')}>{label}</Link>)}
      </nav>}
      {!e.nodeId ? (
        <div className="flex items-start gap-4 rounded-[8px] bg-panel px-5 py-6 ring-1 ring-line">
          <WifiOff className="size-8 shrink-0 text-muted" aria-hidden />
          <div className="flex flex-col gap-1"><span className="text-[18px] text-fg">Узел телеметрии не подключён</span><span className="text-fg2">Номер узла задаётся в разделе «Оборудование».</span></div>
        </div>
      ) : tab === 'history' ? (
        <SourcePowerHistory key={e.id} equipmentId={e.id} selectedPeriodId={Number(search.get('period')) || null} onSelectPeriod={selectPeriod} onSelectSession={openSession} now={now} />
      ) : tab === 'sessions' ? (
        sessionError ? <ErrorState error={sessions.error} onRetry={() => void sessions.refetch()} /> : sessions.isPending ? <SkeletonRows rows={3} /> : requested !== null ? (
          <>
            <Link to={{search: tabSearch('sessions').toString()}} className={action}><ArrowLeft className="size-4" aria-hidden />К истории сеансов</Link>
            {selected && arcId !== null ? <>
              <Link to={{search: backToSession.toString()}} className={action}><ArrowLeft className="size-4" aria-hidden />К сеансу №{selected.id}</Link>
              <ArcAnalysis key={arcId} arcId={arcId} sessionId={selected.id} equipmentId={e.id} />
            </> : selected && post ? <>
              <SessionView key={selected.id} session={selected} post={post} now={now} onOpenArc={openArc} />
              <SessionAnalysis key={`analysis-${selected.id}`} sessionId={selected.id} live={selected.finishedAt === null} />
            </> : <p className="rounded-[8px] bg-panel px-5 py-4 text-fg2 ring-1 ring-line">Запрошенный сеанс не найден на этом оборудовании.</p>}
          </>
        ) : <SessionList sessions={list} selectedId={null} onSelect={openSession} />
      ) : post ? (
        <>
          <LivePanel post={post} arc={burning} socketStatus={socket.status} now={now} />
          {sessionError ? <ErrorState error={sessions.error} onRetry={() => void sessions.refetch()} /> : sessions.isPending ? <SkeletonRows rows={2} /> : (
            <>
              <section aria-label="Текущий сварочный сеанс" className="flex flex-wrap items-center justify-between gap-3 rounded-[8px] bg-panel px-5 py-4 ring-1 ring-line">
                <div className="min-w-0"><h2 className="font-semibold text-fg">{current ? `${tick ? 'Текущий сеанс' : 'Последний открытый сеанс'} №${current.id}` : tick && tick.sourceOn !== false && (tick.sid || tick.allowed === true) ? 'Сеанс регистрируется' : tick ? 'Сварочный сеанс отсутствует' : 'Текущий сеанс не подтверждён'}</h2>
                  <p className="mt-1 text-sm text-fg2">{current ? `${current.welderName || 'Сварщик не определён'} · ${formatDay(current.startedAt, false)} ${formatTime(current.startedAt, true)}` : !tick ? 'Ожидаются свежие данные от узла.' : tick.sourceOn === false ? 'Источник выключен.' : tick.sid || tick.allowed === true ? 'Ожидается обновление данных сеанса.' : 'Новый сеанс появится при регистрации работы.'}</p>
                  {current && !tick && <p className="mt-1 text-sm text-warn">Нет свежих данных: состояние сеанса не подтверждено.</p>}
                </div>
                {current ? <button type="button" className={action} onClick={() => openSession(current.id)}>Открыть сеанс<ChevronRight className="size-4" aria-hidden /></button> : <Link to={{search: tabSearch('sessions').toString()}} className={action}>История сеансов<ChevronRight className="size-4" aria-hidden /></Link>}
              </section>
              {current && <SessionView key={current.id} session={current} post={post} now={now} overview onOpenAnalysis={() => openSession(current.id)} />}
            </>
          )}
        </>
      ) : <SkeletonRows rows={3} />}
    </div>
  )
}
