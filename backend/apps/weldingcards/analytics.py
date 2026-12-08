"""Объяснимый анализ накопленных технологических карт.

Чистые функции: без ORM, LLM и неявной подстановки режимов. Любое число
происходит из конкретных документов. Сводные медианы НЕ являются режимом
для производства: исходным решением остаётся цельная выпущенная карта.
"""

from collections import Counter, defaultdict
import json
from decimal import Decimal
from statistics import median


PASS_FIELDS = (
    ("current", "Ток", "А"),
    ("voltage", "Напряжение", "В"),
    ("speed", "Скорость сварки", "м/ч"),
    ("wire_speed", "Подача проволоки", "м/мин"),
    ("gas_flow", "Расход защитного газа", "л/мин"),
    ("backing_flow", "Газ на поддув", "л/мин"),
    ("plasma_flow", "Плазмообразующий газ", "л/мин"),
)
SINGLE_PASS_FIELDS = (
    ("filler_diameter", "Диаметр присадки", "мм"),
    ("pulse_current", "Ток импульса", "А"),
    ("pulse_time", "Длительность импульса", "с"),
    ("pause_current", "Ток паузы", "А"),
    ("pause_time", "Длительность паузы", "с"),
    ("beam_current", "Ток луча", "мА"),
)
CARD_FIELDS = (
    ("filler", "Присадка"),
    ("tungsten", "Вольфрамовый электрод"),
    ("shield_gas", "Защитный газ"),
    ("backing_gas", "Газ на поддув"),
    ("plasma_gas", "Плазмообразующий газ"),
    ("flux", "Флюс"),
    ("heat_treatment", "Термообработка"),
)


def _decimal(value):
    if value is None or value == "":
        return None
    try:
        result = Decimal(str(value))
        return result if result.is_finite() else None
    except (ValueError, ArithmeticError):
        return None


def _number(value):
    number = _decimal(value)
    if number is None:
        return ""
    return format(number.normalize(), "f").replace(".", ",")


def _passes_word(n):
    if n % 10 == 1 and n % 100 != 11:
        return "проход"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "прохода"
    return "проходов"


def _range(low, high, unit):
    low_n = _number(low)
    high_n = _number(high)
    if not low_n and not high_n:
        return None
    if low_n and high_n:
        return f"{low_n}{'–' + high_n if low_n != high_n else ''} {unit}"
    return f"{'от ' + low_n if low_n else 'до ' + high_n} {unit}"


def _signature(record):
    """В одну статистическую группу попадает лишь сопоставимая технология.

    Пары материал/толщина приводятся к симметричному виду, но НЕ
    разрываются. Например, сталь 2 мм + титан 8 мм не становится сталью
    8 мм, а TIG ручной и TIG механизированный не усредняются.
    """
    sides = sorted(
        ((str(record.get(f"material_{i}_id") or ""),
          _number(record.get(f"thickness_{i}"))) for i in (1, 2))
    )
    return (
        record["method_id"], record.get("welding_mode") or "",
        record.get("equipment_id"),
        record.get("joint_type") or "", record.get("seam_type") or "",
        record.get("groove_type") or "",
        record.get("groove_code") or "",
        record.get("groove_standard") or "",
        json.dumps(record.get("geometry_parameters") or {}, sort_keys=True, default=str),
        tuple((record.get(f"material_{i}_id"), _number(record.get(f"thickness_{i}"))) for i in (1, 2)) if record.get("geometry_parameters") else (),
        _number(record.get("groove_angle")),
        _number(record.get("groove_gap")),
        _number(record.get("groove_root")),
        *(record.get(field) or "" for field in (
            "filler", "shield_gas", "backing_gas", "plasma_gas", "flux", "tungsten"
        )),
        tuple(sides),
    )


def _coverage(record):
    count = 0
    for weld_pass in record["passes"]:
        for name, _, _ in PASS_FIELDS:
            count += int(weld_pass.get(f"{name}_min") is not None)
            count += int(weld_pass.get(f"{name}_max") is not None)
        for name, _, _ in SINGLE_PASS_FIELDS:
            count += int(weld_pass.get(name) is not None)
    count += sum(bool(record.get(name)) for name, _ in CARD_FIELDS)
    return count


def _pass_description(weld_pass):
    details = []
    for key, name, unit in PASS_FIELDS:
        value = _range(weld_pass.get(f"{key}_min"), weld_pass.get(f"{key}_max"), unit)
        if value:
            details.append(f"{name}: {value}")
    for key, name, unit in SINGLE_PASS_FIELDS:
        value = _number(weld_pass.get(key))
        if value:
            details.append(f"{name}: {value} {unit}")
    if weld_pass.get("filler"):
        details.append(f"Присадка: {weld_pass['filler']}")
    return details


def _card_ref(record):
    return {
        "id": record["id"],
        "card_no": record["card_no"],
        "revision": record["revision"],
        "is_released": record["is_released"],
        "is_demo": record["is_demo"],
        "method": record["method_name"],
        "equipment": record.get("equipment_name") or "",
        "thickness": _number(record["matched_thickness"]),
    }


def _medians(records, pass_no):
    """Медиана границ только у карт с одинаковым количеством проходов.

    Для частично заполненного поля выводим точное число наблюдений.
    Каждая медиана — ОПИСАТЕЛЬНАЯ статистика, не новый набор режимов.
    """
    rows = [next((p for p in card["passes"] if p["no"] == pass_no), None)
            for card in records]
    result = []
    for field, label, unit in PASS_FIELDS:
        paired = []
        for row in rows:
            if row is None:
                continue
            lower = _decimal(row.get(f"{field}_min"))
            upper = _decimal(row.get(f"{field}_max"))
            # Не создаём полный диапазон из разных карт и не выводим
            # статистику по единственному значению как подтверждённую пару.
            if lower is not None and upper is not None and lower <= upper:
                paired.append((lower, upper))
        if len(paired) < 2:
            continue
        low = median(pair[0] for pair in paired)
        high = median(pair[1] for pair in paired)
        result.append({
            "label": label,
            "range": _range(low, high, unit),
            "samples": len(paired),
        })
    return result


def build_analysis(records, *, material, thickness, process, match_kind, total_count=None):
    """Возвращает только доказуемые текстовые выводы и ссылки на источники."""
    total = total_count if total_count is not None else len(records)
    if not records:
        return {
            "found": False,
            "summary": (f"Для {material}, { _number(thickness) } мм, процесса {process} "
                        "сопоставимых карт с заполненными проходами не найдено."),
            "match_kind": "none", "source": None, "sources": [],
            "passes": [], "facts": [], "statistics": [],
            "basis_count": 0, "total_count": 0, "released_count": 0,
            "is_demo": False,
        }

    groups = defaultdict(list)
    for record in records:
        groups[_signature(record)].append(record)

    def group_rank(group):
        released_real = [r for r in group if r["is_released"] and not r["is_demo"]]
        released = [r for r in group if r["is_released"]]
        # Производственные выпущенные карты выше учебных и черновиков.
        # При равенстве — более представительная группа и полнота данных.
        return (int(bool(released_real)), len(released_real),
                int(bool(released)), len(released), len(group),
                max(_coverage(r) for r in group))

    group = max(groups.values(), key=group_rank)
    active = [r for r in group if r["is_released"]]
    active_real = [r for r in active if not r["is_demo"]]
    # Тестовые карты и черновики не смешиваем с действующими технологиями.
    basis = active_real if active_real else active if active else group
    # Без типа соединения, вида шва, оборудования и обеих сторон стыка
    # нельзя доказывать сопоставимость нескольких карт одной статистикой.
    required_for_comparison = (
        "joint_type", "seam_type", "equipment_id",
        "material_1_id", "material_2_id", "thickness_1", "thickness_2",
    )
    incomplete_geometry = any(
        any(r.get(field) is None or r.get(field) == ""
            for field in required_for_comparison)
        for r in basis
    )
    if incomplete_geometry and len(basis) > 1:
        basis = [max(basis, key=lambda r: (_coverage(r), -r["id"]))]
    preferred = max(basis, key=lambda r: (_coverage(r), -r["id"]))
    counts = Counter(len(r["passes"]) for r in basis)
    # В случае равенства предпочитаем количество проходов, характерное
    # для наиболее полной выпущенной карты; не округляем среднее 2,5 до 3.
    common_count, freq = sorted(
        counts.items(), key=lambda item: (-item[1],
            item[0] != len(preferred["passes"]), item[0])
    )[0]
    same_scheme = [r for r in basis if len(r["passes"]) == common_count]
    representative = max(same_scheme, key=lambda r: (_coverage(r), -r["id"]))
    source = _card_ref(representative)

    context = f"{material}, толщина {_number(thickness)} мм, процесс {process.upper()}"
    issued_total = sum(r["is_released"] for r in records)
    if match_kind == "exact":
        first_sentence = f"Для условий «{context}» найдено {total} карт(ы)"
    else:
        first_sentence = (
            f"Для условий «{context}» точного совпадения нет. "
            f"По ближайшей толщине найдено {total} карт(ы)"
        )
    summary = (
        f"{first_sentence} с заполненными проходами "
        f"(выпущенных: {issued_total}). "
        f"Для анализа выбрана группа из {len(group)} карт с одинаковыми "
        "способом, оборудованием, геометрией соединения, материалами "
        "обеих сторон и режимом сварки."
    )
    if match_kind == "nearby":
        summary += (f" Толщина у выбранной карты — "
                    f"{_number(representative['matched_thickness'])} мм; "
                    "это аналог, а не точное соответствие запросу.")

    facts = [
        f"Способ: {representative['method_name']}.",
        f"Оборудование: {representative.get('equipment_name') or 'не указано'}.",
        f"Режим: {representative.get('welding_mode') or 'не указан'}.",
    ]
    for key, label in (("joint_type", "Соединение"), ("seam_type", "Вид шва"),
                       ("groove_type", "Разделка")):
        if representative.get(key):
            facts.append(f"{label}: {representative[key]}.")
    if representative.get("material_2") and (
        representative.get("material_1_id") != representative.get("material_2_id")
        or representative.get("thickness_1") != representative.get("thickness_2")
    ):
        facts.append(
            f"Материалы сторон: {representative.get('material_1') or '—'} "
            f"({_number(representative.get('thickness_1'))} мм) и "
            f"{representative['material_2']} "
            f"({_number(representative.get('thickness_2'))} мм)."
        )
    for field, label in CARD_FIELDS:
        if representative.get(field):
            facts.append(f"{label}: {representative[field]}.")
    groove_params = []
    for field, label, unit in (
        ("groove_angle", "угол разделки", "°"),
        ("groove_gap", "зазор", "мм"),
        ("groove_root", "притупление", "мм"),
        ("groove_width", "ширина шва", "мм"),
        ("groove_toe", "заход валика на кромку", "мм"),
    ):
        if _decimal(representative.get(field)) is not None:
            groove_params.append(f"{label} {_number(representative[field])} {unit}")
    if groove_params:
        facts.append("Геометрия: " + ", ".join(groove_params) + ".")

    statistics = []
    if incomplete_geometry and len(group) > 1:
        statistics.append(
            "Для части карт не заполнены условия соединения или оборудование. "
            "Поэтому числовая статистика между ними не рассчитывается."
        )
    if active:
        if len(basis) == 1:
            statistics.append(
                f"В выпущенной карте {source['card_no']} предусмотрено "
                f"{common_count} {_passes_word(common_count)}. Данных для статистического "
                "обобщения нескольких действующих карт пока недостаточно."
            )
        else:
            statistics.append(
                f"В {freq} из {len(basis)} сопоставимых выпущенных карт "
                f"используется {common_count}-проходная схема "
                f"({round(freq / len(basis) * 100)}%)."
            )
    else:
        statistics.append(
            f"В выбранной группе {len(basis)} черновых карт. "
            "Выпущенных технологий нет, статистика не подтверждена действующими документами."
        )
    if len(groups) > 1:
        statistics.append(
            f"Остальные {len(records) - len(group)} карт(ы) отличаются "
            "условиями сварки и не включены в расчёты этой группы."
        )
    demo_in_group = sum(r["is_demo"] for r in group)
    if demo_in_group and not representative["is_demo"]:
        statistics.append(
            f"Учебных карт в группе: {demo_in_group}; они не участвуют "
            "в расчёте по действующим технологиям."
        )
    if representative["is_demo"]:
        statistics.append(
            "Источник относится к учебной серии QA: значения условные, "
            "они не являются накопленным производственным опытом."
        )

    pass_results = []
    for weld_pass in sorted(representative["passes"], key=lambda row: row["no"]):
        no = weld_pass["no"]
        pass_results.append({
            "no": no,
            "details": _pass_description(weld_pass),
            "medians": _medians(same_scheme, no) if len(same_scheme) >= 2 else [],
        })

    if not active:
        conclusion = (
            f"Ближайший найденный документ — черновик {source['card_no']}, "
            "ред. " + str(source["revision"]) + ". Его параметры можно изучить, "
            "но действующей выпущенной технологии для предложения нет."
        )
    elif representative["is_demo"]:
        conclusion = (
            f"Для проверки алгоритма выбрана учебная карта {source['card_no']}. "
            "Её значения можно использовать только для тестирования поиска."
        )
    elif match_kind == "nearby":
        conclusion = (
            f"Ближайший по толщине аналог — выпущенная карта "
            f"{source['card_no']}, ред. {source['revision']} "
            f"({_number(representative['matched_thickness'])} мм). "
            "Её режимы приведены для сравнения; прямого режима для "
            "запрошенной толщины в базе нет."
        )
    else:
        conclusion = (
            f"В качестве исходного технологического решения наиболее близка "
            f"выпущенная карта {source['card_no']}, ред. {source['revision']}. "
            "Параметры проходов выше приведены из неё целиком; "
            "статистические медианы других карт показаны отдельно."
        )

    return {
        "found": True,
        "summary": summary,
        "match_kind": match_kind,
        "source": source,
        "sources": [_card_ref(r) for r in records],
        "passes": pass_results,
        "facts": facts,
        "statistics": statistics,
        "conclusion": conclusion,
        "basis_count": len(basis),
        "total_count": total,
        "released_count": issued_total,
        "is_demo": representative["is_demo"],
        "is_draft_only": not bool(active),
    }
