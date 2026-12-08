import { ArrowDown, ArrowUp, ArrowUpDown } from 'lucide-react'
import { useMemo } from 'react'
import { useNavigate } from 'react-router'
import { formatDate } from '@/shared/lib/format'
import type { WeldingCardListItem } from '@/shared/types/weldingCards'
import { Badge } from '@/shared/ui/Badge'
import { Td, Th, Tr } from '@/shared/ui/Table'
import { materialsText, thicknessText } from './format'
import { sortCards, type CardSort, type CardSortKey } from './cardSort'

const columns: { key: CardSortKey; label: string; numeric?: boolean; title?: string }[] = [
  { key: 'cardNo', label: '№ карты' },
  { key: 'partNumber', label: 'Деталь', title: 'Сортировать по номеру детали' },
  { key: 'operationNumber', label: 'Операция' },
  { key: 'seamNumber', label: 'Шов' },
  { key: 'thickness', label: 'Толщина, мм', numeric: true, title: 'Сортировать по большей толщине сторон, затем по меньшей' },
  { key: 'materials', label: 'Материалы' },
  { key: 'methodName', label: 'Способ' },
  { key: 'equipmentName', label: 'Оборудование' },
  { key: 'passesCount', label: 'Проходов', numeric: true },
  { key: 'isReleased', label: 'Статус' },
  { key: 'authorName', label: 'Автор' },
  { key: 'createdAt', label: 'Создана' },
]

export function CardTable({ items, sort, onSort }: {
  items: WeldingCardListItem[]
  sort: CardSort
  onSort: (key: CardSortKey) => void
}) {
  const navigate = useNavigate()
  const sortedItems = useMemo(() => sortCards(items, sort), [items, sort])
  // Таблица использует область прокрутки CardResultsPanel, а не общий Table.
  // Иначе вложенный overflow-x-auto перехватывает sticky-заголовок.
  return (
    <table className="w-full min-w-[1100px] border-separate border-spacing-0 text-sm">
      <thead className="[&_th]:sticky [&_th]:top-0 [&_th]:z-10 [&_th]:bg-surface">
        <tr>
          {columns.map(({ key, label, numeric, title }) => {
            const active = sort.key === key
            const Icon = active ? (sort.direction === 'asc' ? ArrowUp : ArrowDown) : ArrowUpDown
            return (
              <Th
                key={key}
                className={numeric ? 'text-right' : ''}
                aria-sort={active ? (sort.direction === 'asc' ? 'ascending' : 'descending') : undefined}
              >
                <button
                  type="button"
                  onClick={() => onSort(key)}
                  title={title ?? `Сортировать: ${label}`}
                  className={`inline-flex items-center gap-1 rounded-sm transition-colors hover:text-primary focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary ${active ? 'text-primary' : ''}`}
                >
                  {label}
                  <Icon aria-hidden="true" className={`size-3 shrink-0 ${active ? '' : 'opacity-40'}`} />
                </button>
              </Th>
            )
          })}
        </tr>
      </thead>
      <tbody>
        {sortedItems.map((c) => (
          <Tr
            key={c.id}
            className="cursor-pointer hover:bg-surface-2/60"
            onClick={() => navigate(`/cards/${c.id}`)}
          >
            <Td>
              {/* ссылка — чтобы строку можно было открыть с клавиатуры и в новой вкладке */}
              <a
                href={`/cards/${c.id}`}
                onClick={(e) => {
                  e.preventDefault()
                  e.stopPropagation()
                  navigate(`/cards/${c.id}`)
                }}
                className="font-mono font-semibold hover:text-primary"
              >
                {c.cardNo}
              </a>
              {c.revision > 1 && <span className="block text-xs text-muted">ред. {c.revision}</span>}
            </Td>
            <Td>
              <span className="font-mono text-xs font-semibold">{c.partNumber}</span>
              <span className="block max-w-[220px] truncate text-xs text-muted" title={c.partName}>
                {c.partName}
              </span>
            </Td>
            <Td className="font-mono">{c.operationNumber}</Td>
            <Td className="font-mono">{c.seamNumber}</Td>
            <Td className="text-right font-mono">{thicknessText(c.seamThickness1, c.seamThickness2)}</Td>
            <Td>{materialsText(c.material1Marka, c.material2Marka)}</Td>
            <Td className="max-w-[240px]">{c.methodName}</Td>
            <Td>{c.equipmentName || <span className="text-muted">—</span>}</Td>
            <Td className="text-right font-mono">{c.passesCount}</Td>
            <Td>
              <Badge tone={c.isArchived ? 'gray' : c.isReleased ? 'green' : 'yellow'}>{c.isArchived ? 'Архивная' : c.isReleased ? 'Действующая' : 'Черновик'}</Badge>
            </Td>
            <Td className="whitespace-nowrap">{c.authorName || <span className="text-muted">—</span>}</Td>
            <Td className="whitespace-nowrap">{formatDate(c.createdAt)}</Td>
          </Tr>
        ))}
      </tbody>
    </table>
  )
}
