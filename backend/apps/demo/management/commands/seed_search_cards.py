"""Deterministic catalogue for exercising the technology and search workflows."""

from collections import Counter
from dataclasses import dataclass
from decimal import Decimal as D
from math import pi

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models.deletion import ProtectedError
from rest_framework.exceptions import ValidationError

from apps.equipment.models import Equipment
from apps.materials.models import FillerMaterial, GasFlux, Material, MaterialPair
from apps.methods.models import WeldingMethod
from apps.technology.geometry import (GeometryError, finished_parameters,
                                      nominal_outline, suggested_parameters)
from apps.technology.geometry_service import (create_geometry, gas_category, prepare_geometry,
                                               resolved_rule_parameters, validate_rule_context)
from apps.technology.models import JointGeometry, JointTemplateRule, Operation, Part, SeamSpec
from apps.weldingcards.models import WeldingCard, WeldPass
from apps.weldingcards.serializers import WeldingCardSerializer


STEEL = '12Х18Н10Т'
VNS16 = '06Х15Н6МВФБ (ВНС-16)'
VNS25 = '03Х12Н10МТР (ВНС-25)'
TITANIUM = 'ВТ1-0'
GOST = 'ГОСТ 14771-76'
SERIES = 'technology-search-v2'
JOINTS = {'С': 'Стыковое', 'Т': 'Тавровое', 'У': 'Угловое', 'Н': 'Нахлёсточное'}


@dataclass(frozen=True)
class Scenario:
    material: str
    thickness: D
    method: str
    code: str
    filler: bool = True
    second: D | None = None
    ring: bool = False
    pulse: bool = False

    @property
    def t2(self):
        return self.second if self.second is not None else self.thickness

    @property
    def joint(self):
        return JOINTS[self.code[0]] if self.code else 'Стыковое'

    @property
    def process(self):
        return 'ИП' if self.method == 'mig' else 'ИНп' if self.filler else 'ИН'


def scenarios():
    groups = []

    def add(material, thickness, method, code, *, filler=True, second=None, ring=False, pulse=False):
        groups.append(Scenario(material, D(str(thickness)), method, code, filler,
                               D(str(second)) if second is not None else None, ring, pulse))

    # Fifteen directly comparable 8 mm VNS-16 cards across the three TIG methods.
    for method in ('tig1', 'tig2', 'tig3'):
        add(VNS16, 8, method, 'С17', ring=method == 'tig3')
    for thickness, method, code in ((4,'tig1','С2'), (6,'tig2','С17'), (10,'tig2','С17'),
                                    (12,'tig1','С25'), (12,'tig2','С15'), (16,'tig2','С25'),
                                    (8,'tig1','С8'), (8,'tig2','С25')):
        add(VNS16, thickness, method, code)
    add(VNS16, 8, 'tig2', 'С17', pulse=True)
    for thickness, method, code in ((2,'tig1','С2'), (4,'tig1','С2'), (6,'tig2','С17'),
                                    (8,'tig2','С17'), (10,'tig3','С17'), (12,'tig2','С25'),
                                    (8,'tig1','С25'), (8,'tig1','С17')):
        add(VNS25, thickness, method, code, ring=method=='tig3')
    for thickness in (1, 2, 3):
        for method in ('tig1','tig2'):
            add(STEEL, thickness, method, 'С2', filler=False)
    for thickness in (3, 6, 8):
        for method in ('tig1','tig2'):
            add(STEEL, thickness, method, 'С17')
    for thickness, code in ((8,'С17'),(12,'С25'),(20,'С13'),(30,'С23')):
        add(STEEL, thickness, 'mig', code)
    for thickness, code, method in ((8,'С17','tig3'),(10,'С17','tig3'),(12,'С25','tig2'),
                                    (12,'С15','tig2'),(6,'С8','tig1'),(4,'С7','tig2'),
                                    (6,'С12','tig2'),(8,'С21','tig2')):
        add(STEEL, thickness, method, code, ring=method=='tig3')
    for t1,t2,code,method in ((8,6,'Т1','tig1'),(10,6,'Т3','tig2'),(12,8,'Т3','mig'),
                              (6,4,'Н1','tig1'),(6,4,'Н2','tig2'),(8,6,'Н2','mig'),
                              (6,4,'У4','tig1'),(8,6,'У5','tig2'),(8,6,'Т6','tig2'),
                              (8,6,'У6','tig2')):
        add(STEEL, t1, method, code, second=t2)
    for thickness, method in ((1,'tig1'),(2,'tig1'),(2,'tig2'),(3,'tig3'),(1,'tig4'),(2,'tig4')):
        add(TITANIUM, thickness, method, '', filler=False, ring=method=='tig3')
    return groups


def seed_parameters(seam, rule):
    if rule is None:
        return 'I', dict(gap=0.1, angle_1=0, angle_2=0, root_1=0, root_2=0,
                         weld_width=float(seam.thickness_1)*2, reinforcement=.3, root_reinforcement=.2)
    shape = rule.shape
    validate_rule_context(seam, shape, rule)
    limits = resolved_rule_parameters(seam, rule)
    params = suggested_parameters(shape, seam.thickness_1, seam.thickness_2, limits)
    t = float(min(seam.thickness_1, seam.thickness_2))
    defaults = {'weld_width': max(2, 2*t), 'reinforcement': .5, 'root_reinforcement': .5,
                'root_width': max(1, t), 'edge_offset': float(seam.thickness_2)*.75,
                'overlap': 4*t, 'leg_1': min(6, t*.75), 'leg_2': min(6, t*.75),
                'leg_3': min(6, t*.75), 'leg_4': min(6, t*.75)}
    for key, value in defaults.items():
        if key not in limits or params.get(key) is not None:
            continue
        if key == 'root_reinforcement' and key not in finished_parameters(shape):
            continue
        spec = limits[key]
        low = spec.get('minimum', spec.get('reference_minimum'))
        high = spec.get('maximum', spec.get('reference_maximum'))
        if low is not None:
            value = max(value, low)
        if high is not None:
            value = min(value, high)
        params[key] = round(value, 2)
    # The shared kernel, including the normative checks, is the source of truth.
    data = prepare_geometry(seam, shape, params, rule)
    if any(data['parameters'].get(key) is None for key in finished_parameters(shape)):
        raise GeometryError('Не заполнены размеры готового шва')
    if nominal_outline(data['section'])[0] is None:
        raise GeometryError('Не построен готовый шов')
    return shape, params


class Command(BaseCommand):
    help = 'Заполнить каталог деталей и технологических карт; повторный запуск не меняет существующие карты.'

    def add_arguments(self, parser):
        parser.add_argument('--count', type=int, default=len(scenarios())*5,
                            help='Количество карт (по пять сопоставимых карт в группе)')
        parser.add_argument('--check-only', action='store_true', help='Проверить создание всех записей и откатить транзакцию')
        parser.add_argument('--clear-technology', action='store_true', help='Показать план удаления карт и деталей; наполнение не запускается')
        parser.add_argument('--confirm-clear-technology', action='store_true', help='Выполнить план удаления')
        parser.add_argument('--clear-linked-production', action='store_true', help='Удалить также связанные выполнения, изделия и контроль; сохранить сеансы и дуги')

    def handle(self, *args, count, check_only=False, **options):
        if (options['confirm_clear_technology'] or options['clear_linked_production']) and not options['clear_technology']:
            raise CommandError('Для удаления требуется также --clear-technology')
        if options['clear_technology']:
            if check_only:
                raise CommandError('Удаление и наполнение выполняются отдельно')
            self._clear_technology(options['confirm_clear_technology'], options['clear_linked_production'])
            return
        groups = scenarios()
        if not 1 <= count <= len(groups)*5:
            raise CommandError(f'Количество карт должно быть от 1 до {len(groups)*5}')
        created = Counter()
        skipped = 0
        with transaction.atomic():
            for i in range(count):
                group, variant = divmod(i, 5)
                scenario = groups[group]
                try:
                    if self._create_card(scenario, group, variant):
                        created[scenario.joint] += 1
                    else:
                        skipped += 1
                except (GeometryError, ValidationError, CommandError) as exc:
                    raise CommandError(f'Группа {group+1}, карта {i+1}: {scenario.material}, '
                                       f'{scenario.thickness}/{scenario.t2} мм, {scenario.method}, '
                                       f'{scenario.code or "нестандартное"}: {exc}') from exc
            if check_only:
                transaction.set_rollback(True)
        self.stdout.write(self.style.SUCCESS(
            f'{"Проверено" if check_only else "Создано"}: {sum(created.values())}; '
            f'уже существуют: {skipped}.'))
        for joint, n in created.items():
            self.stdout.write(f'{joint}: {n}')
        if check_only:
            self.stdout.write('Изменения записей отменены.')

    @staticmethod
    def _material(mark):
        matches = list(Material.objects.filter(marka=mark)[:2])
        if len(matches) != 1:
            raise CommandError(f'В справочнике должна быть ровно одна марка {mark}')
        return matches[0]

    @staticmethod
    def _filler(scenario, material):
        if not scenario.filler:
            return None
        marks = {STEEL: ('Св-08Х20Н9Г7Т','Св-04Х19Н11М3'),
                 VNS16: ('Св-06Х15Н60М15','ВНС-25'), VNS25: ('ВНС-25','Св-06Х15Н60М15')}
        allowed = FillerMaterial.objects.filter(kind=FillerMaterial.Kind.WIRE, diameter__gt=0)
        pair = MaterialPair.objects.filter(material_1=material, material_2=material).first()
        if pair:
            allowed = allowed.filter(pk__in=pair.fillers.values('pk'))
        else:
            allowed = allowed.filter(marka__in=marks[scenario.material])
        diameter = D('1.2') if scenario.method == 'mig' else D('1.6') if scenario.thickness <= 8 else D('2.0')
        candidates = list(allowed.order_by('marka','diameter','pk'))
        if not candidates:
            raise CommandError(f'Не найдена присадка для {material.marka}')
        return min(candidates, key=lambda f: (abs(f.diameter-diameter), f.marka, f.pk))

    @staticmethod
    def _equipment(scenario, group):
        equipment = list(Equipment.objects.filter(method_id=scenario.method, is_active=True)
                         .prefetch_related('speed_units', 'parameters').order_by('name','pk'))
        if scenario.pulse:
            equipment = [e for e in equipment if e.has_pulse]
        eligible = [(e,u) for e in equipment for u in e.speed_units.all()
                    if u.to_m_per_h is not None and u.to_m_per_h > 0 and (scenario.ring or not u.is_angular)]
        if not eligible:
            raise CommandError('Нет активного оборудования с подходящей единицей скорости')
        preferred = [(e,u) for e,u in eligible if u.is_angular == scenario.ring] or eligible
        return preferred[group % len(preferred)]

    @staticmethod
    def _geometry(scenario, seam):
        if not scenario.code:
            shape, params = seed_parameters(seam, None)
            return create_geometry(seam, 'Основной', shape, params)
        rules = JointTemplateRule.objects.filter(template__standard=GOST, template__revision=1,
                    template__designation=scenario.code, process=scenario.process).select_related('template').order_by('source_table','thickness_min','pk')
        errors = []
        for rule in rules:
            try:
                shape, params = seed_parameters(seam, rule)
            except GeometryError as exc:
                errors.append(str(exc))
                continue
            return create_geometry(seam, 'Основной', shape, params, rule)
        raise GeometryError('Нет применимого правила с полным контуром: ' + '; '.join(dict.fromkeys(errors)))

    @staticmethod
    def _passes(scenario, geometry, equipment, unit, filler, variant, backing, diameter):
        t = min(scenario.thickness, scenario.t2)
        mig = scenario.method == 'mig'
        area = geometry.section.get('groove_area_mm2')
        double = (geometry.context.get('normative', {}).get('designation') in
                  {'С7','С12','С13','С15','С21','С23','С25','Т3','У5','Н2'})
        if not scenario.filler:
            count = 1
        elif scenario.joint == 'Стыковое':
            capacity = D(13 if mig else 8)
            count = max(2 if double else 1, int((D(str(area or 0))/capacity).to_integral_value(rounding='ROUND_CEILING')))
            if t >= 5:
                count = max(count, 2 if t <= 8 else 3)
        else:
            count = 2 if double else 1
            if t >= 8:
                count *= 2
        factor = unit.to_canonical(D(1), diameter)
        passes = []
        shift = D(variant-2)
        for n in range(1, count+1):
            root = n == 1 and count > 1
            if mig:
                current = min(D(240), D(85)+t*7) - (D(35) if root else 0)
                voltage = min(D(28), D(17)+current/35)
                speed = D(17) if root else D(23)
            else:
                current = min(D(180), D(25)+t*13) - (D(15) if root else 0)
                voltage = D(9)+min(t,D(12))/4
                speed = D(8) if root else D(11)
                if scenario.method in ('tig2','tig3'):
                    speed += 2
            current += shift*2
            voltage += shift/10
            speed += shift/2
            span = D(6) if not mig else D(10)
            row = dict(no=n, current_min=(current-span).quantize(D('.1')), current_max=(current+span).quantize(D('.1')),
                       voltage_min=(voltage-D('.5')).quantize(D('.1')), voltage_max=(voltage+D('.5')).quantize(D('.1')),
                       speed_unit_id=unit.pk, speed_raw_min=((speed-1)/factor).quantize(D('.001')),
                       speed_raw_max=((speed+1)/factor).quantize(D('.001')),
                       speed_required=scenario.method in ('tig2','tig3','mig'),
                       gas_flow_min=D(14 if mig else 8), gas_flow_max=D(18 if mig else 12), extra={})
            if backing:
                row.update(backing_flow_min=D(4), backing_flow_max=D(6))
            if filler:
                row['filler_diameter'] = filler.diameter
                if scenario.method in ('tig2','tig3','mig'):
                    feed = (current/D(40) if mig else D('.8')+D(n%3)/5)
                    row.update(wire_speed_min=(feed-D('.15')).quantize(D('.01')),
                               wire_speed_max=(feed+D('.15')).quantize(D('.01')))
            if scenario.pulse:
                row.update(pulse_current=(current*D('1.5')).quantize(D('.1')),
                           pause_current=(current*D('.5')).quantize(D('.1')), pulse_time=D('.5'), pause_time=D('.5'))
                if scenario.method in ('tig2','tig3'):
                    row['extra']['arc_gap'] = '2'
            if mig:
                row['extra']['voltage_start'] = str(row['voltage_min'])
            if not root and t >= 8 and scenario.method=='tig2':
                for parameter in equipment.parameters.all():
                    if parameter.level=='pass' and parameter.code in ('osc_amplitude','osc_speed','dwell_time'):
                        row['extra'][parameter.code] = {'osc_amplitude':'2','osc_speed':'4','dwell_time':'0.3'}[parameter.code]
            passes.append(row)
        return passes

    def _create_card(self, scenario, group, variant):
        number = f'73.{group+1:03d}.{variant+1:02d}'
        card_no = f'{number}-010'
        existing = WeldingCard.objects.filter(card_no=card_no).order_by('-revision').first()
        if existing:
            if existing.extra.get('seed_series') != SERIES or existing.operation.part.number != number:
                raise CommandError(f'Номер карты {card_no} уже используется')
            return False
        if Part.objects.filter(number=number).exists():
            raise CommandError(f'Номер детали {number} уже используется')
        material = self._material(scenario.material)
        method = WeldingMethod.objects.filter(pk=scenario.method, is_active=True).first()
        if not method:
            raise CommandError(f'Не найден активный способ {scenario.method}')
        equipment, unit = self._equipment(scenario, group)
        filler = self._filler(scenario, material)
        gas = next((g for g in GasFlux.objects.filter(kind=GasFlux.Kind.GAS).order_by('pk')
                    if gas_category(g)=='inert' and 'аргон' in g.value.casefold()), None)
        if not gas:
            raise CommandError('В справочнике отсутствует аргон')
        tungsten = None
        if scenario.method != 'mig':
            electrodes = list(FillerMaterial.objects.filter(kind=FillerMaterial.Kind.TUNGSTEN, diameter__gt=0).order_by('pk'))
            if not electrodes:
                raise CommandError('В справочнике отсутствуют вольфрамовые электроды')
            wanted = D('1.6') if scenario.thickness<=2 else D('2') if scenario.thickness<=6 else D('3')
            tungsten = min(electrodes,key=lambda e:(abs(e.diameter-wanted),e.pk))
        names = {'Стыковое': ('Обечайка корпуса','Секция корпуса','Панель оболочки','Патрубок переходной','Секция кожуха'),
                 'Тавровое': ('Основание с ребром','Панель с усилителем','Кронштейн','Опорный узел','Рама опорная'),
                 'Угловое': ('Корпус коробчатый','Угол корпуса','Кожух','Секция короба','Рама сварная'),
                 'Нахлёсточное': ('Накладка корпуса','Панель с накладкой','Кожух с поясом','Экран защитный','Секция облицовки')}
        name = ('Патрубок кольцевой', 'Обечайка кольцевая', 'Втулка переходная', 'Секция цилиндрическая', 'Корпус цилиндрический')[variant] if scenario.ring else names[scenario.joint][variant]
        part = Part.objects.create(number=number, name=name)
        diameter = D(120+20*(group%4)) if scenario.ring else None
        length = (diameter*D(str(pi))).quantize(D('.1')) if diameter else D(180+40*variant)
        # Assumed blank widths (or axial lengths for annular seams), in mm.
        density = D('4.51') if scenario.material == TITANIUM else D('7.9')
        mass_1 = (length * D(100) * scenario.thickness * density / D(1000000)).quantize(D('.001'))
        mass_2 = (length * D(80) * scenario.t2 * density / D(1000000)).quantize(D('.001'))
        seam = SeamSpec.objects.create(part=part, number='1', joint_type=scenario.joint,
                    material_1=material, material_2=material, thickness_1=scenario.thickness,
                    thickness_2=scenario.t2, pos_1='1', pos_2='2', seam_type='кольцевой' if diameter else 'прямой',
                    seam_diameter=diameter, seam_length=length, mass_1=mass_1, mass_2=mass_2)
        geometry = self._geometry(scenario, seam)
        backing = scenario.joint=='Стыковое' and scenario.method!='tig4'
        controls = ['ВИК','РК'] if scenario.joint=='Стыковое' and scenario.thickness>=3 else ['ВИК','ПВК']
        operation = Operation.objects.create(part=part, seam=seam, number='010', order=10,
                                             name='Сварка соединения', required_controls=controls)
        extra = {'demo': True, 'not_for_production': True, 'seed_series': SERIES}
        if scenario.method!='tig4':
            extra.update(position='Неповоротное кольцевое' if scenario.ring else 'Нижнее', nozzle='12' if scenario.method=='mig' else '10')
        else:
            extra.update(env_welding='Аргон', env_cooling='Аргон')
        if scenario.method in ('tig2','tig3'):
            extra.update(electrode_angle='60', stickout='5')
        if scenario.method=='mig':
            extra.update(stickout='12',offset='0')
        if scenario.method=='tig2':
            extra['offset']='0'
        if any(p.level=='card' and p.code=='cyclogram' for p in equipment.parameters.all()):
            extra['cyclogram']='Нарастание 2 с; спад 3 с'
        payload = dict(operation_id=operation.pk, card_no=card_no, method_id=method.pk,
                       equipment_id=equipment.pk, geometry_id=geometry.pk,
                       welding_mode=WeldingCard.WeldingMode.PULSE if scenario.pulse else WeldingCard.WeldingMode.CONTINUOUS,
                       tungsten_id=tungsten.pk if tungsten else None, filler_id=filler.pk if filler else None,
                       shield_gas_id=gas.pk, backing_gas_id=gas.pk if backing else None,
                       heat_treatment='Не предусмотрена', extra=extra, is_released=not (variant == 4 and group % 4 == 3),
                       passes=self._passes(scenario, geometry, equipment, unit, filler, variant, backing, diameter))
        serializer = WeldingCardSerializer(data=payload)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return True

    def _clear_technology(self, confirm, clear_linked=False):
        from apps.welding.models import (ArcRun, Deviation, Inspection, OperationRun,
                                         PartInstance, RouteCode, Weld, WeldDecision,
                                         WeldPassRun, WeldingSession)

        with transaction.atomic():
            models = (WeldPass, WeldingCard, JointGeometry, Operation, SeamSpec, Part)
            linked_models = (Inspection, RouteCode, WeldPassRun, OperationRun, Weld, PartInstance)
            linked_sessions = WeldingSession.objects.filter(operation_run__isnull=False)
            linked_arcs = ArcRun.objects.filter(pass_run__isnull=False)
            for model in (*models, *linked_models):
                self.stdout.write(f'{model.__name__}: {model.objects.count()}')
            self.stdout.write(f'Сеансов для отвязки: {linked_sessions.count()}; дуг для отвязки: {linked_arcs.count()}')
            if not confirm:
                self.stdout.write('Предварительный просмотр. Для удаления добавьте --confirm-clear-technology.')
                return
            if not clear_linked and any(model.objects.exists() for model in linked_models):
                raise CommandError('Есть производственные связи. Для очистки демонстрационной базы остановите Collector и добавьте --clear-linked-production. Сеансы и дуги сохранятся без привязки.')
            try:
                if clear_linked:
                    from django.db.models import Q
                    Deviation.objects.filter(Q(session__operation_run__isnull=False) | Q(pass_run__isnull=False)).delete()
                    WeldDecision.objects.filter(Q(session__operation_run__isnull=False) | Q(run__isnull=False) | Q(weld__isnull=False)).delete()
                    Inspection.objects.all().delete()
                    RouteCode.objects.all().delete()
                    linked_arcs.update(pass_run=None)
                    linked_sessions.update(operation_run=None)
                    PartInstance.objects.all().delete()
                for model in models:
                    model.objects.all().delete()
            except ProtectedError as exc:
                raise CommandError('Есть защищённые связи; транзакция отменена.') from exc
            self.stdout.write(self.style.SUCCESS('Карты, геометрия, операции, швы и детали удалены. Сеансы, дуги, справочники и данные ClickHouse сохранены.'))
