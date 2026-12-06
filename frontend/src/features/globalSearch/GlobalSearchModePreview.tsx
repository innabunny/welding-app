import { ArrowUpRight, BookOpenText, ChartNoAxesCombined, FileText, FlaskConical } from 'lucide-react'
import type { EngineeringAnswer } from '@/shared/api/weldingCards'
import type { ModeQuery } from './modeQuery'

interface Props {
  query: ModeQuery
  data?: EngineeringAnswer
  isLoading: boolean
  isError: boolean
  onOpenCard: (path: string) => void
  onSelectMaterial: (material: string) => void
}

/** Аналитический ответ, а не каталог карточек. Каждое число из Django API. */
export function GlobalSearchModePreview({ query, data, isLoading, isError, onOpenCard, onSelectMaterial }: Props) {
  const missing = [
    !query.process && 'способ сварки (например, TIG)',
    !query.material && 'марку материала (например, 12Х18Н10Т)',
    !query.thickness && 'толщину в мм (например, 8 мм)',
  ].filter(Boolean)

  if (missing.length) {
    return (
      <section className="rounded-control border border-border bg-surface-2/50 p-5 text-base text-text">
        <p className="font-semibold">Для анализа технологии уточните:</p>
        <p className="mt-2 text-muted">{missing.join(', ')}.</p>
        <p className="mt-3 text-sm text-muted">Пример: «Как сварить TIG 12Х18Н10Т толщиной 8 мм?»</p>
      </section>
    )
  }
  if (isLoading) {
    return <p role="status" className="py-10 text-center text-base text-muted">Анализируем найденные технологии…</p>
  }
  if (isError) {
    return <p role="alert" className="rounded-control border border-danger/30 bg-danger-soft p-5 text-base text-danger">Не удалось получить анализ из базы. Попробуйте ещё раз.</p>
  }
  if (!data?.found || !data.source) {
    return (
      <section className="rounded-control border border-border bg-surface-2/50 p-5 text-base text-text">
        <p className="font-semibold">{data?.materialRecognized === false ? 'Марка не найдена в справочнике' : 'Сопоставимых технологий не найдено'}</p>
        <p className="mt-2 text-sm text-muted">{data?.summary ?? 'Для выбранных условий в базе пока нет данных.'}</p>
        {Boolean(data?.suggestedMaterials?.length) && (
          <div className="mt-3 flex flex-wrap items-center gap-2">
            <span className="text-sm text-muted">Возможно, имелось в виду:</span>
            {data?.suggestedMaterials.map((mark) => (
              <button type="button" key={mark} onClick={() => onSelectMaterial(mark)}
                className="cursor-pointer rounded-control border border-primary/40 px-3 py-1.5 text-sm text-primary hover:bg-primary-soft">
                {mark}
              </button>
            ))}
          </div>
        )}
      </section>
    )
  }

  const source = data.source
  return (
    <article aria-label="Инженерный анализ технологий" className="space-y-5 text-base text-text">
      <header className="space-y-3">
        <h3 className="flex items-center gap-2 text-lg font-semibold">
          <BookOpenText className="size-5 text-primary" aria-hidden />
          Анализ накопленных технологий
        </h3>
        <p className="leading-relaxed">{data.summary}</p>
        <div className="flex flex-wrap gap-2 text-sm">
          <span className="rounded-tag border border-border bg-surface-2 px-2.5 py-1">
            {data.matchKind === 'exact' ? 'Точное совпадение по толщине' : 'Близкая толщина — аналог'}
          </span>
          <span className="rounded-tag border border-border bg-surface-2 px-2.5 py-1">
            {data.releasedCount} выпущенных · {data.totalCount} найдено
          </span>
          {data.isDemo && (
            <span className="inline-flex items-center gap-1 rounded-tag border border-warning/40 bg-warning-soft px-2.5 py-1 text-warning">
              <FlaskConical className="size-4" aria-hidden /> Учебные данные
            </span>
          )}
          {data.isDraftOnly && (
            <span className="rounded-tag border border-warning/40 bg-warning-soft px-2.5 py-1 text-warning">Только черновики</span>
          )}
        </div>
      </header>

      <section className="space-y-2">
        <h4 className="font-semibold">Условия выбранной технологии</h4>
        {data.facts.map((fact, i) => <p key={`${i}:${fact}`} className="leading-relaxed text-text">{fact}</p>)}
      </section>

      <section className="space-y-2">
        <h4 className="flex items-center gap-2 font-semibold"><ChartNoAxesCombined className="size-4 text-primary" aria-hidden />
          Что показывает сравнение
        </h4>
        {data.statistics.map((fact, i) => <p key={`${i}:${fact}`} className="leading-relaxed">{fact}</p>)}
      </section>

      <section className="space-y-3">
        <h4 className="font-semibold">Режимы по проходам из карты {source.cardNo}</h4>
        {data.passes.map((weldPass) => (
          <div key={weldPass.no} className="rounded-control border border-border bg-surface-2/40 p-3 sm:p-4">
            <h5 className="font-semibold">Проход {weldPass.no}</h5>
            {weldPass.details.length > 0 ? (
              <p className="mt-2 leading-relaxed">{weldPass.details.join('; ')}.</p>
            ) : (
              <p className="mt-2 text-sm text-muted">Числовые параметры в этом проходе не заполнены.</p>
            )}
            {weldPass.medians.length > 0 && (
              <div className="mt-3 border-t border-border pt-3 text-sm text-muted">
                <p className="font-semibold">Для сравнения: медианные границы по сопоставимым картам</p>
                <p className="mt-1 leading-relaxed">{weldPass.medians.map((item) => `${item.label.toLowerCase()} ${item.range} (${item.samples} карт)`).join('; ')}.</p>
              </div>
            )}
          </div>
        ))}
      </section>

      <section className="space-y-2 border-t border-border pt-4">
        <h4 className="font-semibold">Вывод</h4>
        <p className="leading-relaxed">{data.conclusion}</p>
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
          <span className="inline-flex items-center gap-1.5 text-sm text-muted">
            <FileText className="size-4" aria-hidden /> Источник: {source.cardNo}, ред. {source.revision} · {source.isReleased ? 'выпущена' : 'черновик'}
          </span>
          <button type="button" onClick={() => onOpenCard(`/cards/${source.id}`)}
            className="inline-flex cursor-pointer items-center gap-2 rounded-control border border-primary/40 bg-surface px-4 py-2.5 font-semibold text-primary hover:bg-primary-soft">
            Открыть карту <ArrowUpRight className="size-4" aria-hidden />
          </button>
        </div>
      </section>

      {data.sources.length > 1 && (
        <details className="rounded-control border border-border p-3 text-sm">
          <summary className="cursor-pointer font-semibold text-text">Все использованные и найденные источники ({data.sources.length})</summary>
          <ul className="mt-3 space-y-2">
            {data.sources.map((card) => (
              <li key={card.id} className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-2">
                <span>{card.cardNo} · {card.method} · {card.thickness} мм · {card.isReleased ? 'выпущена' : 'черновик'}{card.isDemo ? ' · учебная' : ''}</span>
                <button type="button" onClick={() => onOpenCard(`/cards/${card.id}`)} className="cursor-pointer font-semibold text-primary hover:underline">
                  Открыть
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </article>
  )
}
