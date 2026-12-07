import { BookOpenText } from 'lucide-react'
import type { EngineeringExploreAnswer } from '@/shared/api/weldingCards'
import type { ModeQuery } from './modeQuery'
import { CompactSearchCardLinks } from './CompactSearchCards'
import { conditionNotes, exampleCards, shortDetails, uniqueCards, quickPassRows, exampleConditions, comparisonPassRows } from './compactAnswer'
import { QuickSearchPasses, QuickSearchComparison } from './QuickSearchPasses'

interface Props {
  query: ModeQuery
  data?: EngineeringExploreAnswer
  isLoading: boolean
  isError: boolean
  onOpenCard: (path: string) => void
  onSelectMaterial: (material: string) => void
}

/** Содержательный ответ по картам, компактный режим и прямые ссылки. */
export function GlobalSearchExploration({ query, data, isLoading, isError, onOpenCard, onSelectMaterial }: Props) {
  if (!query.material) {
    return <p className="text-base text-muted">Укажите марку материала, например 12Х18Н10Т.</p>
  }
  if (isLoading) return <p role="status" className="py-4 text-sm text-muted">Ищем технологические карты…</p>
  if (isError) return <p role="alert" className="text-sm text-danger">Не удалось получить ответ от сервера.</p>

  const notes = conditionNotes(query, data?.sampleLimited)
  if (!data?.found) {
    return (
      <section className="space-y-2 text-base">
        <p className="font-semibold">{data?.materialRecognized === false ? 'Марка не найдена в справочнике' : 'Подходящих карт не найдено'}</p>
        {data?.suggestedMaterials?.length ? (
          <div className="flex flex-wrap gap-2">
            {data.suggestedMaterials.map((material) => (
              <button type="button" key={material} onClick={() => onSelectMaterial(material)}
                className="cursor-pointer rounded-control bg-primary-soft px-3 py-1.5 text-sm font-semibold text-primary hover:underline">
                {material}
              </button>
            ))}
          </div>
        ) : null}
        {notes.map((note) => <p key={note} className="text-sm text-muted">{note}</p>)}
      </section>
    )
  }

  const cards = uniqueCards(data.examples.flatMap(exampleCards))
  const modeQuestion = !query.goal || query.goal === 'root'

  return (
    <article aria-label="Результат по технологическим картам" className="space-y-3 text-base text-text">
      <header>
        <h3 className="flex items-center gap-2 font-semibold"><BookOpenText className="size-5 text-primary" aria-hidden /> Анализ технологического опыта</h3>
        <p className="mt-1 text-sm text-muted">{query.material}{query.thickness ? ` · ${query.thickness.replace('.', ',')} мм` : ''} · найдено карт: {data.sourcesCount}{cards.length < data.sourcesCount && ` · в ответе: ${cards.length}`}</p>
      </header>
      <div className="space-y-3">
        {data.examples.map((example) => {
          const rows = quickPassRows(example, query.goal)
          const details = shortDetails(example, query.goal)
          const otherCards = exampleCards(example).filter((card) => card.id !== example.source.id)
          return <section key={example.source.id} className="space-y-2 rounded-control border border-border bg-surface-2/40 p-3 sm:p-4">
            <h4 className="font-semibold">{example.source.method}</h4>
            <p className="text-sm text-muted">{exampleConditions(example).join(' · ')}</p>
            {modeQuestion ? <>
              <p className="text-sm text-muted">Режим из карты {example.source.cardNo}{query.goal !== 'root' && ` · проходов: ${example.passCount}`}</p>
              {rows.length ? <QuickSearchPasses rows={rows} /> : <p className="text-sm text-muted">Параметры проходов не указаны.</p>}
              {example.context?.filter((line) => /^(Электрод|Защитный газ|Газ на поддув|Плазмообразующий газ|Флюс|Термообработка):/u.test(line)).map((line) => <p key={line} className="text-sm">{line}</p>)}
            </> : details.length ? <p className="text-sm leading-relaxed">{details.join(' · ')}</p> : <p className="text-sm text-muted">Параметр не указан.</p>}
            {modeQuestion && <QuickSearchComparison rows={comparisonPassRows(example.orientations)} />}
            <CompactSearchCardLinks cards={[example.source]} onOpenCard={onOpenCard} />
            {otherCards.length > 0 && <div className="space-y-1.5">
              <p className="text-xs text-muted">Другие карты группы ({otherCards.length})</p>
              <CompactSearchCardLinks cards={otherCards} onOpenCard={onOpenCard} />
            </div>}
          </section>
        })}
      </div>
      {notes.length > 0 && <p className="text-sm text-muted">{notes.join(' ')}</p>}
    </article>
  )
}
