import type { WeldingSession } from '@/shared/types/welding'
import type { ReceivedTick } from './useTelemetrySocket'

/** Свежий SID важнее незакрытой записи в БД. */
export function currentSession(sessions: WeldingSession[], tick: ReceivedTick | null): WeldingSession | null {
  return sessions.find((session) => session.finishedAt === null && (
    tick === null || (tick.sid !== '' && session.externalId === tick.sid && tick.sourceOn !== false)
  )) ?? null
}

export function sourceState(tick: ReceivedTick | null, session: WeldingSession | null) {
  const power = tick?.sourceOn === true ? 'Включён' : tick?.sourceOn === false ? 'Выключен' : 'Неизвестно'
  const authorization = tick?.allowed === true ? 'Допуск получен' : tick?.allowed === false ? 'Нет авторизации' : 'Неизвестно'
  const welder = tick?.allowed === true ? (tick.welderName || session?.welderName || 'Сварщик не определён') : null
  const process = !tick ? 'Нет свежих данных'
    : tick.sourceOn === false ? 'Не работает'
    : tick.sampleValid === false ? 'Измерения недостоверны'
    : tick.arc ? 'Горение дуги'
    : session ? (session.arcsCount > 0 ? 'Пауза после дуги' : 'Ожидание первой дуги')
    : tick.sid || tick.allowed === true ? 'Ожидание данных сеанса'
    : 'Сеанс отсутствует'
  return { power, authorization, welder, process }
}
