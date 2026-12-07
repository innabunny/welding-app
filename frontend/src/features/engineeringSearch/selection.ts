import type { EngineeringExploreAnswer, EngineeringAnswer, EngineeringSource } from '@/shared/api/weldingCards'
import { exampleCards, groupCards, uniqueCards, comparisonPassRows, type QuickPassRow } from '../globalSearch/compactAnswer.ts'

export interface TechnologyOption {
  source: EngineeringSource
  sources: EngineeringSource[]
  context: string
  comparableCount: number
  comparison: QuickPassRow[]
}

/** Каждый вариант сохраняет собственную группу и цельный исходный режим. */
export function technologyOptions(exploration?: EngineeringExploreAnswer, nearby?: EngineeringAnswer): TechnologyOption[] {
  if (exploration?.found) return exploration.examples.map((example) => ({
    source: example.source,
    sources: exampleCards(example),
    context: example.description.split(';').slice(2).map((text) => text.trim()).join(' · ').replace(/\.$/u, ''),
    comparableCount: example.comparableCount,
    comparison: comparisonPassRows(example.orientations),
  }))
  if (!nearby?.found || !nearby.source) return []
  // Резервный API не возвращает группы геометрии: не объединяем карты.
  return uniqueCards([nearby.source, ...nearby.sources]).map((source) => ({
    source, sources: [source],
    context: `${source.thickness} мм${source.equipment ? ` · ${source.equipment}` : ''}`,
    comparableCount: 1,
    comparison: [],
  }))
}

export function methodOptions(options: TechnologyOption[]) {
  return groupCards(options.map(({ source }) => source)).map(({ method }) => ({
    method, options: options.filter(({ source }) => source.method === method),
  }))
}

export function selectOption(options: TechnologyOption[], selectedId: number | null): TechnologyOption | undefined {
  const chosen = options.find(({ source }) => source.id === selectedId)
  if (chosen) return chosen
  // Первым показываем выпущенный источник; при равных условиях — группу
  // с большим числом сопоставимых карт. Это порядок просмотра, не оценка качества.
  return [...options].sort((a, b) => Number(b.source.isReleased) - Number(a.source.isReleased)
    || b.comparableCount - a.comparableCount)[0]
}
