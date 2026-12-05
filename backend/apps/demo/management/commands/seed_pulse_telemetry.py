"""Создать короткий учебный импульсный сеанс для проверки масштаба графика.

Не подключается к ESP32, не включает аппарат, не создаёт техкарту.
Подходит для тестирования исторического графика без потери пиков при
HTTP-опросе 2 Гц. Все токи и напряжения искусственные, не WPS.
"""

from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.demo.pulse_waveform import BASE_A, FREQUENCY_HZ, PEAK_A, SAMPLE_HZ, samples
from apps.equipment.models import Equipment
from apps.welders.models import Welder
from apps.welding.clickhouse import get_client
from apps.welding.models import ArcRun, WeldingSession

PREFIX = "demo-pulse-"


class Command(BaseCommand):
    help = "Создать архивную тестовую импульсную сварку для проверки графика"

    def add_arguments(self, parser):
        parser.add_argument("--node", help="node_id аппарата, по умолчанию node-01 или первый доступный")
        parser.add_argument("--seconds", type=int, default=60, help="длина дуги: 10–120 с")
        parser.add_argument("--hz", type=float, default=FREQUENCY_HZ, help="частота импульсов: 0.5–2 Гц")
        parser.add_argument("--clear", action="store_true", help="удалить только сеансы этого генератора")

    def handle(self, *args, **opts):
        if opts["clear"]:
            self.clear()
            return

        seconds = opts["seconds"]
        frequency = opts["hz"]
        if not (10 <= seconds <= 120):
            raise CommandError("--seconds должно быть в диапазоне 10–120")
        if not (0.5 <= frequency <= 2):
            raise CommandError("--hz должно быть в диапазоне 0.5–2, при 10 замерах/с")

        active = Equipment.objects.filter(is_active=True)
        equipment = (active.filter(node_id=opts["node"]).first() if opts["node"] else
                     active.filter(node_id="node-01").first() or
                     active.exclude(node_id__isnull=True).exclude(node_id="").first())
        if equipment is None:
            raise CommandError("Не найдено оборудование с node_id. Загрузите справочники или укажите --node")

        now = timezone.now()
        started = now - timedelta(seconds=seconds + 30)
        finished = started + timedelta(seconds=seconds)
        raw = list(samples(seconds, frequency))
        currents = [x[1] for x in raw]
        volts = [x[2] for x in raw]
        sid = PREFIX + uuid4().hex[:16]

        try:
            clickhouse = get_client()
            # Убедиться, что целевая таблица существует, ДО создания сеанса.
            clickhouse.execute("SELECT 1 FROM welding.samples LIMIT 1")
        except Exception as exc:
            raise CommandError(f"ClickHouse недоступен: {exc}") from exc

        with transaction.atomic():
            session = WeldingSession.objects.create(
                external_id=sid,
                equipment=equipment,
                welder=Welder.objects.filter(is_active=True).first(),
                mode=WeldingSession.Mode.TRIAL,
                started_at=started,
                finished_at=finished,
            )
            arc = ArcRun.objects.create(
                session=session, started_at=started, finished_at=finished,
                current_avg=Decimal(str(round(sum(currents) / len(currents), 1))),
                current_min=Decimal(str(round(min(currents), 1))),
                current_max=Decimal(str(round(max(currents), 1))),
                voltage_avg=Decimal(str(round(sum(volts) / len(volts), 1))),
                pulse_freq=Decimal(str(frequency)),
                telemetry_complete=True,
            )
            records = [
                (arc.id, sid, equipment.node_id or "demo", started + timedelta(seconds=t),
                 i, i, i, u)
                for t, i, u in raw
            ]
            try:
                clickhouse.execute(
                    "INSERT INTO welding.samples "
                    "(arc_id, session_id, node, at, i_avg, i_min, i_max, u_avg) VALUES", records,
                )
            except Exception as exc:
                raise CommandError(f"Не удалось записать замеры в ClickHouse: {exc}") from exc

        self.stdout.write(self.style.SUCCESS(
            f"Готово: сеанс {session.id}, оборудование {equipment.name} (ID {equipment.id}); "
            f"{len(raw)} точек по {SAMPLE_HZ} Гц."
        ))
        self.stdout.write(f"Имитация: {BASE_A:g}–{PEAK_A:g} А, {frequency:g} Гц, {seconds} с, режим «Отработка»")
        self.stdout.write(f"Открыть в портале: /telemetry/equipment/{equipment.id}?session={session.id}")
        self.stdout.write("Очистить только эти демосеансы: python manage.py seed_pulse_telemetry --clear")

    def clear(self):
        qs = WeldingSession.objects.filter(external_id__startswith=PREFIX)
        ids = list(qs.values_list("external_id", flat=True))
        if not ids:
            self.stdout.write("Демоимпульсы отсутствуют")
            return
        try:
            # Не трогаем чужие записи. Дождаться удаления из ClickHouse,
            # прежде чем удалить сеансы из PostgreSQL.
            get_client().execute(
                "ALTER TABLE welding.samples DELETE WHERE session_id IN %(ids)s",
                {"ids": tuple(ids)}, settings={"mutations_sync": 1},
            )
        except Exception as exc:
            raise CommandError(f"ClickHouse: очистка не выполнена, сеансы сохранены: {exc}") from exc
        count, _ = qs.delete()
        self.stdout.write(self.style.SUCCESS(f"Демосеансы удалены: {len(ids)} (связанных записей {count})"))
