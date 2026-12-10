# Приём телеметрии: события → PostgreSQL, замеры → ClickHouse.

import json
import logging
import os
import sys
import threading
import time
from datetime import datetime, timedelta, timezone

import django
import paho.mqtt.client as mqtt
from clickhouse_driver import Client as ClickHouseClient
from raw_samples import RawIngest, parse_packet

# Django ORM из примонтированного backend.
sys.path.insert(0, "/backend")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

# Модели импортируются после django.setup().
from apps.equipment.models import Equipment  # noqa: E402
from apps.equipment.validators import is_valid_node_id  # noqa: E402
from apps.welders.models import Welder  # noqa: E402
from apps.welding.models import ArcRun, WeldingSession  # noqa: E402
from apps.welding.broadcast import send_event, send_live  # noqa: E402
from apps.welding.watchdog import check_offline, touch  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)
log = logging.getLogger("collector")

MQTT_HOST = os.environ.get("MQTT_HOST", "mqtt")
MQTT_PORT = int(os.environ.get("MQTT_PORT", 1883))

# Пакетные вставки ограничивают число частей ClickHouse.
BATCH_SIZE = 5000
BATCH_SECONDS = 5


class Collector:
    def __init__(self):
        self.bad_nodes: set[str] = set()
        self.poll_manager = None
        self.duplicate_nodes: set[str] = set()
        self.ch = ClickHouseClient(
            host=os.environ.get("CH_HOST", "clickhouse"),
            port=9000,
            database=os.environ.get("CH_DB", "welding"),
            user=os.environ.get("CH_USER", "welding"),
            password=os.environ.get("CH_PASSWORD", "welding"),
        )
        # Независимый клиент: HTTP-сбор и обычные агрегаты не затрагиваются.
        self.raw_enabled = os.environ.get("RAW_TELEMETRY_ENABLED", "0") == "1"
        self.raw = RawIngest(ClickHouseClient(
            host=os.environ.get("CH_HOST", "clickhouse"), port=9000,
            database=os.environ.get("CH_DB", "welding"),
            user=os.environ.get("CH_USER", "welding"),
            password=os.environ.get("CH_PASSWORD", "welding"),
            connect_timeout=3, send_receive_timeout=5,
        )) if self.raw_enabled else None
        # Отдельные блокировки буфера и клиента ClickHouse: запись из нескольких потоков.
        self.buffer: list[tuple] = []
        self.buffer_lock = threading.Lock()
        self.flush_lock = threading.Lock()
        self.last_flush = time.monotonic()

        # Кэш ID участков для замеров и досылки.
        self.arc_ids: dict[tuple[str, int], int] = {}
        self.last_watch = time.monotonic()


    def run(self):
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        client.on_connect = self.on_connect
        client.on_message = self.on_message

        while True:
            try:
                client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
                break
            except OSError as exc:
                log.warning("брокер недоступен (%s), жду 5 секунд", exc)
                time.sleep(5)

        client.loop_start()
        log.info("приёмник запущен")

        if os.environ.get("POLL_NODES") == "1":
            from poller import PollManager
            self.poll_manager = PollManager(self)
            self.poll_manager.start()

        try:
            while True:
                time.sleep(1)
                self.flush_if_due()
                self.watch_if_due()
                self.flush_raw(client)
        except KeyboardInterrupt:
            log.info("остановка, сбрасываю накопитель")
            self.flush()
            self.flush_raw(client)
            client.loop_stop()


    def watch_if_due(self):
        """Проверка доступности узлов раз в 5 секунд."""
        if time.monotonic() - self.last_watch < 5:
            return
        self.last_watch = time.monotonic()
        try:
            lost = check_offline()
            if lost:
                log.warning("узлов потеряно: %s", lost)
        except Exception:
            log.exception("ошибка проверки связи")        


    def on_connect(self, client, userdata, flags, reason_code, properties=None):
        if reason_code != 0:
            log.error("не удалось подключиться к брокеру: %s", reason_code)
            return

        for topic in ("weld/+/session", "weld/+/arc", "weld/+/samples",
                      "weld/+/access", "weld/+/status", "weld/+/live"):
            client.subscribe(topic, qos=1)
        if self.raw_enabled:
            client.subscribe("weld/+/raw_samples", qos=1)
        log.info("подписался на темы узлов")

    def on_message(self, client, userdata, msg):
        """Точка входа: сюда попадает каждое сообщение из брокера."""
        if msg.topic.endswith("/raw_samples"):
            self.handle_raw(msg)
            return
        try:
            data = json.loads(msg.payload)
        except (json.JSONDecodeError, UnicodeDecodeError):
            log.warning("не разобрал сообщение в %s", msg.topic)
            return

        kind = msg.topic.rsplit("/", 1)[-1]
        node = data.get("node")
        if node is not None and not (isinstance(node, str) and is_valid_node_id(node)):
            # Недопустимый node_id логируем один раз.
            if repr(node) not in self.bad_nodes:
                self.bad_nodes.add(repr(node))
                log.error(
                    "сообщение в %s с недопустимым именем узла %r пропущено: "
                    "нужны латиница, цифры, дефис и точка, например node-01",
                    msg.topic, node,
                )
            return
        if node:
            touch(node)

        # HTTP уже регистрирует сеансы и замеры этих узлов; MQTT не должен их дублировать.
        if (
            kind in ("session", "arc", "samples", "live")
            and self.poll_manager is not None
            and node in self.poll_manager.pollers
        ):
            if node not in self.duplicate_nodes:
                self.duplicate_nodes.add(node)
                log.info(
                    "узел %s опрашивается по HTTP — его данные сварки по MQTT "
                    "пропускаю, чтобы не задвоить сеансы", node,
                )
            return

        try:
            if kind == "session":
                self.handle_session(data)
            elif kind == "arc":
                self.handle_arc(data)
            elif kind == "samples":
                self.handle_samples(data)
            elif kind == "access":
                self.handle_access(client, data)
            elif kind == "status":
                self.handle_status(data)
            elif kind == "live":
                self.handle_live(data)    
        except Exception:
            log.exception("ошибка при обработке %s", msg.topic)


    def handle_raw(self, msg):
        if self.raw is None or msg.retain or len(msg.payload) > 65536:
            return
        try:
            prefix, node, kind = msg.topic.split("/")
            if prefix != "weld" or kind != "raw_samples":
                return
            key, rows = parse_packet(node, json.loads(msg.payload))
            if self.find_equipment(node) is None:
                return
            if not self.raw.enqueue(key, rows):
                log.warning("raw queue full for %s; no ACK", node)
        except Exception:
            log.exception("raw packet rejected: %s", msg.topic)

    def flush_raw(self, client):
        if self.raw is not None:
            def acknowledge(node, data):
                result = client.publish(f"weld/{node}/raw_samples/ack", json.dumps(data), qos=1)
                if result.rc != mqtt.MQTT_ERR_SUCCESS:
                    raise RuntimeError(f"MQTT ACK publish rc={result.rc}")
            self.raw.flush(acknowledge)

    def handle_session(self, data):
        """Начало и конец сеанса сварки."""
        sid = data["sid"]

        if data.get("event") == "start":
            equipment = self.find_equipment(data["node"])
            if equipment is None:
                log.warning("узел %s не привязан к оборудованию", data["node"])
                return

            welder = None
            uid = data.get("uid")
            if uid:
                welder = Welder.objects.filter(rfid_uid=uid.lower()).first()

            # Без указанного режима не считаем сварку работой по техпроцессу.
            mode = data.get("mode") or WeldingSession.Mode.UNSPECIFIED
            WeldingSession.objects.update_or_create(
                external_id=sid,
                defaults={
                    "equipment": equipment,
                    "welder": welder,
                    "mode": mode,
                    "route_code_raw": data.get("route_code", ""),
                    "started_at": ms_to_dt(data["ts"]),
                },
            )

            send_event(data["node"], {
                "event": "session_start",
                "sid": sid,
                "welder": welder.fio if welder else "",
                "mode": mode,
            })
 


            log.info("сеанс %s начат на %s", sid, equipment.name)

        elif data.get("event") == "stop":
            session = WeldingSession.objects.filter(external_id=sid).first()
            if session:
                if session.finished_at is not None:
                    return
                session.finished_at = max(session.started_at, ms_to_dt(data["ts"]))
                session.end_reason = WeldingSession.EndReason.UNKNOWN
                session.save(update_fields=["finished_at", "end_reason"])
                log.info("сеанс %s закончен", sid)
                self.analyze_later(session)
                send_event(data["node"], {"event": "session_stop", "sid": sid})

    def handle_arc(self, data):
        """Участок непрерывного горения дуги."""
        session = WeldingSession.objects.filter(external_id=data["sid"]).first()
        if session is None:
            log.warning("участок дуги для неизвестного сеанса %s", data["sid"])
            return

        key = (data["sid"], data["aid"])

        if data.get("event") == "start":
            arc = ArcRun.objects.create(
                session=session,
                started_at=ms_to_dt(data["ts"]),
            )
            self.arc_ids[key] = arc.id

        elif data.get("event") == "stop":
            arc_id = self.arc_ids.get(key)
            if arc_id is None:
                return
            ArcRun.objects.filter(id=arc_id).update(
                finished_at=ms_to_dt(data["ts"]),
                current_avg=data.get("i_avg"),
                current_min=data.get("i_min"),
                current_max=data.get("i_max"),
                voltage_avg=data.get("u_avg"),
                pulse_freq=data.get("pulse_hz"),
                telemetry_complete=True,
            )

    def handle_samples(self, data):
        """Время замеров рассчитывается по t0 и шагу пакета."""
        key = (data["sid"], data["aid"])
        arc_id = self.arc_ids.get(key)
        if arc_id is None:
            # Досылка или участок ещё не в кэше.
            arc_id = self.find_arc_id(data["sid"], data["aid"])
            if arc_id is None:
                log.warning("порция для неизвестного участка %s", key)
                return
            self.arc_ids[key] = arc_id

        t0 = data["t0"]
        dt = data.get("dt", 100)
        node = data["node"]
        sid = data["sid"]

        rows = []
        for index, point in enumerate(data["points"]):
            i_avg, i_min, i_max, u_avg = point
            rows.append((
                arc_id, sid, node,
                ms_to_dt(t0 + index * dt),
                i_avg, i_min, i_max, u_avg,
            ))
        self.add_rows(rows)

        self.flush_if_due()

    def handle_access(self, client, data):
        """Запрос допуска по карте: отвечаем в тему ack.

        Логика fail-closed: если сварщик не найден или допуск
        просрочен — запрет. Узел без ответа тоже запрещает.
        """
        from datetime import date

        uid = (data.get("uid") or "").strip().lower()
        node = data["node"]
        answer = {
            "ts": int(time.time() * 1000),
            "req": data.get("req", ""),
            "allowed": False,
            "welder": "",
            "welder_id": None,
            "methods": [],
            "reason": "",
        }

        welder = Welder.objects.filter(rfid_uid=uid, is_active=True).first()
        if welder is None:
            answer["reason"] = "карта не зарегистрирована"
        else:
            valid = welder.attestations.filter(
                status="done", valid_until__gte=date.today()
            ).select_related("method")

            answer["welder"] = welder.fio
            answer["welder_id"] = welder.id
            answer["methods"] = [a.method_id for a in valid]

            equipment = self.find_equipment(node)
            if not valid.exists():
                answer["reason"] = "нет действующего допуска"
            elif equipment and equipment.method_id not in answer["methods"]:
                answer["reason"] = "нет допуска на этот способ"
            else:
                answer["allowed"] = True

        client.publish(f"weld/{node}/access/ack", json.dumps(answer), qos=1)
        log.info("допуск %s для %s: %s", uid, node, answer["allowed"])

    def handle_status(self, data):
        """Обновить диагностические поля, присланные узлом."""
        touch(
            data["node"],
            last_status_at=datetime.now(timezone.utc),
            queued=data.get("queued", 0),
            ip=data.get("ip"),
            firmware=data.get("fw"),
            uptime_seconds=data.get("uptime"),
            free_bytes=data.get("free"),
            temperature=data.get("temp"),
            reset_reason=data.get("reset", ""),
        )
        if data.get("queued", 0) > 0:
            log.info("узел %s досылает %s порций", data["node"], data["queued"])

    def handle_live(self, data):
        """Живые значения для интерфейса, без записи в БД."""
        send_live(data["node"], {
            "i": data.get("i"),
            "u": data.get("u"),
            "arc": data.get("arc", False),
            "source_on": data.get("source_on"),
            "allowed": data.get("allowed"),
            "sample_valid": data.get("sample_valid"),
            "sid": data.get("sid", ""),
            "ts": data.get("ts"),
        })



    def add_rows(self, rows: list[tuple]) -> None:
        """Положить точки в накопитель. Вызывается из любого потока."""
        with self.buffer_lock:
            self.buffer.extend(rows)

    def flush_if_due(self):
        """Сбрасываем пачку, когда накопилось достаточно или прошло время."""
        with self.buffer_lock:
            size = len(self.buffer)
        if not size:
            return
        big = size >= BATCH_SIZE
        old = time.monotonic() - self.last_flush >= BATCH_SECONDS
        if big or old:
            self.flush()

    def flush(self):
        """Одна вставка в ClickHouse на всю пачку."""
        with self.flush_lock:
            with self.buffer_lock:
                rows, self.buffer = self.buffer, []
            if not rows:
                return
            try:
                self.ch.execute(
                    "INSERT INTO welding.samples "
                    "(arc_id, session_id, node, at, i_avg, i_min, i_max, u_avg) VALUES",
                    rows,
                )
                log.info("записано точек: %s", len(rows))
            except Exception:
                # При ошибке вставки возвращаем пачку в буфер.
                log.exception("ошибка записи в ClickHouse, оставляю в буфере")
                with self.buffer_lock:
                    self.buffer = rows + self.buffer
            finally:
                self.last_flush = time.monotonic()


    @staticmethod
    def find_equipment(node_id):
        return Equipment.objects.filter(node_id=node_id).first()

    @staticmethod
    def find_arc_id(sid, aid):
        """Участок по порядковому номеру внутри сеанса —
        для досылки после обрыва связи."""
        arcs = ArcRun.objects.filter(
            session__external_id=sid
        ).order_by("started_at").values_list("id", flat=True)
        arcs = list(arcs)
        return arcs[aid - 1] if 0 < aid <= len(arcs) else None

    @staticmethod
    def analyze_later(session):
        """Синхронный анализ закрытого сеанса."""
        if session.operation_run_id is None:
            return
        try:
            from apps.welding.analysis import analyze
            analyze(session.operation_run)
        except Exception:
            log.exception("ошибка разбора сеанса %s", session.id)


def ms_to_dt(ms):
    """Миллисекунды от эпохи → время с часовым поясом UTC."""
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)


if __name__ == "__main__":
    Collector().run()