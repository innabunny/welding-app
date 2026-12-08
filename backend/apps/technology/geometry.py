import math
from xml.sax.saxutils import escape


class GeometryError(ValueError):
    pass


PARAMETER_LABELS = {
    'gap': ('Зазор', 'мм'),
    'flange_height_1': ('Высота отбортовки 1', 'мм'),
    'flange_height_2': ('Высота отбортовки 2', 'мм'),
    'shoulder_1': ('Ширина уступа 1', 'мм'),
    'shoulder_2': ('Ширина уступа 2', 'мм'),
    'angle_1': ('Угол скоса 1', '°'),
    'angle_2': ('Угол скоса 2', '°'),
    'root_1': ('Притупление 1', 'мм'),
    'root_2': ('Притупление 2', 'мм'),
    'weld_width': ('Полная ширина шва', 'мм'),
    'reinforcement': ('Усиление', 'мм'),
    'root_reinforcement': ('Обратное усиление', 'мм'),
    'leg_1': ('Катет по детали 1', 'мм'),
    'leg_2': ('Катет по детали 2', 'мм'),
    'overlap': ('Величина нахлёста', 'мм'),
    'leg_3': ('Обратный катет по детали 1', 'мм'),
    'leg_4': ('Обратный катет по детали 2', 'мм'),
    'edge_offset': ('Смещение кромок n', 'мм'),
    'radius_1': ('Радиус скругления 1', 'мм'),
    'radius_2': ('Радиус скругления 2', 'мм'),
    'root_width': ('Ширина обратного шва', 'мм'),
    'inner_angle_1': ('Угол скоса 1 у притупления', '°'),
    'inner_angle_2': ('Угол скоса 2 у притупления', '°'),
    'step_height': ('Высота перелома от нижней поверхности h', 'мм'),
    'step_depth': ('Глубина наружного скоса h₁', 'мм'),
    'backing_width': ('Ширина подкладки или выступа замка', 'мм'),
    'backing_thickness': ('Толщина подкладки или выступа замка', 'мм'),
    'backing_gap': ('Зазор между деталью и подкладкой или выступом', 'мм'),
    'recess_width': ('Ширина канавки съёмной подкладки', 'мм'),
    'recess_depth': ('Глубина канавки съёмной подкладки', 'мм'),
}


def format_dimension(value):
    return f'{value:g}'.replace('.', ',')


def dimension_range(minimum, maximum, unit):
    suffix = f' {unit}' if unit else ''
    if minimum is None:
        return f'не более {format_dimension(maximum)}{suffix}'
    if maximum is None:
        return f'не менее {format_dimension(minimum)}{suffix}'
    if minimum == maximum:
        return f'{format_dimension(minimum)}{suffix}'
    return f'{format_dimension(minimum)}–{format_dimension(maximum)}{suffix}'


def number(value, name, minimum=0, maximum=1000):
    name, unit = PARAMETER_LABELS.get(name, (name, 'мм'))
    if isinstance(value, bool):
        raise GeometryError(f'{name}: ожидается число')
    try:
        value = float(value)
    except (ValueError, TypeError, OverflowError):
        raise GeometryError(f'{name}: ожидается число') from None
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise GeometryError(f'{name}: допустимо {dimension_range(minimum, maximum, unit)}')
    return value



BACKING_SHAPES = {f'{base}_{kind}': (base, kind) for base in ('I', 'bevel', 'V') for kind in ('removable', 'backing', 'lock')}
REMOVABLE_SHAPES = tuple(shape for shape, (_, kind) in BACKING_SHAPES.items() if kind == 'removable')
TEE_BEVEL_SHAPES = ('tee_bevel', 'tee_bevel_double', 'tee_k', 'tee_k_partial')
CORNER_BEVEL_SHAPES = ('corner_bevel', 'corner_bevel_double', 'corner_k', 'corner_v', 'corner_v_double')
PERPENDICULAR_SHAPES = (*TEE_BEVEL_SHAPES, *CORNER_BEVEL_SHAPES)
PERP_REVERSE_SHAPES = ('tee_bevel_double', 'corner_bevel_double', 'corner_v_double')
FLANGE_SHAPES = ('flange_both', 'flange_one', 'flange_down', 'corner_flange', 'corner_flange_down')
SMALL_OFFSET_SHAPES = ('corner_offset_small','corner_offset_small2')
FLANGE_BOTH = ('flange_both', 'flange_down')
FLANGE_DOWN = ('flange_down', 'corner_flange_down')
JOINT_SHAPES = {
    'стыковое': ('I', 'I_double', 'V', 'V_double_weld', 'bevel', 'bevel_double_weld', 'X', 'K', 'U', 'J', 'U_double', 'J_double', 'broken_bevel', 'broken_v', 'broken_x', 'stepped_v', 'flange_both', 'flange_one', 'flange_down', *BACKING_SHAPES), 'butt': ('I', 'I_double', 'V', 'V_double_weld', 'bevel', 'bevel_double_weld', 'X', 'K', 'U', 'J', 'U_double', 'J_double', 'broken_bevel', 'broken_v', 'broken_x', 'stepped_v', 'flange_both', 'flange_one', 'flange_down', *BACKING_SHAPES),
    'тавровое': ('tee', 'tee_double', *TEE_BEVEL_SHAPES), 'tee': ('tee', 'tee_double', *TEE_BEVEL_SHAPES),
    'угловое': ('corner', 'corner_offset', 'corner_offset_double', 'corner_offset_small', 'corner_offset_small2', 'corner_flange', 'corner_flange_down', *CORNER_BEVEL_SHAPES), 'corner': ('corner', 'corner_offset', 'corner_offset_double', 'corner_offset_small', 'corner_offset_small2', 'corner_flange', 'corner_flange_down', *CORNER_BEVEL_SHAPES),
    'нахлёсточное': ('lap', 'lap_double'), 'нахлесточное': ('lap', 'lap_double'), 'lap': ('lap', 'lap_double'),
}
FILLET_SHAPES = tuple(shape for shape in (*JOINT_SHAPES['tee'], *JOINT_SHAPES['corner'], *JOINT_SHAPES['lap']) if shape not in (*PERPENDICULAR_SHAPES, *FLANGE_SHAPES, *SMALL_OFFSET_SHAPES))
DOUBLE_FILLET_SHAPES = ('tee_double', 'lap_double', 'corner_offset_double')
LAP_SHAPES = ('lap', 'lap_double')
OFFSET_SHAPES = ('corner_offset', 'corner_offset_double')
DOUBLE_SHAPES = ('X', 'K', 'U_double', 'J_double', 'broken_x')
CURVED_SHAPES = ('U', 'J', 'U_double', 'J_double', 'stepped_v')
BROKEN_SHAPES = ('broken_bevel', 'broken_v', 'broken_x')
ROOT_WIDTH_SHAPES = (*REMOVABLE_SHAPES, 'stepped_v', 'U', 'J', 'broken_bevel', 'broken_v', 'I_double', 'V_double_weld', 'bevel_double_weld')
SUPPORTED_SHAPES = (*JOINT_SHAPES['butt'], *FILLET_SHAPES, *PERPENDICULAR_SHAPES, 'corner_flange', 'corner_flange_down', *SMALL_OFFSET_SHAPES)


def finished_parameters(shape):
    if shape in SMALL_OFFSET_SHAPES:
        return ('weld_width','reinforcement','leg_1','leg_2') if shape.endswith('2') else ('weld_width','reinforcement')
    if shape in FLANGE_SHAPES:
        return ('weld_width', 'reinforcement')
    if shape in FILLET_SHAPES:
        return ('leg_1', 'leg_2', 'leg_3', 'leg_4') if shape in DOUBLE_FILLET_SHAPES else ('leg_1', 'leg_2')
    if shape in PERPENDICULAR_SHAPES:
        if shape == 'corner_k':
            return ('weld_width', 'reinforcement', 'root_width', 'root_reinforcement')
        return ('weld_width', 'reinforcement', 'leg_1', 'leg_2') if shape in PERP_REVERSE_SHAPES else ('weld_width', 'reinforcement')
    if shape in BACKING_SHAPES and shape not in REMOVABLE_SHAPES:
        return ('weld_width', 'reinforcement')
    base = ('weld_width', 'reinforcement', 'root_reinforcement')
    return (*base, 'root_width') if shape in ROOT_WIDTH_SHAPES else base


def build_fillet_section(shape, s1, s2, parameters):
    if not isinstance(parameters, dict):
        raise GeometryError('Параметры должны быть объектом')
    legacy = {'angle_1': 0, 'angle_2': 0, 'root_1': 0, 'root_2': 0,
              'weld_width': None, 'reinforcement': None, 'root_reinforcement': None}
    for key, expected in legacy.items():
        value = parameters.get(key, expected)
        if (expected is None and value is not None) or (expected == 0 and number(value, key) != 0):
            raise GeometryError(f'{PARAMETER_LABELS[key][0]}: параметр неприменим к этой форме')
    leg_keys = finished_parameters(shape)
    allowed = {'gap', *leg_keys, *legacy}
    if shape in LAP_SHAPES:
        allowed.add('overlap')
    if shape in OFFSET_SHAPES:
        allowed.add('edge_offset')
    if set(parameters) - allowed:
        raise GeometryError('Неизвестные параметры соединения')
    gap = number(parameters.get('gap'), 'gap')
    p = {**legacy, 'gap': gap}
    for key in leg_keys:
        value = parameters.get(key)
        p[key] = None if value is None else number(value, key, minimum=0.01)
    k1, k2 = p['leg_1'], p['leg_2']
    k3, k4 = p.get('leg_3'), p.get('leg_4')
    if (k1 is None) != (k2 is None) or (k3 is None) != (k4 is None):
        raise GeometryError('Для каждой стороны укажите оба катета или оставьте оба пустыми')
    extent = max(s1, s2, *(p[key] or 0 for key in leg_keys), 1) * 1.5
    fillets = []
    if shape in LAP_SHAPES:
        overlap = p['overlap'] = number(parameters.get('overlap'), 'overlap', minimum=0.01)
        if k2 is not None and k2 > s2:
            raise GeometryError('Катет по верхней детали превышает её толщину')
        if k3 is not None and k3 > s1:
            raise GeometryError('Обратный катет по нижней детали превышает её толщину')
        plate1 = [(-extent,-s1), (overlap,-s1), (overlap,0), (-extent,0)]
        plate2 = [(0,gap), (overlap+extent,gap), (overlap+extent,gap+s2), (0,gap+s2)]
        edges = [[(-extent,0), (overlap,0)], [(0,gap), (0,gap+s2)]]
        if k1 is not None:
            fillets.append([(-k1,0), (0,0), (0,gap+k2)])
        if k3 is not None:
            fillets.append([(overlap,-k3), (overlap,gap), (overlap+k4,gap)])
    elif shape in OFFSET_SHAPES:
        # Part 1 is the vertical plate; part 2 is the horizontal plate (s in tables 32/35).
        n = p['edge_offset'] = number(parameters.get('edge_offset'), 'edge_offset', 0, s2)
        plate1 = [(-s1,-s2-extent), (0,-s2-extent), (0,-n), (-s1,-n)]
        plate2 = [(gap,-s2), (gap+extent,-s2), (gap+extent,0), (gap,0)]
        edges = [[(-s1,-n),(0,-n),(0,-s2-extent)], [(gap,-s2),(gap,0)]]
        if k1 is not None:
            if k1 > s1 or k2 > n:
                raise GeometryError('Катеты наружного шва выходят за доступные поверхности кромок')
            fillets.append([(-k1,-n),(0,-n),(gap,-n+k2)])
        if k3 is not None:
            fillets.append([(0,-s2-k3),(gap,-s2),(gap+k4,-s2)])
    else:
        right = s2 + extent if shape.startswith('tee') else s2
        plate1 = [(-extent,-s1), (right,-s1), (right,0), (-extent,0)]
        plate2 = [(0,gap), (s2,gap), (s2,gap+extent), (0,gap+extent)]
        edges = [[(-extent,0), (right,0)], [(0,gap), (s2,gap)]]
        if k1 is not None:
            fillets.append([(-k1,0), (0,0), (0,gap+k2)])
        if k3 is not None:
            fillets.append([(s2+k3,0),(s2,0),(s2,gap+k4)])
    return {'schema_version': 3, 'units': 'mm', 'alignment': 'face', 'shape': shape,
            'thickness_1': s1, 'thickness_2': s2, 'parameters': p,
            'edge_segments': [[{'kind': 'line', 'start': a, 'end': b} for a,b in zip(edge, edge[1:])] for edge in edges],
            'display_plates': [plate1, plate2], 'nominal_fillets': fillets,
            'nominal_fillet': fillets[0] if fillets and gap == 0 else None,
            'groove_area_mm2': None, 'opening_mm': None}

def build_perpendicular_section(shape, s1, s2, parameters):
    if not isinstance(parameters, dict):
        raise GeometryError('Параметры должны быть объектом')
    keys = ('gap','angle_1','angle_2','root_1','root_2')
    optional = set(finished_parameters(shape)) | {'root_reinforcement'}
    if not set(keys) <= set(parameters) or set(parameters)-set(keys)-optional:
        raise GeometryError('Заполните все размеры подготовки выбранной формы; неизвестные параметры недопустимы')
    p = {key: number(parameters[key], key, maximum=89 if 'angle' in key else 1000) for key in keys}
    for key in optional:
        val = parameters.get(key)
        p[key] = None if val is None else number(val,key,minimum=.01 if key in ('weld_width','root_width','leg_1','leg_2') else 0)
    if 'root_reinforcement' not in finished_parameters(shape):
        if p['root_reinforcement'] not in (0,None):
            raise GeometryError('Обратное усиление неприменимо к данной форме')
        p['root_reinforcement'] = None
    b, a1, a2, c1, c2 = (p[key] for key in keys)
    both = shape in ('corner_v','corner_v_double')
    if a2 <= 0 or c2 >= s2 or (both and (a1<=0 or c1>=s2)) or (not both and (a1 or c1)):
        raise GeometryError('Некорректный угол или притупление подготовленной кромки')
    e, g = p['weld_width'],p['reinforcement']
    k1,k2 = p.get('leg_1'),p.get('leg_2')
    if (k1 is None) != (k2 is None):
        raise GeometryError('Укажите оба катета обратного шва или оставьте оба пустыми')
    extent = max(s1,s2,e or 0,g or 0,k1 or 0,k2 or 0)*1.5
    polygons = []
    if shape in TEE_BEVEL_SHAPES:
        # alpha is measured from the horizontal base, c along the end of the vertical member.
        double = shape in ('tee_k','tee_k_partial')
        run = (s2-c2)/(2 if double else 1)
        rise = run*math.tan(math.radians(a2))
        left_root = (s2-c2)/2 if double else 0
        right_root = s2-run
        edge = [(0,b+rise if double else b),(left_root,b),(right_root,b),(s2,b+rise)]
        plate1 = [(-extent,-s1),(s2+extent,-s1),(s2+extent,0),(-extent,0)]
        plate2 = [*edge,(s2,b+rise+extent),(0,b+rise+extent)]
        opening = b+rise
        if e is not None and e+1e-8 < opening:
            raise GeometryError(f'Высота шва e должна быть не меньше раскрытия по высоте ({format_dimension(round(opening,4))} мм)')
        if e is not None and g is not None:
            polygons.append([(right_root,0),(right_root,b),(s2,b+rise),(s2,e),(s2+g,0)])
            if double:
                polygons.append([(left_root,0),(left_root,b),(0,b+rise),(0,e),(-g,0)])
        if k1 is not None:
            if k1 > s1+extent or k2>extent:
                raise GeometryError('Катеты обратного шва выходят за пределы сечения')
            polygons.append([(-k1,0),(0,0),(0,b+k2)])
        area = b*s2+(2 if double else 1)*run*rise/2
        edges = [[(-extent,0),(s2+extent,0)],edge]
    else:
        # Outer faces are aligned; member 1 is vertical, member 2 is horizontal.
        base = 'K' if shape == 'corner_k' else 'V' if both else 'bevel'
        sec = build_section(base,s2,s2,dict(gap=b,angle_1=a1,angle_2=a2,root_1=c1,root_2=c2))
        edges = [[(point[0]+b/2,point[1]) for point in (segments[0]['start'],*[seg['end'] for seg in segments])] for segments in sec['edge_segments']]
        left,right = edges
        opening = sec['opening_mm']
        if min(x for x,y in left) < -s1-1e-8:
            raise GeometryError('Скос вертикальной детали выходит за её толщину')
        plate1 = [(-s1,-extent),(0,-extent),*left,(-s1,s2)]
        plate2 = [(right[-1][0]+extent,0),*right,(right[-1][0]+extent,s2)]
        area = sec['groove_area_mm2']
        if e is not None and e+1e-8<opening:
            raise GeometryError(f'Ширина шва e должна быть не меньше раскрытия ({format_dimension(round(opening,4))} мм)')
        if e is not None and g is not None:
            lx,rx=left[-1][0],right[-1][0]
            # Keep the toe on the finite top face of the vertical member.
            start=max(-s1,(lx+rx-e)/2)
            if start>lx+1e-8:
                raise GeometryError('Ширина шва не помещается на наружных поверхностях деталей')
            end=start+e
            cap=[(start+e*i/20,s2+g*(1-(2*i/20-1)**2)) for i in range(21)]
            if shape=='corner_k':
                middle=s2/2
                def clip_edge(edge, low):
                    pts=[pt for pt in edge if (pt[1]<=middle if low else pt[1]>=middle)]
                    mid=(0 if edge is left else b,middle)
                    return pts+[mid] if low else [mid]+pts
                up_left,up_right=clip_edge(left,False),clip_edge(right,False)
                polygons.append([*cap,*reversed(up_right),*up_left])
                rw,rg=p.get('root_width'),p['root_reinforcement']
                if rw is not None and rg is not None:
                    min_width=right[0][0]
                    if rw+1e-8<min_width:
                        raise GeometryError('Ширина обратного шва меньше раскрытия снизу')
                    root=[(rw*i/20,-rg*(1-(2*i/20-1)**2)) for i in range(21)]
                    polygons.append([*root,*clip_edge(right,True),*reversed(clip_edge(left,True))])
            else:
                polygons.append([*cap,*reversed(right),*left])
        if k1 is not None:
            polygons.append([(0,-k1),(0,0),(b+k2,0)])
    return {'schema_version':6,'units':'mm','alignment':'face','shape':shape,'thickness_1':s1,'thickness_2':s2,
            'parameters':p,'display_plates':[plate1,plate2],
            'edge_segments':[[{'kind':'line','start':a,'end':b} for a,b in zip(edge,edge[1:]) if math.dist(a,b)>1e-9] for edge in edges],
            'nominal_polygons':polygons,'groove_area_mm2':area,'opening_mm':opening}


def build_backed_section(shape, s1, s2, parameters):
    if s1 != s2:
        raise GeometryError('Подкладки и замок пока поддерживаются только для равных толщин')
    base, kind = BACKING_SHAPES[shape]
    extra = {'backing_width', 'backing_thickness', 'backing_gap'}
    if kind == 'removable':
        extra.update(('recess_width', 'recess_depth'))
    if not isinstance(parameters, dict) or not extra <= set(parameters):
        raise GeometryError('Укажите размеры подкладки или выступа замка')
    bp = {key: number(parameters[key], key, minimum=0 if key == 'backing_gap' else .01) for key in extra}
    gap, width, depth = bp['backing_gap'], bp['backing_width'], bp['backing_thickness']
    main = {key: val for key,val in parameters.items() if key not in extra}
    root_width = main.pop('root_width', None) if kind == 'removable' else None
    if kind != 'removable':
        if main.get('root_reinforcement') is not None and number(main['root_reinforcement'],'root_reinforcement') != 0:
            raise GeometryError('Обратное усиление для остающейся подкладки или замка не задаётся')
        main['root_reinforcement'] = 0
    section = build_section(base, s1, s2, main)
    p = section['parameters']
    b = p['gap']
    if width <= b:
        raise GeometryError('Ширина подкладки или выступа должна превышать зазор соединения')
    if kind == 'removable':
        rw, rd = bp['recess_width'], bp['recess_depth']
        if rw >= width or rd >= depth or rw < b:
            raise GeometryError('Канавка должна помещаться внутри подкладки и перекрывать зазор')
        p['root_width'] = None if root_width is None else number(root_width, 'root_width', minimum=.01, maximum=100000)
        if p['root_width'] is not None and p['root_width'] < b:
            raise GeometryError('Ширина обратного шва должна быть не меньше зазора')
        if p['root_reinforcement'] is not None and p['root_reinforcement'] > gap:
            if p['root_width'] is not None and (p['root_width'] > rw or p['root_reinforcement'] > gap+rd):
                raise GeometryError('Обратное усиление не помещается в канавку съёмной подкладки')
        top = [(-width/2,-gap),(-rw/2,-gap), *[(rw*(i/40-.5),-gap-rd*(1-(2*i/40-1)**2)) for i in range(1,41)],(width/2,-gap)]
        section['backing_plate'] = [*top,(width/2,-gap-depth),(-width/2,-gap-depth)]
    elif kind == 'backing':
        section['backing_plate'] = [(-width/2,-gap),(width/2,-gap),(width/2,-gap-depth),(-width/2,-gap-depth)]
    else:
        # The ledge is part of the second workpiece, not a separate plate.
        right = section['display_plates'][1]
        edge_x = b/2
        right_outer = right[0][0]
        section['display_plates'][1] = [(right_outer,-gap-depth),(edge_x-width,-gap-depth),
                                       (edge_x-width,-gap),(edge_x,-gap),*right[1:]]
    section.update(shape=shape, schema_version=5, backing_kind=kind)
    p.update(bp)
    return section


def build_small_offset_section(shape,s1,s2,parameters):
    legacy = dict(angle_1=0,angle_2=0,root_1=0,root_2=0,root_reinforcement=None)
    required = {'gap','edge_offset'}
    finished = finished_parameters(shape)
    if not isinstance(parameters,dict) or not required <= parameters.keys() or parameters.keys()-required-legacy.keys()-set(finished):
        raise GeometryError('Укажите зазор и смещение кромок')
    for key,value in legacy.items():
        if parameters.get(key,value)!=value:
            raise GeometryError(f'{PARAMETER_LABELS[key][0]}: параметр неприменим')
    b = number(parameters['gap'],'gap')
    n = number(parameters['edge_offset'],'edge_offset',0,s2/2)
    p = {**legacy,'gap':b,'edge_offset':n}
    for key in finished:
        val=parameters.get(key)
        p[key]=None if val is None else number(val,key,0 if key=='reinforcement' else .01)
    e,g=p['weld_width'],p['reinforcement']
    if e is not None and e<=b:
        raise GeometryError('Ширина шва должна превышать зазор')
    extent=max(s1,s2,e or 0,p.get('leg_1') or 0,p.get('leg_2') or 0)*2
    left=[(-s1,-s2-extent),(0,-s2-extent),(0,-n),(-s1,-n)]
    right=[(b,-s2),(b+extent,-s2),(b+extent,0),(b,0)]
    polygons=[]
    if e is not None and g is not None:
        left_toe=-min(s1,(e-b)/2)
        right_toe=left_toe+e
        peak=(max(left_toe,0)+right_toe)/2
        # Two arcs of a parabola meet at the specified maximum height g.
        cap=[(left_toe+(peak-left_toe)*i/20,g-(g+n)*(1-i/20)**2) for i in range(21)]
        cap.extend((peak+(right_toe-peak)*i/20,g*(1-(i/20)**2)) for i in range(1,21))
        polygons.append([*cap,(b,-min(s2,n+s1)),(0,-n)])
    if shape.endswith('2'):
        k1,k2=p['leg_1'],p['leg_2']
        if (k1 is None)!=(k2 is None):
            raise GeometryError('Укажите оба катета обратного шва')
        if k1 is not None:
            polygons.append([(0,-s2-k1),(0,-s2),(b+k2,-s2)])
    return dict(schema_version=6,units='mm',alignment='face',shape=shape,thickness_1=s1,thickness_2=s2,parameters=p,
                edge_segments=[[{'kind':'line','start':left[1],'end':left[2]}],[{'kind':'line','start':right[0],'end':right[-1]}]],
                display_plates=[left,right],nominal_polygons=polygons,groove_area_mm2=None,opening_mm=None)


def build_flange_section(shape, s1, s2, parameters):
    both = shape in FLANGE_BOTH
    down = shape in FLANGE_DOWN
    corner = shape.startswith('corner_')
    required = {'gap', 'radius_2', 'flange_height_2'} | ({'radius_1', 'flange_height_1'} if both else set())
    legacy = dict(angle_1=0, angle_2=0, root_1=0, root_2=0, root_reinforcement=None)
    if not isinstance(parameters, dict) or not required <= parameters.keys() or parameters.keys() - required - legacy.keys() - {'weld_width','reinforcement'}:
        raise GeometryError('Укажите размеры отбортовки')
    for key, expected in legacy.items():
        if parameters.get(key, expected) != expected:
            raise GeometryError(f'{PARAMETER_LABELS[key][0]}: параметр неприменим')
    p = {**legacy, **{key: number(parameters[key], key, minimum=0 if key == 'gap' else .01) for key in required}}
    for key in ('weld_width', 'reinforcement'):
        value = parameters.get(key)
        p[key] = None if value is None else number(value, key, minimum=.01 if key == 'weld_width' else 0)
    gap = p['gap']
    extent = max(s1,s2,p.get('flange_height_1',0),p['flange_height_2'],p.get('weld_width') or 0,1)*2

    def flange(t, side, index):
        r,h = p[f'radius_{index}'],p[f'flange_height_{index}']
        if h < r:
            raise GeometryError('Высота отбортовки должна быть не меньше внутреннего радиуса')
        x = gap/2
        cx = x+t+r
        def transform(pt):
            a,b = pt
            return (side*a, -b-t if down else b)
        def arc(radius):
            return [(cx-radius*math.cos(math.pi*i/180),r-radius*math.sin(math.pi*i/180)) for i in range(91)]
        inner,outer = arc(r),arc(r+t)
        far = cx+extent
        polygon = [(x,h),(x+t,h),*inner,(far,0),(far,-t),*reversed(outer)]
        segments = []
        for radius, pts in ((r,inner),(r+t,outer)):
            segments.append({'kind':'arc','start':transform(pts[0]),'end':transform(pts[-1]),'center':transform((cx,r)),'radius':radius,'sweep_rad':side*(-1 if down else 1)*math.pi/2})
        return [transform(pt) for pt in polygon],segments

    right,right_edges = flange(s2,1,2)
    if both:
        left,left_edges = flange(s1,-1,1)
    else:
        x = -gap/2
        if corner:
            y = p['flange_height_2'] if not down else 0
            left = [(x-s1,y),(x,y),(x,y-extent),(x-s1,y-extent)]
        else:
            left = [(x-extent,0),(x,0),(x,-s1),(x-extent,-s1)]
        left_edges = [{'kind':'line','start':left[1],'end':left[2]}]
    polygons = []
    width,cap = p['weld_width'],p['reinforcement']
    if width is not None and width <= gap:
        raise GeometryError('Ширина шва должна превышать зазор')
    if width is not None and cap is not None:
        # The standard gives the external envelope, not the fusion boundary.
        y = 0 if down else min(p.get('flange_height_1',p['flange_height_2']),p['flange_height_2']) if both or corner else 0
        center = -gap/2 if corner else 0
        x1,x2 = center-width/2,center+width/2
        if down:
            depth = min(s1,s2)
            bottom = [(center+gap/2,-depth),(center-gap/2,-depth)]
        else:
            bottom = [(gap/2, y-min(s1,s2)),(-gap/2,y-min(s1,s2))]
        surface = [(x1+width*i/40,y+cap*4*(i/40)*(1-i/40)) for i in range(41)]
        polygons.append([*surface,*bottom])
    return dict(schema_version=5,units='mm',alignment='face',shape=shape,thickness_1=s1,thickness_2=s2,parameters=p,
                edge_segments=[left_edges,right_edges],display_plates=[left,right],nominal_polygons=polygons,
                groove_area_mm2=None,opening_mm=None)


def build_section(shape, thickness_1, thickness_2, parameters):
    """Cross-section in mm, y upwards."""
    if shape not in SUPPORTED_SHAPES:
        raise GeometryError('Форма сечения пока не поддерживается')
    s1 = number(thickness_1, 'Толщина 1', 0.01)
    s2 = number(thickness_2, 'Толщина 2', 0.01)
    if shape in SMALL_OFFSET_SHAPES:
        return build_small_offset_section(shape,s1,s2,parameters)
    if shape in FLANGE_SHAPES:
        return build_flange_section(shape,s1,s2,parameters)
    if shape in PERPENDICULAR_SHAPES:
        return build_perpendicular_section(shape,s1,s2,parameters)
    if shape in BACKING_SHAPES:
        return build_backed_section(shape, s1, s2, parameters)
    if shape in FILLET_SHAPES:
        return build_fillet_section(shape, s1, s2, parameters)
    if not isinstance(parameters, dict):
        raise GeometryError('Параметры должны быть объектом')
    double = shape in DOUBLE_SHAPES
    curved = shape in CURVED_SHAPES
    keys = {'gap', 'angle_1', 'angle_2', 'root_1', 'root_2'}
    optional = {'weld_width', 'reinforcement', 'root_reinforcement'}
    if curved:
        keys.update(('radius_1', 'radius_2'))
    if shape == 'stepped_v':
        keys.update(('shoulder_1','shoulder_2'))
    if shape in ROOT_WIDTH_SHAPES:
        optional.add('root_width')
    if shape in BROKEN_SHAPES:
        keys.update(('inner_angle_1', 'inner_angle_2', 'step_depth' if double else 'step_height'))
    if not keys <= set(parameters) or set(parameters) - keys - optional:
        raise GeometryError('Заполните все размеры подготовки выбранной формы; неизвестные параметры недопустимы')
    p = {key: number(parameters[key], key, maximum=89 if 'angle' in key else 1000) for key in keys}
    for key in optional:
        value = parameters.get(key)
        p[key] = None if value is None else number(value, key, minimum=-1000 if key == 'reinforcement' and not double and not curved else 0, maximum=100000 if key in ('weld_width', 'root_width') else 1000)
    gap = p['gap']
    a1, a2 = p['angle_1'], p['angle_2']
    c1, c2 = p['root_1'], p['root_2']
    r1, r2 = p.get('radius_1', 0), p.get('radius_2', 0)
    if shape in ('I', 'I_double') and (a1 or a2 or c1 or c2):
        raise GeometryError('Для прямых кромок углы и притупления скоса равны нулю')
    if shape in ('V', 'X', 'V_double_weld', 'broken_v', 'broken_x') and not (a1 > 0 and a2 > 0):
        raise GeometryError('Для этой разделки необходим скос обеих кромок')
    if shape in ('bevel', 'K', 'bevel_double_weld', 'broken_bevel') and ((a1 > 0) == (a2 > 0)):
        raise GeometryError('Необходим скос ровно одной кромки')
    if curved:
        if shape in ('U', 'U_double', 'stepped_v') and not (r1 > 0 and r2 > 0):
            raise GeometryError('Для U-образной разделки необходимы оба радиуса')
        if shape in ('J', 'J_double') and ((r1 > 0) == (r2 > 0)):
            raise GeometryError('Для J-образной разделки необходим радиус ровно одной кромки')
        if (a1 and not r1) or (a2 and not r2):
            raise GeometryError('Угол криволинейного скоса требует ненулевого радиуса')
    if c1 >= s1 or c2 >= s2 or (not a1 and not r1 and c1) or (not a2 and not r2 and c2):
        raise GeometryError('Некорректное притупление кромки')
    if double and s1 != s2:
        raise GeometryError('Двусторонняя разделка пока поддерживается только для равных толщин')

    def edge(x, direction, thickness, angle, land, radius, inner_angle, shoulder=0):
        # Construct one face from the end of the root face to the free surface.
        height = (thickness-land)/2 if double else thickness-land
        a = math.radians(angle)
        origin = thickness-height
        points = [(x, origin)]
        segments = []
        def line(end):
            if math.dist(points[-1], end) > 1e-9:
                segments.append({'kind': 'line', 'start': points[-1], 'end': end})
                points.append(end)
        if radius:
            theta = math.pi/2-a
            arc_height = radius*(1-math.cos(theta))
            if arc_height > height + 1e-8:
                raise GeometryError('Радиус и притупление не помещаются в толщину детали')
            arc_width = radius*math.sin(theta)
            if shape == 'stepped_v':
                shoulder -= radius*math.tan(theta/2)
                if shoulder < -1e-8:
                    raise GeometryError('Радиус скругления не помещается на уступе')
                shoulder = max(0,shoulder)
            if shoulder:
                line((x+direction*shoulder,origin))
            arc_origin = x+direction*shoulder
            opening = shoulder+arc_width + max(0, height-arc_height)*math.tan(a)
            end = (arc_origin+direction*arc_width, origin+arc_height)
            segments.append({'kind': 'arc', 'start': points[-1], 'end': end,
                             'center': (arc_origin, origin+radius), 'radius': radius, 'sweep_rad': direction*theta})
            steps = max(1, math.ceil(theta/math.radians(1)))
            points.extend((arc_origin+direction*radius*math.sin(theta*i/steps), origin+radius*(1-math.cos(theta*i/steps))) for i in range(1,steps+1))
            line((x+direction*opening, thickness))
            area = shoulder*arc_height + radius**2*(theta/2-math.sin(2*theta)/4) + (shoulder+arc_width+opening)*max(0,height-arc_height)/2
        elif shape in BROKEN_SHAPES and angle:
            first = height-p['step_depth'] if double else p['step_height']-land
            if not 0 < first < height:
                raise GeometryError('Перелом скоса должен находиться между притуплением и поверхностью детали')
            if not inner_angle > angle:
                raise GeometryError('Угол у притупления должен быть больше наружного угла скоса')
            first_width = first*math.tan(math.radians(inner_angle))
            opening = first_width+(height-first)*math.tan(a)
            line((x+direction*first_width, origin+first))
            line((x+direction*opening, thickness))
            area = first_width*first/2+(first_width+opening)*(height-first)/2
        else:
            if inner_angle:
                raise GeometryError('Внутренний угол нескошенной кромки должен быть нулевым')
            opening = height*math.tan(a)
            line((x+direction*opening, thickness))
            area = opening*height/2
        if double:
            def mirror(pt):
                return (pt[0], thickness-pt[1])
            lower = []
            for seg in reversed(segments):
                reflected = {**seg, 'start': mirror(seg['end']), 'end': mirror(seg['start'])}
                if seg['kind'] == 'arc':
                    reflected['center'] = mirror(seg['center'])
                lower.append(reflected)
            bottom = [mirror(pt) for pt in reversed(points)]
            if land:
                lower.append({'kind': 'line', 'start': bottom[-1], 'end': points[0]})
            return bottom + (points if land else points[1:]), lower+segments, opening, 2*area
        if land:
            segments.insert(0, {'kind': 'line', 'start': (x,0), 'end': points[0]})
            points.insert(0, (x,0))
        return points, segments, opening, area

    left_edge, left_segments, l, area1 = edge(-gap/2, -1, s1, a1, c1, r1, p.get('inner_angle_1', 0), p.get('shoulder_1', 0))
    right_edge, right_segments, r, area2 = edge(gap/2, 1, s2, a2, c2, r2, p.get('inner_angle_2', 0), p.get('shoulder_2', 0))
    extent = max(s1, s2, 1)
    left_x = min(x for x,y in left_edge)-extent
    right_x = max(x for x,y in right_edge)+extent
    left = [(left_x,0), *left_edge, (left_x,s1)]
    right = [(right_x,0), *right_edge, (right_x,s2)]
    opening = gap+l+r
    for key, minimum in (('weld_width', opening), ('root_width', gap)):
        value = p.get(key)
        if value is not None and value <= 0:
            raise GeometryError(f'{PARAMETER_LABELS[key][0]} должна быть положительной')
        if s1 == s2 and value is not None and value+1e-8 < minimum:
            raise GeometryError(f'{PARAMETER_LABELS[key][0]} должна быть не меньше раскрытия разделки ({format_dimension(round(minimum, 4))} мм)')
    area = gap*s1+area1+area2 if s1 == s2 else None
    result = {'schema_version': 4 if shape in BROKEN_SHAPES or (curved and double) else 2 if double or curved else 1, 'units': 'mm', 'alignment': 'bottom', 'shape': shape,
              'thickness_1': s1, 'thickness_2': s2, 'parameters': p,
              'edge_segments': [left_segments, right_segments], 'display_plates': [left, right],
              'groove_area_mm2': area, 'opening_mm': opening}
    if curved:
        result['edge_points'] = [left_edge, right_edge]
    return result



def suggested_parameters(shape, thickness_1, thickness_2, limits):
    """Keep the tabulated nominal intact; choose a feasible width within its tolerance."""
    parameters = {key: value.get('nominal', value.get('suggested')) for key, value in limits.items()}
    if shape in (*FILLET_SHAPES, *FLANGE_SHAPES, *SMALL_OFFSET_SHAPES) or parameters.get('weld_width') is None:
        return parameters
    if shape in BACKING_SHAPES:
        base,_ = BACKING_SHAPES[shape]
        prep = {key: value for key,value in parameters.items() if not key.startswith(('backing_', 'recess_')) and key != 'root_width'}
        section = build_section(base, thickness_1, thickness_2, {**prep, 'weld_width': None})
    else:
        section = build_section(shape, thickness_1, thickness_2, {**parameters, 'weld_width': None})
    if section['opening_mm'] is None:
        return parameters
    minimum = math.ceil((section['opening_mm']-1e-8)*100)/100
    if parameters['weld_width'] < minimum:
        maximum = limits['weld_width'].get('maximum')
        parameters['weld_width'] = minimum if maximum is None or minimum <= maximum else None
    if shape == 'corner_k' and parameters.get('root_width') is not None:
        root_opening = section['edge_segments'][1][0]['start'][0]
        minimum = math.ceil((root_opening-1e-8)*100)/100
        if parameters['root_width'] < minimum:
            maximum = limits['root_width'].get('maximum')
            parameters['root_width'] = minimum if maximum is None or minimum <= maximum else None
    return parameters


def nominal_outline(section):
    """Display approximation only. Coordinates are mm; no fusion or pass geometry."""
    p = section['parameters']
    if section['shape'] in (*FLANGE_SHAPES,*SMALL_OFFSET_SHAPES):
        if any(p.get(key) is None for key in finished_parameters(section['shape'])):
            return None, 'Укажите размеры готового шва'
        return {'kind':'profile','polygons':section['nominal_polygons'],'gap':1,'envelope':True}, 'Условный наружный контур; граница сплавления не задана'
    if section['shape'] in PERPENDICULAR_SHAPES:
        if any(p.get(key) is None for key in finished_parameters(section['shape'])):
            return None, 'Укажите размеры готового шва'
        return {'kind':'profile','polygons':section['nominal_polygons'],'gap':0}, 'Проектный контур; глубина проплавления не моделируется'
    if section['shape'] in FILLET_SHAPES:
        k1, k2 = p['leg_1'], p['leg_2']
        if any(p.get(key) is None for key in finished_parameters(section['shape'])):
            return None, 'Укажите катеты всех сторон шва'
        gap = p['gap']
        fillets = section.get('nominal_fillets')
        if fillets is None:  # Existing immutable section snapshots
            fillets = [[(-k1, 0), (0, 0), (0, gap + k2)]]
        return {'points': fillets[0], 'polygons': fillets, 'kind': 'fillet', 'gap': gap}, (
            'Условный контур; заполнение зазора не задано' if gap else 'Прямолинейная аппроксимация по катетам')
    s1, s2 = section['thickness_1'], section['thickness_2']
    if s1 != s2:
        return None, 'Не задан переход между разными толщинами'
    width, cap, root_cap = (p[key] for key in ('weld_width', 'reinforcement', 'root_reinforcement'))
    if any(p.get(key) is None for key in finished_parameters(section['shape'])):
        return None, 'Укажите размеры готового шва (в том числе нулевые усиления)'
    if cap < 0:
        return None, 'Контур вогнутого шва пока не моделируется'
    edges = section['edge_segments']
    left, right = section.get('edge_points') or [[segments[0]['start'], *[segment['end'] for segment in segments]] for segments in edges]
    opening_left, opening_right = left[-1][0], right[-1][0]
    center = (opening_left + opening_right) / 2
    top_left, top_right = (center - width/2, s1), (center + width/2, s1)
    # The standard specifies root height, not its exact profile or width.
    double = section['shape'] in DOUBLE_SHAPES
    root_width = width if double else p.get('root_width')
    root_half_width = root_width/2 if root_width is not None else p['gap']/2 + root_cap
    root_center = (left[0][0]+right[0][0])/2
    root_left, root_right = (root_center-root_half_width, 0), (root_center+root_half_width, 0)
    if section.get('backing_kind') in ('backing', 'lock'):
        backing_gap = p['backing_gap']
        root_left, root_right = (left[0][0], -backing_gap), (right[0][0], -backing_gap)
        root_center = (root_left[0]+root_right[0])/2
        return {'kind': 'butt', 'left': left, 'right': right, 'top_left': top_left, 'top_right': top_right,
                'top_control': (center,s1+2*cap), 'root_left': root_left, 'root_right': root_right,
                'root_control': (root_center,-backing_gap), 'cap': cap, 'root_cap': backing_gap}, 'Проплавление и заполнение под кромками не моделируются'
    return {'kind': 'butt', 'left': left, 'right': right, 'top_left': top_left, 'top_right': top_right,
            'top_control': (center, s1 + 2*cap), 'root_left': root_left, 'root_right': root_right,
            'root_control': (root_center, -2*root_cap), 'cap': cap, 'root_cap': root_cap}, (
                'Форма усилений условна; проплавление не моделируется' if root_width is not None else
                'Форма усилений и ширина корневого валика условны' if root_cap else 'Форма усиления условна; проплавление не моделируется')


def section_svg(section, *, schematic=False):
    # Both panels use the same coordinate system and scale.
    plates = [[tuple(point) for point in plate] for plate in section['display_plates']]
    p = section['parameters']
    backing_plate = section.get('backing_plate', [])
    outline, note = nominal_outline(section)
    points = [point for plate in plates for point in plate]
    if outline and outline['kind'] == 'butt':
        # Extend only the schematic cuts of the parent plates if necessary.
        left_x = min(outline['top_left'][0], outline['root_left'][0])
        right_x = max(outline['top_right'][0], outline['root_right'][0])
        margin = max(section['thickness_1'] * .25, .1)
        if left_x < plates[0][0][0] + margin:
            plates[0][0] = (left_x - margin, plates[0][0][1])
            plates[0][-1] = (left_x - margin, plates[0][-1][1])
        if right_x > plates[1][0][0] - margin:
            plates[1][0] = (right_x + margin, plates[1][0][1])
            plates[1][-1] = (right_x + margin, plates[1][-1][1])
        points = [point for plate in plates for point in plate]
        points.extend([outline['top_left'], outline['top_right'], outline['root_left'], outline['root_right'],
                       (outline['top_control'][0], section['thickness_1'] + outline['cap']), (outline['root_control'][0], -outline['root_cap'])])
    elif outline:
        points.extend(point for polygon in outline['polygons'] for point in polygon)
    points.extend(backing_plate)
    xmin, xmax = min(x for x,y in points), max(x for x,y in points)
    ymin, ymax = min(y for x,y in points), max(y for x,y in points)
    scale = min(398/(xmax-xmin), 140/(ymax-ymin))
    offset_x = (500-(xmax-xmin)*scale)/2
    offset_y = 63 + (140-(ymax-ymin)*scale)/2

    def xy(point):
        return offset_x+(point[0]-xmin)*scale, offset_y+(ymax-point[1])*scale

    def point(p):
        x,y = xy(p)
        return f'{x:.4f},{y:.4f}'

    def text(x, y, label, size=12, color='#253746'):
        return f'<text x="{x:.4f}" y="{y:.4f}" text-anchor="middle" font-size="{size}" fill="{color}">{escape(label)}</text>'

    def dimension(x1, y1, x2, y2):
        return (f'<path d="M{x1:.4f} {y1:.4f}L{x2:.4f} {y2:.4f}" fill="none" stroke="#344554" stroke-width=".8" marker-start="url(#a)" marker-end="url(#a)"/>')

    shapes = ''.join(f'<polygon points="{" ".join(map(point, plate))}" fill="url(#h)" stroke="#253746" stroke-width="1.2"/>' for plate in plates)
    prep = text(250, 22, 'Подготовленные кромки', 15) + shapes
    finished = text(250, 22, 'Готовое сварное соединение', 15) + shapes
    if backing_plate:
        backing_svg = f'<polygon points="{" ".join(map(point, backing_plate))}" fill="url(#h)" stroke="#344554" stroke-width="1.2"/>'
        prep += backing_svg
        if section.get('backing_kind') == 'backing':
            finished += backing_svg
    if outline and outline['kind'] == 'butt':
        # Quadratic Bézier curves pass through the specified maximum height at t=.5.
        o = outline
        path = (f'M{point(o["top_left"])}Q{point(o["top_control"])} {point(o["top_right"])} '
                + ' '.join(f'L{point(v)}' for v in reversed(o['right']))
                + f' L{point(o["root_right"])}Q{point(o["root_control"])} {point(o["root_left"])} '
                + ' '.join(f'L{point(v)}' for v in o['left']) + ' Z')
        finished += f'<path d="{path}" fill="#c2dbe3" stroke="#344554" stroke-width="1.2"/>'
        if section['shape'] in ('I','I_double','I_removable','I_backing','I_lock') and p['gap'] == 0:
            # With no preparation gap the fusion boundary cannot be obtained from the edge geometry.
            # Show only a nominal surface-width envelope, never a calculated penetration area.
            t1,t2=o['top_left'],o['top_right']
            bottom=(o['root_left'],o['root_right'])
            if bottom[0][0]==bottom[1][0]:
                bottom=((bottom[0][0]-p['weld_width']/4,bottom[0][1]),(bottom[1][0]+p['weld_width']/4,bottom[1][1]))
            pts=' '.join(map(point,(t1,t2,bottom[1],bottom[0])))
            finished += f'<polygon points="{pts}" fill="#c2dbe3" fill-opacity=".35" stroke="#344554" stroke-dasharray="4 3" stroke-width=".8"/>'
            note='Граница сплавления условна; проплавление не рассчитано'
        if not schematic:
            a, b = xy(o['top_left'])[0], xy(o['top_right'])[0]
            finished += (f'<path d="M{a:.4f} 42H{b:.4f}" stroke="#344554" stroke-width=".8" marker-start="url(#a)" marker-end="url(#a)"/>'
                         + text((a+b)/2, 36, f'e={format_dimension(p["weld_width"])}'))
    elif outline:
        # A nonzero assembly gap has no specified internal filling contour.
        fill = '#c2dbe3' if outline.get('envelope') or not outline['gap'] else 'none'
        for polygon in outline['polygons']:
            pts = ' '.join(map(point, polygon))
            finished += f'<polygon points="{pts}" fill="{fill}" stroke="#344554" stroke-width="1.2"' + (' fill-opacity=".45"' if outline.get('envelope') else '') + (' stroke-dasharray="4 3"' if outline['gap'] else '') + '/>'
    if not schematic:
        s1, s2 = section['thickness_1'], section['thickness_2']
        prep += text(250, 228, f's₁={format_dimension(s1)} мм; s₂={format_dimension(s2)} мм; b={format_dimension(p["gap"])} мм')
        if section['shape'] in SMALL_OFFSET_SHAPES:
            prep += text(250,246,f'n={format_dimension(p["edge_offset"])} мм')
            finished += text(250,228,'; '.join(f'{label}={format_dimension(p[key])} мм' for key,label in (('weld_width','e'),('reinforcement','g'),('leg_1','k₁'),('leg_2','k₂')) if p.get(key) is not None))
        elif section['shape'] in FLANGE_SHAPES:
            prep += text(250,246, '; '.join(f'{label}={format_dimension(p[key])} мм' for key,label in (('radius_1','r₁'),('radius_2','r₂'),('flange_height_1','i₁'),('flange_height_2','i₂')) if key in p))
            finished += text(250,228, '; '.join(f'{label}={format_dimension(p[key])} мм' for key,label in (('weld_width','e'),('reinforcement','g')) if p.get(key) is not None))
        elif section['shape'] in PERPENDICULAR_SHAPES:
            prep += text(250,246,f'α={format_dimension(p["angle_2"])}°; c={format_dimension(p["root_2"])} мм')
            weld = [f'{label}={format_dimension(p[key])} мм' for key,label in (('weld_width','e'),('reinforcement','g'),('root_width','e₁'),('root_reinforcement','g₁')) if p.get(key) is not None]
            if weld:
                finished += text(250,228,'; '.join(weld))
            if p.get('leg_1') is not None:
                finished += text(250,246,f'Обратные катеты: {format_dimension(p["leg_1"])} / {format_dimension(p["leg_2"])} мм')
        elif section['shape'] in FILLET_SHAPES:
            if section['shape'] in LAP_SHAPES:
                prep += text(250, 246, f'Нахлёст: {format_dimension(p["overlap"])} мм')
            if section['shape'] in OFFSET_SHAPES:
                prep += text(250, 246, f'n={format_dimension(p["edge_offset"])} мм')
            if p['leg_1'] is not None and p['leg_2'] is not None:
                finished += text(250, 228, f'Катеты: {format_dimension(p["leg_1"])} / {format_dimension(p["leg_2"])} мм')
                if p.get('leg_3') is not None and p.get('leg_4') is not None:
                    finished += text(250, 246, f'Обратные: {format_dimension(p["leg_3"])} / {format_dimension(p["leg_4"])} мм')
        else:
            prep += text(250, 246, f'α₁={format_dimension(p["angle_1"])}°; α₂={format_dimension(p["angle_2"])}°; c₁={format_dimension(p["root_1"])} мм; c₂={format_dimension(p["root_2"])} мм')
            if section['shape'] in BACKING_SHAPES:
                prep += text(250, 262, f'Подкладка / выступ: {format_dimension(p["backing_width"])} × {format_dimension(p["backing_thickness"])} мм; зазор {format_dimension(p["backing_gap"])} мм', 10.5)
            elif section['shape'] == 'stepped_v':
                prep += text(250,262,f'R₁={format_dimension(p["radius_1"])}; R₂={format_dimension(p["radius_2"])}; уступы {format_dimension(p["shoulder_1"])} / {format_dimension(p["shoulder_2"])} мм',10.5)
            elif section['shape'] in CURVED_SHAPES:
                prep += text(250, 262, f'r₁={format_dimension(p["radius_1"])} мм; r₂={format_dimension(p["radius_2"])} мм')
            elif section['shape'] in BROKEN_SHAPES:
                height = 'step_depth' if section['shape'] in DOUBLE_SHAPES else 'step_height'
                prep += text(250, 262, f'Внутренние углы: {format_dimension(p["inner_angle_1"])}° / {format_dimension(p["inner_angle_2"])}°; h={format_dimension(p[height])} мм')
            elif section['shape'] in DOUBLE_SHAPES:
                prep += text(250, 262, 'Симметричная подготовка с обеих сторон', 10.5)
            weld = [f'{label}={format_dimension(p[key])} мм' for key,label in (('weld_width','e'),('reinforcement','g'),('root_reinforcement','g₁'),('root_width','e₁')) if p.get(key) is not None]
            if weld:
                finished += text(250, 228, '; '.join(weld))
            ybottom = xy((0, 0))[1]
            for x, thickness in ((xy(plates[0][0])[0]-12, s1), (xy(plates[1][0])[0]+12, s2)):
                prep += dimension(x, xy((0, thickness))[1], x, ybottom)
            if p['gap'] > 0:
                a = xy((-p['gap']/2, 0))[0]
                b = xy((p['gap']/2, 0))[0]
                ygap = xy((0, s1/2))[1] if section['shape'] in DOUBLE_SHAPES else ybottom+10
                prep += dimension(a, ygap, b, ygap)
        finished += text(250, 266, note, 10.5, '#526573')
    else:
        prep += text(250, 266, 'Условная схема без размеров', 11, '#526573')
        finished += text(250, 266, 'Условная схема без размеров', 11, '#526573')
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 280">'
            '<defs><pattern id="h" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><path d="M0 0V6" stroke="#667681" stroke-width=".7"/></pattern>'
            '<marker id="a" markerWidth="5" markerHeight="5" refX="2.5" refY="2.5" orient="auto-start-reverse"><path d="M0 0L5 2.5L0 5Z" fill="#344554"/></marker></defs>'
            '<rect width="1000" height="280" fill="white"/><path d="M500 12V268" stroke="#d5dce1"/>'
            '<g font-family="sans-serif">' + prep + '<g transform="translate(500 0)">' + finished + '</g></g></svg>')


def schematic_svg(shape):
    # Illustrative proportions only; never used for validation, storage or calculations.
    if shape in SMALL_OFFSET_SHAPES:
        parameters = dict(gap=1,edge_offset=2,weld_width=8,reinforcement=1)
        if shape.endswith('2'):
            parameters.update(leg_1=3,leg_2=3)
    elif shape in FLANGE_SHAPES:
        parameters = dict(gap=1,radius_2=8,flange_height_2=12,weld_width=20,reinforcement=2)
        if shape in FLANGE_BOTH:
            parameters.update(radius_1=8,flange_height_1=12)
    elif shape in FILLET_SHAPES:
        parameters = {'gap': 0, 'leg_1': 3, 'leg_2': 3}
        if shape in LAP_SHAPES:
            parameters['overlap'] = 12
        if shape in DOUBLE_FILLET_SHAPES:
            parameters.update(leg_3=3, leg_4=3)
        if shape in OFFSET_SHAPES:
            parameters['edge_offset'] = 6
    elif shape in PERPENDICULAR_SHAPES:
        both = shape in ('corner_v','corner_v_double')
        parameters = dict(gap=1,angle_1=30 if both else 0,angle_2=30 if shape in CORNER_BEVEL_SHAPES else 45,root_1=1 if both else 0,root_2=1,weld_width=12,reinforcement=2)
        if shape=='corner_k':
            parameters.update(root_width=8,root_reinforcement=1)
        if shape in PERP_REVERSE_SHAPES:
            parameters.update(leg_1=2,leg_2=2)
    elif shape in BACKING_SHAPES:
        base, kind = BACKING_SHAPES[shape]
        parameters = {'gap': 1, 'angle_1': 30 if base == 'V' else 0, 'angle_2': 30 if base != 'I' else 0,
                      'root_1': 1 if base == 'V' else 0, 'root_2': 1 if base != 'I' else 0, 'weld_width': 12,
                      'reinforcement': 1, 'root_reinforcement': 1 if kind == 'removable' else 0,
                      'backing_width': 12, 'backing_thickness': 3, 'backing_gap': 0}
        if kind == 'lock':
            parameters['root_2'] = 0
        if kind == 'removable':
            parameters.update(root_width=4, recess_width=6, recess_depth=2)
    else:
        parameters = {'gap': 1, 'angle_1': 0, 'angle_2': 0, 'root_1': 0, 'root_2': 0,
                      'weld_width': 12, 'reinforcement': 1, 'root_reinforcement': 1}
        if shape in ('V', 'bevel', 'X', 'K', 'U', 'J', 'V_double_weld', 'bevel_double_weld', 'U_double', 'J_double', 'stepped_v', *BROKEN_SHAPES):
            parameters.update(angle_1=30, root_1=1)
        if shape in ('V', 'X', 'U', 'V_double_weld', 'U_double', 'broken_v', 'broken_x', 'stepped_v'):
            parameters.update(angle_2=30, root_2=1)
        if shape in ROOT_WIDTH_SHAPES:
            parameters['root_width'] = 4
        if shape in CURVED_SHAPES:
            parameters.update(radius_1=2, radius_2=2 if shape in ('U', 'U_double', 'stepped_v') else 0, weld_width=16)
        if shape == 'stepped_v':
            parameters.update(shoulder_1=1.5,shoulder_2=1.5,radius_1=1,radius_2=1)
        if shape in BROKEN_SHAPES:
            parameters.update(inner_angle_1=45, inner_angle_2=45 if shape != 'broken_bevel' else 0, weld_width=16)
            parameters['step_depth' if shape in DOUBLE_SHAPES else 'step_height'] = 2 if shape in DOUBLE_SHAPES else 4
    return section_svg(build_section(shape, 8, 8, parameters), schematic=True)
