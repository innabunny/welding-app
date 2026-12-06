import { test } from 'node:test'
import assert from 'node:assert/strict'
import { getEngineeringQueryIssue, parseModeQuery, suggestProcessTerm } from './modeQuery.ts'

const mode = (process, material, thickness, processAssumed = false) => ({
  process, material, thickness, processAssumed,
})

const cases = [
  ['нужен режим для сварки неплавящимся толщиной 12 мм из марки внс-16', mode('tig', 'ВНС-16', '12', true)],
  ['Подбери аргонодуговую сварку для 12Х18Н10Т толщиной 8 мм', mode('tig', '12Х18Н10Т', '8')],
  ['TIG 12Х18Н10Т 8 мм', mode('tig', '12Х18Н10Т', '8')],
  ['Режим WIG для ВНС‑16 толщиной 12,5 мм', mode('tig', 'ВНС-16', '12.5')],
  ['Режим РАД для ВНС-16 толщиной 12мм', mode('tig', 'ВНС-16', '12')],
  ['Подбери режим MIG для 09Г2С 10 мм', mode('mig', '09Г2С', '10')],
  ['Режим полуавтоматической сварки для 09Г2С 10 мм', mode('mig', '09Г2С', '10')],
  ['Режим плазменной сварки неплавящимся электродом для ВНС-16 12 мм', mode('plasma', 'ВНС-16', '12')],
  ['Режим лазерной сварки ВНС-16, 12 мм', mode('laser', 'ВНС-16', '12')],
  ['Режим TIG для ВТ6 толщиной 5 мм', mode('tig', 'ВТ6', '5')],
  ['Режим TIG для ЭП718 толщиной 4 мм', mode('tig', 'ЭП718', '4')],
  ['Режим TIG для ВНС16 толщиной 12 мм', mode('tig', 'ВНС16', '12')],
  ['Режим TIG для ВНС-16 толщиной 12', mode('tig', 'ВНС-16', '12')],
  ['Режим TIG 12 мм', mode('tig', null, '12')],
  ['Режим TIG 12В 8мм', mode('tig', null, '8')],
  ['Режим TIG для ВНС-16 и ЭП718 толщиной 12 мм', mode('tig', null, '12')],
  ['Режим TIG или MIG для ВНС-16 12 мм', mode(null, 'ВНС-16', '12')],
  ['Режим MIG неплавящимся электродом для ВНС-16 12 мм', mode(null, 'ВНС-16', '12')],
  ['Режим TIG для ВНС-16 10 мм и 12 мм', mode('tig', 'ВНС-16', null)],
  ['Режим TIG для ВНС-16 толщиной от 10 до 14 мм', mode('tig', 'ВНС-16', null)],
  ['TIG ВНС-16 10-14 мм', mode('tig', 'ВНС-16', null)],
  ['Режим TIG для ВНС-16 12,5 мм', mode('tig', 'ВНС-16', '12.5')],
  ['Режим TIG для ВНС-16 толщиной 0 мм', mode('tig', 'ВНС-16', null)],
  ['Режим TIG для ВНС-16 толщиной 1001 мм', mode('tig', 'ВНС-16', null)],
  ['ВНС-16', null],
  ['Найди деталь ВНС-16', null],
  ['TIG ВНС-16', null],
]

for (const [query, expected] of cases) {
  test(query, () => assert.deepEqual(parseModeQuery(query), expected))
}

test('предлагает исправить опечатку в неплавящимся, без подмены запроса', () => {
  const query = 'Нужен режим неплавяшимся для ВНС-16 12 мм'
  assert.deepEqual(suggestProcessTerm(query), {
    original: 'неплавяшимся', correction: 'неплавящимся',
  })
  assert.equal(parseModeQuery(query)?.process, null)
})

test('правильные названия и чужие слова не исправляются', () => {
  assert.equal(suggestProcessTerm('Нужен режим неплавящимся для ВНС-16 12 мм'), null)
  assert.equal(suggestProcessTerm('Найди деталь Кронштейн'), null)
})

test('распознаёт естественный вопрос без слова «режим»', () => {
  assert.deepEqual(parseModeQuery('Как сварить TIG ВТ1-0 толщиной 4 мм?'),
    mode('tig', 'ВТ1-0', '4'))
})

test('ручной и механизированный способы — отдельные признаки запроса', () => {
  assert.deepEqual(parseModeQuery('Подбери ручную аргонодуговую сварку ВТ1-0 4 мм'), {
    ...mode('tig', 'ВТ1-0', '4'), methodHint: 'manual',
  })
  assert.deepEqual(parseModeQuery('Режим механизированной аргонодуговой сварки ВТ1-0 4 мм'), {
    ...mode('tig', 'ВТ1-0', '4'), methodHint: 'mechanized',
  })
})

test('импульсный режим не смешивается с непрерывным', () => {
  assert.deepEqual(parseModeQuery('Импульсный режим TIG ВТ1-0 4 мм'), {
    ...mode('tig', 'ВТ1-0', '4'), weldingMode: 'импульсный',
  })
  assert.deepEqual(parseModeQuery('Непрерывный режим TIG ВТ1-0 4 мм'), {
    ...mode('tig', 'ВТ1-0', '4'), weldingMode: 'непрерывный',
  })
})

// Регрессии: шесть реальных формулировок из файла «формулировки поиска.docx».
const realQuestions = [
  ['Режим сварки для 09Г2с толщиной 5. Каким способом можно сварить и какой проволокой?',
   { process: null, material: '09Г2С', thickness: '5', goal: 'process' }],
  ['Подбери режим сварки для сварки корня шва с разделкой С21 по ост 92-1021 для стали внс-25',
   { process: null, material: 'ВНС-25', thickness: null, goal: 'root', grooveType: 'С21', standard: 'ОСТ 92-1021' }],
  ['Сколько проходов нужно чтобы сварить нержавейку толщиной 13,5 мм',
   { process: null, material: null, thickness: '13.5', goal: 'passes', materialFamily: 'stainless' }],
  ['Нужен диаметр проволоки для сварки вручную соединения Т1 и обеспечения катета 3+2. Материал Ст20.',
   { process: null, material: 'СТ20', thickness: null, goal: 'wire_diameter', jointType: 'Т1', legSize: '3+2', methodHint: 'manual' }],
  ['Какую разделку лучше применить для сварки ВНС16',
   { process: null, material: 'ВНС16', thickness: null, goal: 'groove' }],
  ['С какой скорость варить ВНС25',
   { process: null, material: 'ВНС25', thickness: null, goal: 'speed' }],
]
for (const [question, expected] of realQuestions) {
  test(`реальный инженерный запрос: ${question}`, () => {
    const parsed = parseModeQuery(question)
    assert.ok(parsed)
    for (const [key, value] of Object.entries(expected)) {
      assert.deepEqual(parsed[key], value, key)
    }
  })
}

test('общий запрос без способа сварки сохраняет материал и толщину', () => {
  const query = 'Как сварить 12Х18Н10Т толщиной 8 мм?'
  assert.deepEqual(parseModeQuery(query), mode(null, '12Х18Н10Т', '8'))
  assert.equal(getEngineeringQueryIssue(query), null)
})
test('неоднозначный способ не трактуется как отсутствие фильтра', () => {
  assert.ok(getEngineeringQueryIssue('Режим TIG или MIG для ВНС-16 12 мм'))
  assert.ok(getEngineeringQueryIssue('Режим MIG неплавящимся электродом для ВНС-16 12 мм'))
  assert.equal(getEngineeringQueryIssue('Подбери корневой проход для ВНС-16 для неплавящегося электрода'), null)
})
test('диапазон и недопустимая толщина требуют уточнения, а пропущенная — нет', () => {
  assert.ok(getEngineeringQueryIssue('Режим TIG для ВНС-16 толщиной от 10 до 14 мм'))
  assert.ok(getEngineeringQueryIssue('Режим TIG для ВНС-16 толщиной 0 мм'))
  assert.equal(getEngineeringQueryIssue('С какой скоростью варить ВНС-25'), null)
})
