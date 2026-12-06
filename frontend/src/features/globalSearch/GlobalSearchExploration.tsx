import { ArrowUpRight, BookOpenText, FlaskConical } from 'lucide-react'
import type { EngineeringExploreAnswer } from '@/shared/api/weldingCards'
import type { ModeQuery } from './modeQuery'

interface Props {
  query: ModeQuery
  data?: EngineeringExploreAnswer
  isLoading: boolean
  isError: boolean
  onOpenCard: (path: string) => void
  onSelectMaterial: (material: string) => void
}

/** Ответ по конкретному вопросу. Сами значения всегда приходят из Django. */
export function GlobalSearchExploration({ query, data, isLoading, isError, onOpenCard, onSelectMaterial }: Props) {
  if (!query.material) {
    return (
      <section className="rounded-control border border-border bg-surface-2/50 p-5 text-base text-text">
        <p className="font-semibold">Уточни марку материала</p>
        <p className="mt-2 leading-relaxed text-muted">
          {query.materialFamily === 'stainless'
            ? '«Нержавейка» — целая группа сталей. Для анализа нужна конкретная марка, например 12Х18Н10Т.'
            : 'В запросе не удалось однозначно определить марку. Укажи обозначение из справочника материалов.'}
        </p>
      </section>
    )
  }
  if (isLoading) {
    return <p role="status" className="py-10 text-center text-base text-muted">Анализируем имеющиеся карты…</p>
  }
  if (isError) {
    return <p role="alert" className="rounded-control border border-danger/30 bg-danger-soft p-5 text-base text-danger">Не удалось получить ответ от сервера.</p>
  }
  return (
    <article aria-label="Ответ по технологическим картам" className="space-y-5 text-base text-text">
      <h3 className="flex items-center gap-2 text-lg font-semibold">
        <BookOpenText className="size-5 text-primary" aria-hidden /> Анализ технологического опыта
      </h3>
      <p className="leading-relaxed">{data?.lead ?? 'Нет результатов анализа.'}</p>
      {!data?.materialRecognized && Boolean(data?.suggestedMaterials?.length) && (
        <div className="flex flex-wrap gap-2">
          {data?.suggestedMaterials.map((material) => (
            <button type="button" key={material} onClick={() => onSelectMaterial(material)}
              className="cursor-pointer rounded-control border border-primary/40 px-3 py-1.5 text-sm text-primary hover:bg-primary-soft">
              Искать «{material}»
            </button>
          ))}
        </div>
      )}
      {data?.findings && data.findings.length > 0 && (
        <section className="space-y-2">
          <h4 className="font-semibold">Что удалось установить</h4>
          {data.findings.map((line, i) => <p key={`${i}:${line}`} className="leading-relaxed">{line}</p>)}
        </section>
      )}
      {data?.examples && data.examples.length > 0 && (
        <section className="space-y-3">
          <h4 className="font-semibold">Варианты технологии по сопоставимым условиям</h4>
          {data.examples.map(({ source, description, details, comparableCount, passCount, orientations, sources, context }) => (
            <div key={source.id} className="space-y-3 rounded-control border border-border bg-surface-2/40 p-3 sm:p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h5 className="font-semibold">{source.method}</h5>
                <span className="text-sm text-muted">{source.isReleased ? 'Выпущена' : 'Черновик'}{source.isDemo ? ' · учебная' : ''}</span>
              </div>
              <p className="leading-relaxed text-sm">{description}</p>
              <p className="text-sm text-muted">Проходов: {passCount} · источников в группе: {comparableCount}</p>
              {orientations?.map((pass) => (
                <section key={pass.no} className="space-y-2 border-t border-border pt-3">
                  <h6 className="font-semibold">Проход {pass.no}{query.goal === 'root' ? ' — возможный корневой' : ''}</h6>
                  {pass.parameters.length > 0 ? (
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                      {pass.parameters.map((parameter) => (
                        <div key={parameter.label} className="rounded-control border border-border p-3">
                          <p className="text-sm text-muted">{parameter.label}</p>
                          <p className="text-lg font-semibold">{parameter.value}</p>
                          <p className="text-xs text-muted">{parameter.samples > 1 ? 'Медианный ориентир' : parameter.kind === 'observed' ? 'Значение карты' : 'Середина диапазона одной карты'}</p>
                          <p className="text-xs text-muted">{parameter.kind === 'observed' ? 'Значения в картах (мин–макс)' : parameter.samples > 1 ? 'Медианные границы' : 'Диапазон одной карты'}: {parameter.range} · карт: {parameter.samples}</p>
                        </div>
                      ))}
                    </div>
                  ) : <p className="text-sm text-muted">Нет заполненных полных диапазонов для расчёта.</p>}
                  {pass.fillers.map((line) => <p key={line} className="text-sm">{line}</p>)}
                </section>
              ))}
              {Boolean(orientations?.length) && <p className="text-xs text-muted">Расчётный ориентир, не утверждённый режим. Значения отдельных параметров не гарантируют совместимость.</p>}
              {!orientations?.length && details.map((line, index) => <p key={`${index}:${line}`} className="text-sm leading-relaxed">{line}.</p>)}
              <details className="rounded-control border border-border p-3 text-sm">
                <summary className="cursor-pointer font-semibold">Исходный режим и карты ({sources?.length ?? 1})</summary>
                <p className="mt-2 font-semibold">Пример из одной карты: {source.cardNo}</p>
                {context?.map((line) => <p key={line} className="mt-1 text-muted">{line}</p>)}
                {details.map((line, index) => <p key={`${index}:${line}`} className="mt-1 leading-relaxed">{line}.</p>)}
                {(sources ?? [source]).map((card) => (
                  <button key={card.id} type="button" onClick={() => onOpenCard(`/cards/${card.id}`)}
                    className="mt-2 flex cursor-pointer items-center gap-2 text-primary hover:underline">
                    {card.cardNo} <ArrowUpRight className="size-4" aria-hidden />
                  </button>
                ))}
              </details>
            </div>
          ))}
        </section>
      )}
      {Boolean(data?.limitations?.length) && (
        <section className="space-y-2 border-t border-border pt-3 text-sm text-muted">
          <h4 className="font-semibold text-text">Ограничения и условия применения</h4>
          {data?.limitations.map((line, i) => <p key={`${i}:${line}`} className="leading-relaxed">{line}</p>)}
        </section>
      )}
      {data?.examples.some((item) => item.source.isDemo) && (
        <p className="flex items-center gap-1.5 text-sm text-warning"><FlaskConical className="size-4" aria-hidden /> Учебные данные</p>
      )}
    </article>
  )
}
