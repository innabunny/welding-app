from django.db import migrations


def load_rules(apps, schema_editor):
    Template = apps.get_model('technology', 'JointTemplate')
    Rule = apps.get_model('technology', 'JointTemplateRule')
    db = schema_editor.connection.alias

    def dim(n, minus=0, plus=0):
        return {'nominal': n, 'minimum': n-minus, 'maximum': n+plus}

    def add(code, shape, table, rows):
        template = Template.objects.using(db).get(standard='ГОСТ 14771-76', designation=code, revision=1)
        template.shape = shape
        template.save(using=db, update_fields=['shape'])
        for process,lo,hi,p in rows:
            Rule.objects.using(db).create(template=template,process=process,thickness_min=lo,
                thickness_max=hi,source_table=table,parameters=p)

    def dimensions(b,c,a,e,d,g,*,both=False,reverse=False):
        p = dict(gap=b,angle_1=dim(a,2,2) if both else dim(0),angle_2=dim(a,2,2),
                 root_1=c if both else dim(0),root_2=c,weld_width=dim(e,d,d),reinforcement=g,root_reinforcement={})
        if reverse:p.update(leg_1={},leg_2={})
        return p

    # Tables 36 and 37. The horizontal member is s; the vertical member s1 >= .5s.
    for code,shape,table in [('У6','corner_bevel',36),('У7','corner_bevel_double',37)]:
        rows=[]
        for lo,hi,e in [(3,3.5,6),(3.8,4.5,7),(5,5.5,8),(6,6,10),(7,7,14),
                        (8,8,16 if code=='У6' else 18),(9,9,18),(10,10,20)]:
            p=dimensions(dim(1,1,1),dim(1,1,1),50,e,2,dim(1,1,.5 if hi<=4.5 else 1),reverse=code=='У7')
            rows.extend((process,lo,hi,p) for process in ('ИНп','ИП'))
        ranges=[(3,4,6),(4.5,7,8),(8,11,14),(12,14,18),(16,18,22),(20,22,26),(24,26,30),(28,30,34),
                (32,35 if code=='У6' else 34,38),(38 if code=='У6' else 36,42 if code=='У6' else 40,42),
                (45 if code=='У6' else 42,48 if code=='У6' else 45,46),(50 if code=='У6' else 48,53,50),(56,60,54)]
        for lo,hi,e in ranges:
            c=dim(1,1,1) if hi<=11 else dim(2,2,1)
            p=dimensions(c,c,40,e,2 if hi<=11 else 3 if hi<=(22 if code=='У6' else 18) else 4 if hi<=(42 if code=='У6' else 40) else 5,
                         dim(1,1,1) if hi<=14 else dim(2,2,1),reverse=code=='У7')
            rows.append(('УП',lo,hi,p))
        add(code,shape,table,rows)

    # Table 38. Both faces of the horizontal plate are bevelled; reverse width is e1.
    rows=[]
    for procs,lo,hi,e,e1,d,d1,a,g in [
        (('ИНп','ИП'),6,9,7,5,2,1,50,1),(('ИНп','ИП'),10,12,9,7,2,1,50,1),
        (('ИНп','ИП'),14,16,13,11,2,2,50,1),(('ИНп','ИП'),18,20,17,15,2,2,50,1),
        *[(('УП',),lo,hi,e,e-2,d,d,40,1 if hi<=28 else 2) for lo,hi,e,d in
          [(6,10,8,2),(11,16,10,2),(18,22,13,2),(24,28,16,2),(30,34,19,2),(36,40,22,2),
           (42,45,26,2),(48,53,30,2),(56,63,38,3),(65,70,42,3),(75,80,46,4),(85,90,50,4),(95,100,54,5)]]
    ]:
        cap=dim(g,g,1)
        p=dimensions(dim(1,1,1),dim(2,2,1),a,e,d,cap)
        p.update(root_width=dim(e1,d1,d1),root_reinforcement=cap)
        rows.extend((proc,lo,hi,p) for proc in procs)
    add('У8','corner_k',38,rows)

    # Tables 39 and 40. Two bevels; k1 for the reverse fillet is a design dimension.
    for code,shape,table in [('У9','corner_v',39),('У10','corner_v_double',40)]:
        rows=[]
        for lo,hi,e in [(3,4.5,8 if code=='У9' else 7),(5,8,12),(9,12,16),(14,16,20 if code=='У9' else 22),(18,20,24 if code=='У9' else 28)]:
            p=dimensions(dim(1,1,1),dim(1,1,1),30,e,2,dim(1,1,1),both=True,reverse=code=='У10')
            rows.extend((proc,lo,hi,p) for proc in ('ИНп','ИП'))
        for lo,hi,e,d in [(3,4.5,6,2),(5,8,10,2),(9,12,13,2),(14,16,16,2),(18,20,20 if code=='У9' else 19,2),
                           (22,24,24 if code=='У9' else 22,3),(26,30,28 if code=='У9' else 26,3),(32,36,32,3),
                           (38,42,36,4),(44 if code=='У9' else 45,48,40,4),(50,53,44,5),(56,60,50 if code=='У9' else 48,5)]:
            c=dim(1,1,1) if hi<=8 else dim(2,2,1)
            p=dimensions(c,c,20,e,d,dim(1,1,1) if hi<=20 else dim(2,2,1),both=True,reverse=code=='У10')
            rows.append(('УП',lo,hi,p))
        add(code,shape,table,rows)

    # Tables 42 and 43. The angle is measured from the horizontal base.
    for code,shape,table in [('Т6','tee_bevel',42),('Т7','tee_bevel_double',43)]:
        rows=[]
        g={'minimum_factor_s2':.15,'maximum_factor_s2':.5}
        for lo,hi,e in [(3,4,7),(4.5,6,10),(7,10,16)]:
            rows.append(('ИНп',lo,hi,dimensions(dim(0,0,1),dim(1,1,1),55,e,2,g,reverse=code=='Т7')))
        for lo,hi,e,d in [(3,4,6,2),(4.5,6,8,2),(7,10,12,2),(11,14,16,3),(16,18,20,3),(20,22,24,4),
                           (24,26,28,4),(28,30,32,4),(32,34,36,4),(36,40,40 if code=='Т6' else 42,4),
                           (42,45,44 if code=='Т6' else 46,5),(48,53,48 if code=='Т6' else 50,5),(56,60,52 if code=='Т6' else 54,5)]:
            p=dimensions(dim(0,0,1 if hi<=10 else 2 if hi<=30 else 3),dim(1,1,1) if hi<=10 else dim(2,2,1),45,e,d,g,reverse=code=='Т7')
            rows.extend((proc,lo,hi,p) for proc in ('ИП','УП'))
        add(code,shape,table,rows)

    # Table 44. Symmetric bevels of the vertical member; g is a range proportional to s.
    rows=[]
    g={'minimum_factor_s2':.08,'maximum_factor_s2':.25}
    for lo,hi,e in [(6,9,7),(10,12,9),(14,16,12),(18,20,16)]:
        rows.append(('ИНп',lo,hi,dimensions(dim(1,1,1),dim(1,1,1),55,e,2,g)))
    for lo,hi,e,d in [(6,9,8,2),(10,12,10,2),(14,18,12,3),(20,24,14,3),(26,30,16,4),(32,36,20,4),(38,42,24,4),
                       (45,48,28,5),(50,53,32,5),(56,60,36,5),(63,65,40,5),(70,75,44,5),(80,80,48,5)]:
        c=dim(1,1,1) if hi<=9 else dim(2,2,1)
        p=dimensions(c,c,45,e,d,g)
        rows.extend((proc,lo,hi,p) for proc in ('ИП','УП'))
    add('Т8','tee_k',44,rows)

    # Table 45. Root face is one third of the vertical plate thickness; not full penetration.
    rows=[]
    for lo,hi,e,d in [(12,16,10,2),(18,22,12,2),(24,28,14,2),(30,34,16,2),(36,40,18,2),(42,45,20,2),
                       (48,53,22,2),(56,60,24,2),(63,65,26,3),(70,75,30,3),(80,85,34,3),(90,95,38,4),(100,100,40,4)]:
        p=dimensions(dim(0,0,2 if hi<=34 else 3),{'nominal_factor_s2':1/3,'minimum_factor_s2':1/3,'maximum_factor_s2':1/3},
                     45,e,d,{'minimum_factor_s2':.05,'maximum_factor_s2':.15})
        p['angle_2']=dim(45,5,5)
        rows.extend((proc,lo,hi,p) for proc in ('ИП','УП'))
    add('Т9','tee_k_partial',45,rows)


class Migration(migrations.Migration):
    dependencies = [('technology', '0007_backed_butt_rules')]
    operations = [migrations.RunPython(load_rules)]
