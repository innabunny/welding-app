/**
 * История запросов в текущем браузере. Она не синхронизируется с сервером.
 * Разные пользователи портала используют разные ключи localStorage.
 */
export const SEARCH_HISTORY_LIMIT = 20
const STORAGE_PREFIX = 'welding-global-search-history:v1'
const MAX_QUERY_LENGTH = 250

type HistoryStorage = Pick<Storage, 'getItem' | 'setItem'>

function browserStorage(): HistoryStorage | null {
  try {
    return typeof window === 'undefined' ? null : window.localStorage
  } catch {
    // Например, браузер заблокировал localStorage.
    return null
  }
}

export function historyStorageKey(userId: number): string {
  return `${STORAGE_PREFIX}:user:${userId}`
}

function normalizeQuery(value: string): string {
  return value.trim().replace(/\s+/gu, ' ').slice(0, MAX_QUERY_LENGTH)
}

function sameQuery(a: string, b: string): boolean {
  return a.toLocaleLowerCase('ru-RU') === b.toLocaleLowerCase('ru-RU')
}

/** Новые запросы идут первыми. Регистр букв не создаёт дубликатов. */
export function addSearchQuery(history: readonly string[], input: string): string[] {
  const query = normalizeQuery(input)
  if (query.length < 2) return [...history]
  return [query, ...history.filter((item) => !sameQuery(item, query))]
    .slice(0, SEARCH_HISTORY_LIMIT)
}

export function deleteSearchQuery(history: readonly string[], input: string): string[] {
  const query = normalizeQuery(input)
  return history.filter((item) => !sameQuery(item, query))
}

export function readSearchHistory(
  userId: number | null | undefined,
  storage: HistoryStorage | null = browserStorage(),
): string[] {
  if (!Number.isSafeInteger(userId) || !userId || userId < 1 || !storage) return []
  try {
    const raw = storage.getItem(historyStorageKey(userId))
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []

    const result: string[] = []
    for (const item of parsed) {
      if (typeof item !== 'string') continue
      const query = normalizeQuery(item)
      if (query.length >= 2 && !result.some((existing) => sameQuery(existing, query))) {
        result.push(query)
      }
      if (result.length >= SEARCH_HISTORY_LIMIT) break
    }
    return result
  } catch {
    return []
  }
}

export function writeSearchHistory(
  userId: number | null | undefined,
  history: readonly string[],
  storage: HistoryStorage | null = browserStorage(),
): void {
  if (!Number.isSafeInteger(userId) || !userId || userId < 1 || !storage) return
  try {
    storage.setItem(historyStorageKey(userId), JSON.stringify(history.slice(0, SEARCH_HISTORY_LIMIT)))
  } catch {
    // Отказ в доступе или исчерпана квота: поиск остаётся работоспособным.
  }
}

/** Черновик поля независим от истории: пустая строка — сохранённое состояние. */
export function readSearchDraft(
  userId: number | null | undefined,
  storage: HistoryStorage | null = browserStorage(),
): string {
  if (!Number.isSafeInteger(userId) || !userId || userId < 1 || !storage) return ''
  try {
    return storage.getItem(`welding-global-search-draft:v1:user:${userId}`) ?? ''
  } catch {
    return ''
  }
}

export function writeSearchDraft(
  userId: number | null | undefined,
  value: string,
  storage: HistoryStorage | null = browserStorage(),
): void {
  if (!Number.isSafeInteger(userId) || !userId || userId < 1 || !storage) return
  try {
    storage.setItem(`welding-global-search-draft:v1:user:${userId}`, value)
  } catch {
    // При недоступном хранилище поиск работает без восстановления черновика.
  }
}
