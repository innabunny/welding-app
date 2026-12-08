import {
  ChevronDown,
  ChevronUp,
  FileText,
  Plus,
  Search,
} from 'lucide-react';
import { useEffect, useState, useMemo } from 'react';
import { useNavigate } from 'react-router';
import {
  useEquipmentList,
  useWeldingMethods,
} from '@/features/equipment/queries';
import { useMaterials } from '@/features/materials/queries';
import { CardTable } from '@/features/weldingCards/CardTable';
import { nextCardSort, type CardSort } from '@/features/weldingCards/cardSort';
import { CardResultsPanel } from '@/features/weldingCards/search/CardResultsPanel';
import { useParts, useWeldingCards } from '@/features/weldingCards/queries';
import { plural } from '@/shared/lib/format';
import type { WeldingCardFilters } from '@/shared/types/weldingCards';
import type { Material } from '@/shared/types/materials';
import { Button } from '@/shared/ui/Button';
import { Card } from '@/shared/ui/Card';
import { Input } from '@/shared/ui/Form';
import { EmptyState, ErrorState, SkeletonRows } from '@/shared/ui/States';
import {
  SearchSuggestions,
  type SearchSuggestion,
} from '@/features/weldingCards/search/SearchSuggestions';
import { SearchChips } from '@/features/weldingCards/search/SearchChips';
import { AdvancedFilters } from '@/features/weldingCards/search/AdvancedFilters';

const emptyFilters: WeldingCardFilters = {
  search: '',
  part: '',
  method: '',
  process: '',
  equipment: '',
  material: '',
  thicknessFrom: '',
  thicknessTo: '',
  released: '',
};

// Международные обозначения процессов сварки.
// Ключ — то, что вводит пользователь.
const PROCESS_SEARCH_ALIASES: Record<string, string> = {
  tig: 'tig',
  wig: 'tig',
  gtaw: 'tig',

  mig: 'mig',
  mag: 'mig',
  gmaw: 'mig',
  'mig/mag': 'mig',

  paw: 'plasma',
  plasma: 'plasma',

  ebw: 'ebw',
  lbw: 'laser',
};

// Нормализуем внешне одинаковые латинские и кириллические буквы.
// Например: 12Х18Н10Т (кириллица) и 12X18H10T (латиница).
// Применяем ТОЛЬКО для поиска марки, не меняем сами справочники.
const lookalikes: Record<string, string> = {
  А: 'A',
  В: 'B',
  Е: 'E',
  К: 'K',
  М: 'M',
  Н: 'H',
  О: 'O',
  Р: 'P',
  С: 'C',
  Т: 'T',
  У: 'Y',
  Х: 'X',
};

function markaKey(text: string): string {
  return [...text.toUpperCase()]
    .map((char) => lookalikes[char] ?? char)
    .join('');
}

// Запись вида «03Х12Н10МТР (ВНС-25)» ищем по целому обозначению,
// основной марке или имени в скобках. Это НЕ поиск материалов-аналогов.
function materialNames(marka: string): string[] {
  const match = marka.match(/^(.*?)\s*\(([^()]+)\)\s*$/);
  return match
    ? [marka, match[1]?.trim() ?? '', match[2]?.trim() ?? ''].filter(Boolean)
    : [marka];
}

// Чипы показывают распознанные параметры. Фильтрацию делает только сервер
// (apps.technology.search): нельзя допускать двух независимых фильтров.
function parseSearchQuery(
  query: string | undefined,
  materialsData: Material[] | undefined,
) {
  const parsed: { material?: string; thickness?: string } = {};
  if (!query?.trim()) return parsed;

  let rest = query.trim();
  const normalized = markaKey(rest);
  let best: {
    marka: string;
    start: number;
    end: number;
    length: number;
  } | null = null;

  for (const material of materialsData ?? []) {
    for (const name of materialNames(material.marka)) {
      const key = markaKey(name);
      if (key.length < 3) continue;
      const escaped = key.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const pattern = new RegExp(
        `(?<![\\p{L}\\p{N}_])${escaped}(?![\\p{L}\\p{N}_])`,
        'u',
      );
      const match = pattern.exec(normalized);
      if (match && (!best || key.length > best.length)) {
        best = {
          marka: material.marka,
          start: match.index,
          end: match.index + match[0].length,
          length: key.length,
        };
      }
    }
  }

  if (best) {
    parsed.material = best.marka;
    rest = `${rest.slice(0, best.start)} ${rest.slice(best.end)}`;
  }

  // Диапазон 8–10 мм, одиночный размер 8 мм, «толщина 8».
  const range =
    rest.match(
      /(?<!\w)(?:от\s+)?(\d+(?:[.,]\d+)?)\s*(?:[-–—]|до)\s*(\d+(?:[.,]\d+)?)\s*(?:мм|mm)(?!\w)/i,
    ) ??
    // «2-10» без единиц ищем только отдельным фрагментом, а не
    // внутри обозначения «ВТ1-0» или номера детали.
    rest.match(
      /(?:^|\s)(?:от\s+)?(\d+(?:[.,]\d+)?)\s*(?:[-–—]|до)\s*(\d+(?:[.,]\d+)?)(?=\s|$)/i,
    );
  if (range) {
    const limits = [
      Number(range[1]?.replace(',', '.')),
      Number(range[2]?.replace(',', '.')),
    ];
    parsed.thickness = `${Math.min(...limits)}–${Math.max(...limits)} мм`;
  } else {
    const measured = [
      ...rest.matchAll(/(?<!\w)(\d+(?:[.,]\d+)?)\s*(?:мм|mm)(?!\w)/gi),
    ].map((match) => Number(match[1]?.replace(',', '.')));
    if (measured.length > 0) {
      const lower = Math.min(...measured);
      const upper = Math.max(...measured);
      parsed.thickness =
        lower === upper ? `${lower} мм` : `${lower}–${upper} мм`;
    } else {
      const match =
        rest.match(
          /(?<!\w)толщин(?:а|ы|е|у|ой)?\s*[:=]?\s*(\d+(?:[.,]\d+)?)(?!\w)/i,
        ) ?? (best ? rest.trim().match(/^(\d+(?:[.,]\d+)?)$/) : null);
      if (match?.[1]) parsed.thickness = `${match[1].replace(',', '.')} мм`;
    }
  }

  return parsed;
}

export function CardsPage() {
  const navigate = useNavigate();
  const [sort, setSort] = useState<CardSort>({ key: 'createdAt', direction: 'desc' });
  const [filters, setFilters] = useState<WeldingCardFilters>(emptyFilters);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [suggestionsOpen, setSuggestionsOpen] = useState(false);

  // Не отправляем HTTP-запрос после каждой буквы: данные фильтра меняются
  // сразу, а запрос к API уходит через 300 мс после остановки ввода.
  const [debouncedFilters, setDebouncedFilters] =
    useState<WeldingCardFilters>(emptyFilters);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebouncedFilters(filters), 300);
    return () => window.clearTimeout(timer);
  }, [filters]);

  const list = useWeldingCards(debouncedFilters);

  // React Query может ещё получать новые данные или ждать debounce.
  // Индикатор показываем с задержкой, чтобы быстрые запросы не мигали.
  const resultsUpdating = filters !== debouncedFilters || list.isFetching;
  const [showResultsLoader, setShowResultsLoader] = useState(false);
  useEffect(() => {
    if (!resultsUpdating) {
      setShowResultsLoader(false);
      return;
    }

    const timer = window.setTimeout(() => setShowResultsLoader(true), 350);
    return () => window.clearTimeout(timer);
  }, [resultsUpdating]);

  const parts = useParts();
  const methods = useWeldingMethods();
  const equipment = useEquipmentList({});
  const materials = useMaterials();

  const set = (patch: Partial<WeldingCardFilters>) =>
    setFilters((prev) => ({ ...prev, ...patch }));
  const filtered = Object.values(filters).some((v) => v);
  const newCard = () => navigate('/cards/new');

  // Подсказки берём из тех же справочников, что питают расширенные фильтры.
  // Материалы сравниваем с учётом кириллических/латинских похожих букв.
  // Система НЕ приравнивает похожие марки стали к материалам-аналогам.
  const suggestions = useMemo<SearchSuggestion[]>(() => {
    const query = filters.search?.trim() ?? '';
    if (query.length < 2) return [];

    const queryMark = markaKey(query);
    const queryText = query.toLocaleLowerCase('ru-RU');
    // Проверяем, не ввёл ли пользователь международное
    // обозначение процесса, например TIG или GTAW.
    const aliasProcess = PROCESS_SEARCH_ALIASES[queryText];

    const materialItems: SearchSuggestion[] = (materials.data ?? [])
      .filter((material) => markaKey(material.marka).includes(queryMark))
      .map((material) => ({
        kind: 'material',
        id: String(material.id),
        label: material.marka,
      }));

    const methodItems: SearchSuggestion[] = (methods.data ?? [])
      .filter((method) => {
        if (!method.isActive) return false;

        // Обычный поиск по русскому названию и обозначению.
        const matchesName = `${method.designation} ${method.name}`
          .toLocaleLowerCase('ru-RU')
          .includes(queryText);

        // Поиск по международному обозначению процесса.
        const matchesAlias =
          aliasProcess !== undefined && method.process === aliasProcess;

        return matchesName || matchesAlias;
      })
      .map((method) => ({
        kind: 'method',
        id: method.id,
        label: method.designation
          ? `${method.designation} — ${method.name}`
          : method.name,
      }));

    const partItems: SearchSuggestion[] = (parts.data ?? [])
      .filter((part) =>
        `${part.number} ${part.name}`
          .toLocaleLowerCase('ru-RU')
          .includes(queryText),
      )
      .map((part) => ({
        kind: 'part',
        id: String(part.id),
        label: `${part.number} — ${part.name}`,
      }));

    // Не превращаем раскрывающееся меню в большой второй каталог.
    return [
      ...materialItems.slice(0, 4),
      ...methodItems.slice(0, 4),
      ...partItems.slice(0, 3),
    ].slice(0, 8);
  }, [filters.search, materials.data, methods.data, parts.data]);

  const selectSuggestion = (suggestion: SearchSuggestion) => {
    // После выбора работаем по ID, чтобы не зависеть от написания названия.
    // Саму строку очищаем — частичный текст не должен дополнительно
    // ограничивать результат точного фильтра.
    setFilters((prev) => ({
      ...prev,
      search: '',
      [suggestion.kind]: suggestion.id,
    }));
    setSuggestionsOpen(false);
  };

  const selectedMaterial = materials.data?.find(
    (material) => String(material.id) === filters.material,
  );
  const selectedMethod = methods.data?.find(
    (method) => method.id === filters.method,
  );
  const selectedPart = parts.data?.find(
    (part) => String(part.id) === filters.part,
  );

  // Вычисляем чипы для отображения
  const parsedChips = useMemo(
    () => parseSearchQuery(filters.search, materials.data),
    [filters.search, materials.data],
  );

  let body;
  if (list.isPending) body = <SkeletonRows rows={6} />;
  else if (list.isError)
    body = <ErrorState error={list.error} onRetry={() => list.refetch()} />;
  else if (list.data.length === 0)
    body = filtered ? (
      <EmptyState
        title="Ничего не найдено"
        description="Измените поиск или сбросьте фильтры."
        action={
          <Button variant="secondary" onClick={() => setFilters(emptyFilters)}>
            Сбросить фильтры
          </Button>
        }
      />
    ) : (
      <EmptyState
        icon={<FileText />}
        title="Карт пока нет"
        description="Карта описывает режим одной операции. Нужна деталь с операцией и швом."
        action={
          <Button icon={<Plus />} onClick={newCard}>
            Новая карта
          </Button>
        }
      />
    );
  else body = <CardTable items={list.data} sort={sort} onSort={(key) => setSort((current) => nextCardSort(current, key))} />;

  return (
    <>
      <div className="mb-[22px] flex flex-wrap items-end justify-between gap-5">
        <div>
          <h1 className="mb-1 text-xl font-heading tracking-heading sm:text-2xl">
            Технологические карты
          </h1>
          <p className="text-nav text-muted">
            {list.data
              ? `${list.data.length} ${plural(list.data.length, ['карта', 'карты', 'карт'])}${filtered ? ' по фильтру' : ''}`
              : 'Режимы сварки по операциям'}
          </p>
        </div>
        <Button icon={<Plus />} onClick={newCard}>
          Новая карта
        </Button>
      </div>

      <Card className="p-5">
        {/* === УМНЫЙ ПОИСК === */}
        <div className="mb-4 space-y-3">
          <div
            className="relative"
            onBlur={(event) => {
              // При переходе клавишей Tab с input на кнопку подсказки
              // меню не закрываем: оба элемента находятся внутри блока.
              if (
                !event.currentTarget.contains(
                  event.relatedTarget as Node | null,
                )
              ) {
                setSuggestionsOpen(false);
              }
            }}
          >
            <Search
              className="pointer-events-none absolute left-3 top-[22px] size-4 -translate-y-1/2 text-muted"
              aria-hidden
            />
            <Input
              type="search"
              aria-label="Умный поиск"
              aria-autocomplete="list"
              aria-controls="welding-card-search-suggestions"
              aria-expanded={suggestionsOpen && suggestions.length > 0}
              placeholder="Марка, деталь, способ сварки или толщина: 12Х, ручная, 2–10 мм"
              value={filters.search}
              onFocus={() => setSuggestionsOpen(true)}
              onChange={(e) => {
                set({ search: e.target.value });
                setSuggestionsOpen(true);
              }}
              onKeyDown={(e) => {
                if (e.key === 'Escape') setSuggestionsOpen(false);
              }}
              className="pl-9 h-11 text-base"
            />

            {/* таблица обновляется при вводе, а подсказки
                помогают выбрать ТОЧНЫЙ материал/способ/деталь из справочника.
                Все строки здесь — реальные записи справочников. */}
            {suggestionsOpen && suggestions.length > 0 && (
              <SearchSuggestions
                suggestions={suggestions}
                onSelect={selectSuggestion}
              />
            )}
          </div>

          {/* После выбора подсказки её видно даже при закрытых
              расширенных фильтрах, и можно убрать одной кнопкой. */}
          {/* Выбранные фильтры — каждый можно удалить отдельно */}
          <SearchChips
            selectedMaterial={selectedMaterial}
            selectedMethod={selectedMethod}
            selectedPart={selectedPart}
            recognized={parsedChips}
            onClearMaterial={() => set({ material: '' })}
            onClearMethod={() => set({ method: '' })}
            onClearPart={() => set({ part: '' })}
          />

          {/* Кнопка расширения фильтров */}
          <button
            type="button"
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="flex cursor-pointer items-center gap-1 text-sm font-medium text-primary transition-colors hover:text-primary-hover"
          >
            {showAdvanced ? (
              <ChevronUp className="size-4" />
            ) : (
              <ChevronDown className="size-4" />
            )}
            {showAdvanced
              ? 'Скрыть расширенные фильтры'
              : 'Показать расширенные фильтры'}
          </button>
        </div>

        {/* === РАСШИРЕННЫЕ ФИЛЬТРЫ === */}
        {showAdvanced && (
          <AdvancedFilters
            filters={filters}
            parts={parts.data ?? []}
            methods={methods.data ?? []}
            equipment={equipment.data ?? []}
            materials={materials.data ?? []}
            hasActiveFilters={filtered}
            onChange={set}
            onReset={() => setFilters(emptyFilters)}
          />
        )}

        {/* Постоянная высота списка: число найденных карт не двигает страницу. */}
        <CardResultsPanel
          isLoading={showResultsLoader}
          isBusy={resultsUpdating}
          centered={list.isError || (!list.isPending && list.data?.length === 0)}
        >
          {body}
        </CardResultsPanel>
      </Card>
    </>
  );
}
