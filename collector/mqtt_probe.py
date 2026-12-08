"""Стендовая проверка MQTT, независимо от рабочих сеансов и баз.
Запуск: docker compose exec collector python mqtt_probe.py --seconds 60
"""
import argparse
import json
import math
import os
import re
import time
from dataclasses import dataclass, field


@dataclass
class ProbeStats:
    seen: set[int] = field(default_factory=set)
    acks: dict[int, int] = field(default_factory=dict)
    duplicates: int = 0
    max_sample_gap_ms: int = 0
    last_seq: int = 0
    last_ms: int | None = None
    last_state: dict = field(default_factory=dict)

    def add(self, data):
        seq, sample_ms = data["seq"], data["sample_ms"]
        if seq in self.seen:
            self.duplicates += 1
        else:
            self.seen.add(seq)
        if seq > self.last_seq:
            if self.last_ms is not None:
                self.max_sample_gap_ms = max(self.max_sample_gap_ms, (sample_ms - self.last_ms) % 2**32)
            self.last_ms = sample_ms
            self.last_seq = seq
            self.last_state = data
        # Учитываем только ответы, соответствующие снимкам этого испытания.
        ack = data.get("ack_seq", 0)
        if ack in self.seen and isinstance(data.get("rtt_ms"), int):
            self.acks[ack] = data["rtt_ms"]

    def summary(self):
        if not self.seen:
            return {"received": 0}
        lo, hi = min(self.seen), max(self.seen)
        rtts = sorted(self.acks.values())
        return {
            "first_seq": lo, "last_seq": hi,
            "expected_between_first_last": hi - lo + 1,
            "received": len(self.seen), "missing": hi - lo + 1 - len(self.seen),
            "duplicates": self.duplicates, "max_sample_gap_ms": self.max_sample_gap_ms,
            "rtt_count": len(rtts),
            "rtt_p95_ms": rtts[math.ceil(.95 * len(rtts)) - 1] if rtts else None,
            "rtt_max_ms": max(rtts) if rtts else None,
            "source_on": self.last_state.get("source_on"),
            "arc": self.last_state.get("arc"),
            "sample_valid": self.last_state.get("sample_valid"),
            "i": self.last_state.get("i"), "u": self.last_state.get("u"),
        }


def main():
    import paho.mqtt.client as mqtt
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--node", default="node-01")
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9.-]+", args.node) or args.seconds < 1:
        parser.error("некорректные node/seconds")
    topic = f"weld/{args.node}/probe"
    stats = {}
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

    def on_connect(client, userdata, flags, reason, properties):
        if reason == 0:
            client.subscribe(topic, qos=0)
            print("MQTT подключён, ожидаю", topic, flush=True)
        else:
            print("Брокер отказал:", reason, flush=True)

    def on_message(client, userdata, msg):
        try:
            data = json.loads(msg.payload)
            boot = data["boot"]
            seq, ts = data["seq"], data["sample_ms"]
            if (data["node"] != args.node or not re.fullmatch(r"[0-9a-f]{8}", boot)
                or type(seq) is not int or not 1 <= seq < 2**32
                or type(ts) is not int or not 0 <= ts < 2**32):
                return
            stats.setdefault(boot, ProbeStats()).add(data)
            client.publish(topic + "/ack", f"{boot} {seq} {ts}", qos=0)
        except (ValueError, KeyError, TypeError, AttributeError):
            print("Некорректный probe-пакет", flush=True)

    def report():
        if not stats:
            print("Пакетов пока нет", flush=True)
        for boot, stat in stats.items():
            print(json.dumps({"boot": boot, **stat.summary()}, ensure_ascii=False), flush=True)

    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(os.getenv("MQTT_HOST", "mqtt"), int(os.getenv("MQTT_PORT", "1883")), 30)
    start = time.monotonic()
    next_report = start + 5
    try:
        while time.monotonic() - start < args.seconds:
            rc = client.loop(timeout=0.2)
            if rc != mqtt.MQTT_ERR_SUCCESS:
                time.sleep(0.5)
                try:
                    client.reconnect()
                except OSError:
                    pass
            if time.monotonic() >= next_report:
                report()
                next_report = time.monotonic() + 5
    except KeyboardInterrupt:
        pass
    finally:
        print("Итог испытания:", flush=True)
        report()
        client.disconnect()
    return 0 if stats else 1


if __name__ == "__main__":
    raise SystemExit(main())
