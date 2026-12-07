/** Один знак для меню, входа и вкладки браузера. */
export function PortalBrand({ login = false }: { login?: boolean }) {
  return (
    <div className="flex min-w-0 items-center gap-2.5">
      <img src="/favicon.svg" alt="" className="size-10 shrink-0" />
      <div className="min-w-0">
        <strong className="block text-sm font-semibold leading-tight text-text">Сварочные технологии</strong>
        <span className="mt-0.5 block text-xs text-muted">{login ? 'Вход в портал' : 'Инженерный портал'}</span>
      </div>
    </div>
  )
}
