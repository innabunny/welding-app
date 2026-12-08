from django.db import migrations


def load_rules(apps, schema_editor):
    Template = apps.get_model('technology', 'JointTemplate')
    Rule = apps.get_model('technology', 'JointTemplateRule')
    db = schema_editor.connection.alias

    def dim(n, minus=0, plus=0):
        return {'nominal': n, 'minimum': n-minus, 'maximum': n+plus}

    def add(code, shape, table, processes, rows):
        template = Template.objects.using(db).get(standard='ГОСТ 14771-76', designation=code, revision=1)
        template.shape = shape
        template.save(using=db, update_fields=['shape'])
        for lo, hi, parameters in rows:
            for process in processes:
                Rule.objects.using(db).create(template=template, process=process,
                    thickness_min=lo, thickness_max=hi, source_table=table, parameters=parameters)

    def base(a1, a2, e, tolerance, cap, cap_minus, cap_plus=1):
        return dict(gap=dim(2,2,1), angle_1=dim(a1,2,2) if a1 else dim(0), angle_2=dim(a2,2,2),
                    root_1=dim(2,1,1) if a1 else dim(0), root_2=dim(2,1,1), weld_width=dim(e,tolerance,tolerance),
                    reinforcement=dim(cap,cap_minus,cap_plus), root_reinforcement=dim(cap,cap_minus,cap_plus))

    # Table 16: h is measured from the lower surface, including the root face.
    rows = []
    for lo,hi,e,d in [(18,20,14,3),(22,24,16,3),(26,30,18,3),(32,36,21,3),(38,42,23,3),
                      (45,48,25,4),(50,53,27,4),(56,60,29,4),(63,70,33,5),(75,80,37,5),(85,90,41,5),(95,100,45,5)]:
        p = base(0,20,e,d,2,2)
        p.update(inner_angle_1=dim(0), inner_angle_2=dim(40,2,2), step_height=dim(10 if hi<=30 else 12,0,1),
                 root_width=dim(10 if hi<=53 else 12,2,2), root_reinforcement=dim(2,1,1))
        rows.append((lo,hi,p))
    add('С14','broken_bevel',16,('ИП','УП'),rows)

    # Table 18: double curved preparation of one edge.
    rows = []
    for lo,hi,e,d in [(30,34,16,3),(36,40,17,3),(42,45,18,3),(48,53,20,3),(56,60,22,3),
                      (63,70,24,3),(75,80,26,3),(85,90,28,3),(95,100,30,4),(105,110,32,4),(120,120,34,5)]:
        p = base(0,20,e,d,2 if hi<=110 else 3,2)
        p.update(radius_1=dim(0), radius_2=dim(8 if hi<=60 else 10,0,1))
        rows.append((lo,hi,p))
    add('С16','J_double',18,('ИП','УП'),rows)

    # Table 26: broken bevels of both edges; h=12±1 includes root faces.
    rows = []
    for lo,hi,e,d in [(24,28,22,5),(30,34,25,5),(36,40,28,6),(42,45,30,6),(48,50,33,6),
                      (53,56,35,6),(60,63,38,6),(65,70,40,7),(75,80,43,7),(85,90,48,8),(95,100,53,8)]:
        g = 2 if hi<=70 else 3
        p = base(12,12,e,d,g,g)
        p.update(inner_angle_1=dim(30,2,2),inner_angle_2=dim(30,2,2),step_height=dim(12,1,1),
                 root_width=dim(10 if hi<=50 else 12,2,2), root_reinforcement=dim(g,1,1))
        rows.append((lo,hi,p))
    add('С24','broken_v',26,('ИП','УП'),rows)

    # Table 28: radius 6 +1 mm for each of the four curved bevels.
    rows = []
    for lo,hi,e,d in [(26,30,20,3),(32,36,22,3),(38,42,23,4),(45,48,24,4),(50,53,25,4),(56,60,26,4),
                      (63,70,30,5),(75,80,32,5),(85,90,34,6),(95,100,36,6),(105,110,38,7),(120,120,40,7)]:
        p = base(12,12,e,d,2 if hi<=60 else 3,2)
        p.update(radius_1=dim(6,0,1),radius_2=dim(6,0,1))
        rows.append((lo,hi,p))
    add('С26','U_double',28,('ИП','УП'),rows)

    # Table 29: h1 is measured from each outer face, not from the central root face.
    rows = []
    for lo,hi,e,d in [(26,30,17,4),(32,36,19,4),(38,42,20,4),(45,48,21,4),(50,53,22,5),(56,60,24,5),
                      (63,70,26,6),(75,80,28,6),(85,90,30,6),(95,100,34,6),(105,110,37,7),(120,120,40,7)]:
        g = 2 if hi<=60 else 3
        p = base(12,12,e,d,g,g)
        p.update(inner_angle_1=dim(30,2,2),inner_angle_2=dim(30,2,2),step_depth=dim(10 if hi<=90 else 12,0,1))
        rows.append((lo,hi,p))
    add('С27','broken_x',29,('УП',),rows)


class Migration(migrations.Migration):
    dependencies = [('technology', '0005_joint_catalog')]
    operations = [migrations.RunPython(load_rules)]
