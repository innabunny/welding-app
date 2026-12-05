import assert from 'node:assert/strict'
import { test } from 'node:test'
import { describeArcStage } from './stage.ts'

function post(status, options = {}) {
  return {
    status,
    session: {
      cardId: null,
      currentPlannedPassId: null,
      passPlan: [],
      currentPass: null,
      arcsCount: 1,
      arcSeconds: 45,
      ...options,
    },
  }
}

test('дуга без карты: не придумываем номер прохода', () => {
  assert.deepEqual(describeArcStage(post('arc')), {
    label: 'Дуга', pass: null, live: true, passUnassigned: false,
  })
})

test('дуга по карте без привязки: сообщаем, что проход не определён', () => {
  const result = describeArcStage(post('arc', {cardId: 7, passPlan: [{id: 20, no: 1}]}))
  assert.equal(result?.pass, null)
  assert.equal(result?.passUnassigned, true)
})

test('показываем только подтверждённый проход текущей дуги', () => {
  const result = describeArcStage(post('arc', {
    cardId: 7,
    currentPlannedPassId: 21,
    passPlan: [{id: 20, no: 1}, {id: 21, no: 2}, {id: 22, no: 3}],
  }))
  assert.deepEqual(result?.pass, { no: 2, total: 3 })
  assert.equal(result?.passUnassigned, false)
})

test('старый currentPass не принимаем за проход новой дуги', () => {
  const result = describeArcStage(post('arc', {
    cardId: 7,
    currentPlannedPassId: null,
    currentPass: {no: 1, total: 3},
    passPlan: [{id: 20, no: 1}, {id: 21, no: 2}, {id: 22, no: 3}],
  }))
  assert.equal(result?.pass, null)
  assert.equal(result?.passUnassigned, true)
})

test('пауза после дуги и ожидание до первого зажигания', () => {
  assert.equal(describeArcStage(post('standby'))?.label, 'Пауза')
  assert.equal(describeArcStage(post('standby', {arcsCount: 0, arcSeconds: 0}))?.label, 'Ожидание дуги')
})

test('без свежей телеметрии не называем состояние паузой', () => {
  assert.equal(describeArcStage(post('session'))?.label, 'Нет свежих данных')
  assert.equal(describeArcStage(post('offline'))?.label, 'Нет связи')
  assert.equal(describeArcStage(post('no-node'))?.label, 'Узел не заведён')
})

test('отсутствие открытого сеанса означает отсутствие сведений о проходе', () => {
  assert.equal(describeArcStage({ status: 'free', session: null }), null)
})

test('некорректный ID прохода не выводим на экран', () => {
  const result = describeArcStage(post('arc', {
    cardId: 7, currentPlannedPassId: 999, passPlan: [{ id: 20, no: 1 }],
  }))
  assert.equal(result?.pass, null)
  assert.equal(result?.passUnassigned, true)
})
