from django.db.models import Q
from django.utils import timezone

from .models import NodeOutage
from .session_timeline import build_timeline


def session_analysis(session):
    closed = session.finished_at is not None
    end = session.finished_at or timezone.now()
    arcs, unknown = [], []
    for arc in session.arcs.all():
        if closed and arc.finished_at is None:
            unknown.append((arc.started_at, end))
        else:
            arcs.append((arc.started_at, arc.finished_at or end))
    outages = NodeOutage.objects.filter(
        node__equipment_id=session.equipment_id, started_at__lt=end,
    ).filter(Q(finished_at__isnull=True) | Q(finished_at__gt=session.started_at))
    unknown.extend((outage.started_at, outage.finished_at or end) for outage in outages)
    result = build_timeline(session.started_at, end, arcs, unknown, closed=closed)
    annotations = {a.key: a for a in session.pause_annotations.select_related("updated_by")}
    for segment in result["segments"]:
        annotation = annotations.get(segment["key"]) if segment["can_annotate"] else None
        segment["annotation"] = None if annotation is None else {
            "reason": annotation.reason, "comment": annotation.comment,
            "updated_by": str(annotation.updated_by) if annotation.updated_by else None,
            "updated_at": annotation.updated_at,
        }
        segment["hypothesis"] = None
    return result
