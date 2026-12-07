import type { EngineeringExploreAnswer, EngineeringSource } from '@/shared/api/weldingCards'
import type { ModeQuery } from './modeQuery'

export type SearchExample = EngineeringExploreAnswer['examples'][number]

/** Не объединяем параметры разных групп. Общий список — только навигация. */
export function uniqueCards(cards: EngineeringSource[]): EngineeringSource[] {
  return [...new Map(cards.map((card) => [card.id, card])).values()]
}

export function groupCards(cards: EngineeringSource[]) {
  const groups = new Map<string, EngineeringSource[]>()
  for (const card of uniqueCards(cards)) {
    const group = groups.get(card.method) ?? []
    group.push(card)
    groups.set(card.method, group)
  }
  return [...groups].map(([method, cards]) => ({ method, cards }))
}

export function exampleCards(example: SearchExample): EngineeringSource[] {
  return uniqueCards([example.source, ...(example.sources ?? [])])
}

/** Только сведения, отвечающие на вопрос, без повторного вывода всех режимов. */
export function shortDetails(example: SearchExample, goal: ModeQuery['goal']): string[] {
  switch (goal) {
    case 'passes': return [`Количество проходов: ${example.passCount}`]
    case 'process': return [...new Set(example.details.filter((line) => /^проход \d+: присадка/iu.test(line)))]
    case 'wire_diameter':
    case 'groove':
    case 'speed': return [...new Set(example.details)]
    // Полный режим и первый проход смотрим в исходной карте.
    default: return []
  }
}

/** В быстром поиске сохраняем лишь существенные непроверенные условия. */
export function conditionNotes(query: ModeQuery, sampleLimited = false): string[] {
  const notes: string[] = []
  if (query.standard) notes.push(`Соответствие ${query.standard} не проверено.`)
  if (query.legSize) notes.push(`Катет ${query.legSize} не проверен.`)
  if (query.goal === 'root') notes.push('Назначение первого прохода в картах не указано.')
  if (sampleLimited) notes.push('Показана часть найденных карт. Уточните запрос.')
  return notes
}
