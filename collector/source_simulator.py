"""Opt-in HTTP test source. Run via the simulation Compose profile or manually."""

import argparse
import json
import math
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

NODE_ID = "source-sim-local"
NODE_IP = "127.0.0.2"
EQUIPMENT_NAME = "Испытательный источник (имитация)"


class Source:
    def __init__(self, uid="", tap_seq=0):
        self.lock = threading.Lock()
        self.seen = threading.Event()
        self.off_seen = threading.Event()
        self.uid = uid
        self.source_on = False
        self.allowed = False
        self.arc = False
        self.online = True
        self.valid = True
        self.tap_seq = tap_seq
        self.tap_uid = ""
        self.tap_ok = False
        self.tap_at = 0.0
        self.cards_ver = ""
        self.cards = set()
        self.arc_at = 0.0
        self.count = 0
        self.sum_a = self.sum_v = 0.0
        self.min_a = float("inf")
        self.max_a = 0.0

    def action(self, command):
        with self.lock:
            if command == "on":
                self.source_on = True
            elif command == "off":
                self.source_on = self.allowed = self.arc = False
                self.valid = True
                self.online = True
                self.off_seen.clear()
            elif command in ("auth", "logout"):
                if not self.source_on or self.arc:
                    return "Авторизация меняется только при включённом источнике без дуги."
                if not self.uid or self.uid not in self.cards:
                    return "Нет доступной RFID-карты в полученном списке."
                self.allowed = command == "auth"
                self.tap_seq += 1
                self.tap_uid = self.uid
                self.tap_ok = True
                self.tap_at = time.monotonic()
            elif command == "arc":
                if not self.source_on or not self.valid:
                    return "Включите источник и восстановите достоверность измерений."
                if not self.arc:
                    self.arc = True
                    self.arc_at = time.monotonic()
                    self.count = 0
                    self.sum_a = self.sum_v = self.max_a = 0.0
                    self.min_a = float("inf")
            elif command == "stop":
                self.arc = False
            elif command == "offline":
                self.online = False
            elif command == "online":
                self.online = True
            elif command == "invalid":
                self.valid = False
                self.arc = False
            elif command == "valid":
                self.valid = True
            else:
                return "Неизвестная команда."
        return self.describe()

    def describe(self):
        with self.lock:
            return (f"Источник: {'включён' if self.source_on else 'выключен'}; "
                    f"допуск: {'есть' if self.allowed else 'нет'}; "
                    f"дуга: {'горит' if self.arc else 'нет'}; "
                    f"связь: {'есть' if self.online else 'нет'}; "
                    f"замеры: {'достоверны' if self.valid and self.source_on else 'недоступны'}")

    def state(self):
        with self.lock:
            if not self.online:
                return None
            self.seen.set()
            if not self.source_on:
                self.off_seen.set()
            a = v = 0.0
            if self.arc:
                elapsed = time.monotonic() - self.arc_at
                ramp = min(1.0, 0.15 + elapsed / 1.5)
                a = round((118 + 4 * math.sin(elapsed * 2.3)) * ramp, 1)
                v = round((12.4 + 0.35 * math.sin(elapsed * 1.7)) * ramp, 1)
                self.count += 1
                self.sum_a += a
                self.sum_v += v
                self.min_a = min(self.min_a, a)
                self.max_a = max(self.max_a, a)
            return {
                "source_on": self.source_on, "sample_valid": self.source_on and self.valid,
                "allowed": self.allowed, "arc": self.arc,
                "measuring": self.source_on and self.valid,
                "welder": self.uid if self.allowed else "", "a": a, "v": v,
                "aa": self.sum_a / self.count if self.count else 0,
                "amin": self.min_a if self.count else 0,
                "amax": self.max_a if self.count else 0,
                "va": self.sum_v / self.count if self.count else 0,
                "tap_seq": self.tap_seq, "tap_uid": self.tap_uid, "tap_ok": self.tap_ok,
                "tap_age": max(0, time.monotonic() - self.tap_at) if self.tap_uid else 0,
                "cards_ver": self.cards_ver, "cards_n": len(self.cards),
                "t": 32, "free": 150000,
            }

    def set_cards(self, body):
        lines = body.decode("utf-8").splitlines()
        if not lines or not lines[0].startswith("v="):
            raise ValueError("bad card list")
        cards = {line.strip().lower() for line in lines[1:] if line.strip()}
        if any(not all(c in "0123456789abcdef" for c in uid) for uid in cards):
            raise ValueError("bad UID")
        with self.lock:
            self.cards_ver = lines[0][2:]
            self.cards = cards


def handler_for(source):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, body, content_type="text/plain; charset=utf-8"):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path != "/api/state":
                self.reply(404, b"Not found")
                return
            state = source.state()
            if state is None:
                self.reply(503, b"Offline")
                return
            self.reply(200, json.dumps(state, allow_nan=False).encode(), "application/json")

        def do_POST(self):
            if self.path != "/api/cards":
                self.reply(404, b"Not found")
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024 * 1024:
                    raise ValueError("bad size")
                source.set_cards(self.rfile.read(size))
            except (ValueError, UnicodeError):
                self.reply(400, b"Bad card list")
                return
            self.reply(200, b"OK")

    return Handler


# Long enough for the default 2 Hz polling and 5 s chart updates.
NAMED_CYCLE = [("off", 8), ("on", 12), ("auth", 15), ("arc", 22),
               ("stop", 12), ("arc", 20), ("stop", 10), ("logout", 12),
               ("auth", 12), ("logout", 8), ("off", 8)]
UNNAMED_CYCLE = [("off", 8), ("on", 12), ("arc", 20), ("stop", 12),
                 ("arc", 20), ("stop", 10), ("off", 8), ("offline", 12), ("online", 8)]


def prepare_equipment(method_id, requested_uid):
    sys.path.insert(0, "/backend")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    import django
    django.setup()
    from django.db import transaction
    from apps.equipment.models import Equipment
    from apps.methods.models import WeldingMethod
    from apps.welders.models import Welder
    from apps.welding.models import NodeState
    from poller import CardList

    with transaction.atomic():
        method_qs = WeldingMethod.objects.filter(is_active=True)
        method = (method_qs.filter(pk=method_id).first() if method_id else
                  method_qs.filter(process=WeldingMethod.Process.TIG).first())
        if method is None:
            raise SystemExit("Нет активного способа сварки. Укажите --method <код>.")
        if Equipment.objects.filter(node_ip=NODE_IP).exclude(node_id=NODE_ID).exists():
            raise SystemExit("Адрес имитатора уже занят другим оборудованием. Ничего не изменено.")
        equipment = Equipment.objects.filter(node_id=NODE_ID).first()
        if equipment is not None:
            if (equipment.name != EQUIPMENT_NAME or str(equipment.node_ip) != NODE_IP
                    or equipment.method_id != method.pk or not equipment.is_active):
                raise SystemExit("Идентификатор испытательного узла занят или его настройки изменены. Ничего не изменено.")
        else:
            Equipment.objects.create(name=EQUIPMENT_NAME, node_id=NODE_ID,
                                     node_ip=NODE_IP, method=method)
        _, cards = CardList.build(method.pk)
        if requested_uid is not None and requested_uid.lower() not in cards:
            raise SystemExit("Указанная RFID-карта не имеет допуска на выбранный способ сварки.")
        uid = requested_uid.lower() if requested_uid else (cards[0] if cards else "")
        seq = NodeState.objects.filter(node_id=NODE_ID).values_list("last_tap_seq", flat=True).first() or 0
        name = (Welder.objects.filter(rfid_uid__iexact=uid).values_list("fio", flat=True).first() or "") if uid else ""
    return uid, seq, name


def main():
    parser = argparse.ArgumentParser(description="Локальная имитация источника через HTTP")
    parser.add_argument("--manual", action="store_true", help="ручные команды вместо цикла")
    parser.add_argument("--method", help="код активного способа сварки (по умолчанию TIG)")
    parser.add_argument("--uid", help="UID существующей допущенной карты (по умолчанию первая доступная)")
    parser.add_argument("--no-rfid", action="store_true", help="не имитировать авторизацию")
    args = parser.parse_args()
    if args.no_rfid and args.uid:
        parser.error("--no-rfid и --uid несовместимы")
    if os.environ.get("POLL_NODES") != "1":
        raise SystemExit("Включите POLL_NODES=1 в .env и пересоздайте контейнер collector.")

    source = Source()
    # Bind before creating a database record. A second simulator cannot start.
    with ThreadingHTTPServer((NODE_IP, 80), handler_for(source)) as server:
        uid, seq, name = prepare_equipment(args.method, args.uid)
        source.uid = "" if args.no_rfid else uid
        source.tap_seq = seq
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            print(f"Откройте в телеметрии: {EQUIPMENT_NAME} ({NODE_ID}).", flush=True)
            if source.uid:
                print(f"Для имитации RFID используется существующая карта: {name}. Допуски не меняются.", flush=True)
            else:
                print("Авторизация не имитируется: режим без RFID.", flush=True)
            print("Ожидаю первого HTTP-опроса Collector (до 65 с). Ctrl+C — остановка.", flush=True)
            if not source.seen.wait(65):
                raise SystemExit("Collector не опросил узел. Проверьте его логи и POLL_NODES.")
            if args.manual:
                print("Команды: on, off, auth, logout, arc, stop, offline, online, invalid, valid, status, exit")
                while True:
                    command = input("> ").strip().lower()
                    if command == "exit":
                        break
                    print(source.describe() if command == "status" else source.action(command), flush=True)
            else:
                while True:
                    cycles = [NAMED_CYCLE, UNNAMED_CYCLE] if source.uid else [UNNAMED_CYCLE]
                    for cycle in cycles:
                        for command, seconds in cycle:
                            print(f"{command} ({seconds} с): {source.action(command)}", flush=True)
                            time.sleep(seconds)
        except (KeyboardInterrupt, EOFError):
            pass
        finally:
            source.action("off")
            # Give the real poller a chance to observe the shutdown before disconnecting.
            observed = source.off_seen.wait(5)
            if observed:
                time.sleep(1)
            print("Имитатор остановлен. История испытательного источника сохранена."
                  if observed else "Имитатор остановлен; выключение могло остаться ненаблюдаемым.", flush=True)
            server.shutdown()
            worker.join()


if __name__ == "__main__":
    main()
