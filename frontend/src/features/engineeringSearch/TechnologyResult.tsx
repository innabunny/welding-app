import { ArrowUpRight, FileText } from 'lucide-react'
import { Link } from 'react-router'
import { useState } from 'react'
import { useWeldingCard, useOperation, useSeam } from '@/features/weldingCards/queries'
import { isMethodCode, modeOf, readText, rangeProps, formatOf } from '@/features/weldingCards/fields'
import { num } from '@/features/weldingCards/format'
import { sheetFieldsFor, type FieldSpec } from '@/shared/config/methodFields'
import type { WeldingCard, WeldPass } from '@/shared/types/weldingCards'
import { JointSketchImage } from '@/shared/ui/JointSketchImage'
import { Panel } from '@/shared/ui/Card'
import { EmptyState, ErrorState, SkeletonRows } from '@/shared/ui/States'
import { Table, Th, Td, Tr } from '@/shared/ui/Table'
import { paths } from '@/layouts/navigation'
import { cn } from '@/shared/lib/cn'
import { QuickSearchComparison } from '@/features/globalSearch/QuickSearchPasses'
import { methodOptions, selectOption, type TechnologyOption } from './selection'

function range(lo: string | null, hi: string | null): string {
  const a = num(lo), b = num(hi)
  if (!a && !b) return '—'
  if (!a) return `до ${b}`
  if (!b) return `от ${a}`
  return a === b ? a : `${a}–${b}`
}

function passValue(field: FieldSpec, pass: WeldPass): string {
  if (field.key === 'speed') return range(pass.speedMin ?? null, pass.speedMax ?? null)
  if (field.key === 'pass_filler_id') return pass.fillerText || '—'
  if (field.range) {
    const [lo, hi] = rangeProps(field)
    const value = range(readText(pass, field, lo), readText(pass, field, hi))
    return field.key === 'speed_raw' && value !== '—' && pass.speedUnitName ? `${value} ${pass.speedUnitName}` : value
  }
  const raw = readText(pass, field)
  return (formatOf(field).kind === 'decimal' ? num(raw) : raw) || '—'
}

function PassTable({ card, firstOnly }: { card: WeldingCard; firstOnly: boolean }) {
  const ordered = [...card.passes].sort((a, b) => a.no - b.no)
  const passes = firstOnly ? ordered.slice(0, 1) : ordered
  const fields = isMethodCode(card.methodId) ? sheetFieldsFor(card.methodId, 'pass', modeOf(card.weldingMode)) : []
  const columns = fields.filter((field) => passes.some((pass) => passValue(field, pass) !== '—'))
    .filter((field) => field.key !== 'speed_raw' || passes.some((pass) => !pass.speedMin && !pass.speedMax))
  if (!passes.length || !columns.length) return <p className="text-sm text-muted">Параметры проходов в карте не заполнены.</p>
  return <Table aria-label="Режимы сварки по проходам">
    <thead><tr><Th>Проход</Th>{columns.map((field) => <Th key={field.key} className="whitespace-normal min-w-[72px]">{field.label.replace(/\s*\(от–до\)$/u, '')}{field.unit && field.key !== 'speed_raw' ? `, ${field.unit}` : ''}</Th>)}</tr></thead>
    <tbody>{passes.map((pass) => <Tr key={pass.no}><Td className="font-semibold">{pass.no}</Td>{columns.map((field) => <Td key={field.key} className="tabular-nums">{passValue(field, pass)}</Td>)}</Tr>)}</tbody>
  </Table>
}

const side = (material: string, thickness: string | null) => `${material || 'Материал не указан'} · ${thickness === null ? 'толщина не указана' : `${num(thickness)} мм`}`

function SourceResult({ option, firstOnly }: { option: TechnologyOption; firstOnly: boolean }) {
  const result = useWeldingCard(option.source.id)
  const operation = useOperation(result.data?.operationId ?? null)
  const seam = useSeam(operation.data?.seamId)
  if (result.isPending) return <Panel title="Ориентировочный режим"><SkeletonRows rows={3} /></Panel>
  if (result.isError) return <Panel title="Ориентировочный режим"><ErrorState error={result.error} onRetry={() => void result.refetch()} /></Panel>
  const card = result.data
  const context = [card.equipmentName, card.weldingMode, seam.data?.jointType].filter(Boolean).join(' · ')
  const materials = [ ['Присадка', card.fillerText], ['Электрод', card.tungstenText], ['Защитный газ', card.shieldGasText], ['Газ на поддув', card.backingGasText], ['Плазмообразующий газ', card.plasmaGasText], ['Флюс', card.fluxText], ['Термообработка', card.heatTreatment] ].filter(([, value]) => value)
  return <div className="grid min-w-0 items-start gap-[18px] xl:grid-cols-[minmax(0,13fr)_minmax(0,7fr)]">
    <Panel title={firstOnly ? 'Параметры первого прохода' : 'Ориентировочный режим'} subtitle={card.methodName} className="min-w-0" action={<Link to={`${paths.cards}/${card.id}`} className="inline-flex items-center gap-1 text-sm font-semibold text-primary hover:underline">{card.cardNo}<ArrowUpRight className="size-4" aria-hidden /></Link>}>
      <div className="mb-4 space-y-1 text-sm">
        <p>{side(card.material1Marka, card.seamThickness1)}{(card.material2Marka || card.seamThickness2 !== null) && <> / {side(card.material2Marka, card.seamThickness2)}</>}</p>
        {context && <p className="text-muted">{context}</p>}
        <p className="text-muted">Проходов: {card.passes.length} · карт в группе: {option.sources.length}</p>
        <p className="text-muted">{card.partNumber} · шов {card.seamNumber} · оп. {card.operationNumber}</p>
      </div>
      <PassTable card={card} firstOnly={firstOnly} />
      {materials.length > 0 && <dl className="mt-4 grid gap-2 border-t border-border pt-3 sm:grid-cols-2">{materials.map(([label, value]) => <div key={label} className="text-sm"><dt className="text-xs text-muted">{label}</dt><dd>{value}</dd></div>)}</dl>}
      <p className="mt-3 text-xs text-muted">Режим взят целиком из выбранной карты. Применимость к новой детали проверяет технолог.{firstOnly && ' Назначение первого прохода в карте не задано.'}</p>
    </Panel>
    <Panel title="Эскиз соединения" subtitle={`Из карты ${card.cardNo}`} className="min-w-0">
      {card.grooveSvg ? <JointSketchImage svg={card.grooveSvg} alt={`Эскиз разделки карты ${card.cardNo}`} className="max-h-64 w-full rounded-control border border-border bg-surface object-contain p-2" /> : <EmptyState title="Эскиз не заполнен" description="В исходной карте нет сохранённого эскиза." />}
      <dl className="mt-3 space-y-2 text-sm">
        {([['Разделка', card.grooveType === 'I' ? 'Без скоса' : card.grooveType === 'V' ? 'V-образная' : card.grooveType], ['Угол', card.grooveAngle == null ? '' : `${num(card.grooveAngle)}°`], ['Зазор', card.grooveGap == null ? '' : `${num(card.grooveGap)} мм`], ['Притупление', card.grooveRoot == null ? '' : `${num(card.grooveRoot)} мм`], ['Ширина шва f', card.grooveWidth == null ? '' : `${num(card.grooveWidth)} мм`], ['Усиление', card.grooveCap == null ? '' : `${num(card.grooveCap)} мм`], ['Обратное усиление', card.grooveRootCap == null ? '' : `${num(card.grooveRootCap)} мм`]]).filter(([, value]) => value).map(([label, value]) => <div key={label} className="flex justify-between gap-3"><dt className="text-muted">{label}</dt><dd className="font-medium">{value}</dd></div>)}
      </dl>
    </Panel>
  </div>
}

export function TechnologyResult({ options, firstOnly, nearby }: { options: TechnologyOption[]; firstOnly: boolean; nearby: boolean }) {
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const selected = selectOption(options, selectedId)
  if (!selected) return null
  return <div className="space-y-[18px]">
    {nearby && <p className="text-sm text-muted">Точного совпадения по толщине нет. Показаны ближайшие аналоги.</p>}
    <SourceResult option={selected} firstOnly={firstOnly} />
    <Panel title="Найденные технологии" subtitle="Выберите способ и условия для просмотра режима">
      <div className="divide-y divide-border">
        {methodOptions(options).map(({ method, options: group }) => <section key={method} className="space-y-2 py-3 first:pt-0 last:pb-0">
          <h3 className="text-sm font-semibold">{method}</h3>
          <div className="flex flex-wrap gap-2">{group.map((option) => <button type="button" key={option.source.id} aria-pressed={option.source.id === selected.source.id} onClick={() => setSelectedId(option.source.id)} className={cn('rounded-control border px-3 py-2 text-left text-sm transition-colors', option.source.id === selected.source.id ? 'border-primary bg-primary-soft text-primary' : 'border-border hover:border-primary')}>
            <span className="block font-semibold">{option.source.cardNo} · {option.source.thickness} мм</span><span className="block text-xs text-muted">{option.context}</span>
          </button>)}</div>
        </section>)}
      </div>
    </Panel>
    <Panel title="Источники выбранного варианта" subtitle="Карты, использованные для выбранного варианта">
      {selected.comparison.length > 0 && <div className="mb-3"><QuickSearchComparison rows={selected.comparison} /></div>}
      <div className="flex flex-wrap gap-2">{selected.sources.map((source) => <Link key={source.id} to={`${paths.cards}/${source.id}`} className="inline-flex items-center gap-2 rounded-control bg-primary-soft px-3 py-2 text-sm font-semibold text-primary hover:underline"><FileText className="size-4" aria-hidden />{source.cardNo}<ArrowUpRight className="size-3.5" aria-hidden /></Link>)}</div>
    </Panel>
  </div>
}
