from django.db import migrations


def load_rules(apps, schema_editor):
    Template = apps.get_model('technology', 'JointTemplate')
    Rule = apps.get_model('technology', 'JointTemplateRule')
    db = schema_editor.connection.alias

    def template(code, shape):
        return Template.objects.using(db).create(standard='ГОСТ 14771-76', designation=code,
            revision=1, joint_type='butt', shape=shape, source_edition='2007, изменения 1–3')

    def dim(n, minus=0, plus=0):
        return {'nominal': n, 'minimum': n-minus, 'maximum': n+plus}

    def rule(t, processes, lo, hi, table, parameters):
        for process in processes:
            Rule.objects.using(db).create(template=t, process=process, thickness_min=lo,
                thickness_max=hi, source_table=table, parameters=parameters)

    # Tables 17 and 27: the centered land and both faces use the same nominal e and g.
    for code, shape, table, tig_rows, mig_rows in (
        ('С15', 'K', 17,
         [(6,9,7),(10,12,9),(14,16,13),(18,20,17)],
         [(8,11,8,2),(12,14,10,2),(16,20,12,2),(22,26,16,2),(28,32,18,2),
          (34,38,22,2),(40,44,26,2),(46,50,30,2),(52,56,34,3),(58,62,38,3),
          (64,70,42,3),(72,80,46,4),(82,90,50,4),(92,100,54,5)]),
        ('С25', 'X', 27,
         [(6,9,7),(10,12,9),(14,16,12),(18,20,15)],
         [(6,9,6,2),(10,12,8,2),(14,16,10,2),(18,20,12,2),(22,28,15,2),
          (30,36,18,3),(38,45,20,3),(48,53,24,4),(56,60,28,4),(63,70,32,4),
          (75,80,36,4),(85,90,40,5),(95,100,44,5),(105,110,48,6),(120,120,52,6)]),
    ):
        t = template(code, shape)
        rows = [(('ИНп',), lo, hi, e, 2, 50 if shape == 'K' else 30) for lo,hi,e in tig_rows]
        rows += [(('ИП','УП'), lo, hi, e, d, 40 if shape == 'K' else 20) for lo,hi,e,d in mig_rows]
        for processes, lo, hi, e, d, angle in rows:
            small = hi <= 20
            land = dim(1,1,1) if small else dim(2,2,1)
            cap = dim(1,1,1) if small else dim(2,2,1)
            rule(t, processes, lo, hi, table, {'gap': land,
                'angle_1': dim(angle,2,2) if shape == 'X' else dim(0), 'angle_2': dim(angle,2,2),
                'root_1': land if shape == 'X' else dim(0), 'root_2': land,
                'weld_width': dim(e,d,d), 'reinforcement': cap, 'root_reinforcement': cap})

    # Table 15: single curved edge; Table 25: two curved edges. e1 is explicit.
    t = template('С13', 'J')
    for lo,hi,e,d in [(18,20,17,2),(22,24,18,2),(26,28,20,3),(30,34,22,3),
                      (36,40,24,3),(42,45,26,4),(48,53,28,4),(56,60,30,4),
                      (63,65,34,5),(70,75,38,5),(80,85,42,5),(90,95,44,6),(100,100,46,6)]:
        r = 8 if hi <= 60 else 10
        g = 2 if hi <= 60 else 3
        rule(t, ('ИП','УП'), lo, hi, 15, {'gap': dim(2,2,1), 'angle_1': dim(0), 'angle_2': dim(20,2,2),
            'root_1': dim(0), 'root_2': dim(2,1,1), 'radius_1': dim(0), 'radius_2': dim(r,0,1),
            'weld_width': dim(e,d,d), 'root_width': dim(10 if hi <= 60 else 12,2,2),
            'reinforcement': dim(g,g,1), 'root_reinforcement': dim(2 if hi <= 24 else 3,1,1)})
    t = template('С23', 'U')
    for lo,hi,e,d in [(24,28,28,4),(30,34,30,4),(36,40,32,4),(42,45,34,5),
                      (48,50,36,5),(53,56,38,5),(60,63,40,6),(65,70,43,6),
                      (75,80,48,7),(85,90,52,7),(95,100,58,8)]:
        g = 2 if hi <= 70 else 3
        rule(t, ('ИП','УП'), lo, hi, 25, {'gap': dim(2,2,1), 'angle_1': dim(12,2,2), 'angle_2': dim(12,2,2),
            'root_1': dim(2,1,1), 'root_2': dim(2,1,1), 'radius_1': dim(8,1,1), 'radius_2': dim(8,1,1),
            'weld_width': dim(e,d,d), 'root_width': dim(10 if hi <= 50 else 12,2,2),
            'reinforcement': dim(g,g,1), 'root_reinforcement': dim(g,1,1)})


class Migration(migrations.Migration):
    dependencies = [('technology', '0003_joint_geometry')]
    operations = [migrations.RunPython(load_rules)]
