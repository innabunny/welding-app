import type { PostStatus } from './posts'

/**
 * Человекочитаемое состояние для таблицы постов. Не смешивать наличие
 * открытого сеанса с реально горящей дугой; неизвестное состояние не считать паузой.
 */
export interface EquipmentStateContext {
  status: PostStatus
  hasSession: boolean
  hasArcHistory: boolean
  nodeAssigned: boolean
}

export interface EquipmentStateLabel {
  label: string
  hint: string
}

export function equipmentStateLabel({
  status, hasSession, hasArcHistory, nodeAssigned,
}: EquipmentStateContext): EquipmentStateLabel {
  switch (status) {
    case 'arc':
      return hasSession
        ? { label: 'Варит', hint: 'Узел передаёт свежий признак горения дуги' }
        : { label: 'Дуга без сеанса', hint: 'Дуга обнаружена, но открытый сеанс ещё не получен из API' }
    case 'standby':
      return hasArcHistory
        ? { label: 'Пауза', hint: 'Сеанс открыт, свежие показания есть, дуга не горит' }
        : { label: 'Ожидание дуги', hint: 'Сеанс открыт, свежие показания есть, дуга ещё не зарегистрирована' }
    case 'session':
      return { label: 'Нет свежих данных', hint: 'Сеанс открыт, но состояние дуги сейчас неизвестно' }
    case 'free':
      return { label: 'На связи', hint: 'Узел доступен, открытого сеанса нет' }
    case 'offline':
      return { label: 'Нет связи', hint: 'Backend считает, что связь с узлом потеряна' }
    case 'no-node':
      return nodeAssigned
        ? { label: 'Нет данных узла', hint: 'Номер узла указан, но сообщений от него ещё не было' }
        : { label: 'Узел не назначен', hint: 'У оборудования не указан номер узла телеметрии' }
  }
}
