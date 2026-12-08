"""Адаптер Django ORM → независимый проверяемый аналитический расчёт."""

from decimal import Decimal

from .analytics import build_analysis

# Не возвращаем на клиент огромный массив производственных документов.
MAX_ANALYSIS_CARDS = 300


def _text(obj, field, fallback):
    value = getattr(obj, field, None)
    return value or fallback or ""


def card_record(card, *, material_id, target_thickness=None):
    seam = card.operation.seam
    sides = [
        (index, getattr(seam, f"material_{index}_id"),
         getattr(seam, f"thickness_{index}"))
        for index in (1, 2)
    ]
    matched = [
        (index, thick) for index, mat_id, thick in sides
        if mat_id == material_id and thick is not None
    ]
    if not matched:
        return None
    if target_thickness is None:
        matched.sort(key=lambda item: item[0])
    else:
        matched.sort(key=lambda item: (abs(item[1] - target_thickness), item[0]))
    selected_thickness = matched[0][1]
    data = {
        "id": card.pk,
        "card_no": card.card_no,
        "revision": card.revision,
        "is_released": card.is_released,
        "is_demo": bool(card.card_no.startswith("QA-TK-")
                        or (isinstance(card.extra, dict) and card.extra.get("demo"))
                        or "[QA-SEARCH:" in (card.operation.part.note or "")),
        "method_id": card.method_id,
        "method_name": card.method.name,
        "equipment_id": card.equipment_id,
        "equipment_name": card.equipment.name if card.equipment_id else "",
        "welding_mode": card.welding_mode,
        "material_1_id": seam.material_1_id,
        "material_2_id": seam.material_2_id,
        "material_1": seam.material_1.marka if seam.material_1_id else "",
        "material_2": seam.material_2.marka if seam.material_2_id else "",
        "thickness_1": seam.thickness_1,
        "thickness_2": seam.thickness_2,
        "matched_thickness": selected_thickness,
        "joint_type": seam.joint_type,
        "seam_type": seam.seam_type,
        "groove_type": card.groove_type,
        "groove_angle": card.groove_angle,
        "groove_gap": card.groove_gap,
        "groove_root": card.groove_root,
        "groove_width": None,
        "groove_toe": card.groove_width,
        "groove_cap": getattr(card, "groove_cap", None),
        "groove_root_cap": getattr(card, "groove_root_cap", None),
        "plasma_nozzle_d": getattr(card, "plasma_nozzle_d", None),
        "seam_diameter": getattr(seam, "seam_diameter", None),
        "technical_extra": {k: v for k, v in (card.extra or {}).items()
                            if k not in {"demo", "not_for_production", "seed_series"}} if isinstance(card.extra, dict) else {},
        "filler": _text(card, "filler_text", str(card.filler) if card.filler_id else ""),
        "tungsten": _text(card, "tungsten_text", str(card.tungsten) if card.tungsten_id else ""),
        "shield_gas": _text(card, "shield_gas_text", str(card.shield_gas) if card.shield_gas_id else ""),
        "backing_gas": _text(card, "backing_gas_text", str(card.backing_gas) if card.backing_gas_id else ""),
        "plasma_gas": _text(card, "plasma_gas_text", str(card.plasma_gas) if card.plasma_gas_id else ""),
        "flux": _text(card, "flux_text", str(card.flux) if card.flux_id else ""),
        "heat_treatment": card.heat_treatment,
        "passes": [],
    }
    geometry = getattr(card, 'geometry', None)
    if geometry:
        params = geometry.parameters
        reference = geometry.context.get('normative', {})
        data.update(groove_type=geometry.shape, groove_code=reference.get('designation'),
                    groove_standard=reference.get('standard'), geometry_parameters=params,
                    groove_angle=params['angle_1']+params['angle_2'], groove_gap=params['gap'],
                    groove_root=params['root_1'] if params['root_1']==params['root_2'] else None,
                    groove_width=params['weld_width'], groove_cap=params['reinforcement'],
                    groove_root_cap=params['root_reinforcement'], groove_toe=None)
    fields = (
        "current_min", "current_max", "voltage_min", "voltage_max",
        "speed_min", "speed_max", "wire_speed_min", "wire_speed_max",
        "gas_flow_min", "gas_flow_max", "backing_flow_min", "backing_flow_max",
        "plasma_flow_min", "plasma_flow_max", "filler_diameter",
        "pulse_current", "pulse_time", "pause_current", "pause_time",
        "beam_current",
    )
    for item in sorted(card.passes.all(), key=lambda row: row.no):
        row = {field: getattr(item, field) for field in fields}
        linked_filler = item.filler if getattr(item, "filler_id", None) else (card.filler if card.filler_id else None)
        row.update({"no": item.no,
                    "filler": item.filler_text or (str(item.filler) if getattr(item, "filler_id", None) else data["filler"]),
                    "speed_required": getattr(item, "speed_required", None),
                    "technical_extra": getattr(item, "extra", None) or {},
                    "filler_catalog_diameter": getattr(linked_filler, "diameter", None)})
        data["passes"].append(row)
    return data


def get_engineering_answer(qs, *, material_id, material, thickness, process):
    """Точные карты, иначе только ближайшая толщина того же материала.

    Расширение толщины до +/-15% (не более 2 мм) — только поиск АНАЛОГОВ;
    никаких автоматически предложенных режимов на новую толщину.
    """
    from django.db.models import Q

    def matching(lo, hi):
        condition = Q()
        for position in (1, 2):
            prefix = "operation__seam__"
            clause = Q(**{f"{prefix}material_{position}_id": material_id})
            clause &= Q(**{f"{prefix}thickness_{position}__gte": lo})
            clause &= Q(**{f"{prefix}thickness_{position}__lte": hi})
            condition |= clause
        return condition

    exact = qs.filter(matching(thickness, thickness)).distinct()
    count = exact.count()
    match_kind = "exact"
    selected = exact
    if count == 0:
        allowance = min(Decimal("2"), max(Decimal("0.5"), thickness * Decimal("0.15")))
        nearby = qs.filter(matching(max(Decimal("0"), thickness - allowance),
                                    thickness + allowance)).distinct()
        if nearby.exists():
            nearby_count = nearby.count()
            candidates = [card_record(card, material_id=material_id,
                                      target_thickness=thickness)
                          for card in nearby.order_by("-is_released", "pk")[:MAX_ANALYSIS_CARDS]]
            candidates = [record for record in candidates if record]
            distance = min(abs(Decimal(str(r["matched_thickness"])) - thickness)
                           for r in candidates)
            records = [r for r in candidates if abs(
                Decimal(str(r["matched_thickness"])) - thickness) == distance]
            answer = build_analysis(records, material=material, thickness=thickness,
                                    process=process, match_kind="nearby",
                                    total_count=len(records))
            if nearby_count > MAX_ANALYSIS_CARDS:
                answer["sample_limited"] = True
                answer["summary"] += (
                    f" Из {nearby_count} потенциальных аналогов обработаны "
                    f"первые {MAX_ANALYSIS_CARDS}; ближайшие среди остальных "
                    "могут отличаться."
                )
            return answer
        selected = qs.none()

    records = [card_record(card, material_id=material_id, target_thickness=thickness)
               for card in selected.order_by("-is_released", "pk")[:MAX_ANALYSIS_CARDS]]
    records = [record for record in records if record]
    answer = build_analysis(records, material=material, thickness=thickness,
                            process=process, match_kind=match_kind,
                            total_count=count)
    if count > MAX_ANALYSIS_CARDS:
        answer["sample_limited"] = True
        answer["summary"] += (f" Для расчёта обработаны первые {MAX_ANALYSIS_CARDS} карт(ы); "
                              "выводы не охватывают всю базу.")
    return answer
