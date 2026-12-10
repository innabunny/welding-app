"""Границы сеанса определяются наблюдаемым состоянием допуска, не таймером портала."""


def opening_uid(source_on, allowed, uid, arc):
    if source_on is not True:
        return None
    if allowed is True and uid:
        return uid
    if allowed is False and arc is True:
        return ""
    return None


def end_reason(current_uid, source_on, allowed, uid, *, logout=False):
    if source_on is False:
        return "source_off"
    if source_on is not True:
        return None
    if allowed is True and uid and uid != current_uid:
        return "welder_changed" if current_uid else "unknown"
    if current_uid and allowed is False:
        return "logout" if logout else "unknown"
    return None


def observed_logout(st, uid, previous_seq, previous_at, at):
    """Только новое принятое событие той же карты в интервале наблюдения.

    Старое прикладывание (в том числе отложенный отзыв) не доказывает причину.
    """
    seq = st.get("tap_seq")
    if (not uid or previous_at is None or type(seq) is not int
            or type(previous_seq) is not int or seq <= previous_seq
            or st.get("tap_ok") is not True
            or str(st.get("tap_uid") or "").strip().lower() != uid):
        return False
    try:
        age = float(st["tap_age"])
    except (KeyError, ValueError, TypeError):
        return False
    elapsed = (at - previous_at).total_seconds()
    return 0 <= age <= elapsed + 0.1 and elapsed >= 0
