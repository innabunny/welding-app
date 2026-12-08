import { test } from 'node:test'
import assert from 'node:assert/strict'
import { sortCards, nextCardSort } from './cardSort.ts'

const row = (id, fields = {}) => ({
  id, cardNo: `ТК-${id}`, partNumber: '', operationNumber: '', seamNumber: '',
  seamThickness1: null, seamThickness2: null, material1Marka: '', material2Marka: '',
  methodName: '', equipmentName: '', passesCount: 0, isReleased: false,
  authorName: '', createdAt: '', ...fields,
})
const ids = (rows, key, direction = 'asc') => sortCards(rows, { key, direction }).map((r) => r.id)

test('номера карт сортируются естественно; массив запроса не изменяется', () => {
  const rows = [row(10), row(2), row(1)]
  assert.deepEqual(ids(rows, 'cardNo'), [1, 2, 10])
  assert.deepEqual(ids(rows, 'cardNo', 'desc'), [10, 2, 1])
  assert.deepEqual(rows.map((r) => r.id), [10, 2, 1])
})
test('толщина: числовое сравнение обеих сторон, пустые в конце', () => {
  const rows = [row(1, { seamThickness1: '2', seamThickness2: '12' }), row(2, { seamThickness1: '8' }), row(3), row(4, { seamThickness1: '1,5' }), row(5, { seamThickness1: '1', seamThickness2: '12' })]
  assert.deepEqual(ids(rows, 'thickness'), [4, 2, 5, 1, 3])
  assert.deepEqual(ids(rows, 'thickness', 'desc'), [1, 5, 2, 4, 3])
})
test('число проходов, включая ноль', () => {
  const rows = [row(1, { passesCount: 12 }), row(2), row(3, { passesCount: 2 })]
  assert.deepEqual(ids(rows, 'passesCount'), [2, 3, 1])
})
test('даты сравниваются как моменты времени, а не строки', () => {
  const rows = [row(1, { createdAt: '2026-12-07T10:00:00+03:00' }), row(2, { createdAt: '2026-12-07T08:00:00Z' }), row(3)]
  assert.deepEqual(ids(rows, 'createdAt', 'desc'), [2, 1, 3])
})
test('пустое оборудование в конце и стабильный порядок равных значений', () => {
  const rows = [row(1), row(2, { equipmentName: 'EWM 10' }), row(3, { equipmentName: 'EWM 2' }), row(4, { equipmentName: 'EWM 2' })]
  assert.deepEqual(ids(rows, 'equipmentName'), [3, 4, 2, 1])
  assert.deepEqual(ids(rows, 'equipmentName', 'desc'), [2, 3, 4, 1])
})
test('статус и материалы', () => {
  const rows = [row(1), row(2, { isReleased: true, material1Marka: 'ВНС-25' }), row(3, { material1Marka: 'ВНС-16' })]
  assert.deepEqual(ids(rows, 'isReleased'), [2, 1, 3])
  assert.deepEqual(ids(rows, 'materials'), [3, 2, 1])
})
test('повторное нажатие меняет направление, новый столбец начинает с возрастания', () => {
  const initial = { key: 'createdAt', direction: 'desc' }
  const next = nextCardSort(initial, 'cardNo')
  assert.deepEqual(next, { key: 'cardNo', direction: 'asc' })
  assert.deepEqual(nextCardSort(next, 'cardNo'), { key: 'cardNo', direction: 'desc' })
})
