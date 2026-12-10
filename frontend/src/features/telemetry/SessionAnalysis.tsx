import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useSession } from '@/shared/api/session'
import { api } from '@/shared/api/client'
import { errorMessage } from '@/shared/api/errors'
import { Button } from '@/shared/ui/Button'
import { Select } from '@/shared/ui/Select'
import { ErrorState, SkeletonRows } from '@/shared/ui/States'
import { formatNumber } from '@/shared/lib/format'
import { formatTime } from './format'

const kinds = {
  before_first: 'До первой дуги', between: 'Между дугами', after_last: 'После последней зарегистрированной дуги',
  no_arc: 'Без зарегистрированной дуги', arc: 'Горение дуги', unknown: 'Нет данных',
} as const
const reasons = {
  unknown: 'Причина не определена', preparation: 'Подготовка', cleaning: 'Зачистка',
  positioning: 'Переустановка детали', cooling: 'Охлаждение', setup: 'Настройка оборудования',
  finish: 'Завершение работы', other: 'Другое',
} as const

type Reason = keyof typeof reasons
interface Segment {
  key: string
  kind: keyof typeof kinds
  startedAt: string
  finishedAt: string
  seconds: number
  canAnnotate: boolean
  hypothesis: Exclude<Reason, 'unknown'> | null
  annotation: { reason: Exclude<Reason, 'unknown'>; comment: string; updatedBy: string | null; updatedAt: string } | null
}
interface Analysis {
  startedAt: string
  finishedAt: string
  closed: boolean
  totalSeconds: number
  arcSeconds: number
  pauseSeconds: number
  unknownSeconds: number
  arcShare: number | null
  segments: Segment[]
}
interface AnnotationDraft { key: string; reason: Reason; comment: string }
const analysisKey = (id: number) => ['welding-sessions', 'analysis', id] as const
const endpoint = (id: number) => `/welding-sessions/${id}/analysis/`
const color = (kind: Segment['kind']) => kind === 'arc' ? 'bg-arc' : kind === 'unknown' ? 'bg-muted' : 'bg-warn'
function duration(s: number) {
  if (s < 60) return `${formatNumber(s, 1)} с`
  const seconds = Math.round(s)
  const h = Math.floor(seconds / 3600)
  const m = Math.floor(seconds % 3600 / 60)
  return `${h ? `${h} ч ` : ''}${m} мин ${seconds % 60} с`
}

function PauseRow({ segment, index, sessionId, editable }: { segment: Segment; index: number; sessionId: number; editable: boolean }) {
  const annotation = segment.annotation
  const [reason, setReason] = useState<Reason>(annotation?.reason ?? 'unknown')
  const [comment, setComment] = useState(annotation?.comment ?? '')
  const client = useQueryClient()
  const mutation = useMutation({
    mutationFn: async (draft: AnnotationDraft) => (await api.post<Analysis>(endpoint(sessionId), draft)).data,
    onSuccess: async (data) => {
      client.setQueryData(analysisKey(sessionId), data)
      await client.invalidateQueries({ queryKey: analysisKey(sessionId) })
    },
  })
  const dirty = reason !== (annotation?.reason ?? 'unknown') || (reason !== 'unknown' && comment.trim() !== (annotation?.comment ?? ''))
  const canEdit = editable && segment.canAnnotate
  const needsComment = reason === 'other' && !comment.trim()
  return (
    <div className="grid gap-3 border-t border-line py-3 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.1fr)]">
      <div className="min-w-0">
        <p className="font-medium text-fg"><span className="mr-2 font-mono text-muted">{index + 1}.</span>{kinds[segment.kind]} · {duration(segment.seconds)}</p>
        <p className="mt-1 text-sm text-muted">{formatTime(segment.startedAt, true)} – {formatTime(segment.finishedAt, true)}</p>
        <p className="mt-1 text-sm text-muted">Предположение системы: {segment.hypothesis ? reasons[segment.hypothesis] : 'не определено'}</p>
        {annotation && <p className="mt-1 text-sm text-ok">Подтверждено: {reasons[annotation.reason]} · {annotation.updatedBy ?? 'Автор недоступен'} · {formatTime(annotation.updatedAt, true)}</p>}
        {annotation?.comment && <p className="mt-1 break-words text-sm text-fg2">{annotation.comment}</p>}
      </div>
      {canEdit && <div className="flex min-w-0 flex-col gap-2">
        <label htmlFor={`pause-reason-${segment.key}`} className="text-sm text-fg2">Причина паузы</label>
        <Select id={`pause-reason-${segment.key}`} aria-label={`Причина паузы ${index + 1}`} value={reason} disabled={mutation.isPending} onChange={(e) => setReason(e.target.value as Reason)}>
          {Object.entries(reasons).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
        </Select>
        {reason !== 'unknown' && <label className="flex flex-col gap-1 text-sm text-fg2">Комментарий {reason === 'other' ? '* (обязательно)' : '(необязательно)'}<textarea aria-label={`Комментарий к паузе ${index + 1}`} required={reason === 'other'} value={comment} onChange={(e) => setComment(e.target.value)} maxLength={500} rows={2} disabled={mutation.isPending}
          className="w-full rounded-control border border-line bg-panel px-3 py-2 text-sm text-fg" placeholder={reason === 'other' ? 'Укажите причину (обязательно)' : 'Комментарий (необязательно)'} /></label>}
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" disabled={!dirty || needsComment || mutation.isPending} onClick={() => mutation.mutate({ key: segment.key, reason, comment: reason === 'unknown' ? '' : comment.trim() })}>
            {mutation.isPending ? 'Сохранение…' : reason === 'unknown' ? 'Снять подтверждение' : 'Подтвердить причину'}
          </Button>
          {dirty && <Button variant="ghost" disabled={mutation.isPending} onClick={() => {setReason(annotation?.reason ?? 'unknown'); setComment(annotation?.comment ?? '')}}>Отмена</Button>}
          {mutation.isError && <p role="alert" className="text-sm text-crit">{errorMessage(mutation.error)}</p>}
        </div>
      </div>}
    </div>
  )
}

export function SessionAnalysis({ sessionId, live }: { sessionId: number; live: boolean }) {
  const role = useSession((s) => s.user?.role)
  const editable = role === 'admin' || role === 'master' || role === 'technologist'
  const query = useQuery({ queryKey: analysisKey(sessionId), queryFn: async () => (await api.get<Analysis>(endpoint(sessionId))).data, refetchInterval: live ? 30_000 : false })
  const data = query.data
  return (
    <section aria-label="Анализ сварочного сеанса" className="flex flex-col gap-4 rounded-[8px] bg-panel px-5 py-4 ring-1 ring-line">
      <div className="flex flex-wrap items-baseline gap-2">
        <h2 className="label text-[16px] text-fg">Анализ сварочного сеанса</h2>
        {live && <span className="text-sm text-muted">Предварительный · обновляется автоматически</span>}
        {query.isFetching && !query.isPending && <span role="status" className="ml-auto text-sm text-muted">Обновление…</span>}
      </div>
      {query.isPending ? <SkeletonRows rows={3} /> : query.isError && !data ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : data && <>
        {query.isError && <p role="alert" className="text-sm text-crit">Не удалось обновить анализ. Показаны предыдущие данные.</p>}
        <dl className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          {[
            ['Длительность сеанса', duration(data.totalSeconds)],
            ['Горение дуги', duration(data.arcSeconds)],
            ['Без горения дуги', duration(data.pauseSeconds)],
            ['Нет данных', duration(data.unknownSeconds)],
            ['Доля горения дуги', data.arcShare === null ? '—' : `${formatNumber(data.arcShare, 1)} %`],
          ].map(([label, value]) => <div key={label} className="rounded-[6px] bg-panel2 p-3"><dt className="text-sm text-muted">{label}</dt><dd className="mt-1 font-mono text-lg font-semibold text-fg">{value}</dd></div>)}
        </dl>
        {data.totalSeconds > 0 && <div>
          <div className="flex h-9 overflow-hidden rounded-[6px] bg-panel2 ring-1 ring-line" role="img" aria-label="Распределение времени сеанса по зарегистрированным интервалам">
            {data.segments.map((s, i) => <div key={s.key} title={`${i + 1}. ${kinds[s.kind]}: ${duration(s.seconds)}`} className={`flex min-w-0 items-center justify-center overflow-hidden border-r border-panel last:border-r-0 ${color(s.kind)}`} style={{ width: `${s.seconds / data.totalSeconds * 100}%` }}>
              {s.seconds / data.totalSeconds >= 0.045 && <span className="rounded bg-panel/90 px-1 text-xs font-semibold text-fg">{i + 1}</span>}
            </div>)}
          </div>
          <div className="mt-2 flex justify-between text-xs text-muted"><span>{formatTime(data.startedAt, true)}</span><span>{formatTime(data.finishedAt, true)}</span></div>
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-fg2">
            {([['arc', 'Горение дуги'], ['between', 'Без горения дуги'], ['unknown', 'Нет данных']] as const).map(([kind, label]) => <span key={kind} className="inline-flex items-center gap-2"><span className={`size-2.5 rounded-sm ${color(kind)}`} />{label}</span>)}
          </div>
        </div>}
        <p className="text-sm text-muted">Расчёт по зарегистрированным дугам и известным обрывам связи. Причины пауз не определяются по длительности; подтверждение доступно после завершения сеанса. Старые записи могут содержать ложные срабатывания.</p>
        {data.unknownSeconds > 0 && <p className="text-sm text-warn">Доля дуги рассчитана от полного времени сеанса. В интервалах без данных фактическое состояние неизвестно.</p>}
        {data.segments.some((s) => s.kind !== 'arc' && s.kind !== 'unknown') && <div>
          <h3 className="mb-2 font-medium text-fg">Периоды без горения дуги</h3>
          {data.segments.map((s, i) => s.kind !== 'arc' && s.kind !== 'unknown' ? <PauseRow key={`${s.key}:${s.annotation?.updatedAt ?? ''}`} segment={s} index={i} sessionId={sessionId} editable={editable} /> : null)}
        </div>}
        {data.unknownSeconds > 0 && <div className="text-sm text-muted">{data.segments.map((s, i) => s.kind === 'unknown' ? <p key={s.key}>{i + 1}. Нет данных · {formatTime(s.startedAt, true)} – {formatTime(s.finishedAt, true)} · {duration(s.seconds)}</p> : null)}</div>}
        {!data.segments.length && <p className="text-sm text-muted">Интервалы пока не зарегистрированы.</p>}
      </>}
    </section>
  )
}
