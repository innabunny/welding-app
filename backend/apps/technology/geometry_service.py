from decimal import Decimal

from django.db import transaction
from django.db.models import Max

from .geometry import (GeometryError, JOINT_SHAPES, FILLET_SHAPES, LAP_SHAPES, OFFSET_SHAPES, PERPENDICULAR_SHAPES, FLANGE_SHAPES, SMALL_OFFSET_SHAPES, PARAMETER_LABELS, build_section,
                       dimension_range, format_dimension, section_svg, suggested_parameters)
from .models import JointGeometry, SeamSpec


def seam_context(seam):
    fields = ('material_1_id', 'material_2_id', 'thickness_1', 'thickness_2', 'joint_type',
              'pos_1', 'pos_2', 'mass_1', 'mass_2', 'seam_type', 'seam_diameter', 'seam_length')
    def snapshot(value):
        return format(value.normalize(), 'f') if isinstance(value, Decimal) else str(value) if value is not None else None
    return {field: snapshot(getattr(seam, field)) for field in fields}


def validate_rule_context(seam, shape, rule):
    if JOINT_SHAPES.get(rule.template.joint_type.strip().casefold()) != JOINT_SHAPES.get(seam.joint_type.strip().casefold()):
        raise GeometryError('Тип соединения не соответствует нормативному шаблону')
    if rule.template.standard == 'ГОСТ 14771-76' and not all(
        m and m.group_id and m.group.code == 'Стали и никелевые сплавы'
        for m in (seam.material_1, seam.material_2)
    ):
        raise GeometryError('ГОСТ 14771-76: применимость к материалам не подтверждена справочником')
    if shape != rule.shape:
        raise GeometryError('Форма не соответствует шаблону')
    s1, s2 = seam.thickness_1, seam.thickness_2
    if s1 is None or s2 is None:
        raise GeometryError('Укажите обе толщины')
    if shape in FLANGE_SHAPES:
        thickness = s1 if shape in ('flange_both','flange_down') else s2
        other = s2 if shape in ('flange_both','flange_down') else s1
        minimum = Decimal('.8') if shape == 'flange_down' else thickness/2 if shape == 'corner_flange_down' else Decimal('.5')
        if other < minimum or not rule.thickness_min <= thickness <= rule.thickness_max:
            raise GeometryError('Толщины не соответствуют строке нормативной таблицы отбортовки')
    elif shape in SMALL_OFFSET_SHAPES:
        if s1 < Decimal('.8') or not rule.thickness_min <= s2 <= rule.thickness_max:
            raise GeometryError('Толщины не соответствуют строке нормативной таблицы')
    elif shape in PERPENDICULAR_SHAPES:
        if s1 < s2/2 or not rule.thickness_min <= s2 <= rule.thickness_max:
            raise GeometryError('Толщина детали 1 должна быть не меньше половины толщины детали 2; толщина детали 2 должна соответствовать нормативной строке')
    elif shape in FILLET_SHAPES:
        if s1 < Decimal('0.8') or (shape in LAP_SHAPES and s1 < s2) or not rule.thickness_min <= s2 <= rule.thickness_max:
            raise GeometryError('Толщины не соответствуют строке нормативной таблицы')
    elif s1 != s2 or not rule.thickness_min <= s1 <= rule.thickness_max:
        raise GeometryError('Толщины не соответствуют строке нормативной таблицы')


def resolved_rule_parameters(seam, rule):
    limits = {key: dict(value) for key, value in rule.parameters.items()}
    if rule.shape in OFFSET_SHAPES:
        limits['edge_offset'].update(minimum=float(seam.thickness_2)/2, maximum=float(seam.thickness_2))
    for spec in limits.values():
        if 'minimum_thickness_factor' in spec:
            spec['minimum'] = float(seam.thickness_1) * spec['minimum_thickness_factor']
        for field in ('nominal','minimum','maximum','suggested','referenceMinimum','referenceMaximum'):
            for key, thickness in (('s1',seam.thickness_1),('s2',seam.thickness_2),('sum',seam.thickness_1+seam.thickness_2)):
                factor = spec.get(field+'_factor_'+key)
                if factor is not None:
                    spec[field] = round(float(thickness)*factor+spec.get(field+'_constant',0),2)
        for source,target in (('referenceMinimum','reference_minimum'),('referenceMaximum','reference_maximum')):
            if source in spec:
                spec[target] = spec.pop(source)
    return limits


def prepare_geometry(seam, shape, parameters, rule=None):
    joint = seam.joint_type.strip().casefold()
    if shape not in JOINT_SHAPES.get(joint, ()):
        raise GeometryError('Форма не соответствует типу соединения шва')
    if rule:
        validate_rule_context(seam, shape, rule)
        if parameters is None:
            parameters = suggested_parameters(shape, seam.thickness_1, seam.thickness_2, resolved_rule_parameters(seam, rule))
    section = build_section(shape, seam.thickness_1, seam.thickness_2, parameters)
    if rule:
        if shape in OFFSET_SHAPES and section['parameters']['edge_offset'] <= float(seam.thickness_2)/2:
            raise GeometryError('Смещение n должно быть больше половины толщины детали 2 (табл. 32/35)')
        if shape in FILLET_SHAPES:
            s = float(min(seam.thickness_1, seam.thickness_2))
            limit = 3 if s <= 3 else 1.2*s
            for first, second in (('leg_1','leg_2'),('leg_3','leg_4')):
                a,b = section['parameters'].get(first),section['parameters'].get(second)
                if a is not None and b is not None and min(a,b) > limit + 1e-8:
                    raise GeometryError(f'Расчётный катет K: не более {format_dimension(limit)} мм (ГОСТ 14771-76, п. 8)')
        all_limits = resolved_rule_parameters(seam, rule)
        for key, value in section['parameters'].items():
            if shape in FILLET_SHAPES and key in ('angle_1', 'angle_2', 'root_1', 'root_2', 'weld_width', 'reinforcement', 'root_reinforcement'):
                continue
            limits = all_limits[key]
            minimum, maximum = limits.get('minimum'), limits.get('maximum')
            if value is not None and ((minimum is not None and value < minimum-1e-8) or
                                      (maximum is not None and value > maximum+1e-8)):
                label, unit = PARAMETER_LABELS[key]
                allowed = dimension_range(minimum, maximum, unit)
                reference = f'{rule.template.standard}, {rule.template.designation}, табл. {rule.source_table}'
                raise GeometryError(f'{label}: введено {format_dimension(value)} {unit}; '
                                    f'допустимо {allowed} ({reference})')
    context = seam_context(seam)
    for i in (1, 2):
        material = getattr(seam, f'material_{i}')
        context[f'material_{i}_marka'] = material.marka if material else ''
    if rule:
        context['normative'] = {
            'standard': rule.template.standard, 'designation': rule.template.designation,
            'revision': rule.template.revision, 'edition': rule.template.source_edition,
            'table': rule.source_table, 'process': rule.process, 'parameters': rule.parameters,
        }
    return {'context': context, 'parameters': section['parameters'],
            'section': section, 'svg': section_svg(section)}


@transaction.atomic
def create_geometry(seam, variant, shape, parameters, rule=None):
    seam = SeamSpec.objects.select_for_update().get(pk=seam.pk)
    data = prepare_geometry(seam, shape, parameters, rule)
    latest = JointGeometry.objects.filter(seam=seam, variant=variant).order_by('-revision').first()
    if latest and latest.shape == shape and latest.rule_id == (rule.pk if rule else None) and latest.parameters == data['parameters'] and latest.context == data['context']:
        return latest
    revision = (JointGeometry.objects.filter(seam=seam, variant=variant).aggregate(n=Max('revision'))['n'] or 0) + 1
    return JointGeometry.objects.create(seam=seam, variant=variant, revision=revision,
                                        shape=shape, rule=rule, **data)


def legacy_card_fields(geometry):
    p = geometry.parameters
    def dec(value):
        return None if value is None else Decimal(str(value)).quantize(Decimal('0.1'))
    return dict(groove_type=geometry.shape, groove_angle=dec(p['angle_1']+p['angle_2']),
                groove_gap=dec(p['gap']), groove_root=dec(p['root_1']) if p['root_1']==p['root_2'] else None,
                groove_cap=dec(p['reinforcement']), groove_root_cap=dec(p['root_reinforcement']),
                groove_width=None, groove_svg=geometry.svg)


def gas_category(gas):
    if not gas:
        return None
    name = ' '.join(gas.value.casefold().split())
    if name in ('аргон', 'аргон высшего сорта гост 10157', 'гелий', 'гелий марки а'):
        return 'inert'
    if name in ('углекислый газ', 'диоксид углерода', 'co2', 'со2'):
        return 'co2'
    return None
