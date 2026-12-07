import { test } from 'node:test'
import assert from 'node:assert/strict'
import { conditionNotes, exampleCards, groupCards, shortDetails, quickPassRows, exampleConditions, comparisonPassRows } from './compactAnswer.ts'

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

test('общий режим возвращает компактные строки проходов без дублирования присадки', () => {
  assert.deepEqual(quickPassRows({ ...example, details: [
    'проход 2: Ток: 110–130 А', 'проход 1: присадка ЭП-367, диаметр 1,6 мм',
    'проход 1: Ток: 100–120 А', 'проход 1: Присадка: ЭП-367',
    'проход 1: Диаметр присадки: 1,6 мм', 'проход 1: Ток: 100–120 А',
    'проход 1: Напряжение: 10–12 В',
  ] }, undefined), [
    { no: 1, details: ['присадка ЭП-367, диаметр 1,6 мм', 'Ток: 100–120 А', 'Напряжение: 10–12 В'] },
    { no: 2, details: ['Ток: 110–130 А'] },
  ])
})
test('корневой запрос сохраняет фактический номер первого прохода', () => {
  assert.deepEqual(quickPassRows({ ...example, details: [
    'Проход №3 (назначение «корневой» в карте не задано)', 'Ток: 100–120 А',
    'проход 3: присадка ЭП-367', 'проход 4: Ток: 150 А',
  ] }, 'root'), [{ no: 3, details: ['Ток: 100–120 А', 'присадка ЭП-367'] }])
  assert.deepEqual(quickPassRows(example, 'wire_diameter'), [])
  assert.deepEqual(quickPassRows({ ...example, details: [] }, undefined), [])
})
test('условия явно показывают обе стороны и не повторяют способ и неизвестные поля', () => {
  assert.deepEqual(exampleConditions({ ...example, description: 'TIG; толщина 8 мм; соединение Стыковое; разделка не указана; режим непрерывный; оборудование не указано.', context: ['Материал 1: ВНС-16', 'Материал 2: 12Х18Н10Т', 'Толщины сторон: 8 / 2 мм', 'Присадка: ЭП-367'] }), [
    'Материал 1: ВНС-16', 'Материал 2: 12Х18Н10Т', 'Толщины сторон: 8 / 2 мм', 'соединение Стыковое', 'режим непрерывный',
  ])
})

test('сравнение показывает только параметры с несколькими наблюдениями и различает виды статистики', () => {
  assert.deepEqual(comparisonPassRows([{ no: 1, parameters: [
    { label: 'Ток', range: '100–120 А', samples: 3, kind: 'bounds' },
    { label: 'Напряжение', range: '10–12 В', samples: 1, kind: 'bounds' },
    { label: 'Ток импульса', range: '150–180 А', samples: 2, kind: 'observed' },
  ] }, { no: 2, parameters: [] }]), [{ no: 1, details: [
    'Ток: 100–120 А (медианные границы, карт: 3)', 'Ток импульса: 150–180 А (мин–макс, карт: 2)',
  ] }])
  assert.deepEqual(comparisonPassRows(), [])
})
