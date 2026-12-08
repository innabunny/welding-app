from django.db import migrations, models


def load_rules(apps, schema_editor):
    Template = apps.get_model('technology', 'JointTemplate')
    Rule = apps.get_model('technology', 'JointTemplateRule')
    db = schema_editor.connection.alias

    def dim(n, minus=0, plus=0):
        return {'nominal': n, 'minimum': n-minus, 'maximum': n+plus}

    def add(code, shape, table, processes, lo, hi, p, *, override=False):
        template = Template.objects.using(db).get(standard='ГОСТ 14771-76', designation=code, revision=1)
        if not override and template.shape != shape:
            template.shape = shape
            template.save(using=db, update_fields=['shape'])
        for process in processes:
            Rule.objects.using(db).create(template=template, process=process, thickness_min=lo,
                thickness_max=hi, source_table=table, shape_override=shape if override else '', parameters=p)

    def zeroes():
        return dict(angle_1=dim(0), angle_2=dim(0), root_1=dim(0), root_2=dim(0), root_reinforcement={})

    # Tables 2, 4 and 30. Heights i/l are reference dimensions, not prescribed tolerances.
    for code, shape, table in [('С1','flange_both',2),('С3','flange_one',4),('У1','corner_flange',30)]:
        rows = [(('ИН','ИНп') if code=='У1' else ('ИН',), .5,.9,.2,1.5,1.5),
                (('ИН','ИНп') if code=='У1' else ('ИН',), 1,1.4,.3,1.5,1.5),
                (('ИН','ИНп') if code=='У1' else ('ИН',), 1.5,3 if code=='У1' else 2,.5,1,2),
                (('ИП','УП'), .5,1.4,.5,1.5,2.5), (('ИП','УП'),1.5,4,1,1,3)]
        for procs,lo,hi,b,f,c in rows:
            p = {**zeroes(),'gap':dim(0,0,b),'reinforcement':{},
                 'radius_2':{'minimum_factor_s2':1,'maximum_factor_s2':2,'suggested_factor_s2':1},
                 'flange_height_2':{'referenceMinimum_factor_s2':1,'referenceMaximum_factor_s2':3,'suggested_factor_s2':1}}
            if code=='С1':
                p['weld_width']={'maximum_factor_sum':f,'maximum_constant':c}
                p['radius_1']=dict(p['radius_2']);p['flange_height_1']=dict(p['flange_height_2'])
            elif code=='С3':
                p['weld_width']={'maximum_factor_s2':2*f,'maximum_constant':c}
            else:
                p['weld_width']={'maximum_factor_s2':2,'maximum_constant':3}
            add(code,shape,table,procs,lo,hi,p)

    # Tables 3 and 31. Bend dimensions are not fixed by these tables.
    for procs,lo,hi,f,c,g in [(('ИНп',),.8,1.9,3,2,1),(('ИНп',),2,4,2,2,1.5),
          (('ИП','УП'),1,1.9,3,2,1),(('ИП','УП'),2,6,2,3,1),(('ИП','УП'),7,9,2,3,2),(('ИП','УП'),10,12,2,4,3)]:
        p={**zeroes(),'gap':dim(0,0,2),'reinforcement':dim(0,0,g),'weld_width':{'maximum_factor_s1':f,'maximum_constant':c},
           'radius_1':{},'radius_2':{},'flange_height_1':{},'flange_height_2':{}}
        add('С28','flange_down',3,procs,lo,hi,p)
    for procs,lo,hi,e,d,g in [(('ИНп',),.8,1.5,2,3,1),(('ИНп',),1.6,4,4,3,1),
          (('ИП','УП'),1,1.5,2,3,1),(('ИП','УП'),1.6,4.5,4,3,1),(('ИП','УП'),5,9,8,5,2),(('ИП','УП'),10,12,12,5,2)]:
        p={**zeroes(),'gap':dim(0,0,2),'reinforcement':dim(0,0,g),'weld_width':dim(e,0,d),'radius_2':{},'flange_height_2':{}}
        add('У2','corner_flange_down',31,procs,lo,hi,p)

    # Table 24: radiused shoulders on both bevels; r=1–3, not a prescribed nominal.
    for lo,hi,b,c,e,g,d,g1 in [(4,5.5,.2,2,7,1,.5,1),(6,7,.5,3,8,1,1,2),(8,9,.5,3,10,1,1,2),
                              (10,12,1,3.5,12,2,1,2),(14,16,1,3.5,16,2,1,2),(18,20,1,3.5,18,2,1,2)]:
        radius={'minimum':1,'maximum':3,'suggested':1}
        p=dict(gap=dim(0,0,b),angle_1=dim(20,2,2),angle_2=dim(20,2,2),root_1=dim(c,.5,.5),root_2=dim(c,.5,.5),
               radius_1=radius,radius_2=radius,shoulder_1=dim(1.5,0,.3),shoulder_2=dim(1.5,0,.3),weld_width=dim(e,2,2),
               reinforcement=dim(g,g,d),root_reinforcement=dim(0,0,g1),root_width=dim(5,2,2))
        add('С22','stepped_v',24,('ИНп','ИП'),lo,hi,p)

    # Tables 33/34: n <= 0.5s, distinct from tables 32/35.
    for code,shape,table in [('У4','corner_offset_small',33),('У5','corner_offset_small2',34)]:
        for lo,hi,e,d,g in [(.8,1.4,3,1,1),(1.5,2,5,1,1),(2.2,3.2,7,2,1.5),(3.5,4,8,2,1.5)]:
            if code=='У5' and lo==1.5:d=2
            p={**zeroes(),'gap':dim(0,0,.5),'edge_offset':{'minimum':0,'maximum_factor_s2':.5,'nominal':0},'weld_width':dim(e,d,d),'reinforcement':dim(0,0,g)}
            if code=='У5':p.update(leg_1={},leg_2={})
            add(code,shape,table,('ИНп',),lo,hi,p,override=True)
        rows=[(.8,1.4,4,1,1),(1.5,2.8,6,1,1),(3,5,8,2,1.5),(5.5,8,12,2,2)]
        if code=='У5':rows.append((9,12,15,3,2))
        for lo,hi,e,d,g in rows:
            if code=='У5' and lo==5.5:d=3;g=1.5
            p={**zeroes(),'gap':dim(0,0,1),'edge_offset':{'minimum':0,'maximum_factor_s2':.5,'nominal':0},'weld_width':dim(e,d,d),
               'reinforcement':dim(1,0,g) if code=='У4' else dim(0,0,g)}
            if code=='У5':p.update(leg_1={},leg_2={})
            add(code,shape,table,('ИП','УП'),lo,hi,p,override=True)


class Migration(migrations.Migration):
    dependencies = [('technology','0008_perpendicular_bevel_rules')]
    operations = [
        migrations.AddField(model_name='jointtemplaterule',name='shape_override',field=models.CharField(max_length=20,blank=True,default='')),
        migrations.RemoveConstraint(model_name='jointtemplaterule',name='joint_rule_range_unique'),
        migrations.AddConstraint(model_name='jointtemplaterule',constraint=models.UniqueConstraint(fields=('template','process','thickness_min','thickness_max','source_table'),name='joint_rule_range_unique')),
        migrations.RunPython(load_rules),
    ]
