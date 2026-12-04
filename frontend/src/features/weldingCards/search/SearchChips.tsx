import { X } from 'lucide-react'
import type { Material } from '@/shared/types/materials'
import type { WeldingMethod } from '@/shared/types/methods'
import type { Part } from '@/shared/types/technology'

// Информационные чипы отражают то, что парсер распознал в строке поиска.
// Они не являются самостоятельными фильтрами и поэтому не имеют крестика.
type RecognizedParams = {
  material?: string
  thickness?: string
}

type SearchChipsProps = {
  selectedMaterial: Material | undefined
  selectedMethod: WeldingMethod | undefined
  selectedPart: Part | undefined
  recognized: RecognizedParams
  onClearMaterial: () => void
  onClearMethod: () => void
  onClearPart: () => void
}

// Общий вид ЧИПОВ ВЫБРАННЫХ фильтров: весь чип — кнопка удаления.
// Используем цвета портала, поэтому светлая и тёмная темы работают без dark:.
const selectedChipClass = `
  group inline-flex max-w-full cursor-pointer items-center gap-2
  rounded-full border border-primary/25 bg-primary-soft
  px-3 py-1.5 text-sm text-text transition-colors duration-150
  hover:border-primary/50 hover:bg-surface-2
  focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary
`

// В отличие от выбранных фильтров, распознанные параметры только поясняют
// пользователю, как была интерпретирована его поисковая строка.
const recognizedChipClass = `
  inline-flex max-w-full items-center gap-2 rounded-full
  border border-border bg-surface-2 px-3 py-1.5 text-sm text-text
`

// Только визуальный компонент: не содержит состояния поиска.
// CardsPage передаёт значения и готовые обработчики очистки через props.
export function SearchChips({
  selectedMaterial,
  selectedMethod,
  selectedPart,
  recognized,
  onClearMaterial,
  onClearMethod,
  onClearPart,
}: SearchChipsProps) {
  const hasSelected = Boolean(selectedMaterial || selectedMethod || selectedPart)
  const hasRecognized = Boolean(recognized.material || recognized.thickness)

  if (!hasSelected && !hasRecognized) return null

  return (
    <>
      {/* Выбранные подсказки или значения фильтров можно удалить по одному. */}
      {hasSelected && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1 text-xs font-medium text-muted">Выбрано:</span>

          {selectedMaterial && (
            <button
              type="button"
              onClick={onClearMaterial}
              className={selectedChipClass}
              aria-label={`Убрать материал ${selectedMaterial.marka}`}
            >
              <span className="shrink-0 text-xs text-muted">Материал</span>
              <span className="min-w-0 break-words font-medium">{selectedMaterial.marka}</span>
              <X
                className="size-3.5 shrink-0 text-muted transition-colors group-hover:text-danger"
                aria-hidden="true"
              />
            </button>
          )}

          {selectedMethod && (
            <button
              type="button"
              onClick={onClearMethod}
              className={selectedChipClass}
              aria-label={`Убрать способ ${selectedMethod.name}`}
            >
              <span className="shrink-0 text-xs text-muted">Способ</span>
              <span className="min-w-0 break-words font-medium">{selectedMethod.name}</span>
              <X
                className="size-3.5 shrink-0 text-muted transition-colors group-hover:text-danger"
                aria-hidden="true"
              />
            </button>
          )}

          {selectedPart && (
            <button
              type="button"
              onClick={onClearPart}
              className={selectedChipClass}
              aria-label={`Убрать деталь ${selectedPart.number}`}
            >
              <span className="shrink-0 text-xs text-muted">Деталь</span>
              <span className="min-w-0 break-words font-medium">{selectedPart.number}</span>
              <X
                className="size-3.5 shrink-0 text-muted transition-colors group-hover:text-danger"
                aria-hidden="true"
              />
            </button>
          )}
        </div>
      )}

      {/* Распознанное автоматически можно изменить только через строку поиска. */}
      {hasRecognized && (
        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1 text-xs font-medium text-muted">Распознано:</span>

          {recognized.material && (
            <span className={recognizedChipClass}>
              <span className="shrink-0 text-xs text-muted">Материал</span>
              <span className="min-w-0 break-words font-medium">{recognized.material}</span>
            </span>
          )}

          {recognized.thickness && (
            <span className={recognizedChipClass}>
              <span className="shrink-0 text-xs text-muted">Толщина</span>
              <span className="min-w-0 break-words font-medium">{recognized.thickness}</span>
            </span>
          )}
        </div>
      )}
    </>
  )
}
