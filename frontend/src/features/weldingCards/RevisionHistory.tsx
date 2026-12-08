import { FIELDS } from '@/shared/config/methodFields'
import { errorMessage } from '@/shared/api/errors'
import type { RevisionChange } from '@/shared/types/weldingCards'
import { Badge } from '@/shared/ui/Badge'
import { Button } from '@/shared/ui/Button'
import { Modal } from '@/shared/ui/Modal'
import { useCardRevisionHistory } from './queries'

function changeLabel(change: RevisionChange): string {
  const spec = FIELDS.find((f) => f.key === change.field && f.level === (change.passNo === null ? 'card' : 'pass'))
  const label = change.field.startsWith('extra.') && spec
    ? `${spec.label}${spec.unit ? `, ${spec.unit}` : ''}`
    : change.label
  return change.passNo === null ? label : change.field === 'pass' ? `Проход ${change.passNo}` : `Проход ${change.passNo} · ${label}`
}

export function RevisionHistory({ id, open, onClose, onSelect }: {
  id: number
  open: boolean
  onClose: () => void
  onSelect: (id: number) => void
}) {
  const history = useCardRevisionHistory(id, open)
  return (
    <Modal open={open} title="История редакций" onClose={onClose}
      className="!w-[min(960px,calc(100vw-32px))]"
      footer={<Button variant="secondary" onClick={onClose}>Закрыть</Button>}>
      {history.isPending && <p className="text-sm text-muted">Загрузка…</p>}
      {history.isError && <p role="alert" className="text-sm text-danger">{errorMessage(history.error)}</p>}
      <div className="grid gap-3">
        {history.data?.map((item, index) => (
          <details key={item.id} open={index === 0 || item.id === id} className="rounded-box border border-border">
            <summary className="cursor-pointer px-4 py-3 text-sm">
              <span className="font-semibold">Редакция {item.revision}{item.id === id ? ' (открыта)' : ''}</span>
              <Badge className="ml-2" tone={item.isArchived ? 'gray' : item.isReleased ? 'green' : 'yellow'}>
                {item.isArchived ? 'Архивная' : item.isReleased ? 'Действующая' : 'Черновик'}
              </Badge>
              <span className="ml-2 text-muted">{item.authorName} · {item.previousRevision === null ? 'Первая редакция' : `${item.changes.length} изм.`}</span>
            </summary>
            <div className="grid min-w-0 gap-3 border-t border-border p-4">
              {item.previousRevision === null ? (
                <p className="text-sm text-muted">Первая сохранённая редакция.</p>
              ) : item.changes.length === 0 ? (
                <p className="text-sm text-muted">Нет изменений относительно редакции {item.previousRevision}.</p>
              ) : (
                <div className="overflow-x-auto">
                  <p className="mb-2 text-xs text-muted">Сравнение с редакцией {item.previousRevision}</p>
                  <table className="w-full text-left text-sm">
                    <thead className="bg-surface-2 text-muted">
                      <tr><th className="p-2 font-medium">Параметр</th><th className="p-2 font-medium">Было</th><th className="p-2 font-medium">Стало</th></tr>
                    </thead>
                    <tbody>
                      {item.changes.map((change, i) => (
                        <tr key={i} className="border-b border-border last:border-0">
                          <td className="p-2 align-top">{changeLabel(change)}</td>
                          <td className="p-2 align-top [overflow-wrap:anywhere] text-muted">{change.before}</td>
                          <td className="p-2 align-top [overflow-wrap:anywhere] font-medium">{change.after}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
              {item.id !== id && <Button variant="secondary" className="justify-self-start" onClick={() => onSelect(item.id)}>Открыть редакцию</Button>}
            </div>
          </details>
        ))}
      </div>
    </Modal>
  )
}
