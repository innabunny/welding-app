from decimal import Decimal

from django.db import transaction
from django.db.models import Max

from .geometry import (GeometryError, JOINT_SHAPES, PARAMETER_LABELS, build_section,
                       dimension_range, format_dimension, section_svg)
from .models import JointGeometry, SeamSpec


def seam_context(seam):
    fields = ('material_1_id', 'material_2_id', 'thickness_1', 'thickness_2', 'joint_type',
              'pos_1', 'pos_2', 'mass_1', 'mass_2', 'seam_type', 'seam_diameter', 'seam_length')
    def snapshot(value):
        return format(value.normalize(), 'f') if isinstance(value, Decimal) else str(value) if value is not None else None
    return {field: snapshot(getattr(seam, field)) for field in fields}


def prepare_geometry(seam, shape, parameters, rule=None):
    joint = seam.joint_type.strip().casefold()
    if shape not in JOINT_SHAPES.get(joint, ()):
        raise GeometryError('Форма не соответствует типу соединения шва')
    if rule:
        if JOINT_SHAPES.get(rule.template.joint_type.strip().casefold()) != JOINT_SHAPES.get(joint):
            raise GeometryError('Тип соединения не соответствует нормативному шаблону')
        if rule.template.standard == 'ГОСТ 14771-76' and not all(
            m and m.group_id and m.group.code == 'Стали и никелевые сплавы'
            for m in (seam.material_1, seam.material_2)
        ):
            raise GeometryError('ГОСТ 14771-76: применимость к материалам не подтверждена справочником')
        if shape != rule.template.shape:
            raise GeometryError('Форма не соответствует шаблону')
        if (seam.thickness_1 is None or seam.thickness_2 is None or
                seam.thickness_1 != seam.thickness_2 or
                not rule.thickness_min <= seam.thickness_1 <= rule.thickness_max):
            raise GeometryError('Толщины не соответствуют строке нормативной таблицы')
        if parameters is None:
            parameters = {key: limits.get('nominal') for key, limits in rule.parameters.items()}
    section = build_section(shape, seam.thickness_1, seam.thickness_2, parameters)
    if rule:
        for key, value in section['parameters'].items():
            limits = rule.parameters[key]
            minimum, maximum = limits.get('minimum'), limits.get('maximum')
            if value is not None and ((minimum is not None and value < minimum) or
                                      (maximum is not None and value > maximum)):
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
