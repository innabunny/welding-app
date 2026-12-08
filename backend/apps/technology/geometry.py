import math
from xml.sax.saxutils import escape


class GeometryError(ValueError):
    pass


PARAMETER_LABELS = {
    'gap': ('Зазор', 'мм'),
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



JOINT_SHAPES = {
    'стыковое': ('I', 'V', 'bevel'), 'butt': ('I', 'V', 'bevel'),
    'тавровое': ('tee',), 'tee': ('tee',),
    'угловое': ('corner',), 'corner': ('corner',),
    'нахлёсточное': ('lap',), 'нахлесточное': ('lap',), 'lap': ('lap',),
}
FILLET_SHAPES = ('tee', 'corner', 'lap')
SUPPORTED_SHAPES = ('I', 'V', 'bevel', *FILLET_SHAPES)


def build_fillet_section(shape, s1, s2, parameters):
    if not isinstance(parameters, dict):
        raise GeometryError('Параметры должны быть объектом')
    legacy = {'angle_1': 0, 'angle_2': 0, 'root_1': 0, 'root_2': 0,
              'weld_width': None, 'reinforcement': None, 'root_reinforcement': None}
    for key, expected in legacy.items():
        value = parameters.get(key, expected)
        if (expected is None and value is not None) or (expected == 0 and number(value, key) != 0):
            raise GeometryError(f'{PARAMETER_LABELS[key][0]}: параметр неприменим к этой форме')
    allowed = {'gap', 'leg_1', 'leg_2', *legacy}
    if shape == 'lap':
        allowed.add('overlap')
    if set(parameters) - allowed:
        raise GeometryError('Неизвестные параметры соединения')
    gap = number(parameters.get('gap'), 'Зазор')
    p = {**legacy, 'gap': gap}
    for key in ('leg_1', 'leg_2'):
        value = parameters.get(key)
        p[key] = None if value is None else number(value, key, minimum=0.01)
    k1, k2 = p['leg_1'], p['leg_2']
    if (k1 is None) != (k2 is None):
        raise GeometryError('Укажите оба катета или оставьте оба пустыми')
    if shape == 'lap':
        p['overlap'] = number(parameters.get('overlap'), 'Нахлёст', minimum=0.01)
        if k2 is not None and k2 > s2:
            raise GeometryError('Катет по верхней детали превышает её толщину')
    extent = max(s1, s2, k1 or 0, k2 or 0, 1) * 1.5
    if shape == 'lap':
        overlap = p['overlap']
        plate1 = [(-extent,-s1), (overlap,-s1), (overlap,0), (-extent,0)]
        plate2 = [(0,gap), (overlap+extent,gap), (overlap+extent,gap+s2), (0,gap+s2)]
        edges = [[(-extent,0), (overlap,0)], [(0,gap), (0,gap+s2)]]
    else:
        right = s2 + extent if shape == 'tee' else s2
        plate1 = [(-extent,-s1), (right,-s1), (right,0), (-extent,0)]
        plate2 = [(0,gap), (s2,gap), (s2,gap+extent), (0,gap+extent)]
        edges = [[(-extent,0), (right,0)], [(0,gap), (s2,gap)]]
    # The dashed triangle is a nominal leg-size envelope, not a penetration model.
    fillet = [(-k1,0), (0,0), (0,k2)] if gap == 0 and k1 is not None else None
    return {'schema_version': 1, 'units': 'mm', 'alignment': 'face', 'shape': shape,
            'thickness_1': s1, 'thickness_2': s2, 'parameters': p,
            'edge_segments': [[{'kind': 'line', 'start': a, 'end': b} for a,b in zip(edge, edge[1:])] for edge in edges],
            'display_plates': [plate1, plate2], 'nominal_fillet': fillet,
            'groove_area_mm2': None, 'opening_mm': None}

def build_section(shape, thickness_1, thickness_2, parameters):
    """Cross-section in mm, y upwards."""
    if shape not in SUPPORTED_SHAPES:
        raise GeometryError('Форма сечения пока не поддерживается')
    s1 = number(thickness_1, 'Толщина 1', 0.01)
    s2 = number(thickness_2, 'Толщина 2', 0.01)
    if shape in FILLET_SHAPES:
        return build_fillet_section(shape, s1, s2, parameters)
    if not isinstance(parameters, dict):
        raise GeometryError('Параметры должны быть объектом')
    keys = {'gap', 'angle_1', 'angle_2', 'root_1', 'root_2'}
    optional = {'weld_width', 'reinforcement', 'root_reinforcement'}
    if not keys <= set(parameters) or set(parameters) - keys - optional:
        raise GeometryError('Укажите зазор, углы скоса и притупления обеих кромок; неизвестные параметры недопустимы')
    p = {key: number(parameters[key], key, maximum=89 if key.startswith('angle') else 1000) for key in keys}
    for key in optional:
        value = parameters.get(key)
        p[key] = None if value is None else number(value, key, minimum=-1000 if key == 'reinforcement' else 0, maximum=100000 if key == 'weld_width' else 1000)
    gap = p['gap']
    a1, a2 = p['angle_1'], p['angle_2']
    c1, c2 = p['root_1'], p['root_2']
    if shape == 'I' and (a1 or a2 or c1 or c2):
        raise GeometryError('Для прямых кромок углы и притупления скоса равны нулю')
    if shape == 'V' and not (a1 > 0 and a2 > 0):
        raise GeometryError('Для V-образной разделки необходим скос обеих кромок')
    if shape == 'bevel' and ((a1 > 0) == (a2 > 0)):
        raise GeometryError('Односторонний скос: необходим скос ровно одной кромки')
    if c1 >= s1 or c2 >= s2 or (not a1 and c1) or (not a2 and c2):
        raise GeometryError('Некорректное притупление кромки')
    x1, x2 = -gap / 2, gap / 2
    l = (s1-c1) * math.tan(math.radians(a1))
    r = (s2-c2) * math.tan(math.radians(a2))
    # Outer edges are display cuts, not the physical extent of the parts.
    extent = max(s1, s2, 1)
    left_edge = [(x1, 0), (x1, c1), (x1-l, s1)]
    right_edge = [(x2, 0), (x2, c2), (x2+r, s2)]
    left = [(x1-l-extent, 0), *left_edge, (x1-l-extent, s1)]
    right = [(x2+r+extent, 0), *right_edge, (x2+r+extent, s2)]
    if p['weld_width'] is not None and p['weld_width'] <= 0:
        raise GeometryError('Ширина шва должна быть положительной')
    if s1 == s2 and p['weld_width'] is not None and p['weld_width'] + 1e-8 < gap + l + r:
        raise GeometryError(f'Полная ширина шва должна быть не меньше раскрытия разделки ({format_dimension(round(gap + l + r, 4))} мм)')
    # An unequal-thickness transition has no specified closing surface.
    area = gap*s1 + (l*(s1-c1)+r*(s2-c2))/2 if s1 == s2 else None
    edges = [left_edge, right_edge]
    segments = [[{'kind': 'line', 'start': a, 'end': b} for a,b in zip(edge, edge[1:]) if a != b] for edge in edges]
    return {'schema_version': 1, 'units': 'mm', 'alignment': 'bottom', 'shape': shape,
            'thickness_1': s1, 'thickness_2': s2, 'parameters': p,
            'edge_segments': segments, 'display_plates': [left, right],
            'groove_area_mm2': area, 'opening_mm': gap+l+r}


def nominal_outline(section):
    """Display approximation only. Coordinates are mm; no fusion or pass geometry."""
    p = section['parameters']
    if section['shape'] in FILLET_SHAPES:
        k1, k2 = p['leg_1'], p['leg_2']
        if k1 is None or k2 is None:
            return None, 'Укажите оба катета'
        gap = p['gap']
        points = [(-k1, 0), (0, 0), (0, gap + k2)]
        return {'points': points, 'kind': 'fillet', 'gap': gap}, (
            'Условный контур; заполнение зазора не задано' if gap else 'Прямолинейная аппроксимация по катетам')
    s1, s2 = section['thickness_1'], section['thickness_2']
    if s1 != s2:
        return None, 'Не задан переход между разными толщинами'
    width, cap, root_cap = (p[key] for key in ('weld_width', 'reinforcement', 'root_reinforcement'))
    if width is None or cap is None or root_cap is None:
        return None, 'Укажите ширину и оба усиления (в том числе нулевые)'
    if cap < 0:
        return None, 'Контур вогнутого шва пока не моделируется'
    edges = section['edge_segments']
    left, right = [[segments[0]['start'], *[segment['end'] for segment in segments]] for segments in edges]
    opening_left, opening_right = left[-1][0], right[-1][0]
    center = (opening_left + opening_right) / 2
    top_left, top_right = (center - width/2, s1), (center + width/2, s1)
    # The standard specifies root height, not its exact profile or width.
    root_half_width = p['gap']/2 + root_cap
    root_left, root_right = (-root_half_width, 0), (root_half_width, 0)
    return {'kind': 'butt', 'left': left, 'right': right, 'top_left': top_left, 'top_right': top_right,
            'top_control': (center, s1 + 2*cap), 'root_left': root_left, 'root_right': root_right,
            'root_control': (0, -2*root_cap), 'cap': cap, 'root_cap': root_cap}, (
                'Форма усилений и ширина корневого валика условны' if root_cap else 'Форма усиления условна; проплавление не моделируется')


def section_svg(section, *, schematic=False):
    # Both panels use the same coordinate system and scale.
    plates = [[tuple(point) for point in plate] for plate in section['display_plates']]
    p = section['parameters']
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
                       (outline['top_control'][0], section['thickness_1'] + outline['cap']), (0, -outline['root_cap'])])
    elif outline:
        points.extend(outline['points'])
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
    if outline and outline['kind'] == 'butt':
        # Quadratic Bézier curves pass through the specified maximum height at t=.5.
        o = outline
        path = (f'M{point(o["top_left"])}Q{point(o["top_control"])} {point(o["top_right"])} '
                + ' '.join(f'L{point(v)}' for v in reversed(o['right']))
                + f' L{point(o["root_right"])}Q{point(o["root_control"])} {point(o["root_left"])} '
                + ' '.join(f'L{point(v)}' for v in o['left']) + ' Z')
        finished += f'<path d="{path}" fill="#c2dbe3" stroke="#344554" stroke-width="1.2"/>'
        if not schematic:
            a, b = xy(o['top_left'])[0], xy(o['top_right'])[0]
            finished += (f'<path d="M{a:.4f} 42H{b:.4f}" stroke="#344554" stroke-width=".8" marker-start="url(#a)" marker-end="url(#a)"/>'
                         + text((a+b)/2, 36, f'e={format_dimension(p["weld_width"])}'))
    elif outline:
        # A nonzero assembly gap has no specified internal filling contour.
        pts = ' '.join(map(point, outline['points']))
        fill = 'none' if outline['gap'] else '#c2dbe3'
        finished += f'<polygon points="{pts}" fill="{fill}" stroke="#344554" stroke-width="1.2"' + (' stroke-dasharray="4 3"' if outline['gap'] else '') + '/>'
    if not schematic:
        s1, s2 = section['thickness_1'], section['thickness_2']
        prep += text(250, 228, f's₁={format_dimension(s1)} мм; s₂={format_dimension(s2)} мм; b={format_dimension(p["gap"])} мм')
        if section['shape'] in FILLET_SHAPES:
            if section['shape'] == 'lap':
                prep += text(250, 246, f'Нахлёст: {format_dimension(p["overlap"])} мм')
            if p['leg_1'] is not None and p['leg_2'] is not None:
                finished += text(250, 228, f'Катеты: {format_dimension(p["leg_1"])} / {format_dimension(p["leg_2"])} мм')
        else:
            prep += text(250, 246, f'α₁={format_dimension(p["angle_1"])}°; α₂={format_dimension(p["angle_2"])}°; c₁={format_dimension(p["root_1"])} мм; c₂={format_dimension(p["root_2"])} мм')
            weld = [f'{label}={format_dimension(p[key])} мм' for key,label in (('weld_width','e'),('reinforcement','g'),('root_reinforcement','g₁')) if p[key] is not None]
            if weld:
                finished += text(250, 228, '; '.join(weld))
            ybottom = xy((0, 0))[1]
            for x, thickness in ((xy(plates[0][0])[0]-12, s1), (xy(plates[1][0])[0]+12, s2)):
                prep += dimension(x, xy((0, thickness))[1], x, ybottom)
            if p['gap'] > 0:
                a = xy((-p['gap']/2, 0))[0]
                b = xy((p['gap']/2, 0))[0]
                prep += dimension(a, ybottom+10, b, ybottom+10)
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
    if shape in FILLET_SHAPES:
        parameters = {'gap': 0, 'leg_1': 3, 'leg_2': 3}
        if shape == 'lap':
            parameters['overlap'] = 12
    else:
        parameters = {'gap': 1, 'angle_1': 0, 'angle_2': 0, 'root_1': 0, 'root_2': 0,
                      'weld_width': 12, 'reinforcement': 1, 'root_reinforcement': 1}
        if shape in ('V', 'bevel'):
            parameters.update(angle_1=30, root_1=1)
        if shape == 'V':
            parameters.update(angle_2=30, root_2=1)
    return section_svg(build_section(shape, 8, 8, parameters), schematic=True)
