from hashlib import sha256


PAUSE_KINDS = {"before_first", "between", "after_last", "no_arc"}


def _merge(intervals, start, end):
    merged = []
    for left, right in sorted((max(a, start), min(b, end)) for a, b in intervals):
        if right <= left:
            continue
        if merged and left <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(right, merged[-1][1]))
        else:
            merged.append((left, right))
    return merged


def build_timeline(start, end, arcs, outages=(), *, closed):
    """Partition recorded session time; outages take precedence over arc state."""
    end = max(start, end)
    burning = _merge(arcs, start, end)
    unknown = _merge(outages, start, end)
    segments = []
    ai = oi = 0
    boundaries = sorted({start, end, *(t for p in burning + unknown for t in p)})
    for left, right in zip(boundaries, boundaries[1:]):
        while ai < len(burning) and burning[ai][1] <= left:
            ai += 1
        while oi < len(unknown) and unknown[oi][1] <= left:
            oi += 1
        if oi < len(unknown) and unknown[oi][0] <= left:
            kind = "unknown"
        elif ai < len(burning) and burning[ai][0] <= left:
            kind = "arc"
        elif not burning:
            kind = "no_arc"
        elif ai == 0:
            kind = "before_first"
        elif ai == len(burning):
            kind = "after_last"
        else:
            kind = "between"
        if segments and segments[-1]["kind"] == kind:
            segments[-1]["finished_at"] = right
        else:
            segments.append({"kind": kind, "started_at": left, "finished_at": right})
    totals = {"arc": 0.0, "pause": 0.0, "unknown": 0.0}
    for segment in segments:
        left, right = segment["started_at"], segment["finished_at"]
        kind = segment["kind"]
        seconds = (right - left).total_seconds()
        segment["seconds"] = seconds
        segment["key"] = sha256(f"{kind}|{left.isoformat()}|{right.isoformat()}".encode()).hexdigest()
        segment["can_annotate"] = closed and kind in PAUSE_KINDS
        totals["pause" if kind in PAUSE_KINDS else kind] += seconds
    total = (end - start).total_seconds()
    return {
        "started_at": start, "finished_at": end, "closed": closed,
        "total_seconds": total, "arc_seconds": totals["arc"],
        "pause_seconds": totals["pause"], "unknown_seconds": totals["unknown"],
        "arc_share": totals["arc"] / total * 100 if total else None,
        "segments": segments,
    }
