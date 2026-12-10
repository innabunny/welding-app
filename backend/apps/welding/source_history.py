from django.db import transaction
from django.db.models import F, Q

from apps.equipment.models import Equipment
from .models import ArcRun, SourcePowerPeriod, WeldingSession
from .session_timeline import _merge


def boolean_state(value):
    return value if isinstance(value, bool) else None


class SourcePowerRecorder:
    def __init__(self, node_id, gap_seconds):
        self.node_id = node_id
        self.gap_seconds = gap_seconds
        self.previous = None
        self.last_at = None
        self.initialized = False

    def _open(self):
        return SourcePowerPeriod.objects.filter(node_id=self.node_id, finished_at__isnull=True)

    def _close_open(self, reason):
        self._open().update(finished_at=F("last_observed_at"), end_reason=reason)

    def interrupt(self, reason):
        self._close_open(reason)
        self.previous = None
        self.last_at = None

    def observe(self, at, source_on, allowed):
        source_on = boolean_state(source_on)
        allowed = boolean_state(allowed)
        if self.last_at is not None and at <= self.last_at:
            return
        previous = self.previous
        with transaction.atomic():
            if not self.initialized:
                self._close_open(SourcePowerPeriod.EndReason.RESTART)
                previous = None
            elif self.last_at is not None and (at - self.last_at).total_seconds() >= self.gap_seconds:
                self._close_open(SourcePowerPeriod.EndReason.GAP)
                previous = None

            if source_on is True:
                period = self._open().select_for_update().first()
                if period is None:
                    equipment_id = Equipment.objects.filter(node_id=self.node_id).values_list("id", flat=True).first()
                    if equipment_id is not None:
                        period = SourcePowerPeriod.objects.create(
                            equipment_id=equipment_id, node_id=self.node_id, started_at=at,
                            last_observed_at=at, start_observed=previous is False,
                        )
                        period.authorization_events.create(at=at, allowed=allowed)
                elif at >= period.last_observed_at:
                    last = period.authorization_events.last()
                    if last is None or last.allowed != allowed:
                        period.authorization_events.create(at=at, allowed=allowed)
                    period.last_observed_at = at
                    period.save(update_fields=["last_observed_at"])
            elif source_on is False:
                self._open().filter(last_observed_at__lte=at).update(
                    finished_at=at, end_reason=SourcePowerPeriod.EndReason.OFF,
                )
            elif previous is True:
                self._close_open(SourcePowerPeriod.EndReason.UNKNOWN)

        self.initialized = True
        self.previous = source_on
        self.last_at = at


def period_row(period):
    return {
        "id": period.id, "started_at": period.started_at,
        "finished_at": period.finished_at, "last_observed_at": period.last_observed_at,
        "start_observed": period.start_observed, "end_reason": period.end_reason,
    }


def period_analysis(period):
    start = period.started_at
    end = period.finished_at or period.last_observed_at
    arcs = ArcRun.objects.filter(session__equipment_id=period.equipment_id, started_at__lt=end).filter(
        Q(finished_at__isnull=True) | Q(finished_at__gt=start),
    ).select_related("session")
    arc_intervals = [(arc.started_at, arc.finished_at or end) for arc in arcs
                     if arc.finished_at is not None or arc.session.finished_at is None]
    events = list(period.authorization_events.values_list("at", "allowed"))
    timeline = build_power_timeline(start, end, arc_intervals, events)
    sessions = WeldingSession.objects.filter(equipment_id=period.equipment_id, started_at__lt=end).filter(
        Q(finished_at__isnull=True) | Q(finished_at__gt=start),
    ).order_by("started_at", "id").values("id", "started_at", "finished_at", "welder_name")
    return {**period_row(period), **timeline, "sessions": list(sessions)}


def build_power_timeline(start, end, arcs, events):
    end = max(start, end)
    burning = _merge(arcs, start, end)
    events = sorted(events, key=lambda event: event[0])
    boundaries = sorted({start, end, *(t for p in burning for t in p), *(at for at, _ in events if start < at < end)})
    segments = []
    ei = ai = 0
    allowed = None
    totals = {"arc": 0.0, "unauthorized": 0.0, "authorization_unknown": 0.0}
    for left, right in zip(boundaries, boundaries[1:]):
        while ei < len(events) and events[ei][0] <= left:
            allowed = events[ei][1]
            ei += 1
        while ai < len(burning) and burning[ai][1] <= left:
            ai += 1
        arc = ai < len(burning) and burning[ai][0] <= left
        seconds = (right - left).total_seconds()
        if arc:
            totals["arc"] += seconds
        if allowed is False:
            totals["unauthorized"] += seconds
        elif allowed is None:
            totals["authorization_unknown"] += seconds
        if segments and segments[-1]["arc"] == arc and segments[-1]["allowed"] == allowed:
            segments[-1]["finished_at"] = right
            segments[-1]["seconds"] += seconds
        else:
            segments.append({"started_at": left, "finished_at": right, "seconds": seconds, "arc": arc, "allowed": allowed})
    total = max(0.0, (end - start).total_seconds())
    return {
        "total_seconds": total, "arc_seconds": totals["arc"],
        "unauthorized_seconds": totals["unauthorized"], "authorization_unknown_seconds": totals["authorization_unknown"],
        "arc_share": totals["arc"] / total * 100 if total else None,
        "segments": segments,
    }
