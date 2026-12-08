import { useQuery } from '@tanstack/react-query'
import { LoaderCircle } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { api } from '@/shared/api/client'
import { errorMessage, fieldErrors } from '@/shared/api/errors'
import type { WeldingCardWrite } from '@/shared/types/weldingCards'
import type { GeometryInput, GeometryParameter, GeometryParameters, GeometryPreview, JointGeometry, JointShape, JointTemplate, SeamSpec } from '@/shared/types/technology'
import { Button } from '@/shared/ui/Button'
import { DecimalInput } from '@/shared/ui/DecimalInput'
import { Input, Select } from '@/shared/ui/Form'
import { JointSketchImage } from '@/shared/ui/JointSketchImage'
import { FieldBox } from '../FormBits'

const fields: { key: GeometryParameter; label: string; unit: string }[] = [
  { key: 'flangeHeight1', label: 'Высота отбортовки 1', unit: 'мм' },
  { key: 'flangeHeight2', label: 'Высота отбортовки 2', unit: 'мм' },
  { key: 'shoulder1', label: 'Ширина уступа 1', unit: 'мм' },
  { key: 'shoulder2', label: 'Ширина уступа 2', unit: 'мм' },
  { key: 'gap', label: 'Зазор b', unit: 'мм' },
  { key: 'angle1', label: 'Угол скоса 1', unit: '°' },
  { key: 'angle2', label: 'Угол скоса 2', unit: '°' },
  { key: 'root1', label: 'Притупление 1', unit: 'мм' },
  { key: 'root2', label: 'Притупление 2', unit: 'мм' },
  { key: 'radius1', label: 'Радиус скругления 1', unit: 'мм' },
  { key: 'radius2', label: 'Радиус скругления 2', unit: 'мм' },
  { key: 'innerAngle1', label: 'Угол скоса 1 у притупления', unit: '°' },
  { key: 'innerAngle2', label: 'Угол скоса 2 у притупления', unit: '°' },
  { key: 'stepHeight', label: 'Высота перелома от нижней поверхности h', unit: 'мм' },
  { key: 'stepDepth', label: 'Глубина наружного скоса h₁', unit: 'мм' },
  { key: 'backingWidth', label: 'Ширина подкладки или выступа замка', unit: 'мм' },
  { key: 'backingThickness', label: 'Толщина подкладки или выступа замка', unit: 'мм' },
  { key: 'backingGap', label: 'Зазор под кромками', unit: 'мм' },
  { key: 'recessWidth', label: 'Ширина канавки съёмной подкладки', unit: 'мм' },
  { key: 'recessDepth', label: 'Глубина канавки съёмной подкладки', unit: 'мм' },
  { key: 'rootWidth', label: 'Ширина обратного шва e₁', unit: 'мм' },
  { key: 'weldWidth', label: 'Полная ширина шва e', unit: 'мм' },
  { key: 'reinforcement', label: 'Усиление g', unit: 'мм' },
  { key: 'rootReinforcement', label: 'Обратное усиление g₁', unit: 'мм' },
  { key: 'leg1', label: 'Катет по детали 1', unit: 'мм' },
  { key: 'leg2', label: 'Катет по детали 2', unit: 'мм' },
  { key: 'overlap', label: 'Величина нахлёста', unit: 'мм' },
  { key: 'leg3', label: 'Обратный катет по детали 1', unit: 'мм' },
  { key: 'leg4', label: 'Обратный катет по детали 2', unit: 'мм' },
  { key: 'edgeOffset', label: 'Смещение кромок n', unit: 'мм' },
]
const shapeNames: Record<JointShape, string> = {
  flange_both: 'Отбортовка обеих кромок вверх', flange_one: 'Отбортовка одной кромки вверх', flange_down: 'Отбортовка обеих кромок вниз',
  corner_flange: 'Угловое с отбортовкой вверх', corner_flange_down: 'Угловое с отбортовкой вниз',
  stepped_v: 'Ступенчатый скос обеих кромок', corner_offset_small: 'Угловое с малым смещением', corner_offset_small2: 'Угловое с малым смещением, двустороннее',
  I: 'Без скоса кромок', I_double: 'Без скоса, двусторонний шов', V: 'V-образная', V_double_weld: 'V-образная, двусторонний шов', bevel: 'Скос одной кромки', bevel_double_weld: 'Скос одной кромки, двусторонний шов',
  X: 'X-образная (симметричная)', K: 'K-образная (симметричная)',
  U: 'U-образная', J: 'J-образная',
  U_double: 'Два симметричных криволинейных скоса обеих кромок', J_double: 'Два симметричных криволинейных скоса одной кромки',
  broken_bevel: 'Ломаный скос одной кромки', broken_v: 'Ломаный скос обеих кромок', broken_x: 'Два симметричных ломаных скоса обеих кромок',
  I_removable: 'Без скоса, на съёмной подкладке',
  I_backing: 'Без скоса, на остающейся подкладке',
  I_lock: 'Без скоса, замковое',
  bevel_removable: 'Скос одной кромки, на съёмной подкладке',
  bevel_backing: 'Скос одной кромки, на остающейся подкладке',
  bevel_lock: 'Скос одной кромки, замковое',
  V_removable: 'Скос обеих кромок, на съёмной подкладке',
  V_backing: 'Скос обеих кромок, на остающейся подкладке',
  V_lock: 'Скос обеих кромок, замковое',
  tee: 'Тавровое без скоса, одностороннее', tee_double: 'Тавровое без скоса, двустороннее',
  corner: 'Угловое без скоса', corner_offset: 'Угловое со смещением, одностороннее', corner_offset_double: 'Угловое со смещением, двустороннее',
  tee_bevel: 'Тавровое со скосом одной стороны', tee_bevel_double: 'Тавровое со скосом и обратным швом',
  tee_k: 'Тавровое с двумя симметричными скосами', tee_k_partial: 'Тавровое с двумя скосами, притупление 1/3 толщины',
  corner_bevel: 'Угловое со скосом одной кромки', corner_bevel_double: 'Угловое со скосом одной кромки, двустороннее',
  corner_k: 'Угловое с двумя скосами одной кромки', corner_v: 'Угловое со скосом двух кромок', corner_v_double: 'Угловое со скосом двух кромок, двустороннее',
  lap: 'Нахлёсточное без скоса, одностороннее', lap_double: 'Нахлёсточное без скоса, двустороннее',
}
const jointShapes: Record<string, JointShape[]> = {
  стыковое: ['I', 'I_double', 'V', 'V_double_weld', 'bevel', 'bevel_double_weld', 'X', 'K', 'U', 'J', 'U_double', 'J_double', 'broken_bevel', 'broken_v', 'broken_x', 'stepped_v', 'flange_both', 'flange_one', 'flange_down', 'I_removable', 'I_backing', 'I_lock', 'bevel_removable', 'bevel_backing', 'bevel_lock', 'V_removable', 'V_backing', 'V_lock'], butt: ['I', 'I_double', 'V', 'V_double_weld', 'bevel', 'bevel_double_weld', 'X', 'K', 'U', 'J', 'U_double', 'J_double', 'broken_bevel', 'broken_v', 'broken_x', 'stepped_v', 'flange_both', 'flange_one', 'flange_down', 'I_removable', 'I_backing', 'I_lock', 'bevel_removable', 'bevel_backing', 'bevel_lock', 'V_removable', 'V_backing', 'V_lock'],
  тавровое: ['tee', 'tee_double', 'tee_bevel', 'tee_bevel_double', 'tee_k', 'tee_k_partial'], tee: ['tee', 'tee_double', 'tee_bevel', 'tee_bevel_double', 'tee_k', 'tee_k_partial'], угловое: ['corner', 'corner_offset', 'corner_offset_double', 'corner_offset_small', 'corner_offset_small2', 'corner_flange', 'corner_flange_down', 'corner_bevel', 'corner_bevel_double', 'corner_k', 'corner_v', 'corner_v_double'], corner: ['corner', 'corner_offset', 'corner_offset_double', 'corner_offset_small', 'corner_offset_small2', 'corner_flange', 'corner_flange_down', 'corner_bevel', 'corner_bevel_double', 'corner_k', 'corner_v', 'corner_v_double'],
  нахлёсточное: ['lap', 'lap_double'], нахлесточное: ['lap', 'lap_double'], lap: ['lap', 'lap_double'],
}
const isFlange = (shape: JointShape) => ['flange_both', 'flange_one', 'flange_down', 'corner_flange', 'corner_flange_down'].includes(shape)
const isFlangeBoth = (shape: JointShape) => shape === 'flange_both' || shape === 'flange_down'
const isSmallOffset = (shape: JointShape) => shape === 'corner_offset_small' || shape === 'corner_offset_small2'
const flangeFields = (shape: JointShape): GeometryParameter[] => ['radius2', 'flangeHeight2', ...(isFlangeBoth(shape) ? ['radius1', 'flangeHeight1'] as const : [])]
const isPerp = (shape: JointShape) => ['tee_bevel', 'tee_bevel_double', 'tee_k', 'tee_k_partial', 'corner_bevel', 'corner_bevel_double', 'corner_k', 'corner_v', 'corner_v_double'].includes(shape)
const isPerpTee = (shape: JointShape) => shape.startsWith('tee_') && isPerp(shape)
const isPerpBoth = (shape: JointShape) => shape === 'corner_v' || shape === 'corner_v_double'
const isPerpReverse = (shape: JointShape) => ['tee_bevel_double', 'corner_bevel_double', 'corner_v_double'].includes(shape)
const isFillet = (shape: JointShape) => ['tee', 'corner', 'lap', 'tee_double', 'lap_double', 'corner_offset', 'corner_offset_double'].includes(shape)
const isDoubleFillet = (shape: JointShape) => ['tee_double', 'lap_double', 'corner_offset_double'].includes(shape)
const isLap = (shape: JointShape) => shape === 'lap' || shape === 'lap_double'
const isOffset = (shape: JointShape) => shape === 'corner_offset' || shape === 'corner_offset_double'
const isCurved = (shape: JointShape) => ['U', 'J', 'U_double', 'J_double', 'stepped_v'].includes(shape)
const isBacked = (shape: JointShape) => shape.endsWith('_backing') || shape.endsWith('_lock') || shape.endsWith('_removable')
const isRemovable = (shape: JointShape) => shape.endsWith('_removable')
const backingFields = (shape: JointShape): GeometryParameter[] => isBacked(shape) ? ['backingWidth', 'backingThickness', 'backingGap', ...(isRemovable(shape) ? ['recessWidth', 'recessDepth'] as const : [])] : []
const isBroken = (shape: JointShape) => ['broken_bevel', 'broken_v', 'broken_x'].includes(shape)
const hasRootWidth = (shape: JointShape) => isRemovable(shape) || ['U', 'J', 'stepped_v', 'broken_bevel', 'broken_v', 'I_double', 'V_double_weld', 'bevel_double_weld'].includes(shape)
const isStraight = (shape: JointShape) => shape === 'I' || shape.startsWith('I_')
const isDouble = (shape: JointShape) => ['X', 'K', 'U_double', 'J_double', 'broken_x'].includes(shape)
const shapeFields = (shape: JointShape) => fields.filter(({ key }) => {
  if (isFlange(shape)) return ['gap', 'weldWidth', 'reinforcement', ...flangeFields(shape)].includes(key)
  if (isSmallOffset(shape)) return ['gap', 'edgeOffset', 'weldWidth', 'reinforcement'].includes(key) || shape === 'corner_offset_small2' && ['leg1', 'leg2'].includes(key)
  if (['flangeHeight1','flangeHeight2'].includes(key)) return false
  if (['shoulder1','shoulder2'].includes(key)) return shape === 'stepped_v'
  if (isPerp(shape)) return ['gap', 'angle2', 'root2', 'weldWidth', 'reinforcement'].includes(key) || (isPerpBoth(shape) && ['angle1', 'root1'].includes(key)) || (shape === 'corner_k' && ['rootWidth', 'rootReinforcement'].includes(key)) || (isPerpReverse(shape) && ['leg1', 'leg2'].includes(key))
  if (['backingWidth', 'backingThickness', 'backingGap', 'recessWidth', 'recessDepth'].includes(key)) return backingFields(shape).includes(key)
  if (key === 'rootReinforcement' && isBacked(shape) && !isRemovable(shape)) return false
  if (isFillet(shape)) return ['gap', 'leg1', 'leg2'].includes(key) || (isLap(shape) && key === 'overlap') || (isOffset(shape) && key === 'edgeOffset') || (isDoubleFillet(shape) && ['leg3', 'leg4'].includes(key))
  if (['innerAngle1', 'innerAngle2', 'stepHeight', 'stepDepth'].includes(key)) return isBroken(shape) && (key === 'stepHeight' ? !isDouble(shape) : key === 'stepDepth' ? isDouble(shape) : true)
  return (isCurved(shape) || !['radius1', 'radius2'].includes(key)) && (hasRootWidth(shape) || key !== 'rootWidth') && !['leg1', 'leg2', 'leg3', 'leg4', 'overlap', 'edgeOffset'].includes(key) && (!isStraight(shape) || !['angle1', 'angle2', 'root1', 'root2'].includes(key))
})
const requiredFields = (shape: JointShape): GeometryParameter[] =>
  isFlange(shape) ? ['gap', ...flangeFields(shape)] : isSmallOffset(shape) ? ['gap','edgeOffset'] : isFillet(shape) ? (isLap(shape) ? ['gap', 'overlap'] : isOffset(shape) ? ['gap', 'edgeOffset'] : ['gap']) : ['gap', 'angle1', 'angle2', 'root1', 'root2', ...(isCurved(shape) ? ['radius1', 'radius2'] as const : []), ...(isBroken(shape) ? ['innerAngle1', 'innerAngle2', isDouble(shape) ? 'stepDepth' : 'stepHeight'] as const : []), ...backingFields(shape), ...(shape === 'stepped_v' ? ['shoulder1','shoulder2'] as const : [])]
const finishedFields = (shape: JointShape): GeometryParameter[] =>
  isFlange(shape) ? ['weldWidth','reinforcement'] : isSmallOffset(shape) ? ['weldWidth','reinforcement', ...(shape === 'corner_offset_small2' ? ['leg1','leg2'] as const : [])] : isPerp(shape) ? ['weldWidth', 'reinforcement', ...(shape === 'corner_k' ? ['rootWidth', 'rootReinforcement'] as const : []), ...(isPerpReverse(shape) ? ['leg1', 'leg2'] as const : [])] : isFillet(shape) ? (isDoubleFillet(shape) ? ['leg1', 'leg2', 'leg3', 'leg4'] : ['leg1', 'leg2']) : ['weldWidth', 'reinforcement', ...(isBacked(shape) && !isRemovable(shape) ? [] : ['rootReinforcement'] as const), ...(hasRootWidth(shape) ? ['rootWidth'] as const : [])]
const hasValue = (value: GeometryParameters[GeometryParameter] | undefined) =>
  value != null && String(value).trim() !== '' && Number.isFinite(Number(value))

export function geometryRequiredErrors(input: GeometryInput, releasing: boolean): Record<string, string> {
  const keys = [...requiredFields(input.shape), ...(releasing ? finishedFields(input.shape) : [])]
  const missing = fields.filter(({ key }) => keys.includes(key) && !hasValue(input.parameters[key]))
  return Object.fromEntries(missing.map(({ key, label }) => [`geometryInput.${key}`, `Укажите: ${label.toLowerCase()}`]))
}

const emptyParameters = (shape: JointShape): GeometryParameters => ({
  gap: null, angle1: isStraight(shape) || isFillet(shape) || isFlange(shape) || isSmallOffset(shape) || isPerp(shape) && !isPerpBoth(shape) || shape.startsWith('bevel_') && isBacked(shape) ? 0 : null, angle2: ['V', 'X', 'U', 'V_double_weld', 'U_double', 'broken_v', 'broken_x', 'stepped_v'].includes(shape) || isPerp(shape) || isBacked(shape) && !isStraight(shape) ? null : 0,
  root1: isStraight(shape) || isFillet(shape) || isFlange(shape) || isSmallOffset(shape) || isPerp(shape) && !isPerpBoth(shape) || shape.startsWith('bevel_') && isBacked(shape) ? 0 : null, root2: ['V', 'X', 'U', 'V_double_weld', 'U_double', 'broken_v', 'broken_x', 'stepped_v'].includes(shape) || isPerp(shape) || isBacked(shape) && !isStraight(shape) && !shape.endsWith('_lock') ? null : 0,
  weldWidth: null, reinforcement: null, rootReinforcement: isBacked(shape) && !isRemovable(shape) ? 0 : null,
  ...(isFlange(shape) ? { radius2: null, flangeHeight2: null, ...(isFlangeBoth(shape) ? {radius1: null, flangeHeight1: null} : {}) } : {}),
  ...(shape === 'stepped_v' ? { shoulder1: null, shoulder2: null } : {}),
  ...(isSmallOffset(shape) ? { edgeOffset: null, ...(shape === 'corner_offset_small2' ? { leg1: null, leg2: null } : {}) } : {}),
  ...(isBacked(shape) ? { backingWidth: null, backingThickness: null, backingGap: null, ...(isRemovable(shape) ? { recessWidth: null, recessDepth: null } : {}) } : {}),
  ...(isCurved(shape) ? { radius1: null, radius2: ['U', 'U_double', 'stepped_v'].includes(shape) ? null : 0 } : {}),
  ...(isBroken(shape) ? { innerAngle1: null, innerAngle2: shape === 'broken_bevel' ? 0 : null, ...(isDouble(shape) ? { stepDepth: null } : { stepHeight: null }) } : {}),
  ...(hasRootWidth(shape) || shape === 'corner_k' ? { rootWidth: null } : {}),
  ...(isFillet(shape) || isPerpReverse(shape) ? { leg1: null, leg2: null } : {}),
  ...(isLap(shape) ? { overlap: null } : {}),
  ...(isOffset(shape) ? { edgeOffset: null } : {}),
  ...(isDoubleFillet(shape) ? { leg3: null, leg4: null } : {}),
})

interface Props {
  draft: WeldingCardWrite
  update: (patch: Partial<WeldingCardWrite>) => void
  seam: SeamSpec | undefined
  saved: JointGeometry | null
  process: string
  disabled: boolean
  errors: Record<string, string>
}

export function GrooveEditor({ draft, update, seam, saved, process, disabled, errors }: Props) {
  const input = draft.geometryInput ?? null
  const templates = useQuery({ queryKey: ['joint-templates', seam?.id, seam?.thickness1, seam?.thickness2, seam?.material1Id, seam?.material2Id, seam?.jointType], enabled: Boolean(seam), queryFn: async () => (await api.get<JointTemplate[]>('/joint-templates/', { params: { seam: seam?.id } })).data })
  const geometries = useQuery({ queryKey: ['joint-geometries', seam?.id], enabled: Boolean(seam),
    queryFn: async () => (await api.get<JointGeometry[]>('/joint-geometries/', { params: { seam: seam?.id } })).data })
  const selected = (geometries.data ?? []).find((g) => g.id === draft.geometryId) ?? (saved?.id === draft.geometryId ? saved : null)
  const shapes = (jointShapes[seam?.jointType.trim().toLowerCase() ?? ''] ?? []).filter((shape) => (!isDouble(shape) && !isBacked(shape)) || Number(seam?.thickness1) === Number(seam?.thickness2))
  const supported = Boolean(seam && shapes.length && Number(seam.thickness1) > 0 && Number(seam.thickness2) > 0)
  const rules = (templates.data ?? []).flatMap((t) => t.rules.map((rule) => ({ template: { ...t, shape: rule.shape }, rule })))
  const available = rules.filter(({ template, rule }) => supported && rule.applicable === true && shapes.includes(template.shape) &&
    (process === 'tig' ? ['ИН', 'ИНп'].includes(rule.process) : process === 'mig' && ['ИП', 'УП'].includes(rule.process)))
  const jointType = (['butt', 'tee', 'corner', 'lap'] as const).find((type) => jointShapes[type]?.some((shape) => shapes.includes(shape)))
  const catalogue = (templates.data ?? []).filter((t) => t.jointType === jointType && t.standard === 'ГОСТ 14771-76')
  const selectedRule = rules.find(({ rule }) => rule.id === input?.ruleId)
  const schematicShape = input?.shape ?? shapes[0]
  const schematics = useQuery({
    queryKey: ['joint-schematics'], enabled: !disabled,
    queryFn: async () => (await api.get<Record<JointShape, string>>('/joint-geometries/schematics/')).data,
    staleTime: Infinity,
  })
  const schematic = schematicShape ? schematics.data?.[schematicShape] : undefined
  const edit = (next: GeometryInput) => update({ geometryId: null, geometryInput: next })
  const svg = selected?.svg ?? (!draft.geometryId && !saved ? draft.grooveSvg : '')

  return (
    <div className="grid gap-4">
      {!disabled && (
        <div className="grid gap-3 md:grid-cols-2">
          <FieldBox label="Сохранённая геометрия соединения">{(id) => (
            <Select id={id} value={draft.geometryId ?? ''} disabled={!supported} onChange={(e) => update({ geometryId: e.target.value ? Number(e.target.value) : null, geometryInput: null })}>
              <option value="">Не выбрана</option>
              {(geometries.data ?? []).map((g) => <option key={g.id} value={g.id}>{g.variant} · ред. {g.revision} · {g.context.normative?.designation ?? shapeNames[g.shape]}</option>)}
            </Select>
          )}</FieldBox>
          <div className="flex flex-wrap items-end gap-2">
            <Button variant="secondary" disabled={!supported} onClick={() => {
              const shape = shapes[0]
              if (shape) edit({ shape, variant: 'Основной', ruleId: null, parameters: emptyParameters(shape) })
            }}>Создать геометрию</Button>
            {selected && <Button variant="secondary" disabled={!supported} onClick={() => edit({ shape: selected.shape, variant: selected.variant, ruleId: selected.ruleId, parameters: { ...selected.parameters } })}>Изменить размеры</Button>}
          </div>
        </div>
      )}
      {!supported && !disabled && <p className="text-sm text-muted">Для построения укажите тип соединения и обе толщины в шве детали.</p>}
      {(templates.isError || geometries.isError) && <p className="text-sm text-danger">Не удалось загрузить справочник геометрии.</p>}
      {input && !disabled && <div className="grid gap-4">
        <div className="grid gap-3">
          <div className="grid gap-3 md:grid-cols-3">
            <FieldBox label="Название варианта геометрии" note="Необязательно. По умолчанию — «Основной». Другое название создаёт отдельную группу редакций этого шва.">{(id) => <Input id={id} maxLength={80} placeholder="Основной" value={input.variant} onChange={(e) => edit({ ...input, variant: e.target.value })} />}</FieldBox>
            <FieldBox label="Нормативное соединение" note={templates.isSuccess && !available.length ? 'Нет загруженных правил для указанных материалов, толщин и категории способа сварки.' : undefined}>{(id) => (
              <Select id={id} value={input.ruleId ?? ''} onChange={(e) => {
                const found = available.find(({ rule }) => rule.id === Number(e.target.value))
                if (!found) return edit({ ...input, ruleId: null })
                const parameters = emptyParameters(found.template.shape)
                for (const key of new Set([...requiredFields(found.template.shape), ...shapeFields(found.template.shape).map((field) => field.key)])) {
                  parameters[key] = found.rule.suggestedParameters ? found.rule.suggestedParameters[key] ?? null : found.rule.parameters[key]?.nominal ?? null
                }
                edit({ ...input, shape: found.template.shape, ruleId: found.rule.id, parameters })
              }}>
                <option value="">Нестандартное</option>
                {selectedRule && !available.some(({ rule }) => rule.id === selectedRule.rule.id) && <option value={selectedRule.rule.id} disabled>{selectedRule.template.designation} · {selectedRule.rule.process} (условия изменились)</option>}
                {available.map(({ template, rule }) => <option key={rule.id} value={rule.id}>{template.standard} · {template.designation} · {rule.process}{template.sourceTables.length > 1 ? ` · табл. ${rule.sourceTable}` : ''}</option>)}
              </Select>
            )}</FieldBox>
            <FieldBox label="Форма кромок" note={seam && Number(seam.thickness1) !== Number(seam.thickness2) && shapes.includes('I') ? 'Симметричные двусторонние разделки и соединения с подкладками или замком доступны только для равных толщин.' : undefined}>{(id) => <Select id={id} value={input.shape} disabled={input.ruleId !== null} onChange={(e) => {
              const shape = e.target.value as JointShape
              edit({ ...input, shape, parameters: emptyParameters(shape) })
            }}>{shapes.map((shape) => <option key={shape} value={shape}>{shapeNames[shape]}</option>)}</Select>}</FieldBox>
          </div>
          <p className="text-xs text-muted"><span className="text-danger">*</span> — обязательные размеры подготовки. <span className="text-danger">**</span> — размеры готового шва, обязательны при выпуске карты. Для нулевого размера введите 0.</p>
          {isFillet(input.shape) && <p className="text-xs text-muted">{isOffset(input.shape) ? 'Деталь 1 — вертикальная, деталь 2 — горизонтальная. Для ГОСТ У4/У5 поддерживается только вариант n больше половины толщины детали 2.' : 'Деталь 1 — нижняя, деталь 2 — верхняя.'} Катеты назначаются при проектировании, номинал не подставляется автоматически.</p>}
          {catalogue.length > 0 && <details className="rounded-tile border border-border p-3 text-xs"><summary className="cursor-pointer font-medium">Перечень соединений ГОСТ для этого типа ({catalogue.length})</summary><div className="mt-2 overflow-x-auto"><table className="w-full text-left"><thead><tr className="text-muted"><th className="p-1">Обозначение</th><th className="p-1">Подготовка / шов</th><th className="p-1">Таблицы</th><th className="p-1">Реализация</th></tr></thead><tbody>{catalogue.map((t) => {
            const tables = [...new Set(t.rules.map((rule) => rule.sourceTable))]
            const status = !tables.length ? 'Не реализовано' : t.sourceTables.every((table) => tables.includes(table)) ? 'Правила загружены' : `Частично: табл. ${tables.join(', ')}`
            return <tr key={t.id} className="border-t border-border"><td className="p-1 font-medium">{t.designation}</td><td className="p-1">{t.preparation}; {t.weldCharacter}</td><td className="p-1">{t.sourceTables.join(', ')}</td><td className="p-1 text-muted">{status}</td></tr>
          })}</tbody></table></div></details>}
          {isDouble(input.shape) && <p className="text-xs text-muted">Симметричная разделка: притупление расположено посередине толщины, углы и ширина шва одинаковы с обеих сторон. Усиления задаются отдельно.</p>}
          {isCurved(input.shape) && <p className="text-xs text-muted">Радиусы относятся к скруглениям у притупления. Для нескошенной кромки укажите нулевые угол, притупление и радиус.</p>}
          {isPerp(input.shape) && <p className="text-xs text-muted">{isPerpTee(input.shape) ? 'Деталь 1 — нижняя, деталь 2 — вертикальная. Угол α отсчитывается от горизонтали, e — высота шва, g — выступ от боковой поверхности детали.' : 'Деталь 1 — вертикальная, деталь 2 — горизонтальная. Угол α отсчитывается от вертикали; e — ширина шва на наружной поверхности.'} Контур не задаёт глубину проплавления. {isPerpReverse(input.shape) && 'Катеты обратного шва назначает технолог.'}</p>}
          {isFlange(input.shape) && <p className="text-xs text-muted">Радиус — внутренний радиус изгиба. Высота — от внутренней поверхности листа до торца отбортовки. Размеры, не нормированные ГОСТ, назначаются технологом. Граница сплавления на готовом эскизе условна.</p>}
          {isSmallOffset(input.shape) && <p className="text-xs text-muted">Деталь 1 — вертикальная, деталь 2 — горизонтальная. Смещение не более половины толщины детали 2.</p>}
          {selectedRule?.rule.parameters.weldWidth?.nominal != null && selectedRule.rule.suggestedParameters?.weldWidth === null && <p className="text-xs text-danger">При номинальных размерах раскрытие больше допустимой ширины. Проверьте сочетание размеров в пределах допусков.</p>}
          {isBacked(input.shape) && <p className="text-xs text-muted">Размеры подкладки или выступа, не нормированные ГОСТ, задаются технологом. {isRemovable(input.shape) ? 'Канавка аппроксимируется параболой по заданным ширине и глубине; съёмная подкладка показана только на подготовке.' : input.shape.endsWith('_lock') ? 'Выступ является частью второй детали.' : 'Остающаяся подкладка отображается на обоих эскизах.'}</p>}
          {isBroken(input.shape) && <p className="text-xs text-muted">Углы скоса отсчитываются от вертикали. {isDouble(input.shape) ? 'Глубина наружного скоса отсчитывается от каждой свободной поверхности.' : 'Высота перелома отсчитывается от нижней поверхности, включая притупление.'} Для нескошенной кромки укажите нулевые углы и притупление.</p>}
          {input.shape === 'K' && <p className="text-xs text-muted">Для нескошенной кромки укажите нулевые угол и притупление.</p>}
          <div className="grid gap-x-3 sm:grid-cols-2 lg:grid-cols-4">
            {shapeFields(input.shape).map(({ key, label, unit }) => {
              const limit = selectedRule?.rule.parameters[key]
              const required = requiredFields(input.shape).includes(key)
              const error = errors[`geometryInput.${key}`]
              const fmt = (n: number | string) => Number(n).toLocaleString('ru-RU', { maximumFractionDigits: 2 })
              const suggested = selectedRule?.rule.suggestedParameters?.[key]
              const referenceNote = limit?.referenceMinimum != null && limit?.referenceMaximum != null ? `Справочно по ГОСТ: ${fmt(limit.referenceMinimum)}–${fmt(limit.referenceMaximum)}` : undefined
              const rangeNote = key === 'edgeOffset' && limit?.minimumFactorExclusive != null && limit.minimum != null && limit.maximum != null ? `Более ${fmt(limit.minimum)}, не более ${fmt(limit.maximum)}` : referenceNote ?? (limit?.maximum != null ? (limit.minimum == null ? `Не более ${fmt(limit.maximum)}` : `Допустимо ${fmt(limit.minimum)}–${fmt(limit.maximum)}`) : limit?.minimum != null ? `Не менее ${fmt(limit.minimum)}` : undefined)
              const note = limit?.nominal != null && suggested != null && Number(suggested) !== Number(limit.nominal) ? `${rangeNote ?? ''} · Номинал ${fmt(limit.nominal)}; предложено ${fmt(suggested)} по раскрытию кромок` : rangeNote
              return <FieldBox key={`${input.ruleId}-${input.shape}-${key}`} label={isPerp(input.shape) ? (key === 'angle2' ? 'Угол скоса α' : key === 'root2' ? 'Притупление c' : isPerpTee(input.shape) && key === 'weldWidth' ? 'Высота шва e' : isPerpTee(input.shape) && key === 'reinforcement' ? 'Выступ шва g' : isPerpReverse(input.shape) && key === 'leg1' ? 'Обратный катет по детали 1' : isPerpReverse(input.shape) && key === 'leg2' ? 'Обратный катет по детали 2' : label) : key === 'weldWidth' && isDouble(input.shape) ? 'Ширина шва с каждой стороны e' : label} unit={unit} required={required} requiredOnRelease={finishedFields(input.shape).includes(key)} error={error} note={note}>{(id, describedBy) => (
                <DecimalInput id={id} aria-describedby={describedBy} aria-required={required || undefined} invalid={Boolean(error)} digits={7} places={2} negative={key === 'reinforcement' && !isFlange(input.shape) && !isSmallOffset(input.shape) && !isPerp(input.shape) && !isDouble(input.shape) && !isCurved(input.shape)} value={input.parameters[key] == null ? null : String(input.parameters[key])} onChange={(value) => edit({ ...input, parameters: { ...input.parameters, [key]: value } })} />
              )}</FieldBox>
            })}
          </div>
          <Button variant="secondary" onClick={() => update({ geometryId: saved?.id ?? null, geometryInput: null })}>Отменить изменение геометрии</Button>
        </div>
        {seam && supported && shapes.includes(input.shape) && <GeometrySketch
          key={seam.id}
          seamId={seam.id} input={input} schematic={schematic} schematicError={schematics.isError}
          schematicLoading={schematics.isFetching && !schematic}
        />}
      </div>}
      {!input && svg && <figure className="grid gap-2"><JointSketchImage className="w-full max-w-5xl rounded-tile border border-border bg-surface" alt="Сохранённые эскизы соединения" svg={svg} />{selected && <figcaption className="text-sm text-muted">{selected.variant} · ред. {selected.revision}{selected.context.normative && ` · ${selected.context.normative.standard} ${selected.context.normative.designation}`}</figcaption>}</figure>}
      {!input && !svg && !disabled && schematicShape && <figure className="grid max-w-5xl gap-2">
        <SketchFrame svg={schematic} loading={schematics.isFetching && !schematic} />
        <figcaption className="text-xs text-muted">{schematics.isError ? 'Не удалось загрузить схему соединения.' : 'Условная схема без размеров, не в масштабе. Создайте геометрию, чтобы задать параметры.'}</figcaption>
      </figure>}
      {(errors.geometryId || errors.geometryInput) && <p className="text-sm text-danger">{typeof errors.geometryId === 'string' ? errors.geometryId : typeof errors.geometryInput === 'string' ? errors.geometryInput : 'Проверьте параметры геометрии'}</p>}
    </div>
  )
}

function SketchFrame({ svg, loading = false }: { svg: string | undefined; loading?: boolean }) {
  return <div className="relative aspect-[1000/280] w-full overflow-hidden rounded-tile border border-border bg-surface" aria-busy={loading}>
    {svg && <JointSketchImage className="h-full w-full object-contain" alt="Подготовленные кромки и готовое сварное соединение" svg={svg} />}
    {loading && <div className="absolute inset-0 grid place-items-center bg-surface/80">
      <div className="flex items-center gap-2 rounded-control bg-surface px-3 py-2 text-sm text-muted">
        <LoaderCircle className="size-5 animate-spin text-primary motion-reduce:animate-none" aria-hidden="true" />
        Обновление эскиза…
      </div>
    </div>}
  </div>
}

type PreviewInput = Omit<GeometryInput, 'variant'>

function GeometrySketch({ seamId, input, schematic, schematicError, schematicLoading }: {
  seamId: number
  input: GeometryInput
  schematic: string | undefined
  schematicError: boolean
  schematicLoading: boolean
}) {
  const { shape, ruleId, parameters } = input
  const request = useMemo<PreviewInput>(() => ({ shape, ruleId, parameters }), [shape, ruleId, parameters])
  const [delayed, setDelayed] = useState<PreviewInput | null>(null)
  const [last, setLast] = useState<{ input: PreviewInput; data: GeometryPreview } | null>(null)
  useEffect(() => {
    const timer = setTimeout(() => setDelayed(request), 350)
    return () => clearTimeout(timer)
  }, [request])

  const missingPreparation = fields.filter(({ key }) => requiredFields(shape).includes(key) && !hasValue(parameters[key]))
  const complete = missingPreparation.length === 0
  const ready = complete && delayed === request
  const preview = useQuery({
    queryKey: ['geometry-preview', seamId, delayed], enabled: ready, retry: false,
    queryFn: async ({ signal }) => {
      if (!delayed) throw new Error('Геометрия не задана')
      return (await api.post<GeometryPreview>('/joint-geometries/preview/', { ...delayed, seamId }, { signal })).data
    },
  })
  const current = ready && !preview.isError && !preview.isFetching ? preview.data : undefined
  useEffect(() => {
    if (current) setLast({ input: request, data: current })
  }, [current, request])

  const pending = complete && (!ready || preview.isFetching || preview.isPending)
  const sameNormative = last?.input.shape === shape && last.input.ruleId === ruleId
  const displayed = current ?? (pending || sameNormative ? last?.data : undefined)
  const loading = pending || (!displayed && schematicLoading)
  const previewError = ready && preview.isError
    ? Object.values(fieldErrors(preview.error)).filter((v) => typeof v === 'string').join('; ') || errorMessage(preview.error)
    : ''
  return <div className="grid content-start gap-2">
    <SketchFrame svg={displayed?.svg ?? schematic} loading={loading} />
    <div className="min-h-12 text-sm" role="status">
      {loading ? <span className="sr-only">Обновление эскиза…</span> : <>
        <p className={previewError ? 'text-danger' : 'text-muted'}>{previewError || (!complete ? `Заполните: ${missingPreparation.map(({ label }) => label.toLowerCase()).join(', ')}.` : '')}</p>
        {!current && <p className="text-xs text-muted">{displayed ? 'Последний корректный эскиз.' : schematicError && !schematic ? 'Не удалось загрузить схему.' : 'Условная схема без размеров, не в масштабе.'}</p>}
        {current?.section.grooveAreaMm2 != null && <p className="text-muted">Площадь между кромками: {current.section.grooveAreaMm2.toLocaleString('ru-RU', { maximumFractionDigits: 2 })} мм²</p>}
      </>}
    </div>
    <p className="text-xs text-muted">{isFillet(shape) ? 'Катеты задают условный контур шва. При ненулевом зазоре внутреннее заполнение не моделируется.' : 'Контур готового шва — проектная аппроксимация по введённым размерам. Проплавление и отдельные проходы не моделируются.'}</p>
  </div>
}
