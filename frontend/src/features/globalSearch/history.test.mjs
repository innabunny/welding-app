import { test } from 'node:test'
import assert from 'node:assert/strict'
import {
  SEARCH_HISTORY_LIMIT,
  addSearchQuery,
  deleteSearchQuery,
  historyStorageKey,
  readSearchHistory,
  readSearchDraft,
  writeSearchDraft,
  writeSearchHistory,
} from './history.ts'

function fakeStorage() {
  const data = new Map()
  return {
    getItem: (key) => data.get(key) ?? null,
    setItem: (key, value) => { data.set(key, value) },
    data,
  }
}

test('добавление сохраняет запрос первым и убирает лишние пробелы', () => {
  assert.deepEqual(addSearchQuery([], '  TIG   ВНС-16  12 мм  '), ['TIG ВНС-16 12 мм'])
})

test('не создаёт дубликат с другой раскладкой регистра, но поднимает повторный запрос', () => {
  const result = addSearchQuery(['ВНС-16', 'TIG 12 мм'], 'внс-16')
  assert.deepEqual(result, ['внс-16', 'TIG 12 мм'])
})

test('не сохраняет пустые и односимвольные строки', () => {
  assert.deepEqual(addSearchQuery(['TIG'], ' а '), ['TIG'])
})

test('ограничивает историю двадцатью запросами', () => {
  let history = []
  for (let i = 0; i < 50; i++) history = addSearchQuery(history, `запрос ${i}`)
  assert.equal(history.length, SEARCH_HISTORY_LIMIT)
  assert.deepEqual(history.slice(0, 2), ['запрос 49', 'запрос 48'])
})

test('удаление одной записи не затрагивает остальные', () => {
  assert.deepEqual(deleteSearchQuery(['TIG', 'ВНС-16', 'MIG'], 'внс-16'), ['TIG', 'MIG'])
})

test('разные пользователи имеют отдельные списки на одном устройстве', () => {
  const storage = fakeStorage()
  writeSearchHistory(1, ['TIG'], storage)
  writeSearchHistory(2, ['MIG'], storage)
  assert.notEqual(historyStorageKey(1), historyStorageKey(2))
  assert.deepEqual(readSearchHistory(1, storage), ['TIG'])
  assert.deepEqual(readSearchHistory(2, storage), ['MIG'])
})

test('очистка истории сохраняется при перезагрузке', () => {
  const storage = fakeStorage()
  writeSearchHistory(8, ['TIG'], storage)
  writeSearchHistory(8, [], storage)
  assert.deepEqual(readSearchHistory(8, storage), [])
})

test('не сохраняет данные без авторизованного пользователя', () => {
  const storage = fakeStorage()
  writeSearchHistory(null, ['TIG'], storage)
  assert.deepEqual(readSearchHistory(null, storage), [])
  assert.equal(storage.data.size, 0)
})

test('повреждённые или невалидные данные не ломают поиск', () => {
  const storage = fakeStorage()
  storage.setItem(historyStorageKey(3), '{broken json')
  assert.deepEqual(readSearchHistory(3, storage), [])
  storage.setItem(historyStorageKey(3), JSON.stringify(['TIG', null, 123, 'tig', 'МIG']))
  assert.deepEqual(readSearchHistory(3, storage), ['TIG', 'МIG'])
})

test('заблокированное хранилище не приводит к исключению', () => {
  const storage = {
    getItem: () => { throw new Error('denied') },
    setItem: () => { throw new Error('denied') },
  }
  assert.deepEqual(readSearchHistory(1, storage), [])
  assert.doesNotThrow(() => writeSearchHistory(1, ['TIG'], storage))
})

test('черновик сохраняет пустую строку отдельно от истории', () => {
  const storage = fakeStorage()
  writeSearchHistory(1, ['TIG'], storage)
  writeSearchDraft(1, '  ВНС-16 ', storage)
  assert.equal(readSearchDraft(1, storage), '  ВНС-16 ')
  writeSearchDraft(1, '', storage)
  assert.equal(readSearchDraft(1, storage), '')
  assert.deepEqual(readSearchHistory(1, storage), ['TIG'])
})

test('черновик отдельный для каждого пользователя и не берётся из истории', () => {
  const storage = fakeStorage()
  writeSearchHistory(2, ['MIG'], storage)
  writeSearchDraft(1, 'T', storage)
  assert.equal(readSearchDraft(1, storage), 'T')
  assert.equal(readSearchDraft(2, storage), '')
  writeSearchDraft(null, 'secret', storage)
  assert.equal(readSearchDraft(null, storage), '')
})
