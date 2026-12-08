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
import { FieldBox } from '../FormBits'

const fields: { key: GeometryParameter; label: string; unit: string }[] = [
  { key: 'gap', label: 'Зазор b', unit: 'мм' },
  { key: 'angle1', label: 'Угол скоса 1', unit: '°' },
  { key: 'angle2', label: 'Угол скоса 2', unit: '°' },
  { key: 'root1', label: 'Притупление 1', unit: 'мм' },
  { key: 'root2', label: 'Притупление 2', unit: 'мм' },
  { key: 'weldWidth', label: 'Полная ширина шва e', unit: 'мм' },
  { key: 'reinforcement', label: 'Усиление g', unit: 'мм' },
  { key: 'rootReinforcement', label: 'Обратное усиление g₁', unit: 'мм' },
  { key: 'leg1', label: 'Катет по детали 1', unit: 'мм' },
  { key: 'leg2', label: 'Катет по детали 2', unit: 'мм' },
  { key: 'overlap', label: 'Величина нахлёста', unit: 'мм' },
]
const shapeNames: Record<JointShape, string> = {
  I: 'Без скоса кромок', V: 'V-образная', bevel: 'Скос одной кромки',
  tee: 'Тавровое без скоса', corner: 'Угловое без скоса', lap: 'Нахлёсточное без скоса',
}
const jointShapes: Record<string, JointShape[]> = {
  стыковое: ['I', 'V', 'bevel'], butt: ['I', 'V', 'bevel'],
  тавровое: ['tee'], tee: ['tee'], угловое: ['corner'], corner: ['corner'],
  нахлёсточное: ['lap'], нахлесточное: ['lap'], lap: ['lap'],
}
const isFillet = (shape: JointShape) => ['tee', 'corner', 'lap'].includes(shape)
const shapeFields = (shape: JointShape) => fields.filter(({ key }) => {
  if (isFillet(shape)) return ['gap', 'leg1', 'leg2'].includes(key) || (shape === 'lap' && key === 'overlap')
  return !['leg1', 'leg2', 'overlap'].includes(key) && (shape !== 'I' || !['angle1', 'angle2', 'root1', 'root2'].includes(key))
})
const requiredFields = (shape: JointShape): GeometryParameter[] =>
  isFillet(shape) ? (shape === 'lap' ? ['gap', 'overlap'] : ['gap']) : ['gap', 'angle1', 'angle2', 'root1', 'root2']
const emptyParameters = (shape: JointShape): GeometryParameters => ({
  gap: null, angle1: shape === 'I' || isFillet(shape) ? 0 : null, angle2: shape === 'V' ? null : 0,
  root1: shape === 'I' || isFillet(shape) ? 0 : null, root2: shape === 'V' ? null : 0,
  weldWidth: null, reinforcement: null, rootReinforcement: null,
  ...(isFillet(shape) ? { leg1: null, leg2: null } : {}),
  ...(shape === 'lap' ? { overlap: null } : {}),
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
  const templates = useQuery({ queryKey: ['joint-templates'], queryFn: async () => (await api.get<JointTemplate[]>('/joint-templates/')).data })
  const geometries = useQuery({ queryKey: ['joint-geometries', seam?.id], enabled: Boolean(seam),
    queryFn: async () => (await api.get<JointGeometry[]>('/joint-geometries/', { params: { seam: seam?.id } })).data })
  const selected = (geometries.data ?? []).find((g) => g.id === draft.geometryId) ?? (saved?.id === draft.geometryId ? saved : null)
  const shapes = jointShapes[seam?.jointType.trim().toLowerCase() ?? ''] ?? []
  const supported = Boolean(seam && shapes.length && Number(seam.thickness1) > 0 && Number(seam.thickness2) > 0)
  const rules = (templates.data ?? []).flatMap((t) => t.rules.map((r) => ({ template: t, rule: r })))
  const available = rules.filter(({ template, rule }) => supported && shapes.includes(template.shape) && Number(seam?.thickness1) === Number(seam?.thickness2) &&
    Number(seam?.thickness1) >= Number(rule.thicknessMin) && Number(seam?.thickness1) <= Number(rule.thicknessMax) &&
    (process === 'tig' ? ['ИН', 'ИНп'].includes(rule.process) : process === 'mig' && ['ИП', 'УП'].includes(rule.process)))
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
            <FieldBox label="Нормативное соединение">{(id) => (
              <Select id={id} value={input.ruleId ?? ''} onChange={(e) => {
                const found = available.find(({ rule }) => rule.id === Number(e.target.value))
                if (!found) return edit({ ...input, ruleId: null })
                const parameters = emptyParameters(found.template.shape)
                for (const key of new Set([...requiredFields(found.template.shape), ...shapeFields(found.template.shape).map((field) => field.key)])) {
                  parameters[key] = found.rule.parameters[key]?.nominal ?? null
                }
                edit({ ...input, shape: found.template.shape, ruleId: found.rule.id, parameters })
              }}>
                <option value="">Нестандартное</option>
                {selectedRule && !available.some(({ rule }) => rule.id === selectedRule.rule.id) && <option value={selectedRule.rule.id} disabled>{selectedRule.template.designation} · {selectedRule.rule.process} (условия изменились)</option>}
                {available.map(({ template, rule }) => <option key={rule.id} value={rule.id}>{template.standard} · {template.designation} · {rule.process}</option>)}
              </Select>
            )}</FieldBox>
            <FieldBox label="Форма кромок">{(id) => <Select id={id} value={input.shape} disabled={input.ruleId !== null} onChange={(e) => {
              const shape = e.target.value as JointShape
              edit({ ...input, shape, parameters: emptyParameters(shape) })
            }}>{shapes.map((shape) => <option key={shape} value={shape}>{shapeNames[shape]}</option>)}</Select>}</FieldBox>
          </div>
          <div className="grid gap-x-3 sm:grid-cols-2 lg:grid-cols-4">
            {shapeFields(input.shape).map(({ key, label, unit }) => {
              const limit = selectedRule?.rule.parameters[key]
              return <FieldBox key={key} label={label} unit={unit} note={limit && limit.maximum !== undefined ? `${limit.minimum === undefined ? 'До' : `${limit.minimum}–`} ${limit.maximum}` : undefined}>{(id, describedBy) => (
                <DecimalInput id={id} aria-describedby={describedBy} digits={7} places={2} negative={key === 'reinforcement'} value={input.parameters[key] == null ? null : String(input.parameters[key])} onChange={(value) => edit({ ...input, parameters: { ...input.parameters, [key]: value } })} />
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
      {!input && svg && <figure className="grid gap-2"><img className="w-full max-w-5xl rounded-tile border border-border bg-white" alt="Сохранённые эскизы соединения" src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`} />{selected && <figcaption className="text-sm text-muted">{selected.variant} · ред. {selected.revision}{selected.context.normative && ` · ${selected.context.normative.standard} ${selected.context.normative.designation}`}</figcaption>}</figure>}
      {!input && !svg && !disabled && schematicShape && <figure className="grid max-w-5xl gap-2">
        <SketchFrame svg={schematic} loading={schematics.isFetching && !schematic} />
        <figcaption className="text-xs text-muted">{schematics.isError ? 'Не удалось загрузить схему соединения.' : 'Условная схема без размеров, не в масштабе. Создайте геометрию, чтобы задать параметры.'}</figcaption>
      </figure>}
      {(errors.geometryId || errors.geometryInput) && <p className="text-sm text-danger">{typeof errors.geometryId === 'string' ? errors.geometryId : typeof errors.geometryInput === 'string' ? errors.geometryInput : 'Проверьте параметры геометрии'}</p>}
    </div>
  )
}

function SketchFrame({ svg, loading = false }: { svg: string | undefined; loading?: boolean }) {
  return <div className="relative aspect-[1000/280] w-full overflow-hidden rounded-tile border border-border bg-white" aria-busy={loading}>
    {svg && <img className="h-full w-full object-contain" alt="Подготовленные кромки и готовое сварное соединение" src={`data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`} />}
    {loading && <div className="absolute inset-0 grid place-items-center bg-white/80">
      <div className="flex items-center gap-2 rounded-control bg-white px-3 py-2 text-sm text-muted">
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

  const complete = requiredFields(shape).every((key) => {
    const value = parameters[key]
    return value != null && String(value).trim() !== '' && Number.isFinite(Number(value))
  })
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
        <p className={previewError ? 'text-danger' : 'text-muted'}>{previewError || (!complete ? 'Заполните обязательные размеры.' : '')}</p>
        {!current && <p className="text-xs text-muted">{displayed ? 'Последний корректный эскиз.' : schematicError && !schematic ? 'Не удалось загрузить схему.' : 'Условная схема без размеров, не в масштабе.'}</p>}
        {current?.section.grooveAreaMm2 != null && <p className="text-muted">Площадь между кромками: {current.section.grooveAreaMm2.toLocaleString('ru-RU', { maximumFractionDigits: 2 })} мм²</p>}
      </>}
    </div>
    <p className="text-xs text-muted">{isFillet(shape) ? 'Позиция 1 — нижняя деталь. Катеты задают условный контур одностороннего шва. Нормативы для этой формы пока не загружены.' : 'Контур готового шва — проектная аппроксимация по введённым размерам. Проплавление и отдельные проходы не моделируются.'}</p>
  </div>
}
