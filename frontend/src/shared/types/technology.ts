import type { DecimalString } from './common'

export interface Part {
  id: number
  number: string
  name: string
  note: string
  isActive: boolean
  seamsCount: number
  operationsCount: number
}

export interface Operation {
  id: number
  partId: number
  partNumber: string
  seamId: number
  seamNumber: string
  seamThickness1: DecimalString | null
  seamThickness2: DecimalString | null
  number: string
  name: string
  order: number
  /** Контроль после операции: ['РК', 'ВИК'] */
  requiredControls: string[]
  /** Есть ли карта или её редакции */
  hasCard: boolean
  cardId: number | null
  cardNo: string
  cardIsReleased: boolean
  cardIsArchived: boolean
}

export interface SeamSpec {
  id: number
  partId: number
  partNumber: string
  number: string
  jointType: string
  material1Id: number | null
  material1Marka: string
  material2Id: number | null
  material2Marka: string
  thickness1: DecimalString | null
  thickness2: DecimalString | null
  /** «прямой» / «кольцевой» / пусто */
  seamType: string
  seamDiameter: DecimalString | null
  seamLength: DecimalString | null
  pos1: string
  pos2: string
  mass1: DecimalString | null
  mass2: DecimalString | null
  operationsCount: number
}

/** Карточка детали: швы и операции вложенными списками */
export interface PartDetail extends Part {
  seams: SeamSpec[]
  operations: Operation[]
}

export interface PartWrite {
  number: string
  name: string
  note: string
  isActive: boolean
}

export interface SeamWrite {
  partId: number
  number: string
  jointType: string
  material1Id: number | null
  material2Id: number | null
  thickness1: DecimalString | null
  thickness2: DecimalString | null
  pos1: string
  pos2: string
  mass1: DecimalString | null
  mass2: DecimalString | null
  seamType: string
  seamDiameter: DecimalString | null
  seamLength: DecimalString | null
}

export interface OperationWrite {
  partId: number
  seamId: number | null
  number: string
  name: string
  order: number
  requiredControls: string[]
}

export interface PartFilters {
  search?: string
  active?: boolean
  /** Только детали, где есть операции без техкарты */
  withoutCards?: boolean
}

export type JointShape = 'I' | 'V' | 'bevel' | 'tee' | 'corner' | 'lap'
type ButtParameter = 'gap' | 'angle1' | 'angle2' | 'root1' | 'root2' | 'weldWidth' | 'reinforcement' | 'rootReinforcement'
type FilletParameter = 'leg1' | 'leg2' | 'overlap'
export type GeometryParameter = ButtParameter | FilletParameter
export type GeometryParameters = Record<ButtParameter, number | string | null> & Partial<Record<FilletParameter, number | string | null>>
export interface GeometryInput {
  shape: JointShape
  variant: string
  ruleId: number | null
  parameters: GeometryParameters
}
export interface GeometryPreview {
  parameters: GeometryParameters
  section: { grooveAreaMm2: number | null; openingMm: number | null }
  svg: string
}
export interface JointGeometry extends GeometryPreview {
  id: number
  seamId: number
  variant: string
  revision: number
  shape: JointShape
  ruleId: number | null
  context: { normative?: { standard: string; designation: string; process: string; table: number } }
}
export interface JointTemplateRule {
  id: number
  process: 'ИН' | 'ИНп' | 'ИП' | 'УП'
  thicknessMin: string
  thicknessMax: string
  sourceTable: number
  parameters: Partial<Record<GeometryParameter, { nominal?: number; minimum?: number; maximum?: number }>>
}
export interface JointTemplate {
  id: number
  standard: string
  designation: string
  shape: JointShape
  rules: JointTemplateRule[]
}
