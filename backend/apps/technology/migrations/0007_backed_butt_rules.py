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
        for process, lo, hi, parameters in rows:
            Rule.objects.using(db).create(template=template, process=process,
                thickness_min=lo, thickness_max=hi, source_table=table, parameters=parameters)

    def prep(gap, a1=0, a2=0, c1=None, c2=None):
        return dict(gap=gap, angle_1=dim(a1,2,2) if a1 else dim(0), angle_2=dim(a2,2,2) if a2 else dim(0),
                    root_1=c1 or dim(0), root_2=c2 or dim(0))

    def backing(kind, width=None, thickness=None):
        p = dict(backing_gap=dim(0,0,.5), backing_width=width or {}, backing_thickness=thickness or {})
        if kind == 'removable':
            p.update(recess_width={}, recess_depth={})
        else:
            p['root_reinforcement'] = dim(0)
        return p

    # Table 6: removable backing, e is an upper bound, e1 has its own tolerance.
    rows = []
    for proc,lo,hi,b,bplus,e,e1,e1d,g,gm,gp,g1,g1m,g1p in [
        ('ИН',.5,.9,0,.1,6,2,1,0,.1,.1,0,0,.2),
        ('ИН',1,1.5,0,.2,7,4,2,0,.3,.2,0,0,.5),
        ('ИН',1.6,2.2,0,.3,8,4,2,0,.5,.2,0,0,1),
        ('ИН',2.5,4,0,.3,9,4,2,0,1,.3,0,0,1),
        ('ИНп',.8,1.4,0,.5,7,4,2,.5,.2,.5,0,0,.5),
        ('ИНп',1.5,2.2,0,1,8,4,2,.5,.2,.5,.5,.5,.5),
        ('ИНп',2.5,6,0,1,12,4,2,1,.5,.5,.5,.5,.5),
        ('ИП',.8,1.4,0,1,7,4,2,.5,.2,.5,0,0,.5),
        ('ИП',1.5,2.8,0,1.5,8,4,2,1,.5,1,0,0,.5),
        ('ИП',3,6,0,2,12,6,2,1.5,.5,1,.5,.5,.5),
        ('УП',.8,1.4,0,1.5,6,6,2,1,.5,1,1,.5,1),
        ('УП',1.5,2.8,0,1.5,7,6,2,1,.5,1,1,.5,1),
        ('УП',3,4,0,2,8,6,2,1.5,.5,1,1,.5,1),
        ('УП',4.5,6,2,2,9,6,2,1.5,.5,1,1.5,1,1),
        ('УП',7,8,2,2,12,6,2,2,1,1,1.5,1,1),
    ]:
        p = prep(dim(b,0,bplus))
        p.update(backing('removable'), weld_width={'maximum': e}, root_width=dim(e1,e1d,e1d),
                 reinforcement=dim(g,gm,gp), root_reinforcement=dim(g1,g1m,g1p))
        rows.append((proc,lo,hi,p))
    add('С4','I_removable',6,rows)

    # Tables 7 and 8: the backing or integral ledge has a specified minimum thickness.
    for code, shape, table, width_max in [('С5','I_backing',7,20),('С6','I_lock',8,15)]:
        rows = []
        for proc,lo,hi,b,bplus,e,g,gm,gp,delta in [
            ('ИН',.5,.9,0,.1,6,0,.1,.1,'s'),('ИН',1,1.5,0,.2,7,0,.2,.2,'s'),
            ('ИН',1.6,2.2,0,.3,8,0,.2,.2,'s'),('ИН',2.5,4,0,.3,10,0,.2,.2,'s'),
            ('ИНп',.8,1.5,0,.5,7,.5,.2,.5,'s'),('ИНп',1.6,2.2,0,1,8,.5,.2,.5,'s'),
            ('ИНп',2.5,6,0,1,12,1,.5,.5,3),('ИП',.8,1.4,0,1,7,.5,.2,.5,'s'),
            ('ИП',1.5,2.8,0,1.5,8,1,.5,1,'s'),('ИП',3,6,0,2,12,1.5,.5,1,3),
            ('УП',.8,1.4,0,1.5,6,1,.5,1,'s'),('УП',1.5,2.8,0,2,7,1,.5,1,'s'),
            ('УП',3,4,0,2,8,1.5,.5 if code=='С5' else 1,1,3),
            ('УП',4.5,6,2,2,9,1.5,.5 if code=='С5' else 1,1,3),('УП',7,8,2,2,12,2,1,1,3),
        ]:
            thickness = {'minimum_thickness_factor':1} if delta=='s' else {'minimum':delta}
            p = prep(dim(b,0,bplus))
            p.update(backing('lock' if code=='С6' else 'backing', {'minimum':5,'maximum':width_max}, thickness),
                     weld_width={'maximum':e}, reinforcement=dim(g,gm,gp))
            rows.append((proc,lo,hi,p))
        add(code,shape,table,rows)

    small = [(3,3.5),(3.8,4.5),(5,5.5),(6,6),(7,7),(8,8),(9,9),(10,10)]
    # Tables 11–13: one bevel, removable backing / permanent backing / lock.
    for code, shape, table, small_e, large_e, kind in [
        ('С9','bevel_removable',11,[6,7,8,10,14,16,18,20],[6,10,16,20,24,28,32,36,40,44,48,52,56],'removable'),
        ('С10','bevel_backing',12,[6,7,8,12,14,16,18,20],[6,10,16,20,24,30,34,38,42,46,50,54,58],'backing'),
        ('С11','bevel_lock',13,[7,8,9,12,14,16,18,20],[6,10,16,20,24,30,34,38,42,46],'lock'),
    ]:
        rows = []
        for (lo,hi),e in zip(small,small_e):
            p = prep(dim(0,0,3) if kind=='lock' else dim(1,1,1),0,50,c2=dim(0) if kind=='lock' else dim(1,1,1))
            p.update(backing(kind, {'minimum':8 if kind=='lock' else 10,'maximum':20 if kind=='lock' else 30} if kind!='removable' else None,
                             {'minimum':3} if kind!='removable' else None), weld_width=dim(e,2,2),
                     reinforcement=dim(1,1 if kind!='removable' or hi<=5.5 else 0,.5 if hi<=5.5 else 1))
            if kind=='removable':p.update(root_width=dim(4,2,2),root_reinforcement=dim(1 if hi<=5.5 else 1.5,1,1))
            rows.extend((proc,lo,hi,p) for proc in ('ИНп','ИП'))
        thick = [(3,4.5),(5,7)] if kind=='removable' else [(3,4),(4.5,7)]
        thick += [(8,11),(12,14),(16,18),(20,22),(24,26),(28,30),(32,34),(36,40),(42,45),(48,53),(56,60)]
        for (lo,hi),e in zip(thick,large_e):
            gap = dim(2,2,2 if kind=='lock' or (kind=='backing' and lo>=42) else 1)
            if hi<=11:gap = dim(2,2,2) if kind=='lock' else dim(1,1,1)
            c = dim(0) if kind=='lock' else dim(1,1,1) if hi<=11 else dim(2,2,1)
            p = prep(gap,0,40,c2=c)
            d = 2 if hi<=11 else 3 if hi<=(22 if kind=='removable' else 18) else 4 if hi<=40 else 5
            g = 1 if hi<=11 else 2.5 if kind=='backing' and lo>=42 else 2
            p.update(backing(kind, {'minimum':8 if kind=='lock' else 10,'maximum':20 if kind=='lock' else 30} if kind!='removable' else None,
                             {'minimum':3} if kind!='removable' else None),weld_width=dim(e,d,d),
                     reinforcement=dim(g,0 if kind=='removable' and hi<=11 else min(g,2),1.5 if g==2.5 else 1))
            if kind=='removable':p.update(root_width=dim(4 if hi<=11 else 6 if hi<=18 else 8,2,2),root_reinforcement=dim(1.5 if hi<=11 else 2,1,1))
            rows.append(('УП',lo,hi,p))
        add(code,shape,table,rows)

    # Tables 20–22: preparation of both edges, including an integral lock.
    for code,shape,table,kind in [('С18','V_removable',20,'removable'),('С19','V_backing',21,'backing'),('С20','V_lock',22,'lock')]:
        rows=[]
        if kind=='removable':
            small_rows=[(3,3.5,6),(3.8,4.5,7),(5,5.5,8),(6,6,10),(7,8,12),(9,10,14)]
        elif kind=='backing':
            small_rows=[(3,3.5,6),(3.8,4,7),(5,5.5,9),(6,6,10),(7,7,11),(8,8,12),(9,9,14),(10,10,16)]
        else:
            small_rows=[(3,3.5,5),(3.8,4.5,6),(5,5.5,8),(6,6,9),(7,7,10),(8,8,11),(9,9,12),(10,10,14)]
        for lo,hi,e in small_rows:
            c=dim(1,1,1)
            p=prep(dim(1,1,1),30,30,c,dim(0) if kind=='lock' else c)
            p.update(backing(kind,{'minimum':5 if kind=='lock' else 10,'maximum':20 if kind=='lock' else 30} if kind!='removable' else None,
                             {'minimum':3} if kind!='removable' else None),weld_width=dim(e,2,2),reinforcement=dim(1,1,.5 if hi<=4.5 else 1))
            if kind=='removable':p.update(root_width=dim(4,2,2),root_reinforcement=dim(1,1,1))
            rows.extend((proc,lo,hi,p) for proc in ('ИНп','ИП'))
        ranges=[(3,4),(4.5,7),(8,11),(12,14),(16,18),(20,22),(24,26),(28,30),(32,36),(38,42),(45,48),(50,53),(56,60)]
        widths=[8,10,12,15,18,22,26,30,34,38,42,46,52] if kind=='removable' else [8,10,12,16,20,26,30,34,38,44,48,52,56] if kind=='backing' else [8,10,12,16,20,26,30,34,38,42,46,50,54]
        for (lo,hi),e in zip(ranges,widths):
            c=dim(1,1,1) if hi<=11 else dim(2,2,1)
            b=dim(1,1,1) if hi<=11 else dim(2,2,2 if kind!='removable' and lo>=38 else 1)
            p=prep(b,20,20,c,dim(0) if kind=='lock' else c)
            d=2 if hi<=11 else 3 if hi<=18 else 4 if kind=='lock' or hi<=42 else 5
            p.update(backing(kind,{'minimum':5 if kind=='lock' else 10,'maximum':20 if kind=='lock' else 30} if kind!='removable' else None,
                             {'minimum':3} if kind!='removable' else None),weld_width=dim(e,d,d),reinforcement=dim(1 if hi<=11 else 2,1 if hi<=11 else 2,1))
            if kind=='removable':p.update(root_width=dim(4 if hi<=11 else 6 if hi<=18 else 8,2,2),root_reinforcement=dim(1,1,1))
            rows.append(('УП',lo,hi,p))
        add(code,shape,table,rows)


class Migration(migrations.Migration):
    dependencies = [('technology', '0006_complex_butt_profiles')]
    operations = [migrations.RunPython(load_rules)]
