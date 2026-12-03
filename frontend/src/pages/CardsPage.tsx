import {
  ChevronDown,
  ChevronRight,
  ChevronUp,
  FileText,
  Flame,
  Layers3,
  Plus,
  Search,
  X,
} from 'lucide-react';
import { useEffect, useState, useMemo } from 'react';
import { useNavigate } from 'react-router';
import {
  useEquipmentList,
  useWeldingMethods,
} from '@/features/equipment/queries';
import { useMaterials } from '@/features/materials/queries';
import { CardTable } from '@/features/weldingCards/CardTable';
import { useParts, useWeldingCards } from '@/features/weldingCards/queries';
import { processLabels } from '@/shared/config/processes';
import { plural } from '@/shared/lib/format';
import type { WeldingCardFilters } from '@/shared/types/weldingCards';
import type { Material } from '@/shared/types/materials';
import { Button } from '@/shared/ui/Button';
import { Card } from '@/shared/ui/Card';
import { DecimalInput } from '@/shared/ui/DecimalInput';
import { Input, Select } from '@/shared/ui/Form';
import { EmptyState, ErrorState, SkeletonRows } from '@/shared/ui/States';

// Стили выбранных фильтров.
const selectedChipClass = `
  group inline-flex max-w-full cursor-pointer items-center gap-2
  rounded-full border border-primary/25 bg-primary-soft
  px-3 py-1.5 text-sm text-text
  transition-colors duration-150
  hover:border-primary/50 hover:bg-surface-2
  focus-visible:outline-2 focus-visible:outline-offset-2
  focus-visible:outline-primary
`;

// Стили информационных чипов.
// Они только показывают распознанные параметры и не являются кнопками.
const recognizedChipClass = `
  inline-flex max-w-full items-center gap-2
  rounded-full border border-border bg-surface-2
  px-3 py-1.5 text-sm text-text
`;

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

// Подсказка выбирает точную запись из справочника, а не только её текст.
// Для поиска по мере ввода саму строку можно оставить незавершённой («12Х»).
type SearchSuggestion = {
  kind: 'material' | 'method' | 'part';
  id: string;
  label: string;
};

export function CardsPage() {
  const navigate = useNavigate();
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

    const materialItems: SearchSuggestion[] = (materials.data ?? [])
      .filter((material) => markaKey(material.marka).includes(queryMark))
      .map((material) => ({
        kind: 'material',
        id: String(material.id),
        label: material.marka,
      }));

    const methodItems: SearchSuggestion[] = (methods.data ?? [])
      .filter(
        (method) =>
          method.isActive &&
          `${method.designation} ${method.name}`
            .toLocaleLowerCase('ru-RU')
            .includes(queryText),
      )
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
      ...methodItems.slice(0, 3),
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
  const hasChips = parsedChips.material || parsedChips.thickness;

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
  else body = <CardTable items={list.data} />;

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
          {filters.search !== debouncedFilters.search && (
            <p className="mt-1 text-xs text-muted" role="status">
              Поиск…
            </p>
          )}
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
              <div
                id="welding-card-search-suggestions"
                role="listbox"
                aria-label="Подсказки для поиска"
                className="
      absolute inset-x-0 top-full z-30 mt-2
      max-h-80 overflow-y-auto
      rounded-card border border-border
      bg-surface text-text shadow-card
    "
              >
                {/* Заголовок списка подсказок */}
                <div
                  role="presentation"
                  className="
        flex items-center justify-between
        border-b border-border
        bg-surface-2/50 px-4 py-2.5
      "
                >
                  <span className="text-xs font-semibold text-muted">
                    Подходящие варианты
                  </span>

                  <span className="text-xs text-muted">
                    {suggestions.length}
                  </span>
                </div>

                {/* Варианты из справочников */}
                <div className="p-1.5">
                  {suggestions.map((suggestion) => {
                    // Для каждой категории выбираем свою иконку.
                    const Icon =
                      suggestion.kind === 'material'
                        ? Layers3
                        : suggestion.kind === 'method'
                          ? Flame
                          : FileText;

                    // Подпись категории под названием записи.
                    const typeLabel =
                      suggestion.kind === 'material'
                        ? 'Материал'
                        : suggestion.kind === 'method'
                          ? 'Способ сварки'
                          : 'Деталь';

                    return (
                      <button
                        key={`${suggestion.kind}-${suggestion.id}`}
                        type="button"
                        role="option"
                        aria-selected={false}
                        onClick={() => selectSuggestion(suggestion)}
                        className="
              group flex w-full cursor-pointer
              items-center gap-3
              rounded-control px-3 py-2.5
              text-left
              transition-colors duration-150
              hover:bg-primary-soft
              focus-visible:bg-primary-soft
              focus-visible:outline-2
              focus-visible:outline-primary
            "
                      >
                        {/* Иконка в цветной подложке */}
                        <span
                          className="
                flex size-9 shrink-0
                items-center justify-center
                rounded-control bg-primary-soft
                text-primary
              "
                        >
                          <Icon className="size-4" aria-hidden="true" />
                        </span>

                        {/* Название и категория */}
                        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                          <span className="break-words text-sm font-medium text-text">
                            {suggestion.label}
                          </span>

                          <span className="text-xs text-muted">
                            {typeLabel}
                          </span>
                        </span>

                        {/* Стрелка появляется при наведении */}
                        <ChevronRight
                          aria-hidden="true"
                          className="
                size-4 shrink-0 text-primary
                opacity-0 transition-opacity
                group-hover:opacity-100
                group-focus-visible:opacity-100
              "
                        />
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          {/* После выбора подсказки её видно даже при закрытых
              расширенных фильтрах, и можно убрать одной кнопкой. */}
          {/* Выбранные фильтры — каждый можно удалить отдельно */}
          {(selectedMaterial || selectedMethod || selectedPart) && (
            <div className="flex flex-wrap items-end gap-2">
              <span className="mr-1 text-md font-medium text-muted">
                Выбрано:
              </span>

              {/* Материал */}
              {selectedMaterial && (
                <button
                  type="button"
                  onClick={() => set({ material: '' })}
                  className={selectedChipClass}
                  aria-label={`Убрать материал ${selectedMaterial.marka}`}
                >
                  <span className="shrink-0 text-xs text-muted">Материал</span>

                  <span className="min-w-0 break-words font-medium">
                    {selectedMaterial.marka}
                  </span>

                  <X
                    className="size-3.5 shrink-0 text-muted transition-colors group-hover:text-danger"
                    aria-hidden="true"
                  />
                </button>
              )}

              {/* Способ сварки */}
              {selectedMethod && (
                <button
                  type="button"
                  onClick={() => set({ method: '' })}
                  className={selectedChipClass}
                  aria-label={`Убрать способ ${selectedMethod.name}`}
                >
                  <span className="shrink-0 text-xs text-muted">Способ</span>

                  <span className="min-w-0 break-words font-medium">
                    {selectedMethod.name}
                  </span>

                  <X
                    className="size-3.5 shrink-0 text-muted transition-colors group-hover:text-danger"
                    aria-hidden="true"
                  />
                </button>
              )}

              {/* Деталь */}
              {selectedPart && (
                <button
                  type="button"
                  onClick={() => set({ part: '' })}
                  className={selectedChipClass}
                  aria-label={`Убрать деталь ${selectedPart.number}`}
                >
                  <span className="shrink-0 text-xs text-muted">Деталь</span>

                  <span className="min-w-0 break-words font-medium">
                    {selectedPart.number}
                  </span>

                  <X
                    className="size-3.5 shrink-0 text-muted transition-colors group-hover:text-danger"
                    aria-hidden="true"
                  />
                </button>
              )}
            </div>
          )}

          {/* Чипы распознанных параметров */}
          {hasChips && (
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="text-muted">Распознано:</span>
              {parsedChips.material && (
                <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-blue-700 ring-1 ring-inset ring-blue-600/20">
                  Материал: {parsedChips.material}
                </span>
              )}
              {parsedChips.thickness && (
                <span className="inline-flex items-center gap-1 rounded-full bg-green-50 px-2.5 py-0.5 text-green-700 ring-1 ring-inset ring-green-600/20">
                  Толщина: {parsedChips.thickness}
                </span>
              )}
            </div>
          )}

          {/* Кнопка расширения фильтров */}
          <button
            type="button"
            onClick={() => setShowAdvanced(!showAdvanced)}
            className="flex items-center gap-1 text-sm font-medium text-blue-600 hover:text-blue-700 transition-colors"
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

        {/* === РАСШИРЕННЫЕ ФИЛЬТРЫ (Сворачиваемые) === */}
        {showAdvanced && (
          <div className="mb-4 grid gap-3 border-t border-gray-100 pt-4 sm:grid-cols-2 lg:grid-cols-4 animate-in fade-in slide-in-from-top-2 duration-200">
            <Select
              aria-label="Деталь"
              value={filters.part}
              onChange={(e) => set({ part: e.target.value })}
            >
              <option value="">Все детали</option>
              {parts.data?.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.number} — {p.name}
                </option>
              ))}
            </Select>

            <Select
              aria-label="Статус"
              value={filters.released}
              onChange={(e) =>
                set({
                  released: e.target.value as WeldingCardFilters['released'],
                })
              }
            >
              <option value="">Выпущенные и черновики</option>
              <option value="1">Только выпущенные</option>
              <option value="0">Только черновики</option>
            </Select>

            <Select
              aria-label="Процесс"
              value={filters.process}
              onChange={(e) => set({ process: e.target.value })}
            >
              <option value="">Все процессы</option>
              {Object.entries(processLabels).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>

            <Select
              aria-label="Способ сварки"
              value={filters.method}
              onChange={(e) => set({ method: e.target.value })}
            >
              <option value="">Все способы</option>
              {methods.data
                ?.filter(
                  (m) => !filters.process || m.process === filters.process,
                )
                .map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.designation ? `${m.designation} — ${m.name}` : m.name}
                  </option>
                ))}
            </Select>

            <Select
              aria-label="Оборудование"
              value={filters.equipment}
              onChange={(e) => set({ equipment: e.target.value })}
            >
              <option value="">Всё оборудование</option>
              {equipment.data?.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.name}
                </option>
              ))}
            </Select>

            <Select
              aria-label="Материал"
              value={filters.material}
              onChange={(e) => set({ material: e.target.value })}
            >
              <option value="">Все материалы</option>
              {materials.data?.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.marka}
                </option>
              ))}
            </Select>

            <div className="grid grid-cols-[auto_minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-1.5 sm:col-span-2 lg:col-span-1">
              <span className="text-xs text-muted">Толщина</span>
              <DecimalInput
                aria-label="Толщина от, мм"
                placeholder="от"
                digits={7}
                places={2}
                value={filters.thicknessFrom || null}
                onChange={(v) => set({ thicknessFrom: v ?? '' })}
              />
              <span aria-hidden className="text-muted">
                –
              </span>
              <DecimalInput
                aria-label="Толщина до, мм"
                placeholder="до"
                digits={7}
                places={2}
                value={filters.thicknessTo || null}
                onChange={(v) => set({ thicknessTo: v ?? '' })}
              />
            </div>

            {filtered && (
              <Button
                variant="ghost"
                onClick={() => setFilters(emptyFilters)}
                className="flex cursor-pointer items-center justify-center gap-2 justify-self-start text-red-600 hover:bg-red-50 hover:text-red-700 uppercase"
              >
                Сбросить фильтры <X className="size-4 shrink-0 mb-1" />
              </Button>
            )}
          </div>
        )}

        {body}
      </Card>
    </>
  );
}
