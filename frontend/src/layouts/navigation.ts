import {
  Activity,
  AlignLeft,
  FileText,
  Gauge,
  House,
  Layers,
  Sparkles,
  UserRound,
  Wrench,
  Zap,
  type LucideIcon,
} from 'lucide-react'

export const paths = {
  dashboard: '/',
  welds: '/welds',
  telemetry: '/telemetry',
  engineeringSearch: '/engineering-search',
  cards: '/cards',
  parts: '/parts',
  materials: '/materials',
  equipment: '/equipment',
  attestation: '/attestation',
  service: '/service',
  login: '/login',
} as const

/** Какой счётчик показывать у пункта меню */
export type NavCounter = 'attestation' | 'service'

export interface NavItem {
  to: string
  label: string
  icon: LucideIcon
  counter?: NavCounter
}

export interface NavGroup {
  title: string
  items: NavItem[]
}

export const navigation: NavGroup[] = [
  {
    title: 'Производство',
    items: [
      { to: paths.dashboard, label: 'Рабочий стол', icon: House },
      { to: paths.welds, label: 'Сварные швы', icon: Activity },
      { to: paths.telemetry, label: 'Телеметрия', icon: Gauge },
      { to: paths.engineeringSearch, label: 'Интеллектуальный поиск', icon: Sparkles },
    ],
  },
  {
    title: 'Технология',
    items: [
      { to: paths.cards, label: 'Технологические карты', icon: FileText },
      { to: paths.parts, label: 'Детали и операции', icon: AlignLeft },
      { to: paths.materials, label: 'Справочники', icon: Layers },
    ],
  },
  {
    title: 'Персонал и оборудование',
    items: [
      { to: paths.attestation, label: 'Аттестация сварщиков', icon: UserRound, counter: 'attestation' },
      { to: paths.equipment, label: 'Оборудование', icon: Zap },
      { to: paths.service, label: 'Заявки на обслуживание', icon: Wrench, counter: 'service' },
    ],
  },
]
