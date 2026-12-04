import { ChevronRight, FileText, Flame, Layers3 } from 'lucide-react'

// Тип одной подсказки. Идентификатор относится к записи справочника,
// а не к тексту, который пользователь ввёл в поисковую строку.
// Так после выбора можно установить точный фильтр по ID.
export type SearchSuggestion = {
  kind: 'material' | 'method' | 'part'
  id: string
  label: string
}

type SearchSuggestionsProps = {
  suggestions: SearchSuggestion[]
  onSelect: (suggestion: SearchSuggestion) => void
}

// Только отображение подсказок и реакция на выбор.
// Компонент НЕ ищет записи, НЕ делает запросы к API и НЕ меняет фильтры:
// всю эту логику пока оставляем в CardsPage.
//
// Панель позиционируется относительно родительского блока с className="relative".
// Цвета берутся из токенов Tailwind, которые автоматически переключаются
// при смене светлой/тёмной темы нашего портала.
export function SearchSuggestions({ suggestions, onSelect }: SearchSuggestionsProps) {
  if (suggestions.length === 0) return null

  return (
    <div
      id="welding-card-search-suggestions"
      role="listbox"
      aria-label="Подсказки для поиска"
      className="absolute inset-x-0 top-full z-30 mt-2 max-h-80 overflow-y-auto rounded-card border border-border bg-surface text-text shadow-card"
    >
      {/* Заголовок остаётся частью панели и визуально отделяет её от инпута. */}
      <div
        role="presentation"
        className="flex items-center justify-between border-b border-border bg-surface-2/50 px-4 py-2.5"
      >
        <span className="text-xs font-semibold text-muted">Подходящие варианты</span>
        <span className="text-xs text-muted">{suggestions.length}</span>
      </div>

      <div className="p-1.5">
        {suggestions.map((suggestion) => {
          // Иконку и подпись определяем только по типу записи из справочника.
          const Icon = suggestion.kind === 'material'
            ? Layers3
            : suggestion.kind === 'method'
              ? Flame
              : FileText

          const typeLabel = suggestion.kind === 'material'
            ? 'Материал'
            : suggestion.kind === 'method'
              ? 'Способ сварки'
              : 'Деталь'

          return (
            <button
              key={`${suggestion.kind}-${suggestion.id}`}
              type="button"
              role="option"
              aria-selected={false}
              onClick={() => onSelect(suggestion)}
              className="group flex w-full cursor-pointer items-center gap-3 rounded-control px-3 py-2.5 text-left transition-colors duration-150 hover:bg-primary-soft focus-visible:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary"
            >
              <span className="flex size-9 shrink-0 items-center justify-center rounded-control bg-primary-soft text-primary">
                <Icon className="size-4" aria-hidden="true" />
              </span>

              <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="break-words text-sm font-medium text-text">
                  {suggestion.label}
                </span>
                <span className="text-xs text-muted">{typeLabel}</span>
              </span>

              {/* Декоративная стрелка появляется при наведении или фокусе. */}
              <ChevronRight
                className="size-4 shrink-0 text-primary opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
                aria-hidden="true"
              />
            </button>
          )
        })}
      </div>
    </div>
  )
}
