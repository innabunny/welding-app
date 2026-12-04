/**
 * Единый часовой пояс предприятия для отображения событий.
 * В Docker Compose он передаётся из SITE_TIME_ZONE (корневой .env).
 * Во всех хранилищах продолжаем использовать абсолютные моменты времени (UTC).
 */
export const SITE_TIME_ZONE = import.meta.env?.VITE_SITE_TIME_ZONE?.trim() || 'Europe/Moscow'

const LOCALE = 'ru-RU'
const DASH = '—'
const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/

type DateValue = Date | string | number

type DateParts = { year: string; month: string; day: string }

const dayKeyFormatter = new Intl.DateTimeFormat('en-GB', {
  timeZone: SITE_TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
})

const offsetFormatter = new Intl.DateTimeFormat('en-GB', {
  timeZone: SITE_TIME_ZONE,
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
})

function dateParts(parts: Intl.DateTimeFormatPart[]): DateParts {
  const get = (type: keyof DateParts) => parts.find((p) => p.type === type)?.value ?? ''
  return { year: get('year'), month: get('month'), day: get('day') }
}

/**
 * YYYY-MM-DD — календарная дата, а НЕ момент времени. Её нельзя
 * пересчитывать из UTC в часовой пояс предприятия (дата могла бы смениться).
 */
function parseValue(value: DateValue): { date: Date; calendarDate: boolean } {
  const calendarDate = typeof value === 'string' && DATE_ONLY.test(value)
  const date = calendarDate ? new Date(`${value}T00:00:00Z`) : new Date(value)
  return { date, calendarDate }
}

/** Время события (ISO с Z/offset или Unix миллисекунды) в поясе предприятия. */
export function siteTime(value: DateValue | null | undefined, withSeconds = false): string {
  if (value === null || value === undefined || value === '') return DASH
  const { date } = parseValue(value)
  if (!Number.isFinite(date.getTime())) return DASH
  return new Intl.DateTimeFormat(LOCALE, {
    timeZone: SITE_TIME_ZONE,
    hour: '2-digit',
    minute: '2-digit',
    ...(withSeconds ? { second: '2-digit' } : {}),
  }).format(date)
}

/** Дата события в поясе предприятия либо буквальная календарная дата YYYY-MM-DD. */
export function siteDate(
  value: DateValue | null | undefined,
  options: Intl.DateTimeFormatOptions = { day: '2-digit', month: '2-digit', year: 'numeric' },
): string {
  if (value === null || value === undefined || value === '') return DASH
  const { date, calendarDate } = parseValue(value)
  if (!Number.isFinite(date.getTime())) return DASH
  return new Intl.DateTimeFormat(LOCALE, {
    ...options,
    timeZone: calendarDate ? 'UTC' : SITE_TIME_ZONE,
  }).format(date)
}

/** YYYY-MM-DD в календаре предприятия: едино для отчётов, смен и «сегодня». */
export function siteDayKey(value: DateValue = Date.now()): string {
  if (typeof value === 'string' && DATE_ONLY.test(value)) return value
  const { date } = parseValue(value)
  if (!Number.isFinite(date.getTime())) return ''
  const { year, month, day } = dateParts(dayKeyFormatter.formatToParts(date))
  return `${year}-${month}-${day}`
}

/** Час (0–23) в часовом поясе предприятия. */
export function siteHour(value: DateValue = Date.now()): number {
  const { date } = parseValue(value)
  if (!Number.isFinite(date.getTime())) return 0
  const parts = offsetFormatter.formatToParts(date)
  return Number(parts.find((p) => p.type === 'hour')?.value ?? '0')
}

/**
 * Смещение пояса предприятия относительно UTC для конкретного момента.
 * Нельзя подставлять getTimezoneOffset() браузера: он может находиться где угодно.
 * Используем его для выравнивания шкалы графика по местным круглым минутам.
 */
export function siteUtcOffsetMs(epochMs: number): number {
  const parts = offsetFormatter.formatToParts(new Date(epochMs))
  const fields = (type: string): number => Number(parts.find((p) => p.type === type)?.value ?? '0')
  const utcOfLocal = Date.UTC(
    fields('year'), fields('month') - 1, fields('day'),
    fields('hour'), fields('minute'), fields('second'),
  )
  return utcOfLocal - Math.floor(epochMs / 1000) * 1000
}
