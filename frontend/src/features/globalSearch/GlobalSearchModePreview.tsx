import type { EngineeringAnswer } from '@/shared/api/weldingCards'
import type { ModeQuery } from './modeQuery'
import { CompactSearchCards } from './CompactSearchCards'
import { uniqueCards } from './compactAnswer'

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
  return (
    <article aria-label="Найденные технологические карты" className="space-y-3 text-base text-text">
      <header>
        <h3 className="font-semibold">{data.matchKind === 'nearby' ? 'Карты с близкой толщиной' : 'Технологические карты'} · {cards.length}</h3>
        {data.matchKind === 'nearby' && <p className="mt-1 text-sm text-muted">Точного совпадения для {query.thickness?.replace('.', ',')} мм нет.</p>}
      </header>
      <CompactSearchCards cards={cards} onOpenCard={onOpenCard} />
      {data.sampleLimited && <p className="text-sm text-muted">Показана часть найденных карт. Уточните запрос.</p>}
    </article>
  )
}
