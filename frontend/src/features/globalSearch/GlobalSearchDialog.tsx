import { useQuery } from '@tanstack/react-query'
import {
  Activity,
  ArrowUpRight,
  FileText,
  Gauge,
  History,
  Trash2,
  Layers3,
  LoaderCircle,
  Search,
  Sparkles,
  X,
  type LucideIcon,
} from 'lucide-react'
import { useEffect, useRef, useState, type KeyboardEvent as ReactKeyboardEvent } from 'react'
import { useNavigate } from 'react-router'
import { fetchEngineeringAnalysis, fetchEngineeringExploration, fetchMaterialSuggestions, fetchWeldingCards } from '@/shared/api/weldingCards'
import { fetchParts } from '@/shared/api/technology'
import { fetchWeldList } from '@/shared/api/welding'
import { paths } from '@/layouts/navigation'
import { useSession } from '@/shared/api/session'
import { GlobalSearchResults, type GlobalSearchGroup } from './GlobalSearchResults'
import { prepareGlobalSearchQuery } from './query'
import { getEngineeringQueryIssue, parseModeQuery, suggestProcessTerm } from './modeQuery'
import { GlobalSearchModePreview } from './GlobalSearchModePreview'
import { GlobalSearchExploration } from './GlobalSearchExploration'
import { addSearchQuery, deleteSearchQuery, readSearchHistory, writeSearchHistory, readSearchDraft, writeSearchDraft } from './history'


const EXAMPLES = ['Подбери режим TIG для 12Х18Н10Т толщиной 8 мм', 'РИН', '12Х18Н10Т']
const MAX_PREVIEW = 5

interface Props { onClose: () => void }

/**
 * Окно поиска доступно с любого экрана. Данные берём из имеющегося API
 * техкарт, деталей и сварных швов. Нейросетевого поиска здесь пока НЕТ.
 */
export function GlobalSearchDialog({ onClose }: Props) {
  const navigate = useNavigate()
  const userId = useSession((state) => state.user?.id ?? null)
  const inputRef = useRef<HTMLInputElement>(null)
  const dialogRef = useRef<HTMLDivElement>(null)
  const [query, setQuery] = useState(() => readSearchDraft(userId))
  const [debouncedQuery, setDebouncedQuery] = useState('')
  const [activeIndex, setActiveIndex] = useState(0)
  const [history, setHistory] = useState<string[]>(() => readSearchHistory(userId))
  const [historyOpen, setHistoryOpen] = useState(false)
  const trimmedQuery = query.trim()
  const canSearch = trimmedQuery.length >= 2
  const historyRef = useRef(history)
  // При удалении записи она не должна сразу восстановиться из текущего поля.
  const suppressHistorySave = useRef(false)

  function updateHistory(next: string[]) {
    historyRef.current = next
    setHistory(next)
    writeSearchHistory(userId, next)
  }

  function updateQuery(value: string) {
    suppressHistorySave.current = false
    writeSearchDraft(userId, value)
    setQuery(value)
    setActiveIndex(0)
    setHistoryOpen(false)
  }

  function reuseHistoryQuery(value: string) {
    updateHistory(addSearchQuery(historyRef.current, value))
    suppressHistorySave.current = true
    writeSearchDraft(userId, value)
    setQuery(value)
    setActiveIndex(0)
    setHistoryOpen(false)
    inputRef.current?.focus()
  }

  function removeHistoryQuery(value: string) {
    if (query.trim().toLocaleLowerCase('ru-RU') === value.toLocaleLowerCase('ru-RU')) {
      suppressHistorySave.current = true
    }
    updateHistory(deleteSearchQuery(historyRef.current, value))
  }

  function clearSearchHistory() {
    suppressHistorySave.current = true
    updateHistory([])
  }

  // При смене учётной записи не показываем историю предыдущего пользователя.
  useEffect(() => {
    const saved = readSearchHistory(userId)
    historyRef.current = saved
    setHistory(saved)
    setQuery(readSearchDraft(userId))
    setHistoryOpen(false)
    suppressHistorySave.current = true
  }, [userId])

  // Сохраняем осмысленный запрос после паузы в наборе, а не каждый символ.
  useEffect(() => {
    if (!userId || trimmedQuery.length < 2 || suppressHistorySave.current) return
    const timer = window.setTimeout(() => {
      if (suppressHistorySave.current) return
      const next = addSearchQuery(historyRef.current, trimmedQuery)
      // Не перезаписываем хранилище, если восстановили последний запрос.
      if (next.length === historyRef.current.length && next.every((item, index) => item === historyRef.current[index])) return
      updateHistory(next)
    }, 1000)
    return () => window.clearTimeout(timer)
  }, [trimmedQuery, userId])

  // Откладываем запрос к серверу на 300 мс, не задерживая ввод.
  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedQuery(trimmedQuery), 300)
    return () => window.clearTimeout(timer)
  }, [trimmedQuery])

  // Служебные слова не мешают поиску в существующих API.
  // Марки, числовые значения и номера при этом НЕ изменяем.
  const searchText = prepareGlobalSearchQuery(debouncedQuery)
  const modeQuery = parseModeQuery(trimmedQuery)
  const processCorrection = suggestProcessTerm(trimmedQuery)
  const stableModeQuery = parseModeQuery(debouncedQuery)
  const queryIssue = stableModeQuery ? getEngineeringQueryIssue(debouncedQuery) : null
  const modeReady = Boolean(stableModeQuery?.material) && !queryIssue
  const enabled = !modeQuery && searchText.length >= 2 && canSearch
  const exploration = useQuery({
    queryKey: ['global-search', 'engineering-explore', stableModeQuery],
    queryFn: () => fetchEngineeringExploration({
      goal: stableModeQuery?.goal ?? 'mode',
      material: stableModeQuery?.material ?? '',
      ...(stableModeQuery?.process ? { process: stableModeQuery.process } : {}),
      ...(stableModeQuery?.thickness ? { thickness: stableModeQuery.thickness } : {}),
      ...(stableModeQuery?.methodHint ? { methodHint: stableModeQuery.methodHint } : {}),
      ...(stableModeQuery?.weldingMode ? { weldingMode: stableModeQuery.weldingMode } : {}),
      ...(stableModeQuery?.grooveType ? { grooveType: stableModeQuery.grooveType } : {}),
      ...(stableModeQuery?.jointType ? { jointType: stableModeQuery.jointType } : {}),
      ...(stableModeQuery?.standard ? { standard: stableModeQuery.standard } : {}),
      ...(stableModeQuery?.legSize ? { legSize: stableModeQuery.legSize } : {}),
    }),
    enabled: modeReady
      && trimmedQuery === debouncedQuery && canSearch,
    staleTime: 15_000,
    retry: 1,
  })

  // Сохраняем прежний поиск аналогов, только если точный общий запрос
  // не нашёл данных и при переходе к старому API не потеряются фильтры.
  const useNearbyFallback = Boolean(!queryIssue && exploration.data?.found === false && exploration.data.materialRecognized
    && stableModeQuery?.process && stableModeQuery.thickness && !stableModeQuery.goal
    && !stableModeQuery.grooveType && !stableModeQuery.jointType && !stableModeQuery.standard && !stableModeQuery.legSize)
  const mode = useQuery({
    queryKey: ['global-search', 'mode-preview', stableModeQuery],
    queryFn: () => fetchEngineeringAnalysis({
      process: stableModeQuery?.process ?? '',
      material: stableModeQuery?.material ?? '',
      thickness: stableModeQuery?.thickness ?? '',
      ...(stableModeQuery?.methodHint ? { methodHint: stableModeQuery.methodHint } : {}),
      ...(stableModeQuery?.weldingMode ? { weldingMode: stableModeQuery.weldingMode } : {}),
    }),
    enabled: useNearbyFallback && trimmedQuery === debouncedQuery && canSearch,
    staleTime: 15_000,
    retry: 1,
  })

  const cards = useQuery({
    queryKey: ['global-search', 'cards', searchText],
    queryFn: () => fetchWeldingCards({ search: searchText }),
    enabled,
    staleTime: 15_000,
    retry: 1,
  })
  const parts = useQuery({
    queryKey: ['global-search', 'parts', searchText],
    queryFn: () => fetchParts({ search: searchText }),
    enabled,
    staleTime: 15_000,
    retry: 1,
  })
  const welds = useQuery({
    queryKey: ['global-search', 'welds', searchText],
    queryFn: () => fetchWeldList({ search: searchText }),
    enabled,
    staleTime: 15_000,
    retry: 1,
  })

  // Каждая категория строится из фактических ответов API — никаких
  // имитаций результатов. Открываем существующие страницы портала.
  const groups: GlobalSearchGroup[] = [
    {
      key: 'cards', label: 'Технологические карты', total: cards.data?.length ?? 0,
      items: (cards.data ?? []).slice(0, MAX_PREVIEW).map((card) => ({
        key: `card:${card.id}`,
        path: `${paths.cards}/${card.id}`,
        title: `${card.cardNo || `Карта № ${card.id}`} · ред. ${card.revision}`,
        subtitle: `${card.material1Marka || 'Материал не указан'} · ${card.seamThickness1 ? `${card.seamThickness1} мм` : 'толщина не указана'} · ${card.methodName || 'способ не указан'}`,
        details: `${card.partNumber} · ${card.equipmentName || 'оборудование не указано'}`,
      })),
    },
    {
      key: 'parts', label: 'Детали', total: parts.data?.length ?? 0,
      items: (parts.data ?? []).slice(0, MAX_PREVIEW).map((part) => ({
        key: `part:${part.id}`,
        path: `${paths.parts}?search=${encodeURIComponent(searchText)}`, // Открываем список деталей с поиском.
        title: `${part.number} · ${part.name}`,
        subtitle: `Швов: ${part.seamsCount} · операций: ${part.operationsCount}`,
      })),
    },
    {
      key: 'welds', label: 'Сварные швы', total: welds.data?.length ?? 0,
      items: (welds.data ?? []).slice(0, MAX_PREVIEW).map((weld) => ({
        key: `weld:${weld.id}`,
        path: `${paths.welds}/${weld.id}`,
        title: `${weld.partNumber} · шов ${weld.seamNumber}`,
        subtitle: `Изделие № ${weld.serialNo} · ${weld.seamThickness1 ?? weld.seamThickness2 ?? '—'} мм`,
        details: `Статус: ${{
          in_work: 'В работе', done: 'Сварен', accepted: 'Принят', rejected: 'Забракован',
        }[weld.status]}`,
      })),
    },
  ]
  const results = groups.flatMap((group) => group.items)
  // Если ввод изменился, старый список не показываем как результат нового запроса.
  const searching = canSearch && (
    trimmedQuery !== debouncedQuery || (modeQuery ? (modeReady && (exploration.isPending || (useNearbyFallback && mode.isPending))) : (cards.isPending || parts.isPending || welds.isPending))
  )
  const hasError = cards.isError || parts.isError || welds.isError
  // Для обычного поиска предлагаем исправление ОДНОЙ технической марки,
  // только когда ни один источник не нашёл совпадений.
  const materialSuggestions = useQuery({
    queryKey: ['global-search', 'material-suggestions', searchText],
    queryFn: () => fetchMaterialSuggestions(searchText),
    enabled: canSearch && !modeQuery && !searching && !hasError
      && results.length === 0 && searchText.length >= 4
      && !/\s/u.test(searchText) && trimmedQuery === debouncedQuery,
    staleTime: 30_000,
    retry: 1,
  })

  function selectSuggestedMaterial(suggestion: string) {
    if (!modeQuery?.material) return
    // Приводим только типографские дефисы; сам пользователь подтверждает
    // замену, после клика заново запускается обычный пайплайн поиска.
    const normalized = query.replace(/[‐‑‒–—−]/gu, '-')
    const escaped = modeQuery.material.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
    updateQuery(normalized.replace(new RegExp(escaped, 'iu'), suggestion))
    inputRef.current?.focus()
  }

  useEffect(() => {
    const oldOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    inputRef.current?.focus()
    return () => { document.body.style.overflow = oldOverflow }
  }, [])

  function goTo(path: string) {
    if (userId && trimmedQuery.length >= 2) {
      updateHistory(addSearchQuery(historyRef.current, trimmedQuery))
    }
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
    if (modeQuery || !results.length || searching) return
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
        goTo(selected.path)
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
        className="h-fit w-full max-w-[860px] overflow-hidden rounded-card border border-border bg-surface text-text shadow-[0_24px_90px_rgba(0,0,0,0.24)]"
      >
        <div className="border-b border-border bg-surface-2/50 px-4 pb-4 pt-4 sm:px-6 sm:pt-5">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0">
              <div className="mb-1 flex items-center gap-2 text-sm font-semibold tracking-wide text-primary">
                <Sparkles className="size-4" aria-hidden="true" />
                ЕДИНЫЙ ПОИСК
              </div>
              <h2 id="global-search-title" className="text-lg font-semibold sm:text-xl">
                Что нужно найти?
              </h2>
              <p className="mt-1 text-base text-muted">Ищите информацию, не покидая текущую страницу</p>
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <button
                type="button"
                aria-expanded={historyOpen}
                aria-controls="global-search-history"
                onClick={() => setHistoryOpen((open) => !open)}
                className={`flex h-9 cursor-pointer items-center gap-1.5 rounded-control border px-2.5 text-sm transition-colors ${historyOpen ? 'border-primary/50 bg-primary-soft text-primary' : 'border-border text-muted hover:bg-surface-2 hover:text-text'}`}
              >
                <History className="size-4" aria-hidden="true" />
                История
                {history.length > 0 && <span className="tabular-nums">{history.length}</span>}
              </button>
              <button
              type="button"
              onClick={onClose}
              aria-label="Закрыть поиск"
              className="grid size-9 shrink-0 cursor-pointer place-items-center rounded-control text-muted hover:bg-surface-2 hover:text-text"
            >
              <X className="size-5" aria-hidden="true" />
              </button>
            </div>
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
              onChange={(event) => updateQuery(event.target.value)}
              onKeyDown={onInputKeyDown}
              className="min-w-0 flex-1 bg-transparent text-base text-text outline-none placeholder:text-muted focus:outline-none"
            />
            {query && (
              <button
                type="button"
                aria-label="Очистить запрос"
                onClick={() => { updateQuery(''); inputRef.current?.focus() }}
                className="grid size-8 shrink-0 cursor-pointer place-items-center rounded-control text-muted hover:bg-surface-2 hover:text-text"
              >
                <X className="size-4" aria-hidden="true" />
              </button>
            )}
          </div>
        </div>

        <div className="max-h-[55vh] min-h-24 overflow-y-auto px-4 py-4 sm:px-6">
          {historyOpen ? (
            <section id="global-search-history" aria-label="История поиска">
              <div className="mb-3 flex items-center justify-between gap-3">
                <h3 className="text-base font-semibold text-text">Недавние запросы</h3>
                {history.length > 0 && (
                  <button type="button" onClick={clearSearchHistory}
                    className="cursor-pointer text-sm text-muted underline-offset-2 hover:text-danger hover:underline">
                    Очистить историю
                  </button>
                )}
              </div>
              {history.length === 0 ? (
                <p className="py-6 text-center text-sm text-muted">История пока пуста.</p>
              ) : (
                <ul className="space-y-1">
                  {history.map((item) => (
                    <li key={item} className="flex items-center gap-2 rounded-control hover:bg-surface-2">
                      <button type="button" onClick={() => reuseHistoryQuery(item)}
                        title={item}
                        className="flex min-w-0 flex-1 cursor-pointer items-center gap-2 rounded-control px-2 py-2 text-left text-sm text-text focus-visible:outline-2 focus-visible:outline-primary">
                        <History className="size-4 shrink-0 text-muted" aria-hidden="true" />
                        <span className="truncate">{item}</span>
                      </button>
                      <button type="button" onClick={() => removeHistoryQuery(item)}
                        aria-label={`Удалить запрос из истории: ${item}`}
                        className="grid size-9 shrink-0 cursor-pointer place-items-center rounded-control text-muted hover:bg-danger-soft hover:text-danger focus-visible:outline-2 focus-visible:outline-primary">
                        <Trash2 className="size-4" aria-hidden="true" />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          ) : (
          <>
          {!trimmedQuery && (
            <>
          
              <h3 className="mb-2 mt-2 text-sm font-semibold uppercase tracking-wide text-muted">Примеры запросов</h3>
              <div className="flex flex-wrap gap-2">
                {EXAMPLES.map((example) => (
                  <button
                    key={example}
                    type="button"
                    onClick={() => { updateQuery(example); inputRef.current?.focus() }}
                    className="cursor-pointer rounded-full border border-border bg-surface-2 px-3 py-1.5 text-base text-text transition-colors hover:border-primary/50 hover:bg-primary-soft"
                  >
                    {example}
                  </button>
                ))}
              </div>
            </>
          )}

          {trimmedQuery && !canSearch && (
            <p className="py-10 text-center text-base text-muted">Введите хотя бы два символа для поиска.</p>
          )}

          {canSearch && searching && (
            <div role="status" className="flex items-center justify-center gap-2 py-10 text-base text-muted">
              <LoaderCircle className="size-5 animate-spin" aria-hidden="true" />
              {modeQuery ? 'Анализируем технологические карты…' : 'Ищем карты, детали и сварные швы…'}
            </div>
          )}

          {canSearch && modeQuery && !searching && (
            <div className="space-y-3">
              {modeQuery.processAssumed && (
                <p className="rounded-control border border-border bg-surface-2/60 p-3 text-sm text-muted">
                  По слову «неплавящимся» предварительно определили TIG.
                  Если речь о плазменной сварке, уточните способ в запросе.
                </p>
              )}
              {queryIssue ? (
                <p className="rounded-control border border-border bg-surface-2/50 p-4 text-base text-text">{queryIssue}</p>
              ) : !useNearbyFallback ? (
                <GlobalSearchExploration
                  query={modeQuery}
                  data={exploration.data}
                  isLoading={exploration.isPending && modeReady}
                  isError={exploration.isError}
                  onOpenCard={goTo}
                  onSelectMaterial={selectSuggestedMaterial}
                />
              ) : (
                <GlobalSearchModePreview
                  query={modeQuery}
                  data={mode.data}
                  isLoading={mode.isPending && modeReady}
                  isError={mode.isError}
                  onOpenCard={goTo}
                  onSelectMaterial={selectSuggestedMaterial}
                />
              )}
            </div>
          )}

          {canSearch && !modeQuery && !searching && hasError && (
            <div role="alert" className="mb-3 rounded-control border border-danger/30 bg-danger-soft p-4 text-sm text-danger">
              Не удалось загрузить результаты из {cards.isError && parts.isError && welds.isError ? 'всех источников' : 'части источников'}.
              <button
                type="button"
                className="ml-2 cursor-pointer font-semibold underline"
                onClick={() => {
                  if (cards.isError) void cards.refetch()
                  if (parts.isError) void parts.refetch()
                  if (welds.isError) void welds.refetch()
                }}
              >
                Повторить
              </button>
            </div>
          )}

          {canSearch && !modeQuery && !searching && (!hasError || results.length > 0) && (
            <>
              <GlobalSearchResults
                groups={groups}
                activeIndex={activeIndex}
                onHover={setActiveIndex}
                onSelect={goTo}
              />
              {Boolean(materialSuggestions.data?.length) && (
                <div className="mt-3 flex flex-wrap items-center gap-2 rounded-control border border-border p-3 text-sm text-muted">
                  <span>Возможно, вы имели в виду:</span>
                  {materialSuggestions.data?.map((mark) => (
                    <button type="button" key={mark}
                      onClick={() => { updateQuery(mark); inputRef.current?.focus() }}
                      className="cursor-pointer rounded-control border border-primary/40 px-3 py-1.5 text-primary hover:bg-primary-soft">
                      {mark}
                    </button>
                  ))}
                </div>
              )}
            </>
          )}
          {canSearch && !searching && processCorrection && (
            <div className="mt-3 flex flex-wrap items-center gap-2 rounded-control border border-border p-3 text-sm text-muted">
              Возможно, опечатка в названии способа:
              <button type="button"
                className="cursor-pointer rounded-control border border-primary/40 px-3 py-1.5 text-primary hover:bg-primary-soft"
                onClick={() => {
                  updateQuery(query.replace(processCorrection.original, processCorrection.correction))
                  inputRef.current?.focus()
                }}
              >
                {processCorrection.correction}
              </button>
            </div>
          )}
          </>
          )}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border bg-surface-2/40 px-4 py-3 text-sm text-muted sm:px-6">
          <span>Ищем в картах, деталях и сварных швах · нормативка пока не подключена</span>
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
