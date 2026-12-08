"""Ответы на вопросы технолога с неполным набором условий.

Это не генератор новых режимов: выводится только связанная с конкретной картой
информация. Разделка и тип соединения сравниваются как точные коды.
Неизвестные в модели ГОСТ/ОСТ, размеры катета и назначение прохода
отражаются в ограничениях, а не превращаются в вымышленные совпадения.
"""

from collections import Counter
import json
from statistics import median

from .analytics import (PASS_FIELDS, SINGLE_PASS_FIELDS, _decimal, _number, _range, _signature,
                        _pass_description, _coverage)
from .engineering import MAX_ANALYSIS_CARDS, card_record

GOALS = frozenset({"process", "root", "passes", "wire_diameter", "groove", "speed", "mode"})


def normalize_code(value):
    """Только графические двойники С/C и Т/T в кодах соединений."""
    value = (value or "").upper().replace(" ", "")
    return value.translate(str.maketrans({"C": "С", "T": "Т"}))


def _reference(record):
    return {
        "id": record["id"], "card_no": record["card_no"],
        "revision": record.get("revision"),
        "is_released": record["is_released"], "is_demo": record["is_demo"],
        "method": record["method_name"],
        "equipment": record.get("equipment_name") or "не указано",
        "thickness": _number(record.get("matched_thickness")),
    }


def _row_value(record, field, title, unit):
    results = []
    for p in record["passes"]:
        if field in {"speed", "current", "voltage", "wire_speed"}:
            value = _range(p.get(f"{field}_min"), p.get(f"{field}_max"), unit)
        else:
            raw = p.get(field)
            value = f"{_number(raw)} {unit}" if raw is not None else None
        if value:
            results.append(f"проход {p['no']}: {title.lower()} {value}")
    return results


def _filler(record):
    values = []
    for p in record["passes"]:
        name = p.get("filler") or record.get("filler") or ""
        diameter = p.get("filler_diameter")
        # Диаметр из связанного справочника разрешён только при отсутствии
        # отдельного значения в проходе; данные не смешиваются по разным картам.
        if diameter is None:
            diameter = p.get("filler_catalog_diameter")
        if name or diameter is not None:
            text = f"проход {p['no']}: " + (f"присадка {name}" if name else "присадка")
            if diameter is not None:
                text += f", диаметр {_number(diameter)} мм"
            values.append(text)
    return values


def _relevant(record, goal):
    if goal in {"process", "mode"}:
        return [*_filler(record), *(f"проход {p['no']}: {detail}"
                for p in record["passes"] for detail in _pass_description(p))]
    if goal == "root":
        first = min(record["passes"], key=lambda row: row["no"], default=None)
        if not first:
            return []
        details = [*_pass_description(first), *_filler({**record, "passes": [first]})]
        if not details:
            return []
        return [f"Проход №{first['no']} (назначение «корневой» в карте не задано)", *details]
    if goal == "passes":
        return [f"Предусмотрено {len(record['passes'])} проходов"]
    if goal == "wire_diameter":
        return [row for row in _filler(record) if "диаметр" in row]
    if goal == "groove":
        groove = record.get("groove_type")
        if not groove:
            return []
        vals = [f"Разделка {groove}"]
        if record.get("groove_code"):
            vals.append(f"{record.get('groove_standard') or ''} {record['groove_code']}".strip())
        for field, name, unit in (("groove_angle", "угол", "°"),
                                  ("groove_gap", "зазор", "мм"),
                                  ("groove_root", "притупление", "мм")):
            if record.get(field) is not None:
                vals.append(f"{name} {_number(record[field])} {unit}")
        return vals
    if goal == "speed":
        return _row_value(record, "speed", "скорость сварки", "м/ч")
    return []


def _comparison_key(record):
    """Схема проходов, присадки и геометрия должны совпадать до расчёта."""
    required = ("joint_type", "seam_type", "equipment_id", "welding_mode",
                "material_1_id", "material_2_id", "thickness_1", "thickness_2")
    if any(record.get(field) in (None, "") for field in required):
        return ("incomplete", record["id"])
    scheme = tuple((p["no"], p.get("filler") or record.get("filler") or "",
                    _number(p.get("filler_diameter") if p.get("filler_diameter") is not None
                            else p.get("filler_catalog_diameter")),
                    p.get("speed_required"),
                    json.dumps(p.get("technical_extra") or {}, sort_keys=True, default=str))
                   for p in sorted(record["passes"], key=lambda p: p["no"]))
    return (_signature(record), *(_number(record.get(field)) for field in
            ("groove_width", "groove_toe", "groove_cap", "groove_root_cap", "plasma_nozzle_d", "seam_diameter")),
            record.get("heat_treatment") or "",
            json.dumps(record.get("technical_extra") or {}, sort_keys=True, default=str), scheme)


def _orientations(records, goal):
    """Медиана середины и границ полных диапазонов; не утверждённый режим."""
    if goal in {"groove", "passes", "wire_diameter"}:
        return []
    numbers = sorted(p["no"] for p in records[0]["passes"])
    if goal == "root":
        numbers = numbers[:1]
    result = []
    for no in numbers:
        rows = [p for r in records for p in r["passes"] if p["no"] == no]
        parameters = []
        for field, label, unit in PASS_FIELDS:
            if goal == "speed" and field != "speed":
                continue
            pairs = []
            for row in rows:
                low, high = (_decimal(row.get(f"{field}_{suffix}")) for suffix in ("min", "max"))
                if low is not None and high is not None and low <= high:
                    pairs.append((low, high))
            if not pairs:
                continue
            parameters.append({"label": label, "value": f"{_number(median((a+b)/2 for a,b in pairs))} {unit}",
                               "range": _range(median(a for a,b in pairs), median(b for a,b in pairs), unit),
                               "samples": len(pairs), "kind": "bounds"})
        if goal != "speed":
            for field, label, unit in SINGLE_PASS_FIELDS:
                if field == "filler_diameter":
                    continue  # Только фактически встречающиеся диаметры, не среднее.
                values = [_decimal(row.get(field)) for row in rows]
                values = [value for value in values if value is not None]
                if values:
                    parameters.append({"label": label, "value": f"{_number(median(values))} {unit}",
                                       "range": _range(min(values), max(values), unit),
                                       "samples": len(values), "kind": "observed"})
        fillers = Counter()
        for record in records:
            row = next(p for p in record["passes"] if p["no"] == no)
            for value in _filler({**record, "passes": [row]}):
                fillers[value] += 1
        result.append({"no": no, "parameters": parameters,
                       "fillers": [f"{name} — {n} карт(ы)" for name,n in fillers.items()]})
    return result


def _representative(group, goal):
    """Цельная карта с параметрами, близкими к центру группы.

    Нормируем отклонения по разбросу каждого параметра, чтобы амперы
    не перевешивали секунды. Пропущенные измерения не получают преимущества.
    Это критерий выбора примера, не оценка качества сварки.
    """
    records = [r for r, _ in group]
    vectors = []
    for record in records:
        vector = {}
        rows = sorted(record["passes"], key=lambda p: p["no"])
        if goal == "root":
            rows = rows[:1]
        if goal in {"root", "mode", "process", "speed"}:
            for p in rows:
                for field, _, _ in PASS_FIELDS:
                    if goal == "speed" and field != "speed":
                        continue
                    low, high = (_decimal(p.get(f"{field}_{suffix}")) for suffix in ("min", "max"))
                    if low is not None and high is not None and low <= high:
                        vector[(p["no"], field)] = (low + high) / 2
                if goal != "speed":
                    for field, _, _ in SINGLE_PASS_FIELDS:
                        if field != "filler_diameter" and (value := _decimal(p.get(field))) is not None:
                            vector[(p["no"], field)] = value
        vectors.append(vector)
    centers = {}
    for key in sorted(set().union(*(v.keys() for v in vectors))):
        values = [v[key] for v in vectors if key in v]
        centers[key] = (median(values), max(values) - min(values))

    def rank(index):
        record, details = group[index]
        vector = vectors[index]
        distance = sum(1 if key not in vector else abs(vector[key] - center) / spread if spread else 0
                       for key, (center, spread) in centers.items())
        return (distance, -len(details), -_coverage(record), record["card_no"], record["id"])

    return group[min(range(len(group)), key=rank)]

def explore_records(records, *, material, goal, thickness=None,
                    process=None, groove_type=None, joint_type=None,
                    standard=None, leg_size=None, total_count=None):
    """Формирует только подтверждённые данными карты выводы (pure Python)."""
    if goal not in GOALS:
        raise ValueError("Неизвестный тип запроса")
    limitations = []
    if standard:
        limitations.append(f"Отбор по {standard}: учитывается сохранённая ссылка на нормативное правило; это не подтверждение качества выполненного шва.")
    if leg_size:
        limitations.append(f"Катет {leg_size} нельзя подтвердить: такого структурированного параметра в картах нет.")
    if goal in {"mode", "process", "root", "speed"}:
        limitations.append("Расчётные ориентиры — статистика по заполненным параметрам карт, а не утверждённые или экспериментально проверенные режимы. Неуказанные условия нельзя считать подтверждёнными.")
    if goal == "root":
        limitations.append("В модели проход не помечается как корневой. Первый проход не считается корневым автоматически.")
    if thickness is None:
        limitations.append("Толщина не указана: результаты разделены по толщинам исходных документов, универсальный режим не рассчитывается.")
    if process is None:
        limitations.append("Способ сварки не указан: технологии разных способов не объединяются в единый режим.")

    records = [r for r in records
               if (not groove_type or normalize_code(groove_type) in {normalize_code(r.get("groove_type")), normalize_code(r.get("groove_code"))})
               and (not standard or (r.get("groove_standard") or "").casefold() == standard.casefold())
               and (not joint_type or normalize_code(r.get("joint_type")) == normalize_code(joint_type))]
    # Просьбы о конкретной величине требуют заполненного поля. Список
    # карт «без скорости» не является ответом на вопрос о скорости.
    populated = [(r, _relevant(r, goal)) for r in records]
    populated = [(r, details) for r, details in populated if details]
    if total_count and total_count > MAX_ANALYSIS_CARDS:
        limitations.append(f"Проверены не более {MAX_ANALYSIS_CARDS} из {total_count} потенциальных карт; результат неполный.")
    if not populated:
        conditions = [f"материала {material}"]
        if thickness is not None:
            conditions.append(f"толщины {_number(thickness)} мм")
        if groove_type:
            conditions.append(f"разделки {groove_type}")
        if joint_type:
            conditions.append(f"соединения {joint_type}")
        return {
            "found": False, "lead": "По картам для " + ", ".join(conditions) +
                    " подтверждённых сведений по заданному вопросу не найдено.",
            "findings": [], "examples": [], "limitations": limitations,
            "sources_count": 0, "sample_limited": total_count is not None and total_count > MAX_ANALYSIS_CARDS,
        }

    # Приоритет источников внутри каждой технологии, а не всей выборки:
    # наличие производственной TIG не должно скрывать отдельную MIG.
    groups = {}
    for record, details in populated:
        groups.setdefault(_comparison_key(record), []).append((record, details))
    selected_groups = []
    for group in groups.values():
        real = [(r, d) for r, d in group if r["is_released"] and not r["is_demo"]]
        demos = [(r, d) for r, d in group if r["is_released"] and r["is_demo"]]
        drafts = [(r, d) for r, d in group if not r["is_demo"]]
        selected_groups.append(real or demos or drafts or group)
    selected_groups.sort(key=lambda items: (items[0][0]["method_name"],
                        items[0][0]["matched_thickness"], -len(items), items[0][0]["card_no"]))
    usable = [item for group in selected_groups for item in group]
    if goal == "process" and not any(_filler(r) for r, _ in usable):
        limitations.append("В отобранных картах не указаны марки присадочных материалов; ответ о проволоке не подтверждён.")
    if not any(r["is_released"] and not r["is_demo"] for r, _ in usable):
        limitations.append("В найденных источниках нет выпущенной производственной карты с заполненным запрошенным параметром.")
    if any(r["is_demo"] for r, _ in usable):
        limitations.append("В ответ включены учебные карты: значения предназначены для проверки поиска, не для производственных рекомендаций.")
    if any(not r["is_released"] for r, _ in usable):
        limitations.append("В ответ включены черновики; их значения не утверждены.")

    examples = []
    for group in selected_groups:
        record, details = _representative(group, goal)
        examples.append({
            "source": _reference(record),
            "description": (f"{record['method_name']}; толщина "
                            f"{_number(record['matched_thickness'])} мм; "
                            f"соединение {record.get('joint_type') or 'не указано'}; "
                            f"разделка {record.get('groove_type') or 'не указана'}; "
                            f"режим {record.get('welding_mode') or 'не указан'}; "
                            f"оборудование {record.get('equipment_name') or 'не указано'}."),
            "details": details,
            "context": [f"{label}: {record[field]}" for field, label in (
                ("material_1", "Материал 1"), ("material_2", "Материал 2"),
                ("filler", "Присадка"), ("tungsten", "Электрод"), ("shield_gas", "Защитный газ"),
                ("backing_gas", "Газ на поддув"), ("plasma_gas", "Плазмообразующий газ"),
                ("flux", "Флюс"), ("heat_treatment", "Термообработка")) if record.get(field)] +
                [f"Толщины сторон: {_number(record.get('thickness_1')) or 'не указана'} / "
                 f"{_number(record.get('thickness_2')) or 'не указана'} мм"],
            "comparable_count": len(group),
            "pass_count": len(record["passes"]),
            "orientations": _orientations([r for r, _ in group], goal),
            "sources": [_reference(r) for r, _ in group],
        })
    findings = []
    if goal in {"process", "mode"}:
        processes = Counter(r["method_name"] for r, _ in usable)
        findings.append("В картах для этих условий встречаются способы: " +
                        "; ".join(f"{name} — {n} карт(ы)" for name, n in processes.most_common()) + ".")
        findings.append("Наличие карты показывает применённый способ, но само по себе не доказывает, что он лучше остальных.")
    elif goal == "passes":
        by_condition = [len(r["passes"]) for r, _ in usable]
        distribution = Counter(by_condition)
        findings.append("Количество проходов по найденным технологиям: " +
                        "; ".join(f"{n} — в {count} карт(ах)" for n, count in sorted(distribution.items())) + ".")
        if len(groups) > 1:
            findings.append("Разные способы и толщины показаны раздельно; усреднение количества проходов между ними некорректно.")
    elif goal == "root":
        findings.append((f"Отобраны карты с разделкой {groove_type}. " if groove_type else "Разделка в запросе не указана. ") +
                        "Приведены данные первого прохода, без утверждения о его корневом назначении.")
    elif goal == "groove":
        types = Counter(r.get("groove_type") for r, _ in usable)
        findings.append("В имеющихся картах применялись разделки: " +
                        "; ".join(f"{name} — {n} карт(ы)" for name, n in types.most_common()) + ".")
        findings.append("Частота встречаемости разделки не доказывает, что она оптимальна для нового соединения.")
    elif goal == "wire_diameter":
        findings.append("Ниже приведены зафиксированные в картах присадки и диаметры, если они указаны.")
    elif goal == "speed":
        findings.append("Скорость сварки приведена по конкретным проходам и толщинам; общий диапазон для разных технологий не рассчитывается.")

    intro = (f"По запросу о материале {material}" +
             (f" толщиной {_number(thickness)} мм" if thickness is not None else "") +
             f" найдены {len(populated)} карт(ы) с данными по вопросу. ")
    if len(usable) < len(populated):
        intro += f"Для ответа использованы {len(usable)} карт(ы) с приоритетом выпущенных источников."
    return {"found": True, "lead": intro, "findings": findings,
            "examples": examples, "limitations": limitations,
            "sources_count": len(populated),
            "sample_limited": bool(total_count and total_count > MAX_ANALYSIS_CARDS)}


def explore_cards(qs, *, material_id, material, goal, thickness=None, process=None,
                  groove_type=None, joint_type=None, standard=None, leg_size=None):
    """Django-адаптер: все условия толщины на той же стороне, что материал."""
    from django.db.models import Q

    def side(index):
        kwargs = {f"operation__seam__material_{index}_id": material_id}
        if thickness is not None:
            kwargs[f"operation__seam__thickness_{index}"] = thickness
        return Q(**kwargs)

    qs = qs.filter(side(1) | side(2))
    # Фильтруем коды в SQL ДО ограничения выборки 300 карт: иначе
    # подходящая С21 может оказаться за пределами выборки.
    if groove_type:
        code = normalize_code(groove_type)
        variants = {code, code.replace("С", "C").replace("Т", "T")}
        condition = Q()
        for variant in variants:
            condition |= Q(groove_type__iexact=variant) | Q(geometry__rule__template__designation__iexact=variant)
        qs = qs.filter(condition)
    if joint_type:
        code = normalize_code(joint_type)
        variants = {code, code.replace("С", "C").replace("Т", "T")}
        condition = Q()
        for variant in variants:
            condition |= Q(operation__seam__joint_type__iexact=variant)
        qs = qs.filter(condition)
    if standard:
        qs = qs.filter(geometry__rule__template__standard__iexact=standard)
    qs = qs.select_related("geometry__rule__template").distinct()
    count = qs.count()
    records = [card_record(card, material_id=material_id, target_thickness=thickness)
               for card in qs.order_by("-is_released", "pk")[:MAX_ANALYSIS_CARDS]]
    return explore_records([r for r in records if r], material=material, goal=goal,
                           thickness=thickness, process=process,
                           groove_type=groove_type, joint_type=joint_type,
                           standard=standard, leg_size=leg_size, total_count=count)
