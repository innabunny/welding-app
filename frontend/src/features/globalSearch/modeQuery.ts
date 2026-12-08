/**
 * Разбор запроса на подбор режима сварки без LLM.
 * Возвращаем только явно распознанные параметры; не придумываем толщины и марки.
 * Результат служит запросом к существующим картам, не готовым режимом для производства.
 */
export interface ModeQuery {
  process: string | null
  material: string | null
  thickness: string | null
  /** Способ предположен по слову «неплавящимся», а не явно назван пользователем. */
  processAssumed: boolean
  /** Уточнение конкретного способа внутри группы, только если названо явно. */
  methodHint?: 'manual' | 'mechanized'
  weldingMode?: 'импульсный' | 'непрерывный'
  /** Тип ответа: вместо общего режима — конкретный вопрос технолога. */
  goal?: 'process' | 'root' | 'passes' | 'wire_diameter' | 'groove' | 'speed'
  grooveType?: string
  jointType?: string
  standard?: string
  legSize?: string
  /** Общее название группы — не точная марка стали. */
  materialFamily?: 'stainless'
}


type Process = 'tig' | 'mig' | 'plasma' | 'ebw' | 'diff' | 'contact' | 'laser'

// Только подтверждаемые соответствия. Обозначение «неплавящийся» ниже
// обрабатываем отдельно: это не исключительно TIG (возможна и плазма).
const PROCESS_ALIASES: ReadonlyArray<{ process: Process; pattern: RegExp }> = [
  { process: 'tig', pattern: /(?<![\p{L}\d])(?:tig|wig|gtaw|рин|рад)(?![\p{L}\d])|аргонодуг/iu },
  { process: 'mig', pattern: /(?<![\p{L}\d])(?:mig|mag|gmaw)(?![\p{L}\d])|полуавтомат/iu },
  { process: 'plasma', pattern: /(?<![\p{L}\d])paw(?![\p{L}\d])|плазмен/iu },
  { process: 'ebw', pattern: /(?<![\p{L}\d])ebw(?![\p{L}\d])|электронно[\s-]*лучев/iu },
  { process: 'laser', pattern: /(?<![\p{L}\d])lbw(?![\p{L}\d])|лазерн/iu },
  { process: 'contact', pattern: /контактн/iu },
  { process: 'diff', pattern: /диффузионн/iu },
]

// Материал может начинаться с цифры (12Х18Н10Т, 09Г2С) или буквы
// (ВНС-16, ВТ6, ЭП718). Не объявляем синонимами ВНС-16 и ВНС16:
// эквивалентность обозначений должен подтверждать справочник материалов.
const MATERIAL_TOKEN = /(?<![\p{L}\d])(?:\d{1,3}[\p{L}][\p{L}\d-]{1,14}|[\p{L}]{1,8}-?\d[\p{L}\d-]{0,14})(?![\p{L}\d-])/giu
const MEASUREMENT_TOKEN = /^\d+(?:мм|mm|а|a|в|v|гц|hz|кв|кг)$/iu
const MILLIMETERS = /(?<![\p{L}\d])(\d+(?:[.,]\d+)?)\s*(?:мм|mm)(?![\p{L}])/giu
const THICKNESS_WITHOUT_UNIT = /толщин[\p{L}]*\s*[:=]?\s*(\d+(?:[.,]\d+)?)(?![\p{L}\d])/iu

// Диапазон/несколько значений нельзя молча превращать в точную толщину.
// Для диапазонного поиска потребуется отдельный API-контракт.
const THICKNESS_RANGE = /(?:(?<![\p{L}\d])от\s+\d+(?:[.,]\d+)?\s*(?:мм|mm)?\s+до\s+\d+(?:[.,]\d+)?\s*(?:мм|mm)?|\d+(?:[.,]\d+)?\s*(?:мм|mm)?\s*(?:-|\.\.|…)\s*\d+(?:[.,]\d+)?\s*(?:мм|mm)|\d+(?:[.,]\d+)?\s*(?:мм|mm)?\s*(?:и|или|\/)\s*\d+(?:[.,]\d+)?\s*(?:мм|mm))/iu

function parseProcess(text: string): { process: Process | null; assumed: boolean } {
  const explicit = PROCESS_ALIASES.filter(({ pattern }) => pattern.test(text)).map(({ process }) => process)
  const nonConsumable = /неплавящ/iu.test(text)

  // Например, «TIG или MIG» и «MIG неплавящимся» — неоднозначные запросы.
  if (explicit.length > 1 || (nonConsumable && explicit.length === 1 && explicit[0] !== 'tig' && explicit[0] !== 'plasma')) {
    return { process: null, assumed: false }
  }
  if (explicit.length === 1) return { process: explicit[0] ?? null, assumed: false }
  if (nonConsumable) return { process: 'tig', assumed: true }
  return { process: null, assumed: false }
}

function parseMaterial(text: string): string | null {
  // С21 и Т1 — обозначения геометрии, а не марки. Если их не исключить,
  // прежний разбор видит в запросе два материала и отбрасывает оба.
  const geometry = [...text.matchAll(/(?:разделк[\p{L}]*|соединени[\p{L}]*)\s+([СCТT]\d{1,3})(?![\p{L}\d])/giu)]
    .map((match) => match[1]?.toLocaleUpperCase('ru-RU'))
  const materials = [...text.matchAll(MATERIAL_TOKEN)]
    .map(([value]) => value.toLocaleUpperCase('ru-RU'))
    .filter((value) => !MEASUREMENT_TOKEN.test(value) && !geometry.includes(value))
  const unique = [...new Set(materials)]
  return unique.length === 1 ? unique[0] ?? null : null
}

function questionGoal(text: string): ModeQuery['goal'] | null {
  if (/диаметр[\p{L}]*\s+проволок|проволок[\p{L}]*\s+диаметр/iu.test(text)) return 'wire_diameter'
  if (/корн[яе]\s+шва|корнев[\p{L}]*\s+проход/iu.test(text)) return 'root'
  if (/сколько\s+проход|количеств[\p{L}]*\s+проход/iu.test(text)) return 'passes'
  if (/какую\s+разделку|разделк[\p{L}]*.*(?:применить|выбрать|подобрать)/iu.test(text)) return 'groove'
  if (/скорост[ьюи]|скорость/iu.test(text)) return 'speed'
  if (/каким\s+способом|какой\s+проволок/iu.test(text)) return 'process'
  return null
}

function parseThickness(text: string): string | null {
  if (THICKNESS_RANGE.test(text)) return null

  const matches = [...text.matchAll(MILLIMETERS)].map((match) => match[1])
  if (matches.length === 0) {
    const fallback = text.match(THICKNESS_WITHOUT_UNIT)?.[1]
    if (fallback) matches.push(fallback)
  }
  const unique = [...new Set(matches.map((value) => Number(value?.replace(',', '.'))))]
  if (unique.length !== 1) return null
  const thickness = unique[0]
  return thickness !== undefined && Number.isFinite(thickness) && thickness > 0 && thickness <= 1000
    ? String(thickness)
    : null
}

export function parseModeQuery(query: string): ModeQuery | null {
  const text = query.trim().replace(/\s+/gu, ' ').replace(/[‐‑‒–—−]/gu, '-')
  if (!text) return null

  const { process, assumed } = parseProcess(text)
  const thickness = parseThickness(text)
  const goal = questionGoal(text)
  const hasIntent = Boolean(goal) || /режим|параметр|подбер|подбор|подобрать|рекоменд|как\s+свар|сколько\s+проход|технологи[юя]/iu.test(text)
    || Boolean(process && (thickness || /\d+(?:[.,]\d+)?\s*(?:мм|mm)(?![\p{L}])/iu.test(text)))
  if (!hasIntent) return null

  const methodHint = /механизированн|автоматизированн/iu.test(text)
    ? 'mechanized'
    : /ручн|вручную/iu.test(text) ? 'manual' : null
  const hasPulse = /импульсн/iu.test(text)
  const hasContinuous = /непрерывн/iu.test(text)
  const weldingMode = hasPulse === hasContinuous ? null : hasPulse ? 'импульсный' : 'непрерывный'
  const grooveType = text.match(/разделк[\p{L}]*\s+([СC]\d{1,3})(?![\p{L}\d])/iu)?.[1]?.toLocaleUpperCase('ru-RU')
  const jointType = text.match(/соединени[\p{L}]*\s+([ТT]\d{1,3})(?![\p{L}\d])/iu)?.[1]?.toLocaleUpperCase('ru-RU')
  const standardMatch = text.match(/(?<![\p{L}\d])(гост|ост)\s*(\d{1,6}\s*[-–]\s*\d{2,6})/iu)
  const standard = standardMatch?.[1] && standardMatch[2] ? `${standardMatch[1].toLocaleUpperCase('ru-RU')} ${standardMatch[2].replace(/\s+/gu, '')}` : null
  const legSize = text.match(/катет[\p{L}]*\s+(\d+(?:[.,]\d+)?\s*\+\s*\d+(?:[.,]\d+)?)/iu)?.[1]?.replace(/\s+/gu, '')
  const material = parseMaterial(text)
  return {
    process,
    material,
    thickness,
    processAssumed: assumed,
    ...(methodHint ? { methodHint } : {}),
    ...(weldingMode ? { weldingMode } : {}),
    ...(goal ? { goal } : {}),
    ...(grooveType ? { grooveType } : {}),
    ...(jointType ? { jointType } : {}),
    ...(standard ? { standard } : {}),
    ...(legSize ? { legSize } : {}),
    ...(!material && /нержавейк|нержавеющ/iu.test(text) ? { materialFamily: 'stainless' as const } : {}),
  }
}

/** Отсутствие условия и неоднозначное условие — разные ситуации. */
export function getEngineeringQueryIssue(query: string): string | null {
  const text = query.trim().replace(/[‐‑‒–—−]/gu, '-')
  const explicit = PROCESS_ALIASES.filter(({ pattern }) => pattern.test(text))
  if (explicit.length > 1 || (explicit.length === 1 && /неплавящ/iu.test(text)
      && explicit[0]?.process !== 'tig' && explicit[0]?.process !== 'plasma')) {
    return 'Указаны разные или противоречивые способы сварки. Уточните один способ или уберите его из запроса для сравнения всех вариантов.'
  }
  if (THICKNESS_RANGE.test(text)) {
    return 'Указан диапазон толщин. Для расчёта задайте одну толщину или уберите её из запроса для сравнения толщин по картам.'
  }
  if ((THICKNESS_WITHOUT_UNIT.test(text) || [...text.matchAll(MILLIMETERS)].length > 0) && !parseThickness(text)) {
    return 'Не удалось однозначно определить допустимую толщину. Уточните толщину в миллиметрах.'
  }
  return null
}

/**
 * Только ПОДСКАЗКА для опечаток в известных словах о способе сварки.
 * Мы не исправляем ввод молча и не подменяем технологию.
 */
const PROCESS_WORDS = [
  'неплавящимся', 'неплавящего', 'неплавящим', 'неплавящей',
  'аргонодуговая', 'аргонодуговой', 'аргонодуговую',
  'полуавтоматическая', 'полуавтоматической',
  'плазменная', 'плазменной',
] as const

function editDistanceUpToOne(a: string, b: string): boolean {
  if (a === b || Math.abs(a.length - b.length) > 1) return false
  let i = 0
  let j = 0
  let edits = 0
  while (i < a.length && j < b.length) {
    if (a[i] === b[j]) { i++; j++; continue }
    if (++edits > 1) return false
    if (a.length > b.length) i++
    else if (a.length < b.length) j++
    else { i++; j++ }
  }
  return edits + Number(i < a.length || j < b.length) === 1
}

export function suggestProcessTerm(query: string): { original: string; correction: string } | null {
  for (const original of query.match(/\p{L}{7,}/gu) ?? []) {
    const word = original.toLocaleLowerCase('ru-RU')
    if (PROCESS_WORDS.some((term) => term === word)) continue
    const matches = PROCESS_WORDS.filter((term) => term.slice(0, 4) === word.slice(0, 4)
      && editDistanceUpToOne(word, term))
    if (matches.length === 1) return { original, correction: matches[0] ?? '' }
  }
  return null
}
