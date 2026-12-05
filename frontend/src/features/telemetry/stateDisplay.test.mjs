import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { equipmentStateLabel } from './stateDisplay.ts'

const from = (status, overrides = {}) => equipmentStateLabel({
  status, hasSession: false, hasArcHistory: false, nodeAssigned: true, ...overrides,
})

describe('Состояние оборудования — подписи и неоднозначные случаи', () => {
  it('показывает «Варит» только при свежей дуге и сеансе', () => {
    assert.equal(from('arc', { hasSession: true }).label, 'Варит')
    assert.equal(from('arc').label, 'Дуга без сеанса')
  })
  it('отличает паузу после дуги от ожидания первой дуги', () => {
    assert.equal(from('standby', { hasSession: true, hasArcHistory: false }).label, 'Ожидание дуги')
    assert.equal(from('standby', { hasSession: true, hasArcHistory: true }).label, 'Пауза')
  })
  it('не называет пропажу телеметрии простоем или ожиданием', () => {
    assert.equal(from('session', { hasSession: true }).label, 'Нет свежих данных')
  })
  it('различает отсутствие связи и открытый сеанс', () => {
    assert.equal(from('offline').label, 'Нет связи')
    assert.equal(from('free').label, 'На связи')
  })
  it('не путает неуказанный узел с отсутствием данных от него', () => {
    assert.equal(from('no-node').label, 'Нет данных узла')
    assert.equal(from('no-node', { nodeAssigned: false }).label, 'Узел не назначен')
  })
})
