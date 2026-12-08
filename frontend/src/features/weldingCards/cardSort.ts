import type { WeldingCardListItem } from '../../shared/types/weldingCards'

export type CardSortKey = 'cardNo' | 'partNumber' | 'operationNumber' | 'seamNumber'
  | 'thickness' | 'materials' | 'methodName' | 'equipmentName' | 'passesCount'
  | 'isReleased' | 'authorName' | 'createdAt'

export interface CardSort {
  key: CardSortKey
  direction: 'asc' | 'desc'
}

const collator = new Intl.Collator('ru', { numeric: true, sensitivity: 'base' })
type SortValue = string | number

function valueOf(card: WeldingCardListItem, key: CardSortKey): SortValue[] {
  switch (key) {
    case 'thickness':
      // Для разнотолщинного соединения сначала сравниваем большую толщину.
      return [card.seamThickness1, card.seamThickness2]
        .filter((value): value is string => value !== null && value.trim() !== '')
        .map((value) => Number(value.replace(',', '.')))
        .filter(Number.isFinite)
        .sort((a, b) => b - a)
    case 'materials':
      return [card.material1Marka, card.material2Marka].filter(Boolean)
    case 'cardNo':
      return card.cardNo ? [card.cardNo, card.revision] : []
    case 'passesCount':
      return [card.passesCount]
    case 'isReleased':
      return [card.isArchived ? 2 : card.isReleased ? 0 : 1]
    case 'createdAt': {
      const timestamp = Date.parse(card.createdAt)
      return Number.isFinite(timestamp) ? [timestamp] : []
    }
    default: {
      const value = card[key].trim()
      return value ? [value] : []
    }
  }
}

export function nextCardSort(current: CardSort, key: CardSortKey): CardSort {
  return { key, direction: current.key === key && current.direction === 'asc' ? 'desc' : 'asc' }
}

export function sortCards(items: readonly WeldingCardListItem[], sort: CardSort): WeldingCardListItem[] {
  const direction = sort.direction === 'asc' ? 1 : -1
  return items.map((card) => ({ card, values: valueOf(card, sort.key) })).sort((a, b) => {
    // Неизвестные значения остаются в конце при обоих направлениях.
    if (!a.values.length || !b.values.length) return b.values.length - a.values.length
    for (let i = 0; i < Math.min(a.values.length, b.values.length); i++) {
      const x = a.values[i]
      const y = b.values[i]
      const diff = typeof x === 'number' && typeof y === 'number'
        ? x - y
        : collator.compare(String(x), String(y))
      if (diff) return diff * direction
    }
    return (a.values.length - b.values.length) * direction
  }).map(({ card }) => card)
}
