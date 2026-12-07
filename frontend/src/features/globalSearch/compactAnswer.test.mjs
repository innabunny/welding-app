import { test } from 'node:test'
import assert from 'node:assert/strict'
import { conditionNotes, exampleCards, groupCards, shortDetails } from './compactAnswer.ts'

const source = { id: 1, cardNo: '14.315-020', method: 'Ручная TIG', thickness: '8', isDemo: false }
const demo = { ...source, id: 2, cardNo: 'QA-TK-0001', isDemo: true }
const other = { ...source, id: 3, method: 'Механизированная TIG' }
const example = { source, sources: [source, demo], passCount: 2,
  details: ['проход 1: присадка ЭП-367, диаметр 1,6 мм', 'проход 1: Ток: 100–120 А'] }

test('ссылки на все карты группы без повторов', () => {
  assert.deepEqual(exampleCards(example), [source, demo])
  assert.deepEqual(exampleCards({ source }), [source])
})
test('разные способы разделяются; происхождение карты не меняет отображение', () => {
  assert.deepEqual(groupCards([source, demo, source, other]), [
    { method: source.method, cards: [source, demo] }, { method: other.method, cards: [other] },
  ])
})
test('общий подбор не выводит полный перечень режимов', () => {
  assert.deepEqual(shortDetails(example, undefined), [])
  assert.deepEqual(shortDetails(example, 'root'), [])
})
test('вопрос о способе и присадке не выводит посторонние параметры', () => {
  assert.deepEqual(shortDetails(example, 'process'), [example.details[0]])
})
test('конкретный вопрос возвращает только запрошенные данные', () => {
  assert.deepEqual(shortDetails(example, 'passes'), ['Количество проходов: 2'])
  const speed = 'проход 1: скорость сварки 8–10 м/ч'
  assert.deepEqual(shortDetails({ ...example, details: [speed, speed] }, 'speed'), [speed])
  const diameter = 'проход 1: присадка ЭП-367, диаметр 1,6 мм'
  assert.deepEqual(shortDetails({ ...example, details: [diameter] }, 'wire_diameter'), [diameter])
  assert.deepEqual(shortDetails({ ...example, details: ['Разделка С21'] }, 'groove'), ['Разделка С21'])
})
test('неподтверждённые условия не скрываются при сокращении текста', () => {
  assert.deepEqual(conditionNotes({}), [])
  assert.deepEqual(conditionNotes({ goal: 'root', standard: 'ОСТ 92-1021', legSize: '3+2' }, true), [
    'Соответствие ОСТ 92-1021 не проверено.', 'Катет 3+2 не проверен.',
    'Назначение первого прохода в картах не указано.', 'Показана часть найденных карт. Уточните запрос.',
  ])
})
