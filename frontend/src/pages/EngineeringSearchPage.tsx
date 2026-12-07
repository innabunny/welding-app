import { Search, Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useSearchParams } from 'react-router'
import { useEngineeringSearch } from '@/features/globalSearch/useEngineeringSearch'
import { conditionNotes } from '@/features/globalSearch/compactAnswer'
import { TechnologyResult } from '@/features/engineeringSearch/TechnologyResult'
import { technologyOptions } from '@/features/engineeringSearch/selection'
import { processLabels } from '@/shared/config/processes'
import { Button } from '@/shared/ui/Button'
import { Panel } from '@/shared/ui/Card'
import { AutoTextarea } from '@/shared/ui/Textarea'
import { EmptyState, ErrorState, SkeletonRows } from '@/shared/ui/States'

const EXAMPLE = 'Подбери режим TIG для 12Х18Н10Т толщиной 8 мм'

function Workspace({ submitted, onSearch }: { submitted: string; onSearch: (text: string) => void }) {
  const [draft, setDraft] = useState(submitted)
  const { exploration, mode, useNearbyFallback, queryIssue, parsed } = useEngineeringSearch(submitted, Boolean(submitted))
  const loading = Boolean(parsed?.material && !queryIssue && (exploration.isPending || (useNearbyFallback && mode.isPending)))
  const options = technologyOptions(exploration.data, useNearbyFallback ? mode.data : undefined)
  const suggestions = exploration.data?.suggestedMaterials ?? []
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const text = draft.trim()
    if (!text) return
    if (text === submitted) {
      if (parsed?.material && !queryIssue) {
        void exploration.refetch()
        if (useNearbyFallback) void mode.refetch()
      }
    }
    else onSearch(text)
  }
  const conditions = parsed ? [parsed.material, parsed.thickness ? `${parsed.thickness.replace('.', ',')} мм` : 'толщина не указана', parsed.process ? (processLabels[parsed.process] ?? parsed.process) : 'все способы', parsed.methodHint === 'manual' ? 'ручная' : parsed.methodHint === 'mechanized' ? 'механизированная' : '', parsed.weldingMode, parsed.grooveType ? `разделка ${parsed.grooveType}` : '', parsed.jointType ? `соединение ${parsed.jointType}` : ''].filter(Boolean) : []
  return <div className="space-y-[18px]">
    <Panel title="Запрос технолога" className="min-w-0" action={<button type="button" onClick={() => setDraft(EXAMPLE)} className="text-sm text-primary hover:underline">Пример запроса</button>}>
      <form onSubmit={submit} className="grid items-start gap-3 sm:grid-cols-[minmax(0,1fr)_auto]">
        <AutoTextarea value={draft} onChange={(event) => setDraft(event.target.value)} aria-label="Запрос технолога" placeholder="Укажите материал, толщину и условия сварки…" />
        <div className="flex items-center gap-2 sm:flex-col sm:items-stretch">
          <Button type="submit" icon={<Search />} disabled={!draft.trim()} className="sm:h-10">Подобрать</Button>
          {(draft || submitted) && <Button variant="ghost" onClick={() => { setDraft(''); if (submitted) onSearch('') }}>Очистить</Button>}
        </div>
      </form>
      {submitted && parsed && <p className="mt-3 text-sm text-muted">{conditions.join(' · ')}</p>}
      {parsed?.processAssumed && <p className="mt-1 text-xs text-muted">Предполагаем TIG. Для плазменной сварки уточните способ.</p>}
    </Panel>
    {!submitted ? <EmptyState icon={<Sparkles />} title="Подбор технологии" description="Введите инженерный запрос, чтобы найти подходящие карты и посмотреть режимы сварки." /> :
      queryIssue ? <EmptyState title="Уточните условия" description={queryIssue} /> :
      !parsed || !parsed.material ? <EmptyState title="Уточните запрос" description="Укажите марку материала и задачу подбора технологии. Толщину и способ можно не указывать для просмотра разных вариантов." /> :
      loading ? <Panel title="Подбираем технологию"><SkeletonRows rows={3} /></Panel> :
      exploration.isError ? <ErrorState error={exploration.error} onRetry={() => void exploration.refetch()} /> :
      useNearbyFallback && mode.isError ? <ErrorState error={mode.error} onRetry={() => void mode.refetch()} /> :
      !options.length ? <EmptyState title={exploration.data?.materialRecognized === false ? 'Марка не найдена в справочнике' : 'Подходящих технологических карт не найдено'} description={suggestions.length ? `Возможно, имелось в виду: ${suggestions.join(', ')}. Уточните марку в запросе.` : 'Измените условия или уточните запрос.'} /> :
      <>
        <TechnologyResult options={options} firstOnly={parsed.goal === 'root'} nearby={useNearbyFallback} />
        {conditionNotes(parsed, exploration.data?.sampleLimited || mode.data?.sampleLimited).filter((note) => parsed.goal !== 'root' || !note.startsWith('Назначение')).map((note) => <p key={note} className="text-xs text-muted">{note}</p>)}
      </>}
  </div>
}

export function EngineeringSearchPage() {
  const [params, setParams] = useSearchParams()
  const submitted = params.get('q')?.trim() ?? ''
  return <>
    <header className="mb-[22px]">
      <h1 className="mb-1 text-xl font-heading tracking-heading sm:text-2xl">Интеллектуальный поиск</h1>
      <p className="text-nav text-muted">Подбор технологии сварки на основе технологических карт</p>
    </header>
    <Workspace key={submitted} submitted={submitted} onSearch={(text) => setParams(text ? { q: text } : {})} />
  </>
}
