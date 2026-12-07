import { createBrowserRouter } from 'react-router'
import { AppLayout } from '@/layouts/AppLayout'
import { paths } from '@/layouts/navigation'
import type { RouteHandle } from '@/layouts/Topbar'
import { AttestationEditPage } from '@/pages/AttestationEditPage'
import { AttestationPage } from '@/pages/AttestationPage'
import { CardEditPage } from '@/pages/CardEditPage'
import { CardSheetPage } from '@/pages/CardSheetPage'
import { CardsPage } from '@/pages/CardsPage'
import { CardTapsPage } from '@/pages/CardTapsPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { EngineeringSearchPage } from '@/pages/EngineeringSearchPage'
import { EquipmentPage } from '@/pages/EquipmentPage'
import { EquipmentTelemetryPage } from '@/pages/EquipmentTelemetryPage'
import { LoginPage } from '@/pages/LoginPage'
import { NotFoundPage } from '@/pages/NotFoundPage'
import { PartPage } from '@/pages/PartPage'
import { PartsPage } from '@/pages/PartsPage'
import { MaterialsPage } from '@/pages/MaterialsPage'
import { ServicePage } from '@/pages/ServicePage'
import { TelemetryDebugPage } from '@/pages/TelemetryDebugPage'
import { TelemetryPage } from '@/pages/TelemetryPage'
import { TelemetrySummaryPage } from '@/pages/TelemetrySummaryPage'
import { WeldPage } from '@/pages/WeldPage'
import { WeldsPage } from '@/pages/WeldsPage'

export const router = createBrowserRouter([
  { path: paths.login, element: <LoginPage /> },
  {
    element: <AppLayout />,
    children: [
      {
        index: true,
        element: <DashboardPage />,
        handle: { crumb: 'Рабочий стол' } satisfies RouteHandle,
      },
      {
        path: paths.equipment,
        element: <EquipmentPage />,
        handle: { crumb: 'Оборудование' } satisfies RouteHandle,
      },
      {
        path: paths.welds,
        element: <WeldsPage />,
        handle: { crumb: 'Сварные швы' } satisfies RouteHandle,
      },
      {
        path: `${paths.welds}/:id`,
        element: <WeldPage />,
        handle: { crumb: 'Паспорт шва' } satisfies RouteHandle,
      },
      {
        path: paths.telemetry,
        element: <TelemetrySummaryPage />,
        handle: { crumb: 'Телеметрия' } satisfies RouteHandle,
      },
      {
        path: `${paths.telemetry}/active`,
        element: <TelemetryPage />,
        handle: { crumb: 'Оборудование в работе' } satisfies RouteHandle,
      },
      {
        path: `${paths.telemetry}/equipment/:id`,
        element: <EquipmentTelemetryPage />,
        handle: { crumb: 'Аппарат' } satisfies RouteHandle,
      },
      {
        path: `${paths.telemetry}/card-taps`,
        element: <CardTapsPage />,
        handle: { crumb: 'Журнал прикладываний карт' } satisfies RouteHandle,
      },
      // временно: проверка данных телеметрии, без оформления
      {
        path: `${paths.telemetry}/debug`,
        element: <TelemetryDebugPage />,
        handle: { crumb: 'Телеметрия: проверка данных' } satisfies RouteHandle,
      },
      {
        path: paths.engineeringSearch,
        element: <EngineeringSearchPage />,
        handle: { crumb: 'Интеллектуальный поиск' } satisfies RouteHandle,
      },
      {
        path: paths.cards,
        element: <CardsPage />,
        handle: { crumb: 'Технологические карты' } satisfies RouteHandle,
      },
      {
        path: `${paths.cards}/new`,
        element: <CardEditPage />,
        handle: { crumb: 'Новая карта' } satisfies RouteHandle,
      },
      {
        path: `${paths.cards}/:id`,
        element: <CardEditPage />,
        handle: { crumb: 'Технологическая карта' } satisfies RouteHandle,
      },
      {
        path: `${paths.cards}/:id/sheet`,
        element: <CardSheetPage />,
        handle: { crumb: 'Бланк техкарты' } satisfies RouteHandle,
      },
      {
        path: paths.parts,
        element: <PartsPage />,
        handle: { crumb: 'Детали и операции' } satisfies RouteHandle,
      },
      {
        path: `${paths.parts}/:id`,
        element: <PartPage />,
        handle: { crumb: 'Деталь' } satisfies RouteHandle,
      },
      {
        path: paths.materials,
        element: <MaterialsPage />,
        handle: { crumb: 'Справочники' } satisfies RouteHandle,
      },
      {
        path: paths.attestation,
        element: <AttestationPage />,
        handle: { crumb: 'Аттестация сварщиков' } satisfies RouteHandle,
      },
      {
        path: `${paths.attestation}/new`,
        element: <AttestationEditPage />,
        handle: { crumb: 'Новая аттестация' } satisfies RouteHandle,
      },
      {
        path: `${paths.attestation}/:id`,
        element: <AttestationEditPage />,
        handle: { crumb: 'Аттестация' } satisfies RouteHandle,
      },
      {
        path: paths.service,
        element: <ServicePage />,
        handle: { crumb: 'Заявки на обслуживание' } satisfies RouteHandle,
      },
      { path: '*', element: <NotFoundPage />, handle: { crumb: 'Не найдено' } satisfies RouteHandle },
    ],
  },
])
