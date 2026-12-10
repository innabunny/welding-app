"""Experimental raw stream. Never creates or closes welding sessions."""
import logging
import math
import re
import threading
from collections import OrderedDict

log = logging.getLogger(__name__)
NODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]{0,49}")
BOOT = re.compile(r"[0-9a-f]{32}")
MAX_PACKETS = 1000
MAX_POINTS = 100
COLUMNS = (
    "node, boot_id, sequence, i_us, u_us, utc_ms, adc_i, adc_u, "
    "current_a, voltage_v, filtered_i, filtered_u, power_w, "
    "source_on, valid_i, valid_u, arc"
)
DDL = """CREATE TABLE IF NOT EXISTS welding.raw_samples (
    node String, boot_id String, sequence UInt64,
    i_us UInt64, u_us UInt64, utc_ms Nullable(UInt64),
    adc_i Nullable(Int16), adc_u Nullable(Int16),
    current_a Nullable(Float64), voltage_v Nullable(Float64),
    filtered_i Nullable(Float64), filtered_u Nullable(Float64),
    power_w Nullable(Float64), source_on Nullable(UInt8),
    valid_i UInt8, valid_u UInt8, arc UInt8,
    received_at DateTime64(3, 'UTC') DEFAULT now64(3)
) ENGINE = ReplacingMergeTree ORDER BY (node, boot_id, sequence)"""


def uint(value, maximum=2**63 - 1):
    if type(value) is not int or not 0 <= value <= maximum:
        raise ValueError("invalid unsigned integer")
    return value


def flag(value, nullable=False):
    if nullable and value is None:
        return None
    if type(value) is not bool:
        raise ValueError("invalid flag")
    return int(value)


def adc(value):
    if value is not None and (type(value) is not int or not -32768 <= value <= 32767):
        raise ValueError("invalid ADC value")
    return value


def number(value):
    if value is None:
        return None
    if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 1e6:
        raise ValueError("invalid measurement")
    return float(value)


def parse_packet(topic_node, data):
    if not isinstance(data, dict) or type(data.get("v")) is not int or data["v"] != 1:
        raise ValueError("unsupported raw protocol")
    node, boot = data.get("node"), data.get("boot_id")
    if node != topic_node or not NODE.fullmatch(topic_node) or not isinstance(boot, str) or not BOOT.fullmatch(boot):
        raise ValueError("invalid node or boot identifier")
    points = data.get("points")
    if not isinstance(points, list) or not 1 <= len(points) <= MAX_POINTS:
        raise ValueError("invalid point count")
    rows = []
    prev_seq = -1
    prev_i_us = -1
    prev_u_us = -1
    for p in points:
        if not isinstance(p, list) or len(p) != 14:
            raise ValueError("invalid raw point")
        seq, i_us, u_us, utc, ai, au, i, u, fi, fu, source, vi, vu, arc = p
        seq, i_us, u_us = uint(seq), uint(i_us), uint(u_us)
        if seq <= prev_seq or i_us < prev_i_us or u_us < prev_u_us:
            raise ValueError("non-monotonic packet")
        prev_seq, prev_i_us, prev_u_us = seq, i_us, u_us
        if utc is not None:
            utc = uint(utc, 253402300799999)
        ai, au = adc(ai), adc(au)
        i, u, fi, fu = map(number, (i, u, fi, fu))
        source, vi, vu, arc = flag(source, True), flag(vi), flag(vu), flag(arc)
        if (vi and (ai is None or i is None)) or (vu and (au is None or u is None)):
            raise ValueError("valid channel without measurement")
        power = i * u if vi and vu else None
        rows.append((node, boot, seq, i_us, u_us, utc, ai, au, i, u, fi, fu, power, source, vi, vu, arc))
    # Retransmission must retain the exact packet and point IDs.
    return (node, boot, rows[0][2], rows[-1][2]), rows


class RawIngest:
    def __init__(self, client, max_packets=MAX_PACKETS):
        self.client = client
        self.max_packets = max_packets
        self.pending = OrderedDict()
        self.lock = threading.Lock()
        self.initialized = False

    def enqueue(self, key, rows):
        with self.lock:
            if key in self.pending:
                if self.pending[key] != rows:
                    raise ValueError("packet ID reused with different contents")
                return True
            if len(self.pending) >= self.max_packets:
                return False  # no ACK: sender must retry
            self.pending[key] = rows
            return True

    def flush(self, acknowledge):
        # Called only by Collector's main loop, not MQTT network thread.
        with self.lock:
            batch = list(self.pending.items())[:100]
        if not batch:
            return 0
        try:
            if not self.initialized:
                self.client.execute(DDL)
                self.initialized = True
            rows = [row for _, points in batch for row in points]
            self.client.execute(f"INSERT INTO welding.raw_samples ({COLUMNS}) VALUES", rows,
                                settings={"async_insert": 0})
        except Exception:
            log.exception("raw samples not saved; retaining unacknowledged packets")
            return 0
        # ACK is only application-level confirmation of successful synchronous INSERT.
        # Lost ACKs cause retransmission; readers use FINAL for logical deduplication.
        with self.lock:
            for key, _ in batch:
                del self.pending[key]
        for (node, boot, first, last), points in batch:
            try:
                acknowledge(node, {"v": 1, "boot_id": boot, "first_seq": first,
                                   "last_seq": last, "count": len(points)})
            except Exception:
                log.exception("raw ACK failed; sender can retry")
        return len(rows)
