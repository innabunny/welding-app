import type { EngineeringExploreAnswer } from '@/shared/api/weldingCards'
import type { ModeQuery } from './modeQuery'
import { CompactSearchCards, CompactSearchCardLinks } from './CompactSearchCards'
import { conditionNotes, exampleCards, shortDetails, uniqueCards } from './compactAnswer'

interface Props {
  query: ModeQuery
  data?: EngineeringExploreAnswer
  isLoading: boolean
  isError: boolean
  onOpenCard: (path: string) => void
  onSelectMaterial: (material: string) => void
}

/** Краткий ответ в модальном поиске. Полные режимы доступны в самих картах. */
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
  const hasSpecificAnswer = data.examples.some((example) => shortDetails(example, query.goal).length > 0)

  return (
    <article aria-label="Результат по технологическим картам" className="space-y-3 text-base text-text">
      <header>
        <h3 className="font-semibold">Технологические карты · {data.sourcesCount}</h3>
        <p className="mt-0.5 text-sm text-muted">{query.material}{query.thickness ? ` · ${query.thickness.replace('.', ',')} мм` : ''}</p>
        {cards.length < data.sourcesCount && <p className="text-sm text-muted">В ответе: {cards.length} из {data.sourcesCount}</p>}
      </header>
      {hasSpecificAnswer ? (
        <div className="divide-y divide-border">
          {data.examples.map((example) => {
            const details = shortDetails(example, query.goal)
            return (
              <section key={example.source.id} className="space-y-2 py-3 first:pt-0 last:pb-0">
                <h4 className="text-sm font-semibold">{example.source.method}</h4>
                <p className="text-sm text-muted">{example.context?.filter((line) => /^(Материал [12]|Толщины сторон):/u.test(line)).join(' · ') || `${example.source.thickness} мм`}</p>
                {details.length > 0 ? <p className="text-sm">{details.join('; ')}</p> : <p className="text-sm text-muted">Параметр не указан.</p>}
                <CompactSearchCardLinks cards={exampleCards(example)} onOpenCard={onOpenCard} />
              </section>
            )
          })}
        </div>
      ) : <CompactSearchCards cards={cards} onOpenCard={onOpenCard} />}
      {query.goal === 'process' && !hasSpecificAnswer && <p className="text-sm text-muted">Присадка в найденных картах не указана.</p>}
      {notes.length > 0 && <p className="text-sm text-muted">{notes.join(' ')}</p>}
    </article>
  )
}
