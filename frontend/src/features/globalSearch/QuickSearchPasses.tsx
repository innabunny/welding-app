import type { QuickPassRow } from './compactAnswer'

/** Одна строка на проход, никаких отдельных карточек на каждый показатель. */
export function QuickSearchPasses({ rows }: { rows: QuickPassRow[] }) {
  if (!rows.length) return null
  return <dl className="divide-y divide-border border-y border-border text-sm">
    {rows.map(({ no, details }) => <div key={no} className="grid gap-1 py-2 sm:grid-cols-[90px_minmax(0,1fr)]">
      <dt className="font-semibold text-text">Проход {no}</dt>
      <dd className="min-w-0 leading-relaxed text-text">{details.join(' · ')}</dd>
    </div>)}
  </dl>
}

export function QuickSearchComparison({ rows }: { rows: QuickPassRow[] }) {
  if (!rows.length) return null
  return <details className="text-sm">
    <summary className="cursor-pointer font-medium text-primary hover:underline">Сравнение сопоставимых карт</summary>
    <div className="mt-2 space-y-2">
      <p className="text-xs text-muted">Статистика для сравнения, не отдельный режим сварки.</p>
      <QuickSearchPasses rows={rows} />
    </div>
  </details>
}
