import { X } from 'lucide-react';
import { processLabels } from '@/shared/config/processes';
import type { Equipment } from '@/shared/types/equipment';
import type { Material } from '@/shared/types/materials';
import type { WeldingMethod } from '@/shared/types/methods';
import type { Part } from '@/shared/types/technology';
import type { WeldingCardFilters } from '@/shared/types/weldingCards';
import { Button } from '@/shared/ui/Button';
import { DecimalInput } from '@/shared/ui/DecimalInput';
import { Select } from '@/shared/ui/Form';

// Компонент только отображает расширенные фильтры.
// Данные справочников и состояние фильтров остаются в CardsPage.
// Когда пользователь меняет одно поле, передаём родителю только изменённое значение.
type AdvancedFiltersProps = {
  filters: WeldingCardFilters;
  parts: Part[];
  methods: WeldingMethod[];
  equipment: Equipment[];
  materials: Material[];
  hasActiveFilters: boolean;
  onChange: (patch: Partial<WeldingCardFilters>) => void;
  onReset: () => void;
};

export function AdvancedFilters({
  filters,
  parts,
  methods,
  equipment,
  materials,
  hasActiveFilters,
  onChange,
  onReset,
}: AdvancedFiltersProps) {
  return (
    <div className="mb-4 grid animate-in gap-3 border-t border-border pt-4 fade-in slide-in-from-top-2 duration-200 sm:grid-cols-2 lg:grid-cols-4">
      {/* Деталь: значения — идентификаторы справочника, а не названия. */}
      <Select
        aria-label="Деталь"
        value={filters.part}
        onChange={(e) => onChange({ part: e.target.value })}
      >
        <option value="">Все детали</option>
        {parts.map((part) => (
          <option key={part.id} value={part.id}>
            {part.number} — {part.name}
          </option>
        ))}
      </Select>

      {/* Значения '1' и '0' совпадают с параметрами API. */}
      <Select
        aria-label="Статус"
        value={filters.released}
        onChange={(e) =>
          onChange({
            released: e.target.value as WeldingCardFilters['released'],
          })
        }
      >
        <option value="">Действующие и черновики</option>
        <option value="1">Только действующие</option>
        <option value="0">Только черновики</option>
        <option value="archived">Архивные редакции</option>
      </Select>

      <Select
        aria-label="Процесс"
        value={filters.process}
        onChange={(e) => onChange({ process: e.target.value })}
      >
        <option value="">Все процессы</option>
        {Object.entries(processLabels).map(([value, label]) => (
          <option key={value} value={value}>
            {label}
          </option>
        ))}
      </Select>

      {/* Показываем способы выбранного процесса, но не сбрасываем способ автоматически.
          Такое поведение было в CardsPage — на этапе переноса его не меняем. */}
      <Select
        aria-label="Способ сварки"
        value={filters.method}
        onChange={(e) => onChange({ method: e.target.value })}
      >
        <option value="">Все способы</option>
        {methods
          .filter(
            (method) => !filters.process || method.process === filters.process,
          )
          .map((method) => (
            <option key={method.id} value={method.id}>
              {method.designation
                ? `${method.designation} — ${method.name}`
                : method.name}
            </option>
          ))}
      </Select>

      <Select
        aria-label="Оборудование"
        value={filters.equipment}
        onChange={(e) => onChange({ equipment: e.target.value })}
      >
        <option value="">Всё оборудование</option>
        {equipment.map((item) => (
          <option key={item.id} value={item.id}>
            {item.name}
          </option>
        ))}
      </Select>

      <Select
        aria-label="Материал"
        value={filters.material}
        onChange={(e) => onChange({ material: e.target.value })}
      >
        <option value="">Все материалы</option>
        {materials.map((material) => (
          <option key={material.id} value={material.id}>
            {material.marka}
          </option>
        ))}
      </Select>

      {/* DecimalInput работает со строковым десятичным числом либо null.
          При очистке поля в фильтры возвращаем пустую строку — как и раньше. */}
      <div className="grid grid-cols-[auto_minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-1.5 sm:col-span-2 lg:col-span-1">
        <span className="text-xs text-muted">Толщина</span>
        <DecimalInput
          aria-label="Толщина от, мм"
          placeholder="от"
          digits={7}
          places={2}
          value={filters.thicknessFrom || null}
          onChange={(value) => onChange({ thicknessFrom: value ?? '' })}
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
          onChange={(value) => onChange({ thicknessTo: value ?? '' })}
        />
      </div>

      {/* Сбрасываем все фильтры, включая поисковую строку.
          Цвета семантические: автоматически подстраиваются под обе темы. */}
      {hasActiveFilters && (
        <Button
          variant="ghost"
          onClick={onReset}
          className="cursor-pointer justify-self-start gap-2 text-danger uppercase hover:bg-danger-soft hover:text-danger"
        >
          Сбросить фильтры
          <X className="size-4 shrink-0" aria-hidden="true" />
        </Button>
      )}
    </div>
  );
}
