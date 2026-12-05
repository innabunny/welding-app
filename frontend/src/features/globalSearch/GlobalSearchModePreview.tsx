import { ArrowUpRight, AlertTriangle, FileText } from 'lucide-react'
import type { ModePreviewResponse } from '@/shared/api/weldingCards'
import type { ModeQuery } from './modeQuery'

interface Props {
  query: ModeQuery
  data?: ModePreviewResponse
  isLoading: boolean
  isError: boolean
  onOpenCard: (path: string) => void
  onSelectMaterial: (material: string) => void
}

function range(min: number | string | null, max: number | string | null, unit: string): string {
  const readable = (value: number | string) => {
    const n = Number(value)
    return Number.isFinite(n) ? n.toLocaleString('ru-RU', { maximumFractionDigits: 3 }) : String(value)
  }
  if (min == null && max == null) return '—'
  if (min == null) return max == null ? '—' : `до ${readable(max)} ${unit}`
  if (max == null) return `от ${readable(min)} ${unit}`
  return `${readable(min)}${Number(min) === Number(max) ? '' : `–${readable(max)}`} ${unit}`
}

/** Режимы — только значения из карты, никакой выдуманной статистики. */
export function GlobalSearchModePreview({ query, data, isLoading, isError, onOpenCard, onSelectMaterial }: Props) {
  const missing = [
    !query.process && 'способ сварки (например, TIG)',
    !query.material && 'марку материала (например, 12Х18Н10Т)',
    !query.thickness && 'толщину в мм (например, 8 мм)',
  ].filter(Boolean)

  if (missing.length) {
    return (
      <div className="rounded-control border border-border bg-surface-2/50 p-5 text-base text-text">
        <p className="font-semibold">Для подбора режима уточните:</p>
        <p className="mt-2 text-muted">{missing.join(', ')}.</p>
        <p className="mt-3 text-sm text-muted">Пример: «Подбери режим TIG для 12Х18Н10Т толщиной 8 мм».</p>
      </div>
    )
  }

  if (isLoading) {
    return <p role="status" className="py-10 text-center text-base text-muted">Подбираем параметры из технологических карт…</p>
  }
  if (isError) {
    return <p role="alert" className="rounded-control border border-danger/30 bg-danger-soft p-5 text-base text-danger">Не удалось получить параметры из базы. Попробуйте ещё раз.</p>
  }
  if (!data?.source) {
    return (
      <div className="rounded-control border border-border bg-surface-2/50 p-5 text-base text-text">
        <p className="font-semibold">{data?.materialRecognized === false ? 'Марка не найдена в справочнике' : 'Точного совпадения в базе нет'}</p>
        <p className="mt-2 text-sm text-muted">{data?.materialRecognized === false
          ? 'Проверьте обозначение материала. Мы не заменяем марки автоматически.'
          : 'Для выбранных способа, марки материала и толщины нет карты с заполненными параметрами проходов. Другие материалы и толщины автоматически не подставляем.'}</p>
        {Boolean(data?.suggestedMaterials?.length) && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span className="text-sm text-muted">Возможно, имелось в виду:</span>
            {data?.suggestedMaterials?.map((mark) => (
              <button type="button" key={mark} onClick={() => onSelectMaterial(mark)}
                className="cursor-pointer rounded-control border border-primary/40 px-3 py-1.5 text-sm text-primary hover:bg-primary-soft">
                {mark}
              </button>
            ))}
          </div>
        )}
      </div>
    )
  }

  const source = data.source
  return (
    <section aria-label="Ориентировочные параметры сварки" className="space-y-4">
      <div className="rounded-control border border-primary/30 bg-primary-soft p-4 sm:p-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 text-lg font-semibold text-text">
            <FileText className="size-5 text-primary" aria-hidden />
            Ориентировочные параметры
          </h3>
          <span className="rounded-tag border border-border bg-surface px-3 py-1 text-sm font-medium text-text">
            {source.isReleased ? 'Выпущенная карта' : 'ЧЕРНОВИК'}
          </span>
        </div>
        <p className="mt-2 text-base text-text">{source.material} · {source.thickness} мм · {source.methodName}</p>
        <p className="mt-1 text-sm text-muted">Оборудование: {source.equipmentName || 'не указано'} · совпадающих карт: {data.count}</p>
        <div className="mt-4 overflow-x-auto rounded-control border border-border bg-surface">
          <table className="w-full min-w-[560px] text-left text-sm sm:text-base">
            <thead className="border-b border-border bg-surface-2 text-sm text-muted">
              <tr><th className="px-3 py-3">Проход</th><th className="px-3 py-3">Ток</th><th className="px-3 py-3">Напряжение</th><th className="px-3 py-3">Скорость</th><th className="px-3 py-3">Газ</th></tr>
            </thead>
            <tbody className="divide-y divide-border">
              {data.passes.map((pass) => (
                <tr key={pass.no} className="text-text">
                  <td className="px-3 py-3 font-semibold">{pass.no}</td>
                  <td className="whitespace-nowrap px-3 py-3">{range(pass.currentMin, pass.currentMax, 'А')}</td>
                  <td className="whitespace-nowrap px-3 py-3">{range(pass.voltageMin, pass.voltageMax, 'В')}</td>
                  <td className="whitespace-nowrap px-3 py-3">{range(pass.speedMin, pass.speedMax, 'м/ч')}</td>
                  <td className="whitespace-nowrap px-3 py-3">{range(pass.gasFlowMin, pass.gasFlowMax, 'л/мин')}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {data.passes.some((pass) => pass.wireSpeedMin != null || pass.wireSpeedMax != null) && (
          <p className="mt-3 text-sm text-text">Подача проволоки по проходам: {data.passes.map((pass) => `№${pass.no}: ${range(pass.wireSpeedMin, pass.wireSpeedMax, 'м/мин')}`).join('; ')}</p>
        )}
        <button
          type="button"
          onClick={() => onOpenCard(`/cards/${source.id}`)}
          className="mt-4 inline-flex cursor-pointer items-center gap-2 rounded-control border border-primary/40 bg-surface px-4 py-2.5 text-base font-semibold text-primary hover:bg-primary-soft"
        >
          Открыть источник: карта {source.cardNo}, ред. {source.revision}
          <ArrowUpRight className="size-4" aria-hidden />
        </button>
      </div>
      <div className="flex items-start gap-2 rounded-control border border-border bg-surface-2/60 p-4 text-sm text-muted">
        <AlertTriangle className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden />
        <p>{source.isReleased
          ? 'Это значения из одной найденной выпущенной карты, а не утверждённый режим для другого соединения. Перед применением технолог проверяет геометрию, положение, оборудование и остальные условия.'
          : 'Источник — черновик. Значения приведены только для ознакомления и не разрешены к использованию в производстве. Требуется проверка и выпуск технологической карты.'}</p>
      </div>
    </section>
  )
}
