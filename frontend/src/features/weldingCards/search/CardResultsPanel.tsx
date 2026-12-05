import { LoaderCircle } from 'lucide-react';
import { useLayoutEffect, useRef, useState, type ReactNode } from 'react';

type CardResultsPanelProps = {
  children: ReactNode;
  isLoading: boolean;
  isBusy: boolean;
  centered: boolean;
};

/**
 * Панель занимает доступное место до нижней границы окна браузера.
 * Её высота не зависит от числа результатов; длинная таблица прокручивается внутри.
 * Минимальная высота нужна на случай, когда раскрытые фильтры выше окна.
 */
export function CardResultsPanel({
  children,
  isLoading,
  isBusy,
  centered,
}: CardResultsPanelProps) {
  const panelRef = useRef<HTMLElement>(null);
  const [panelHeight, setPanelHeight] = useState<number | null>(null);

  // Определяем свободное место между верхом таблицы и низом окна.
  // При раскрытии фильтров CardsPage перерисовывается, и эффект
  // пересчитывает координату панели с учётом их новой высоты.
  useLayoutEffect(() => {
    const panel = panelRef.current;
    if (!panel) return;

    const updateHeight = () => {
      const topInDocument = panel.getBoundingClientRect().top + window.scrollY;
      const available = Math.floor(window.innerHeight - topInDocument - 30);
      // Если фильтры выше экрана, сама страница останется прокручиваемой.
      const nextHeight = Math.max(220, available);
      setPanelHeight((current) => (current === nextHeight ? current : nextHeight));
    };

    updateHeight();
    window.addEventListener('resize', updateHeight);
    return () => window.removeEventListener('resize', updateHeight);
  });

  return (
    <section
      ref={panelRef}
      aria-label="Результаты поиска технологических карт"
      aria-busy={isBusy}
      style={panelHeight === null ? undefined : { height: panelHeight }}
      className="relative min-h-[220px] overflow-hidden rounded-control border border-border bg-surface"
    >
      {/* Одна область прокрутки для обеих осей: так шапка таблицы остаётся
          закреплённой при вертикальном скролле, а узкий экран скроллится по X. */}
      <div
        inert={isBusy}
        className="h-full overflow-auto overscroll-contain [scrollbar-gutter:stable]"
      >
        <div
          className={
            centered
              ? 'flex min-h-full items-center justify-center p-4'
              : 'min-h-full p-3 sm:p-4'
          }
        >
          <div className={centered ? 'w-full max-w-lg' : 'w-full'}>
            {children}
          </div>
        </div>
      </div>

      {/* Старые строки видны на фоне, но недоступны для выбора, пока идёт поиск.
          Задержка показа управляется в CardsPage: быстрые запросы не мигают. */}
      {isLoading && (
        <div
          role="status"
          aria-live="polite"
          className="absolute inset-0 z-10 flex items-center justify-center bg-surface/75 backdrop-blur-[1.5px]"
        >
          <div className="flex items-center gap-3 rounded-card border border-border bg-surface px-5 py-4 shadow-card">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-primary-soft text-primary">
              <LoaderCircle
                aria-hidden="true"
                className="size-5 animate-spin motion-reduce:animate-none"
              />
            </span>
            <span className="flex flex-col gap-0.5">
              <span className="text-sm font-semibold text-text">
                Ищем технологические карты
              </span>
              <span className="text-xs text-muted">
                Обновляем результаты поиска…
              </span>
            </span>
          </div>
        </div>
      )}
    </section>
  );
}
