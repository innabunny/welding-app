"""Deterministic fixtures for search testing, not normative welding regimes."""
from decimal import Decimal as D
from math import radians, tan
from xml.sax.saxutils import escape


def groove_dimensions(t1, t2, kind=None):
    """Only butt joints: synthetic dimensions, no GOST designation claimed."""
    t = min(t1, t2)
    bevel = kind == 'V' if kind else t >= D('5')
    return dict(groove_type='V' if bevel else 'I',
                groove_angle=D('60') if bevel else D('0'),
                groove_gap=D('2') if bevel else D('0.5'),
                groove_root=min(D('2'), t / 2).quantize(D('0.1')) if bevel else D('0'),
                groove_cap=D('1.5') if bevel else D('0.5'),
                groove_root_cap=D('0.5'), groove_width=D('1.5'))


def gost_butt_dimensions(t1, t2, method):
    """Подмножество ГОСТ 14771-76: С2 (табл. 5), С17 (табл. 19).

    method — ИН, ИНп, ИП или УП, уже определённый вызывающим кодом.
    Только равные толщины. Не интерполируем отсутствующие строки ГОСТ.
    groove_angle — полный угол раскрытия, в ГОСТ С17 alpha — угол одной кромки.
    groove_width — заход валика на одну кромку, НЕ размер e из ГОСТ.
    Возвращаем геометрию и происхождение размеров, либо None.
    """
    if not t1 or t1 != t2 or method not in ('ИН', 'ИНп', 'ИП', 'УП'):
        return None
    t = D(t1)
    def between(a, b):
        return D(a) <= t <= D(b)

    def result(code, table, angle, gap, root, cap, root_cap, e, *, max_width=False):
        # Для С2 e — только верхняя граница. Выбираем условный размер
        # 2 мм в пределах таблицы, а не выдаём максимум за номинал.
        width = D(2) if max_width else D(e)
        opening = D(gap) + D(str(2*float(t-D(root))*tan(radians(angle/2))))
        toe = ((width-opening)/2).quantize(D('0.1'))
        if toe < 0:
            return None
        values = dict(groove_type='I' if angle == 0 else 'V',
                      groove_angle=D(angle), groove_gap=D(gap), groove_root=D(root),
                      groove_cap=D(cap), groove_root_cap=D(root_cap), groove_width=toe)
        reference = dict(standard='ГОСТ 14771-76', joint=code, table=table,
                         method=method, e_mm=str(e), e_kind='max' if max_width else 'nominal',
                         selected_e_mm=str(width))
        return values, reference

    # С17: односторонний шов со скосом двух кромок.
    if method in ('ИНп', 'ИП'):
        for lo, hi, width, angle in (
            ('4.5','5.5',7,60), ('6','6',8,60), ('7','7',10,60),
            ('8','8',12,40), ('9','10',14,40),
        ):
            if between(lo, hi):
                return result('С17', 19, angle, 1, 1, 1, 1, width)
    # С2: односторонний шов без скоса. Таблица 5; b номинально 0.
    if method == 'ИН':
        for lo, hi, width in (('0.5','0.9',6), ('1','1.4',7), ('1.5','1.9',7),
                              ('2','2.8',8), ('3','4',9)):
            if between(lo,hi):
                return result('С2', 5, 0, 0, 0, 0, 0, width, max_width=True)
    else:
        for lo, hi, width, cap in (('0.8','1.2',7,'1'), ('1.4','2',7,'1'),
                                   ('2.2','4',8,'1.5'), ('4.5','6',12,'1.5')):
            if between(lo,hi):
                return result('С2', 5, 0, 0, 0, cap, cap, width, max_width=True)
    # С17 для УП, другие типы и диапазоны намеренно пока не переносим.
    return None


def groove_svg(t1, t2, values):
    """Schematic cross-section (both plates shown at their actual relative thickness).

    No pass boundaries inferred. groove_width is the toe overlap per side,
    matching the current frontend editor, not the total bead width.
    """
    kind = values['groove_type']
    if kind not in ('I', 'V') or not t1 or not t2:
        return ''
    a, b = map(float, (t1, t2))
    gap, root, angle, cap, root_cap, toe = (float(values[k] or 0) for k in (
        'groove_gap', 'groove_root', 'groove_angle', 'groove_cap', 'groove_root_cap', 'groove_width'))
    if min(a, b) <= 0 or gap < 0 or root < 0 or root >= min(a,b) or not 0 <= angle < 180:
        return ''
    scale = min(16, 110 / max(a, b))
    left, right, y = 250-gap*scale/2, 250+gap*scale/2, 170
    sl = max(0, a-root)*scale*tan(radians(angle/2)) if kind == 'V' else 0
    sr = max(0, b-root)*scale*tan(radians(angle/2)) if kind == 'V' else 0
    lt, rt = left-sl, right+sr
    if lt < 75 or rt > 425:
        return ''
    yl, yr, yr0 = y-a*scale, y-b*scale, y-root*scale
    toe_px = toe*scale
    # Schematic cap connects the two top faces; no inferred weld-pass layout.
    points_l = f'45,{yl} {lt},{yl} {left},{yr0} {left},{y} 45,{y}'
    points_r = f'{rt},{yr} 455,{yr} 455,{y} {right},{y} {right},{yr0}'
    weld = (f'M {lt-toe_px},{yl} Q 250,{min(yl,yr)-2*cap*scale} {rt+toe_px},{yr} '
            f'L {rt},{yr} {right},{yr0} {right},{y} Q 250,{y+2*root_cap*scale} {left},{y} '
            f'L {left},{yr0} {lt},{yl} Z')
    labels = [f's1={t1} мм; s2={t2} мм', f'α={values["groove_angle"]}°; b={values["groove_gap"]} мм; c={values["groove_root"]} мм',
              f'g={values["groove_cap"]} мм; g1={values["groove_root_cap"]} мм; f={values["groove_width"]} мм']
    text = ''.join(f'<text x="250" y="{205+i*19}" text-anchor="middle">{escape(label)}</text>' for i,label in enumerate(labels))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="500" height="255" viewBox="0 0 500 255">'
            '<rect width="500" height="255" fill="#fff"/>'
            '<g stroke="#344554" stroke-width="1.5" fill="#dce4e8">'
            f'<polygon points="{points_l}"/><polygon points="{points_r}"/>'
            f'<path d="{weld}" fill="#93c5c1"/></g>'
            f'<g font-family="sans-serif" font-size="13" fill="#263746">{text}</g></svg>')
