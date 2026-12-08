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

export type JointShape = 'I' | 'I_double' | 'V' | 'V_double_weld' | 'bevel' | 'bevel_double_weld' | 'X' | 'K' | 'U' | 'J' | 'U_double' | 'J_double' | 'broken_bevel' | 'broken_v' | 'broken_x' | 'I_removable' | 'I_backing' | 'I_lock' | 'bevel_removable' | 'bevel_backing' | 'bevel_lock' | 'V_removable' | 'V_backing' | 'V_lock' | 'tee' | 'corner' | 'lap' | 'tee_double' | 'lap_double' | 'corner_offset' | 'corner_offset_double' | 'tee_bevel' | 'tee_bevel_double' | 'tee_k' | 'tee_k_partial' | 'corner_bevel' | 'corner_bevel_double' | 'corner_k' | 'corner_v' | 'corner_v_double' | 'flange_both' | 'flange_one' | 'flange_down' | 'corner_flange' | 'corner_flange_down' | 'stepped_v' | 'corner_offset_small' | 'corner_offset_small2'
type ButtParameter = 'gap' | 'angle1' | 'angle2' | 'root1' | 'root2' | 'weldWidth' | 'reinforcement' | 'rootReinforcement'
type FilletParameter = 'leg1' | 'leg2' | 'overlap' | 'leg3' | 'leg4' | 'edgeOffset'
type CurvedParameter = 'radius1' | 'radius2' | 'rootWidth' | 'innerAngle1' | 'innerAngle2' | 'stepHeight' | 'stepDepth' | 'backingWidth' | 'backingThickness' | 'backingGap' | 'recessWidth' | 'recessDepth' | 'flangeHeight1' | 'flangeHeight2' | 'shoulder1' | 'shoulder2'
export type GeometryParameter = ButtParameter | FilletParameter | CurvedParameter
export type GeometryParameters = Record<ButtParameter, number | string | null> & Partial<Record<FilletParameter | CurvedParameter, number | string | null>>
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
  shape: JointShape
  process: 'ИН' | 'ИНп' | 'ИП' | 'УП'
  thicknessMin: string
  thicknessMax: string
  sourceTable: number
  applicable: boolean | null
  suggestedParameters: Partial<GeometryParameters> | null
  parameters: Partial<Record<GeometryParameter, { nominal?: number; minimum?: number; maximum?: number; referenceMinimum?: number; referenceMaximum?: number; minimumFactorExclusive?: number; maximumFactor?: number }>>
}
export interface JointTemplate {
  id: number
  standard: string
  designation: string
  shape: JointShape | ''
  jointType: string
  preparation: string
  weldCharacter: string
  sourceTables: number[]
  rules: JointTemplateRule[]
}
