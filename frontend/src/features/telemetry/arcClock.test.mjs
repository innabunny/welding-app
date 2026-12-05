import assert from 'node:assert/strict'
import { test } from 'node:test'
import { arcClockSeconds, updateArcClock } from './arcClock.ts'

const input = (overrides = {}) => ({
  sessionId: 7, serverSeconds: 0, fetchedAt: 1000, tickAt: null, arc: false, ...overrides,
})

test('дуга считается отдельно от времени сеанса', () => {
  let clock = updateArcClock(null, input())
  assert.equal(arcClockSeconds(clock, 20000), 0)
  clock = updateArcClock(clock, input({ tickAt: 20000, arc: true }))
  clock = updateArcClock(clock, input({ tickAt: 20500, arc: true }))
  assert.equal(arcClockSeconds(clock, 24000), 4)
  clock = updateArcClock(clock, input({ tickAt: 25000, arc: false }))
  assert.equal(arcClockSeconds(clock, 40000), 5)
})

test('после паузы возобновляем без прибавления паузы', () => {
  let clock = updateArcClock(null, input({tickAt: 2000, arc: true}))
  clock = updateArcClock(clock, input({tickAt: 5000, arc: false}))
  clock = updateArcClock(clock, input({tickAt: 9000, arc: true}))
  clock = updateArcClock(clock, input({tickAt: 11000, arc: false}))
  assert.equal(arcClockSeconds(clock, 30000), 5)
})

test('новый снимок сервера не приводит к двойному счёту', () => {
  let clock = updateArcClock(null, input({tickAt: 1000, arc: true}))
  clock = updateArcClock(clock, input({tickAt: 3000, arc: true}))
  clock = updateArcClock(clock, input({serverSeconds: 4, fetchedAt: 5000, tickAt: 5000, arc: true}))
  assert.equal(arcClockSeconds(clock, 6000), 5)
  clock = updateArcClock(clock, input({serverSeconds: 4, fetchedAt: 5000, tickAt: 6000, arc: true}))
  assert.equal(arcClockSeconds(clock, 7000), 6)
})

test('сброс при смене сеанса', () => {
  const prev = updateArcClock(null, input({serverSeconds: 70}))
  const next = updateArcClock(prev, input({sessionId: 8, serverSeconds: 0}))
  assert.equal(arcClockSeconds(next, 12000), 0)
})

test('не считаем весь пропуск при исчезновении телеметрии', () => {
  let clock = updateArcClock(null, input({tickAt: 1000, arc: true}))
  clock = updateArcClock(clock, input({tickAt: 1500, arc: true}))
  assert.equal(arcClockSeconds(clock, 12000), 6.5)
  clock = updateArcClock(clock, input({tickAt: 16000, arc: true}))
  assert.equal(arcClockSeconds(clock, 16000), 6.5)
})

test('показание без дуги не запускает таймер; начальное время берём из сервера', () => {
  const clock = updateArcClock(null, input({serverSeconds: 18, tickAt: 4000, arc: false}))
  assert.equal(arcClockSeconds(clock, 99000), 18)
})
