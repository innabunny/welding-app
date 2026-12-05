import { ChevronRight } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router'
import { cn } from '@/shared/lib/cn'
import { ModeChip, StateCell, ToleranceCell, TypeLine } from './Badges'
import { fmt1, formatClock, secondsSince, shortName } from './format'
import { isFresh, type Post } from './posts'
import { arcClockSeconds, updateArcClock, type ArcClock } from './arcClock'
import { equipmentPath } from './routes'

const TH = 'label px-3 py-2 text-left text-xs font-semibold text-muted'

/** Только моментальное значение из WebSocket; нет средней величины за проход. */
function LiveParameter({ label, value, out }: { label: string; value: number | null; out: boolean }) {
  return (
    <div className="w-[90px] shrink-0">
      <span className="block whitespace-nowrap text-xs text-muted">{label}</span>
      <span className={cn('block font-mono text-[20px] font-semibold leading-tight tabular-nums',
        value === null ? 'text-muted' : out ? 'text-crit' : 'text-fg')}
      >{fmt1(value)}</span>
      <span className="block whitespace-nowrap text-xs text-muted">
        {value === null ? 'нет данных' : 'сейчас'}
      </span>
    </div>
  )
}

/** Отображает время горения дуги с локальным отсчётом между снимками Django. */
function ArcTime({ post, now, sessionsUpdatedAt }: { post: Post; now: number; sessionsUpdatedAt: number }) {
  const session = post.session
  const tick = isFresh(post.tick, now) && (
    !session?.externalId || post.tick?.sid === session.externalId
  ) ? post.tick : null
  const [clock, setClock] = useState<ArcClock | null>(null)

  useEffect(() => {
    if (!session) {
      setClock(null)
      return
    }
    setClock((previous) => updateArcClock(previous, {
      sessionId: session.id,
      serverSeconds: session.arcSeconds,
      fetchedAt: sessionsUpdatedAt,
      tickAt: tick?.receivedAt ?? null,
      arc: tick?.arc === true && post.status === 'arc',
    }))
  }, [session?.id, session?.arcSeconds, sessionsUpdatedAt, tick?.receivedAt, tick?.arc, post.status])

  if (!session) return <span className="text-muted">—</span>
  const seconds = clock?.sessionId === session.id
    ? arcClockSeconds(clock, now) : session.arcSeconds
  const state = post.status === 'arc' ? 'Горит' :
    post.status === 'standby' ? (session.arcsCount === 0 && seconds === 0 ? 'Ожидание' : 'Пауза') :
    post.status === 'session' ? 'Нет свежих данных' :
    post.status === 'offline' ? 'Нет связи' : '—'
  return (
    <div className="flex min-w-[145px] flex-col gap-1">
      <span className="font-mono text-[18px] font-semibold tabular-nums text-fg">{formatClock(seconds)}</span>
      <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs text-muted">
        <span className={cn('inline-block size-2 shrink-0 rounded-full', post.status === 'arc' ? 'arc-dot bg-arc' : 'invisible')} aria-hidden />
        {state}
      </span>
    </div>
  )
}

interface Props {
  posts: Post[]
  /** сколько варит всего, без учёта вкладки */
  inWork: number
  welding: number
  total: number
  idle: number
  noData: number
  offline: number
  emptyText?: string
  now: number
  sessionsUpdatedAt: number
}

export function ActiveTable({ posts, inWork, welding, total, idle, noData, offline, emptyText, now, sessionsUpdatedAt }: Props) {
  const navigate = useNavigate()
  return (
    <section aria-label="Оборудование в работе" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
        <h2 className="label text-[16px] text-fg">
          Посты телеметрии{' '}
          <span className="tnum font-mono text-fg2">
            · {total}
          </span>
        </h2>
        <span className="tnum text-[14px] text-muted">
          варит {welding} · открыто сеансов {inWork} · на связи без сеанса {idle}
          {noData > 0 && ` · нет данных узла ${noData}`}
          {offline > 0 && ` · нет связи ${offline}`}
        </span>
      </div>
      {posts.length === 0 ? (
        <p className="rounded-[8px] bg-panel px-4 py-4 text-fg2 ring-1 ring-line">
          {emptyText ?? 'По выбранному фильтру сейчас никто не варит.'}
        </p>
      ) : (
        <div className="overflow-x-auto rounded-[8px] ring-1 ring-line">
          <table className="tnum w-full min-w-[1180px] table-fixed border-collapse bg-panel text-[15px]">
            <colgroup>
              <col className="w-[15%]" />
              <col className="w-[13%]" />
              <col className="w-[7%]" />
              <col className="w-[10%]" />
              <col className="w-[7%]" />
              <col className="w-[12%]" />
              <col className="w-[18%]" />
              <col className="w-[11%]" />
              <col className="w-[5%]" />
              <col className="w-[2%]" />
            </colgroup>
            <thead className="bg-panel2">
              <tr>
                <th className={TH}>Оборудование</th>
                <th className={TH}>Состояние</th>
                <th className={TH}>Сварщик</th>
                <th className={TH}>Деталь · зав. №</th>
                <th className={TH}>Шов · опер.</th>
                <th className={TH}>Время горения дуги</th>
                <th className={TH}>Параметры сварки</th>
                <th className={TH}>Допуск</th>
                <th className={TH}>Сеанс</th>
                <th className="w-8" aria-label="Открыть" />
              </tr>
            </thead>
            <tbody>
              {posts.map((post) => {
                const { equipment: e, session: s } = post
                const tick = isFresh(post.tick, now) ? post.tick : null
                const bar = post.tolerance === 'out-now' || post.tolerance === 'was'
                const open = () => navigate(equipmentPath(e.id))
                const none = <span className="text-muted">—</span>
                return (
                  <tr
                    key={e.id}
                    onClick={open}
                    className={cn(
                      'h-[110px] cursor-pointer border-t border-line align-top hover:bg-panel2',
                      post.tolerance === 'out-now' && 'bg-crit-bg hover:bg-crit-bg/80',
                    )}
                  >
                    <td className="px-3 py-3">
                      <div className="flex items-start gap-2">
                        <span className={cn('mt-0.5 inline-block h-10 w-1 shrink-0 rounded-[4px] bg-crit', !bar && 'invisible')} aria-hidden />
                        <div className="flex min-w-0 flex-col">
                          <button
                            type="button"
                            onClick={(ev) => {
                              ev.stopPropagation()
                              open()
                            }}
                            className="text-left font-cond text-[16px] font-semibold text-fg hover:underline"
                          >
                            {e.name}
                          </button>
                          <TypeLine method={e.methodDesignation || e.methodName} workshop={e.workshopName} />
                          <span className="mt-1 block h-6">
                            {s && <ModeChip mode={s.mode} />}
                          </span>
                        </div>
                      </div>
                    </td>
                    <td className="px-3 py-3">
                      <StateCell post={post} />
                      <div className="mt-1 font-mono text-xs text-muted">{e.nodeId}</div>
                    </td>
                    <td className="px-3 py-3">
                      {s ? (
                        <>
                          <div className="text-fg" title={s.welderName}>
                            {s.welderName ? shortName(s.welderName) : '—'}
                          </div>
                          {s.welderRank && <div className="text-xs text-muted">{s.welderRank} разряд</div>}
                        </>
                      ) : (
                        none
                      )}
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 font-mono">
                      {s ? (
                        <>
                          <div className="text-fg">{s.partNumber || 'без привязки'}</div>
                          <div className="text-xs text-fg2">№ {s.serialNo || '—'}</div>
                        </>
                      ) : (
                        none
                      )}
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 font-mono text-fg">
                      {s ? `${s.seamNumber || '—'} · ${s.operationNumber || '—'}` : none}
                    </td>
                    <td className="whitespace-nowrap px-3 py-3"><ArcTime post={post} now={now} sessionsUpdatedAt={sessionsUpdatedAt} /></td>
                    <td className="px-3 py-3">
                      <div className="flex flex-nowrap gap-2" title="Текущие показания из WebSocket, не средние за проход">
                        <LiveParameter label="Ток, А" value={tick?.i ?? null} out={post.iFit === 'out'} />
                        <LiveParameter label="Напряжение, В" value={tick?.u ?? null} out={post.uFit === 'out'} />
                      </div>
                    </td>
                    <td className="px-3 py-3">{post.tolerance ? <ToleranceCell tolerance={post.tolerance} /> : none}</td>
                    <td className="whitespace-nowrap px-3 py-3">
                      {s ? (
                        <>
                          <div className="font-mono text-fg">{formatClock(secondsSince(s.startedAt, now))}</div>
                          <div className="font-mono text-xs text-muted">{String(s.id).padStart(4, '0').slice(-4)}</div>
                        </>
                      ) : (
                        none
                      )}
                    </td>
                    <td className="px-2 py-3 text-muted">
                      <ChevronRight className="size-5" aria-hidden />
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
