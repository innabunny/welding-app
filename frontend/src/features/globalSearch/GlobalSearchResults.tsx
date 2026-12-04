import { ArrowUpRight, FileText, Layers3, Activity, type LucideIcon } from 'lucide-react'
import { cn } from '@/shared/lib/cn'

export interface GlobalSearchItem {
  key: string
  path: string
  title: string
  subtitle: string
  details?: string
}

export interface GlobalSearchGroup {
  key: 'cards' | 'parts' | 'welds'
  label: string
  total: number
  items: GlobalSearchItem[]
}

interface Props {
  groups: GlobalSearchGroup[]
  activeIndex: number
  onHover: (index: number) => void
  onSelect: (path: string) => void
}

const GROUP_ICONS: Record<GlobalSearchGroup['key'], LucideIcon> = {
  cards: FileText,
  parts: Layers3,
  welds: Activity,
}

/**
 * Все категории используют один формат результатов и общий индекс клавиатуры.
 * Поиск и маршрутизация остаются в GlobalSearchDialog.
 */
export function GlobalSearchResults({ groups, activeIndex, onHover, onSelect }: Props) {
  const foundGroups = groups.filter((group) => group.items.length > 0)
  const total = groups.reduce((sum, group) => sum + group.total, 0)
  let position = 0

  if (foundGroups.length === 0) {
    return (
      <div className="rounded-control border border-dashed border-border bg-surface-2/40 px-4 py-8 text-center">
        <p className="text-base font-semibold text-text">Ничего не найдено</p>
        <p className="mt-1 text-sm text-muted">
          Попробуйте марку материала, номер детали, обозначение TIG или номер изделия.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-5">
      <p className="text-sm text-muted">Всего совпадений: {total}</p>
      {foundGroups.map((group) => {
        const Icon = GROUP_ICONS[group.key]
        return (
          <section key={group.key} aria-label={group.label}>
            <div className="mb-2 flex items-center justify-between gap-3">
              <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">{group.label}</h3>
              <span className="text-sm text-muted">Найдено: {group.total}</span>
            </div>
            <ul className="space-y-1">
              {group.items.map((item) => {
                const index = position++
                return (
                  <li key={item.key}>
                    <button
                      type="button"
                      onMouseEnter={() => onHover(index)}
                      onClick={() => onSelect(item.path)}
                      className={cn(
                        'group flex w-full cursor-pointer items-center gap-3 rounded-control px-3 py-3 text-left transition-colors',
                        index === activeIndex ? 'bg-primary-soft' : 'hover:bg-surface-2'
                      )}
                    >
                      <span className="grid size-10 shrink-0 place-items-center rounded-control border border-border bg-surface text-primary">
                        <Icon className="size-5" aria-hidden="true" />
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-base font-semibold text-text">{item.title}</span>
                        <span className="mt-0.5 block truncate text-base text-muted">{item.subtitle}</span>
                        {item.details && (
                          <span className="mt-0.5 block truncate text-base text-muted">{item.details}</span>
                        )}
                      </span>
                      <ArrowUpRight className="size-4 shrink-0 text-muted group-hover:text-primary" aria-hidden="true" />
                    </button>
                  </li>
                )
              })}
            </ul>
            {group.total > group.items.length && (
              <p className="mt-2 text-center text-sm text-muted">
                Показаны первые {group.items.length} результатов в этом разделе. Уточните запрос.
              </p>
            )}
          </section>
        )
      })}
    </div>
  )
}
