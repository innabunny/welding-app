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

export interface QuickPassRow { no: number; details: string[] }

/** Строки фактического режима представительной карты, без вычисления нового режима.
 * В API общего режима параметры имеют префикс прохода, в ответе о корне
 * номер первого прохода задан отдельной строкой. Не предполагаем, что это №1.
 */
export function quickPassRows(example: SearchExample, goal: ModeQuery['goal']): QuickPassRow[] {
  if (goal && goal !== 'root') return []
  const rows = new Map<number, string[]>()
  let firstNo: number | undefined
  for (const line of example.details) {
    const root = line.match(/^Проход №(\d+)\s*\(/u)
    if (root) { firstNo = Number(root[1]); continue }
    const match = line.match(/^проход\s+(\d+):\s*(.+)$/iu)
    const no = match ? Number(match[1]) : firstNo
    const detail = match ? match[2] : line
    if (no === undefined || !detail) continue
    if (goal === 'root' && firstNo !== undefined && no !== firstNo) continue
    const values = rows.get(no) ?? []
    if (!values.includes(detail)) values.push(detail)
    rows.set(no, values)
  }
  return [...rows].sort(([a], [b]) => a - b).map(([no, details]) => {
    // В API присадка иногда дублируется отдельными полями имени и диаметра.
    const filler = details.find((detail) => /^присадка(?:\s|$)/iu.test(detail))
    return { no, details: details.filter((detail) => !filler || detail === filler ||
      (!/^Присадка:/iu.test(detail) && !(/, диаметр\s/iu.test(filler) && /^Диаметр присадки:/iu.test(detail)))) }
  })
}

/** Контекст источника: обе стороны, а не только совпавшая толщина. */
export function exampleConditions(example: SearchExample): string[] {
  const sides = (example.context ?? []).filter((line) => /^(Материал [12]|Толщины сторон):/u.test(line))
  const other = example.description.split(';').slice(2).map((text) => text.trim().replace(/\.$/u, ''))
    .filter((text) => text && !/не указан(?:о|а)?$/u.test(text))
  return [...(sides.length ? sides : [`${example.source.thickness} мм`]), ...other]
}

/** Сравнение отдельно от цельного режима и только при нескольких наблюдениях. */
export function comparisonPassRows(passes: ReadonlyArray<{
  no: number
  parameters: ReadonlyArray<{ label: string; range: string; samples: number; kind?: 'bounds' | 'observed' }>
}> = []): QuickPassRow[] {
  return passes.map(({ no, parameters }) => ({
    no,
    details: parameters.filter(({ samples }) => samples > 1).map(({ label, range, samples, kind }) =>
      `${label}: ${range} (${kind === 'observed' ? 'мин–макс' : 'медианные границы'}, карт: ${samples})`),
  })).filter(({ details }) => details.length > 0)
}
