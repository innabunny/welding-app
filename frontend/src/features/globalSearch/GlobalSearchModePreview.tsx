import type { EngineeringAnswer } from '@/shared/api/weldingCards'
import type { ModeQuery } from './modeQuery'
import { QuickSearchPasses, QuickSearchComparison } from './QuickSearchPasses'
import { CompactSearchCardLinks } from './CompactSearchCards'
import { uniqueCards, comparisonPassRows } from './compactAnswer'

interface Props {
  query: ModeQuery
  data?: EngineeringAnswer
  isLoading: boolean
  isError: boolean
  onOpenCard: (path: string) => void
  onSelectMaterial: (material: string) => void
}

/** Резервный поиск ближайших аналогов — тот же компактный вид результата. */
export function GlobalSearchModePreview({ query, data, isLoading, isError, onOpenCard, onSelectMaterial }: Props) {
  const missing = [!query.process && 'способ сварки', !query.material && 'марку материала', !query.thickness && 'толщину'].filter(Boolean)
  if (missing.length) return <p className="text-base text-muted">Уточните: {missing.join(', ')}.</p>
  if (isLoading) return <p role="status" className="py-4 text-sm text-muted">Ищем технологические карты…</p>
  if (isError) return <p role="alert" className="text-sm text-danger">Не удалось получить ответ от сервера.</p>
  if (!data?.found || !data.source) {
    return (
      <section className="space-y-2 text-base">
        <p className="font-semibold">{data?.materialRecognized === false ? 'Марка не найдена в справочнике' : 'Подходящих карт не найдено'}</p>
        {data?.suggestedMaterials?.length ? (
          <div className="flex flex-wrap gap-2">
            {data.suggestedMaterials.map((mark) => (
              <button type="button" key={mark} onClick={() => onSelectMaterial(mark)}
                className="cursor-pointer rounded-control bg-primary-soft px-3 py-1.5 text-sm font-semibold text-primary hover:underline">
                {mark}
              </button>
            ))}
          </div>
        ) : null}
      </section>
    )
  }
  const cards = uniqueCards([data.source, ...data.sources])
  const otherCards = cards.filter((card) => card.id !== data.source?.id)
  return (
    <article aria-label="Найденные технологические карты" className="space-y-3 text-base text-text">
      <header>
        <h3 className="font-semibold">{data.matchKind === 'nearby' ? 'Карты с близкой толщиной' : 'Технологические карты'} · {cards.length}</h3>
        {data.matchKind === 'nearby' && <p className="mt-1 text-sm text-muted">Точного совпадения для {query.thickness?.replace('.', ',')} мм нет.</p>}
      </header>
      <section className="space-y-2 rounded-control border border-border bg-surface-2/40 p-3 sm:p-4">
        <h4 className="font-semibold">{data.source.method}</h4>
        <p className="text-sm text-muted">Толщина {data.source.thickness} мм · режим из карты {data.source.cardNo}</p>
        <p className="text-sm text-muted">{data.facts.filter((fact) => !fact.startsWith('Способ:')).join(' ')}</p>
        <QuickSearchPasses rows={data.passes.map(({ no, details }) => ({ no, details }))} />
        <QuickSearchComparison rows={comparisonPassRows(data.passes.map(({ no, medians }) => ({ no, parameters: medians })))} />
        <CompactSearchCardLinks cards={[data.source]} onOpenCard={onOpenCard} />
        {otherCards.length > 0 && <div className="space-y-1.5">
          <p className="text-xs text-muted">Другие найденные карты ({otherCards.length})</p>
          <CompactSearchCardLinks cards={otherCards} onOpenCard={onOpenCard} />
        </div>}
      </section>
      {data.sampleLimited && <p className="text-sm text-muted">Показана часть найденных карт. Уточните запрос.</p>}
    </article>
  )
}
