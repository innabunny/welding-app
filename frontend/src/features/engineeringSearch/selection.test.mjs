import { test } from 'node:test'
import assert from 'node:assert/strict'
import { technologyOptions, methodOptions, selectOption } from './selection.ts'

const source = { id: 1, method: 'Ручная TIG', cardNo: 'ТК-1', thickness: '8', isReleased: true }
const second = { ...source, id: 2, cardNo: 'ТК-2', isDemo: true }
const other = { ...source, id: 3, method: 'Механизированная TIG', thickness: '8' }
const thick = { ...source, id: 4, thickness: '12' }
const draft = { ...source, id: 5, isReleased: false }
const example = (source, sources) => ({ source, sources, description: `${source.method}; толщина ${source.thickness} мм; соединение Стыковое.`, comparableCount: sources.length })
const exploration = { found: true, examples: [example(other, [other]), example(source, [source, second, source]), example(thick, [thick])] }

test('группы backend сохраняются и карты не теряются, включая созданные через demo', () => {
  const options = technologyOptions(exploration)
  assert.equal(options.length, 3)
  assert.deepEqual(options[1].sources, [source, second])
  assert.equal(options[1].context, 'соединение Стыковое')
  assert.equal(methodOptions(options).length, 2)
  assert.equal(methodOptions(options)[1].options.length, 2)
})
test('выбор варианта сохраняет исходную карту, приоритет просмотра — выпущенные и сопоставимые', () => {
  const options = technologyOptions({ ...exploration, examples: [example(draft, [draft]), ...exploration.examples] })
  assert.equal(selectOption(options, null).source.id, 1)
  assert.equal(selectOption(options, 4).source.id, 4)
  assert.equal(selectOption(options, 999).source.id, 1)
  assert.equal(selectOption([], null), undefined)
})
test('аналог по близкой толщине не смешивает карты, пустой ответ остаётся пустым', () => {
  const nearby = { found: true, source, sources: [source, other] }
  assert.deepEqual(technologyOptions(undefined, nearby).map(({ sources }) => sources), [[source], [other]])
  assert.deepEqual(technologyOptions({ found: false }), [])
  assert.deepEqual(technologyOptions(undefined, { found: false }), [])
})
