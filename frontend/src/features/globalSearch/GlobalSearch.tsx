import { Search } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { GlobalSearchDialog } from './GlobalSearchDialog'

/**
 * Строка в шапке и глобальное сочетание Ctrl+K / Cmd+K.
 * Поиск вынесен из Topbar, чтобы шапка не обрастала логикой.
 */
export function GlobalSearch({ section }: { section: string }) {
  const [open, setOpen] = useState(false)
  const triggerRef = useRef<HTMLButtonElement>(null)

  function closeSearch() {
    setOpen(false)
    window.requestAnimationFrame(() => triggerRef.current?.focus())
  }

  useEffect(() => {
    const onGlobalKeyDown = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && !event.altKey && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setOpen(true)
        // Повторное Ctrl+K переводит фокус в уже открытый поиск.
        document.getElementById('global-search-input')?.focus()
      }
    }
    window.addEventListener('keydown', onGlobalKeyDown)
    return () => window.removeEventListener('keydown', onGlobalKeyDown)
  }, [])

  return (
    <>
      <div className="flex min-w-0 flex-1 justify-center">
        <button
          ref={triggerRef}
          type="button"
          aria-label={`Открыть поиск по порталу${section ? `, раздел ${section}` : ''}`}
          aria-haspopup="dialog"
          aria-expanded={open}
          aria-controls="global-search-dialog"
          aria-keyshortcuts="Control+k Meta+k"
          onClick={() => setOpen(true)}
          className="group flex h-10 w-full max-w-[650px] cursor-pointer items-center gap-3 rounded-control border border-border bg-surface-2 px-3 text-left text-muted transition-colors hover:border-primary/60 hover:bg-primary-soft focus-visible:outline-2 focus-visible:outline-primary"
        >
          <Search className="size-[18px] shrink-0 text-primary" aria-hidden="true" />
          <span className="min-w-0 flex-1 truncate text-base group-hover:text-text">
            Поиск по порталу: технология, материал, деталь...
          </span>
          <kbd className="hidden shrink-0 rounded-tag border border-border bg-surface px-2 py-1 font-mono text-xs text-muted lg:block">
            Ctrl K
          </kbd>
        </button>
      </div>

      {/* Портал нужен: backdrop-blur у Topbar создаёт отдельный слой. */}
      {open && createPortal(<GlobalSearchDialog onClose={closeSearch} />, document.body)}
    </>
  )
}
