import type {
  CardRevisionHistoryItem,
  SimilarParams,
  SimilarResponse,
  WeldingCard,
  WeldingCardFilters,
  WeldingCardListItem,
  WeldingCardWrite,
} from '@/shared/types/weldingCards'
import { api } from './client'

export async function fetchWeldingCards(filters: WeldingCardFilters): Promise<WeldingCardListItem[]> {
  // параметры запроса бэк читает в snake_case — camelCase-парсер их не трогает
  const map: Record<keyof WeldingCardFilters, string> = {
    search: 'search',
    part: 'part',
    method: 'method',
    process: 'process',
    equipment: 'equipment',
    material: 'material',
    thicknessFrom: 'thickness_from',
    thicknessTo: 'thickness_to',
    released: 'released',
  }
  const params: Record<string, string> = {}
  for (const [key, name] of Object.entries(map) as [keyof WeldingCardFilters, string][]) {
    const value = filters[key]?.trim()
    if (value) params[name] = value
  }
  const { data } = await api.get<WeldingCardListItem[]>('/welding-cards/', { params })
  return data
}

export async function fetchWeldingCard(id: number): Promise<WeldingCard> {
  const { data } = await api.get<WeldingCard>(`/welding-cards/${id}/`)
  return data
}

export async function fetchCardRevisions(id: number): Promise<WeldingCardListItem[]> {
  const { data } = await api.get<WeldingCardListItem[]>(`/welding-cards/${id}/revisions/`)
  return data
}

export async function fetchCardRevisionHistory(id: number): Promise<CardRevisionHistoryItem[]> {
  const { data } = await api.get<CardRevisionHistoryItem[]>(`/welding-cards/${id}/revision-changes/`)
  return data
}

export async function createCardRevision(id: number): Promise<WeldingCard> {
  const { data } = await api.post<WeldingCard>(`/welding-cards/${id}/new-revision/`)
  return data
}

/** PUT, а не PATCH: проходы сервер пересобирает из присланного массива целиком */
export async function saveWeldingCard(id: number | null, body: WeldingCardWrite): Promise<WeldingCard> {
  const { data } =
    id === null
      ? await api.post<WeldingCard>('/welding-cards/', body)
      : await api.put<WeldingCard>(`/welding-cards/${id}/`, body)
  return data
}

export async function fetchSimilar({ method, material, thickness, tolerance }: SimilarParams): Promise<SimilarResponse> {
  const params: Record<string, string> = { method }
  if (material) params.material = String(material)
  if (thickness) params.thickness = thickness
  if (tolerance) params.tolerance = tolerance
  const { data } = await api.get<SimilarResponse>('/welding-cards/similar/', { params })
  return data
}

/** Только параметры по реальной карте из БД: не генерация чисел моделью. */
export interface ModePreviewPass {
  no: number
  currentMin: string | number | null
  currentMax: string | number | null
  voltageMin: string | number | null
  voltageMax: string | number | null
  speedMin: string | number | null
  speedMax: string | number | null
  wireSpeedMin: string | number | null
  wireSpeedMax: string | number | null
  gasFlowMin: string | number | null
  gasFlowMax: string | number | null
}

export interface ModePreviewSource {
  id: number
  cardNo: string
  revision: number
  isReleased: boolean
  methodName: string
  equipmentName: string
  material: string
  thickness: string
}

export interface ModePreviewCard extends ModePreviewSource {
  passes: ModePreviewPass[]
}

export interface ModePreviewResponse {
  count: number
  materialRecognized?: boolean
  suggestedMaterials?: string[]
  /** Все найденные карты: режимы разных карт никогда не смешиваются. */
  cards: ModePreviewCard[]
  /** Обратная совместимость со старой версией API. */
  source: ModePreviewSource | null
  passes: ModePreviewPass[]
}

export async function fetchModePreview(params: {
  process: string
  material: string
  thickness: string
}): Promise<ModePreviewResponse> {
  const { data } = await api.get<ModePreviewResponse>('/welding-cards/mode-preview/', { params })
  return data
}

/** Только подсказки для исправления опечатки; не меняет материал автоматически. */
export async function fetchMaterialSuggestions(fragment: string): Promise<string[]> {
  const { data } = await api.get<{ suggestions: string[] }>(
    '/welding-cards/material-suggestions/', { params: { fragment } },
  )
  return data.suggestions
}

/** Ответ аналитического поиска: цельный режим одной карты + проверяемая статистика. */
export interface EngineeringSource {
  id: number
  cardNo: string
  revision: number
  isReleased: boolean
  isDemo: boolean
  method: string
  equipment: string
  thickness: string
}

export interface EngineeringPass {
  no: number
  /** Точные параметры прохода выбранной карты. */
  details: string[]
  /** Медианы из сопоставимой группы; никогда не подменяют режим источника. */
  medians: Array<{ label: string; range: string; samples: number }>
}

export interface EngineeringAnswer {
  found: boolean
  materialRecognized: boolean
  suggestedMaterials: string[]
  summary: string
  matchKind: 'exact' | 'nearby' | 'none'
  totalCount: number
  basisCount: number
  releasedCount: number
  isDemo: boolean
  isDraftOnly: boolean
  sampleLimited?: boolean
  source: EngineeringSource | null
  sources: EngineeringSource[]
  facts: string[]
  statistics: string[]
  passes: EngineeringPass[]
  conclusion: string
}

export async function fetchEngineeringAnalysis(params: {
  process: string
  material: string
  thickness: string
  methodHint?: 'manual' | 'mechanized'
  weldingMode?: 'импульсный' | 'непрерывный'
}): Promise<EngineeringAnswer> {
  const { data } = await api.get<EngineeringAnswer>('/welding-cards/engineering-analysis/', {
    params: {
      process: params.process,
      material: params.material,
      thickness: params.thickness,
      ...(params.methodHint ? { method_hint: params.methodHint } : {}),
      ...(params.weldingMode ? { welding_mode: params.weldingMode } : {}),
    },
  })
  return data
}

/** Ответ на конкретный инженерный вопрос, даже без способа или толщины. */
export interface EngineeringExploreAnswer {
  found: boolean
  materialRecognized: boolean
  suggestedMaterials: string[]
  lead: string
  findings: string[]
  limitations: string[]
  sourcesCount: number
  sampleLimited?: boolean
  examples: Array<{
    source: EngineeringSource
    description: string
    details: string[]
    comparableCount: number
    passCount: number
    context?: string[]
    orientations?: Array<{ no: number; parameters: Array<{ label: string; value: string; range: string; samples: number; kind: 'bounds' | 'observed' }>; fillers: string[] }>
    sources?: EngineeringSource[]
  }>
}

export async function fetchEngineeringExploration(params: {
  goal: 'mode' | 'process' | 'root' | 'passes' | 'wire_diameter' | 'groove' | 'speed'
  material: string
  process?: string
  thickness?: string
  methodHint?: 'manual' | 'mechanized'
  weldingMode?: 'импульсный' | 'непрерывный'
  grooveType?: string
  jointType?: string
  standard?: string
  legSize?: string
}): Promise<EngineeringExploreAnswer> {
  const { data } = await api.get<EngineeringExploreAnswer>('/welding-cards/engineering-explore/', {
    params: {
      goal: params.goal,
      material: params.material,
      ...(params.process ? { process: params.process } : {}),
      ...(params.thickness ? { thickness: params.thickness } : {}),
      ...(params.methodHint ? { method_hint: params.methodHint } : {}),
      ...(params.weldingMode ? { welding_mode: params.weldingMode } : {}),
      ...(params.grooveType ? { groove_type: params.grooveType } : {}),
      ...(params.jointType ? { joint_type: params.jointType } : {}),
      ...(params.standard ? { standard: params.standard } : {}),
      ...(params.legSize ? { leg_size: params.legSize } : {}),
    },
  })
  return data
}
