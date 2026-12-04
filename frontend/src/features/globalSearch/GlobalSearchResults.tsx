import { ArrowUpRight, FileText } from 'lucide-react'
import { cn } from '@/shared/lib/cn'
import type { WeldingCardListItem } from '@/shared/types/weldingCards'

interface Props {
  items: WeldingCardListItem[]
  total: number
  activeIndex: number
  onHover: (index: number) => void
  onSelect: (id: number) => void
}

/** Только отображение найденных карт; ни запросов, ни маршрутизации здесь нет. */
export function GlobalSearchResults({ items, total, activeIndex, onHover, onSelect }: Props) {
  return (
    <>
      <div className="mb-2 flex items-center justify-between gap-3">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">Технологические карты</h3>
        <span className="text-xs text-muted">Найдено: {total}</span>
      </div>

      {items.length > 0 ? (
        <ul className="space-y-1" aria-label="Найденные технологические карты">
          {items.map((card, index) => (
            <li key={card.id}>
              <button
                type="button"
                onMouseEnter={() => onHover(index)}
                onClick={() => onSelect(card.id)}
                className={cn(
                  'group flex w-full cursor-pointer items-center gap-3 rounded-control px-3 py-3 text-left transition-colors',
                  index === activeIndex ? 'bg-primary-soft' : 'hover:bg-surface-2'
                )}
              >
                <span className="grid size-10 shrink-0 place-items-center rounded-control border border-border bg-surface text-primary">
                  <FileText className="size-5" aria-hidden="true" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-semibold text-text">
                    {card.cardNo || `Карта № ${card.id}`}
                    <span className="ml-2 text-xs font-normal text-muted">ред. {card.revision}</span>
                  </span>
                  <span className="mt-0.5 block truncate text-xs text-muted">
                    {card.material1Marka || 'Материал не указан'} ·{' '}
                    {card.seamThickness1 ? `${card.seamThickness1} мм` : 'толщина не указана'} ·{' '}
                    {card.methodName || 'Способ не указан'}
                  </span>
                  <span className="mt-0.5 block truncate text-xs text-muted">
                    {card.partNumber} · {card.equipmentName || 'Оборудование не указано'}
                  </span>
                </span>
                <ArrowUpRight className="size-4 shrink-0 text-muted group-hover:text-primary" aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <div className="rounded-control border border-dashed border-border bg-surface-2/40 px-4 py-7 text-center">
          <p className="text-sm font-semibold text-text">Технологические карты не найдены</p>
          <p className="mt-1 text-xs text-muted">Попробуйте уточнить марку, толщину или способ сварки.</p>
        </div>
      )}

      {total > items.length && (
        <p className="mt-3 text-center text-xs text-muted">
          Показаны первые {items.length} результатов. Уточните запрос.
        </p>
      )}
    </>
  )
}
