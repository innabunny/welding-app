from django.db import migrations, models


# ГОСТ 14771-76, таблица 1; номера таблиц размеров — 2–47.
# Пустая форма означает, что пока нет проверенной параметрической модели.
CATALOG = (
    ('С1', 'butt', 'Отбортовка двух кромок', 'Односторонний', [2], ''),
    ('С28', 'butt', 'Отбортовка двух кромок', 'Односторонний', [3], ''),
    ('С3', 'butt', 'Отбортовка одной кромки', 'Односторонний', [4], ''),
    ('С2', 'butt', 'Без скоса кромок', 'Односторонний', [5], 'I'),
    ('С4', 'butt', 'Без скоса кромок', 'Односторонний на съёмной подкладке', [6], ''),
    ('С5', 'butt', 'Без скоса кромок', 'Односторонний на остающейся подкладке', [7], ''),
    ('С6', 'butt', 'Без скоса кромок', 'Односторонний замковый', [8], ''),
    ('С7', 'butt', 'Без скоса кромок', 'Двусторонний', [9], 'I_double'),
    ('С8', 'butt', 'Скос одной кромки', 'Односторонний', [10], 'bevel'),
    ('С9', 'butt', 'Скос одной кромки', 'Односторонний на съёмной подкладке', [11], ''),
    ('С10', 'butt', 'Скос одной кромки', 'Односторонний на остающейся подкладке', [12], ''),
    ('С11', 'butt', 'Скос одной кромки', 'Односторонний замковый', [13], ''),
    ('С12', 'butt', 'Скос одной кромки', 'Двусторонний', [14], 'bevel_double_weld'),
    ('С13', 'butt', 'Криволинейный скос одной кромки', 'Двусторонний', [15], 'J'),
    ('С14', 'butt', 'Ломаный скос одной кромки', 'Двусторонний', [16], ''),
    ('С15', 'butt', 'Два симметричных скоса одной кромки', 'Двусторонний', [17], 'K'),
    ('С16', 'butt', 'Два симметричных криволинейных скоса одной кромки', 'Двусторонний', [18], ''),
    ('С17', 'butt', 'Скос двух кромок', 'Односторонний', [19], 'V'),
    ('С18', 'butt', 'Скос двух кромок', 'Односторонний на съёмной подкладке', [20], ''),
    ('С19', 'butt', 'Скос двух кромок', 'Односторонний на остающейся подкладке', [21], ''),
    ('С20', 'butt', 'Скос двух кромок', 'Односторонний замковый', [22], ''),
    ('С21', 'butt', 'Скос двух кромок', 'Двусторонний', [23], 'V_double_weld'),
    ('С22', 'butt', 'Ступенчатый скос двух кромок', 'Односторонний', [24], ''),
    ('С23', 'butt', 'Криволинейный скос двух кромок', 'Двусторонний', [25], 'U'),
    ('С24', 'butt', 'Ломаный скос двух кромок', 'Двусторонний', [26], ''),
    ('С25', 'butt', 'Два симметричных скоса двух кромок', 'Двусторонний', [27], 'X'),
    ('С26', 'butt', 'Два симметричных криволинейных скоса двух кромок', 'Двусторонний', [28], ''),
    ('С27', 'butt', 'Два симметричных ломаных скоса двух кромок', 'Двусторонний', [29], ''),
    ('У1', 'corner', 'Отбортовка одной кромки', 'Односторонний', [30], ''),
    ('У2', 'corner', 'Отбортовка одной кромки', 'Односторонний', [31], ''),
    ('У4', 'corner', 'Без скоса кромок', 'Односторонний', [32, 33], 'corner_offset'),
    ('У5', 'corner', 'Без скоса кромок', 'Двусторонний', [34, 35], 'corner_offset_double'),
    ('У6', 'corner', 'Скос одной кромки', 'Односторонний', [36], ''),
    ('У7', 'corner', 'Скос одной кромки', 'Двусторонний', [37], ''),
    ('У8', 'corner', 'Два симметричных скоса одной кромки', 'Двусторонний', [38], ''),
    ('У9', 'corner', 'Скос двух кромок', 'Односторонний', [39], ''),
    ('У10', 'corner', 'Скос двух кромок', 'Двусторонний', [40], ''),
    ('Т1', 'tee', 'Без скоса кромок', 'Односторонний', [41], 'tee'),
    ('Т3', 'tee', 'Без скоса кромок', 'Двусторонний', [41], 'tee_double'),
    ('Т6', 'tee', 'Скос одной кромки', 'Односторонний', [42], ''),
    ('Т7', 'tee', 'Скос одной кромки', 'Двусторонний', [43], ''),
    ('Т8', 'tee', 'Два симметричных скоса одной кромки', 'Двусторонний', [44], ''),
    ('Т9', 'tee', 'Два симметричных скоса одной кромки', 'Двусторонний', [45], ''),
    ('Н1', 'lap', 'Без скоса кромок', 'Односторонний', [46], 'lap'),
    ('Н2', 'lap', 'Без скоса кромок', 'Двусторонний', [47], 'lap_double'),
)


def load_catalog(apps, schema_editor):
    Template = apps.get_model('technology', 'JointTemplate')
    Rule = apps.get_model('technology', 'JointTemplateRule')
    db = schema_editor.connection.alias
    templates = {}
    for code, joint, preparation, character, tables, shape in CATALOG:
        t, _ = Template.objects.using(db).update_or_create(
            standard='ГОСТ 14771-76', designation=code, revision=1,
            defaults=dict(joint_type=joint, preparation=preparation, weld_character=character,
                          source_tables=tables, shape=shape, source_edition='2007, изменения 1–3'))
        templates[code] = t

    def rule(code, processes, lo, hi, table, gap_max, **extra):
        t = templates[code]
        parameters = {'gap': {'nominal': 0, 'minimum': 0, 'maximum': gap_max},
                      'leg_1': {}, 'leg_2': {}, **extra}
        if code in ('Т3', 'Н2', 'У5'):
            parameters.update(leg_3={}, leg_4={})
        for process in processes:
            Rule.objects.using(db).create(template=t, process=process, thickness_min=lo,
                                          thickness_max=hi, source_table=table, parameters=parameters)

    def dim(n, minus=0, plus=0):
        return {'nominal': n, 'minimum': n-minus, 'maximum': n+plus}

    def butt_rule(code, processes, lo, hi, table, p):
        for process in processes:
            Rule.objects.using(db).create(template=templates[code], process=process,
                thickness_min=lo, thickness_max=hi, source_table=table, parameters=p)

    # Table 9: both faces have the same maximum width, not a prescribed nominal.
    for process, lo, hi, gap, width, cap in (
        ('ИН',3,4,dim(0,0,.5),9,dim(0,0,.2)),
        ('ИН',4.5,6,dim(0,0,1),10,dim(0,0,.2)),
        ('ИНп',3,4,dim(0,0,1),9,dim(1,1,.5)),
        ('ИНп',4.5,6,dim(0,0,2),10,dim(1,1,.5)),
        ('ИП',3,4,dim(0,0,1),9,dim(1,1,1)),
        ('ИП',4.5,6,dim(0,0,2),10,dim(1,1,1)),
        ('УП',3,4,dim(0,0,.5),8,dim(1.5,1,1)),
        ('УП',4.5,6,dim(0,0,1),9,dim(2,1.5,1.5)),
        ('УП',7,8,dim(1.5,1,1),10,dim(2,1.5,1.5)),
        ('УП',9,10,dim(1.5,1,1),12,dim(2,1.5,1.5)),
        ('УП',11,12,dim(2,1,1),14,dim(2,1.5,1.5)),
    ):
        butt_rule('С7', (process,), lo, hi, 9, dict(gap=gap, angle_1=dim(0), angle_2=dim(0),
            root_1=dim(0), root_2=dim(0), weld_width={'maximum':width}, root_width={'maximum':width},
            reinforcement=cap, root_reinforcement=cap))

    # Tables 10 and 14: a single prepared edge; e1 is explicit only in table 14.
    for code, table in (('С8',10),('С12',14)):
        for lo,hi,e in [(3,3.5,6),(3.8,4.5,7),(5,5.5,8),(6,6,10),(7,7,14),(8,8,16 if code=='С8' else 18),(9,9,18),(10,10,20)]:
            small = hi <= 4.5
            p = dict(gap=dim(1,1,1), angle_1=dim(0), angle_2=dim(50,2,2), root_1=dim(0), root_2=dim(1,1,1),
                     weld_width=dim(e,2,2), reinforcement=dim(1,1,.5 if small else 1), root_reinforcement=dim(1,1,1))
            if code == 'С12':
                p.update(root_width=dim(6 if small else 8,2,2), root_reinforcement=dim(.5,0,.5) if small else dim(1,0,1))
            butt_rule(code, ('ИНп','ИП'), lo, hi, table, p)
        for lo,hi,e,d in [(3,4,6,2),(4.5,7,8,2),(8,11,14,2),(12,14,18,3),(16,18,22,3),(20,22,26,3),
                          (24,26,30,4),(28,30,34,4),(32,34,38,4),(36,40,42,4),(42,45,46,5),(48,53,50,5),(56,60,54,5)]:
            p = dict(gap=dim(2,2,1), angle_1=dim(0), angle_2=dim(40,2,2), root_1=dim(0), root_2=dim(2,2,1),
                     weld_width=dim(e,d,d), reinforcement=dim(1,1,1) if hi<=11 else dim(2,2,1), root_reinforcement=dim(1,1,1))
            if code == 'С12':
                p.update(root_width=dim(8 if hi<=18 else 10,2,2), root_reinforcement=dim(2,1,1))
            butt_rule(code, ('УП',), lo, hi, table, p)

    # Table 23: V preparation with a separately dimensioned reverse seam.
    for processes, lo, hi, e, d, angle in [
        (('ИНп','ИП'),3,3.5,6,1,30),(('ИНп','ИП'),3.8,4.5,7,2,30),(('ИНп','ИП'),5,5.5,8,2,30),
        (('ИНп','ИП'),6,6,10,2,30),(('ИНп','ИП'),7,8,12,2,30),(('ИНп','ИП'),9,10,14,2,30),
        *[(('УП',),lo,hi,e,d,20) for lo,hi,e,d in [(3,4,6,2),(4.5,7,8,2),(8,11,10,2),(12,14,13,3),(16,18,16,3),
            (20,22,20,4),(24,26,24,4),(28,30,28,4),(32,36,32,4),(38,42,36,4),(44,48,40,4),(50,54,44,4),(56,60,48,4)]]
    ]:
        small = angle==30 and hi<=4.5
        land = dim(1,1,1) if small else dim(2,2,1)
        p = dict(gap=land, angle_1=dim(angle,2,2), angle_2=dim(angle,2,2), root_1=land, root_2=land,
            weld_width=dim(e,d,d), root_width=dim(6 if small else 8 if hi<=18 else 10,2,2),
            reinforcement=dim(1,1,.5 if small else 1) if hi<=11 else dim(2,2,1),
            root_reinforcement=dim(.5,0,.5) if small else dim(1,0,1) if hi<=11 else dim(2,1,1))
        butt_rule('С21', processes, lo, hi, 23, p)

    for code in ('Т1', 'Т3'):
        for lo, hi, gap in ((.8, 3, .5), (3.2, 5.5, 1), (6, 20, 1.5), (22, 40, 2)):
            rule(code, ('ИНп', 'ИП', 'УП'), lo, hi, 41, gap)
    # B is marked as a reference dimension in the drawings, not a nominal.
    for code, table in (('Н1', 46), ('Н2', 47)):
        for processes, lo, hi, gap, b_lo, b_hi in (
            (('ИН',), .8, 3, .2, 3, 12), (('ИН',), 3.2, 4, .5, 5, 16),
            (('ИНп',), .8, 5, .5, 3, 20), (('ИНп',), 5.5, 10, 1, 8, 40),
            (('ИП','УП'), .8, 2, .5, 3, 20), (('ИП','УП'), 2.2, 5, 1, 3, 20),
            (('ИП','УП'), 5.5, 10, 1, 8, 40), (('ИП','УП'), 11, 28, 1.5, 12, 100),
            (('ИП','УП'), 30, 60, 2, 30, 240),
        ):
            rule(code, processes, lo, hi, table, gap,
                 overlap={'reference_minimum': b_lo, 'reference_maximum': b_hi})
    # Only the n > 0.5s variant (tables 32/35). Tables 33/34 require another contour.
    for code, table in (('У4', 32), ('У5', 35)):
        for processes, lo, hi, gap in (
            (('ИНп',), .8, 5.5, .5), (('ИНп',), 6, 10, 1),
            (('ИП','УП'), .8, 6, 1), (('ИП','УП'), 7, 11, 1.5),
            (('ИП','УП'), 12, 30, 2),
        ):
            rule(code, processes, lo, hi, table, gap,
                 edge_offset={'minimum_factor_exclusive': .5, 'maximum_factor': 1})


class Migration(migrations.Migration):
    dependencies = [('technology', '0004_extended_butt_rules')]
    operations = [
        migrations.AlterField(model_name='jointtemplate', name='shape', field=models.CharField(max_length=20, blank=True)),
        migrations.AddField(model_name='jointtemplate', name='preparation', field=models.CharField(max_length=160, blank=True)),
        migrations.AddField(model_name='jointtemplate', name='weld_character', field=models.CharField(max_length=100, blank=True)),
        migrations.AddField(model_name='jointtemplate', name='source_tables', field=models.JSONField(default=list, blank=True)),
        migrations.RunPython(load_catalog),
    ]
