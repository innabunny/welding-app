import { ArrowUpRight, FileText } from 'lucide-react'
import type { ModePreviewCard, ModePreviewResponse } from '@/shared/api/weldingCards'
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
  // Совместимость с более старым backend: там есть одна source, но нет cards.
  const cards: ModePreviewCard[] = data?.cards ?? (
    data?.source ? [{ ...data.source, passes: data.passes }] : []
  )

  if (cards.length === 0) {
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

  return (
    <section aria-label="Результаты поиска режимов" className="space-y-3">
      <h3 className="flex items-center gap-2 text-lg font-semibold text-text">
        <FileText className="size-5 text-primary" aria-hidden />
        Найдено карт: {data?.count ?? cards.length}
      </h3>
      {cards.map((card) => (
        <div key={card.id} className="rounded-control border border-border bg-surface p-4 sm:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="text-base font-semibold text-text">Карта {card.cardNo}, ред. {card.revision}</h4>
            <span className="rounded-tag border border-border bg-surface-2 px-3 py-1 text-sm font-medium text-text">
              {card.isReleased ? 'Выпущена' : 'Черновик'}
            </span>
          </div>
          <p className="mt-2 text-base text-text">{card.material} · {card.thickness} мм · {card.methodName}</p>
          <p className="mt-1 text-sm text-muted">Оборудование: {card.equipmentName || 'не указано'}</p>
          <div className="mt-4 overflow-x-auto rounded-control border border-border bg-surface">
            <table className="w-full min-w-[560px] text-left text-sm sm:text-base">
              <thead className="border-b border-border bg-surface-2 text-sm text-muted">
                <tr>
                  <th className="px-3 py-3">Проход</th>
                  <th className="px-3 py-3">Ток</th>
                  <th className="px-3 py-3">Напряжение</th>
                  <th className="px-3 py-3">Скорость</th>
                  <th className="px-3 py-3">Газ</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {card.passes.map((pass) => (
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
          {card.passes.some((pass) => pass.wireSpeedMin != null || pass.wireSpeedMax != null) && (
            <p className="mt-3 text-sm text-text">
              Подача проволоки: {card.passes.map((pass) => `№${pass.no}: ${range(pass.wireSpeedMin, pass.wireSpeedMax, 'м/мин')}`).join('; ')}
            </p>
          )}
          <button
            type="button"
            onClick={() => onOpenCard(`/cards/${card.id}`)}
            className="mt-4 inline-flex cursor-pointer items-center gap-2 rounded-control border border-primary/40 bg-surface px-4 py-2.5 text-base font-semibold text-primary hover:bg-primary-soft"
          >
            Открыть карту
            <ArrowUpRight className="size-4" aria-hidden />
          </button>
        </div>
      ))}
    </section>
  )
}
