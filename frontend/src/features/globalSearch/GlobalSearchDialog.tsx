import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  ArrowUpRight,
  FileText,
  Gauge,
  Layers3,
  LoaderCircle,
  Search,
  Sparkles,
  X,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from 'react'
import { useNavigate } from 'react-router'
import { fetchWeldingCards } from '@/shared/api/weldingCards'
import { paths } from '@/layouts/navigation'
import { GlobalSearchResults } from './GlobalSearchResults'

// Быстрые переходы уже работают. Поиск по остальным разделам добавим позднее.
const QUICK_LINKS: { label: string; caption: string; path: string; icon: LucideIcon }[] = [
  { label: 'Технологические карты', caption: 'Режимы и проходы', path: paths.cards, icon: FileText },
  { label: 'Детали и операции', caption: 'Состав изделий', path: paths.parts, icon: Layers3 },
  { label: 'Сварные швы', caption: 'Журнал производства', path: paths.welds, icon: Activity },
  { label: 'Телеметрия', caption: 'Показания оборудования', path: paths.telemetry, icon: Gauge },
]
const EXAMPLES = ['TIG 12Х18Н10Т 8 мм', 'РИН', '12Х18Н10Т']
const MAX_PREVIEW = 6

interface Props { onClose: () => void }

/**
 * Окно поиска доступно с любого экрана. Данные берём из имеющегося API
 * техкарт. Других источников и нейросетевого поиска здесь пока НЕТ.
 */
export function GlobalSearchDialog({ onClose }: Props) {
  const navigate = useNavigate()
  const inputRef = useRef<HTMLInputElement>(null)
  const dialogRef = useRef<HTMLDivElement>(null)
  const [query, setQuery] = useState('')
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [activeIndex, setActiveIndex] = useState(0)
  const trimmedQuery = query.trim()
  const canSearch = trimmedQuery.length >= 2

  // Откладываем запрос к серверу на 300 мс, не задерживая ввод.
  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQuery(trimmedQuery), 300)
    return () => window.clearTimeout(timer)
  }, [trimmedQuery])

  const cards = useQuery({
    queryKey: ['global-search', 'cards', debouncedQuery],
    queryFn: () => fetchWeldingCards({ search: debouncedQuery }),
    enabled: debouncedQuery.length >= 2,
    staleTime: 15_000,
    retry: 1,
  })

  // Пока API не поддерживает пагинацию, выводим ограниченный превью-список.
  const results = !canSearch || trimmedQuery !== debouncedQuery ? [] : (cards.data ?? []).slice(0, MAX_PREVIEW)
  const searching = canSearch && (trimmedQuery !== debouncedQuery || cards.isPending)

  useEffect(() => {
    const oldOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    inputRef.current?.focus()
    return () => { document.body.style.overflow = oldOverflow }
  }, [])

  function goTo(path: string) {
    onClose()
    navigate(path)
  }

  function onDialogKeyDown(event: ReactKeyboardEvent<HTMLDivElement>) {
    if (event.key === 'Escape') {
      event.preventDefault()
      onClose()
      return
    }

    // Не выпускаем Tab / Shift+Tab за пределы диалога.
    if (event.key === 'Tab' && dialogRef.current) {
      const items = Array.from(dialogRef.current.querySelectorAll<HTMLElement>(
        'button:not([disabled]), input:not([disabled]), a[href]'
      ))
      const first = items[0]
      const last = items[items.length - 1]
      if (first && last && event.shiftKey && document.activeElement === first) {
        event.preventDefault()
        last.focus()
      } else if (first && last && !event.shiftKey && document.activeElement === last) {
        event.preventDefault()
        first.focus()
      }
    }
  }

  function onInputKeyDown(event: ReactKeyboardEvent<HTMLInputElement>) {
    if (!results.length || searching) return
    if (event.key === 'ArrowDown') {
      event.preventDefault()
      setActiveIndex((index) => (index + 1) % results.length)
    } else if (event.key === 'ArrowUp') {
      event.preventDefault()
      setActiveIndex((index) => (index - 1 + results.length) % results.length)
    } else if (event.key === 'Enter') {
      const selected = results[activeIndex]
      if (selected) {
        event.preventDefault()
        goTo(`${paths.cards}/${selected.id}`)
      }
    }
  }

  return (
    <div
      className="fixed inset-0 z-[100] flex justify-center overflow-y-auto bg-[#081720]/65 px-3 pb-8 pt-8 backdrop-blur-[3px] sm:pt-16"
      onMouseDown={(event) => { if (event.target === event.currentTarget) onClose() }}
    >
      <div
        id="global-search-dialog"
        ref={dialogRef}
        role="dialog"
        aria-modal="true"
        aria-labelledby="global-search-title"
        onKeyDown={onDialogKeyDown}
        className="h-fit w-full max-w-[740px] overflow-hidden rounded-card border border-border bg-surface text-text shadow-[0_24px_90px_rgba(0,0,0,0.24)]"
      >
        <div className="border-b border-border bg-surface-2/50 px-4 pb-4 pt-4 sm:px-6 sm:pt-5">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0">
              <div className="mb-1 flex items-center gap-2 text-xs font-semibold tracking-wide text-primary">
                <Sparkles className="size-4" aria-hidden="true" />
                ЕДИНЫЙ ПОИСК
              </div>
              <h2 id="global-search-title" className="text-lg font-semibold sm:text-xl">
                Что нужно найти?
              </h2>
              <p className="mt-1 text-sm text-muted">Ищите информацию, не покидая текущую страницу</p>
            </div>
            <button
              type="button"
              onClick={onClose}
              aria-label="Закрыть поиск"
              className="grid size-9 shrink-0 cursor-pointer place-items-center rounded-control text-muted hover:bg-surface-2 hover:text-text"
            >
              <X className="size-5" aria-hidden="true" />
            </button>
          </div>

          <div className="mt-4 flex h-12 items-center gap-3 rounded-control border border-primary/40 bg-surface px-3 focus-within:border-primary focus-within:ring-2 focus-within:ring-primary/15">
            <Search className="size-5 shrink-0 text-primary" aria-hidden="true" />
            <input
              id="global-search-input"
              ref={inputRef}
              value={query}
              type="text"
              autoComplete="off"
              aria-label="Введите поисковый запрос"
              placeholder="Например: TIG 12Х18Н10Т 8 мм"
              onChange={(event) => { setQuery(event.target.value); setActiveIndex(0) }}
              onKeyDown={onInputKeyDown}
              className="min-w-0 flex-1 bg-transparent text-base text-text outline-none placeholder:text-muted focus:outline-none"
            />
            {query && (
              <button
                type="button"
                aria-label="Очистить запрос"
                onClick={() => { setQuery(''); setActiveIndex(0); inputRef.current?.focus() }}
                className="grid size-8 shrink-0 cursor-pointer place-items-center rounded-control text-muted hover:bg-surface-2 hover:text-text"
              >
                <X className="size-4" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>

        <div className="max-h-[55vh] min-h-44 overflow-y-auto px-4 py-4 sm:px-6">
          {!trimmedQuery && (
            <>
              <h3 className="mb-3 text-xs font-semibold uppercase tracking-wide text-muted">Быстрые переходы</h3>
              <div className="grid gap-2 sm:grid-cols-2">
                {QUICK_LINKS.map(({ label, caption, path, icon: Icon }) => (
                  <button
                    key={path}
                    type="button"
                    onClick={() => goTo(path)}
                    className="group flex cursor-pointer items-center gap-3 rounded-control border border-border bg-surface p-3 text-left transition-colors hover:border-primary/50 hover:bg-primary-soft"
                  >
                    <span className="grid size-10 shrink-0 place-items-center rounded-control bg-primary-soft text-primary">
                      <Icon className="size-5" aria-hidden="true" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-sm font-semibold text-text">{label}</span>
                      <span className="block truncate text-xs text-muted">{caption}</span>
                    </span>
                    <ArrowUpRight className="size-4 shrink-0 text-muted group-hover:text-primary" aria-hidden="true" />
                  </button>
                ))}
              </div>
              <h3 className="mb-2 mt-5 text-xs font-semibold uppercase tracking-wide text-muted">Примеры запросов</h3>
              <div className="flex flex-wrap gap-2">
                {EXAMPLES.map((example) => (
                  <button
                    key={example}
                    type="button"
                    onClick={() => { setQuery(example); setActiveIndex(0); inputRef.current?.focus() }}
                    className="cursor-pointer rounded-full border border-border bg-surface-2 px-3 py-1.5 text-sm text-text transition-colors hover:border-primary/50 hover:bg-primary-soft"
                  >
                    {example}
                  </button>
                ))}
              </div>
            </>
          )}

          {trimmedQuery && !canSearch && (
            <p className="py-10 text-center text-sm text-muted">Введите хотя бы два символа для поиска.</p>
          )}

          {canSearch && searching && (
            <div role="status" className="flex items-center justify-center gap-2 py-10 text-sm text-muted">
              <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
              Ищем технологические карты…
            </div>
          )}

          {canSearch && !searching && cards.isError && (
            <div role="alert" className="rounded-control border border-danger/30 bg-danger-soft p-4 text-sm text-danger">
              Не удалось загрузить результаты.
              <button type="button" className="ml-2 cursor-pointer font-semibold underline" onClick={() => void cards.refetch()}>
                Повторить
              </button>
            </div>
          )}

          {canSearch && !searching && !cards.isError && (
            <GlobalSearchResults
              items={results}
              total={cards.data?.length ?? 0}
              activeIndex={activeIndex}
              onHover={setActiveIndex}
              onSelect={(id) => goTo(`${paths.cards}/${id}`)}
            />
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border bg-surface-2/40 px-4 py-3 text-xs text-muted sm:px-6">
          <span>Сейчас подключён поиск по технологическим картам</span>
          <span className="hidden items-center gap-2 sm:flex">
            <kbd className="rounded-tag border border-border px-1.5 py-0.5">↑↓</kbd> выбор
            <kbd className="rounded-tag border border-border px-1.5 py-0.5">Enter</kbd> открыть
            <kbd className="rounded-tag border border-border px-1.5 py-0.5">Esc</kbd> закрыть
          </span>
        </div>
      </div>
    </div>
  )
}
