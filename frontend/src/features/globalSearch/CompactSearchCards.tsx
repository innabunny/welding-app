import { ArrowUpRight, FileText } from 'lucide-react'
import type { EngineeringSource } from '@/shared/api/weldingCards'
import { groupCards } from './compactAnswer'

interface Props {
  cards: EngineeringSource[]
  onOpenCard: (path: string) => void
}

export function CompactSearchCardLinks({ cards, onOpenCard }: Props) {
  return (
    <div className="flex flex-wrap gap-2">
      {cards.map((card) => (
        <button key={card.id} type="button" onClick={() => onOpenCard(`/cards/${card.id}`)}
          aria-label={`Открыть карту ${card.cardNo}`}
          className="inline-flex min-h-9 cursor-pointer items-center gap-1.5 rounded-control bg-primary-soft px-3 py-1.5 text-sm font-semibold text-primary transition-colors hover:bg-primary/15 hover:underline focus-visible:outline-2 focus-visible:outline-primary">
          <FileText className="size-4 shrink-0" aria-hidden />
          {card.cardNo || `Карта № ${card.id}`}
          {card.thickness && <span className="font-normal">· {card.thickness} мм</span>}
          <ArrowUpRight className="size-3.5 shrink-0" aria-hidden />
        </button>
      ))}
    </div>
  )
}

export function CompactSearchCards({ cards, onOpenCard }: Props) {
  return (
    <div className="divide-y divide-border">
      {groupCards(cards).map(({ method, cards: group }) => (
        <section key={method} className="space-y-2 py-3 first:pt-0 last:pb-0">
          <h4 className="text-sm font-semibold text-text">{method} <span className="font-normal text-muted">· {group.length}</span></h4>
          <CompactSearchCardLinks cards={group} onOpenCard={onOpenCard} />
        </section>
      ))}
    </div>
  )
}
