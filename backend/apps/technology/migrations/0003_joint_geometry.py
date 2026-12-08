import django.db.models.deletion as deletion
from django.db import migrations, models


def load_rules(apps, schema_editor):
    Template = apps.get_model('technology', 'JointTemplate')
    Rule = apps.get_model('technology', 'JointTemplateRule')
    def template(code, shape):
        return Template.objects.create(standard='ГОСТ 14771-76', designation=code, revision=1,
            joint_type='butt', shape=shape, source_edition='2007, изменения 1–3')
    def dim(nominal, low, high):
        return dict(nominal=nominal, minimum=low, maximum=high)
    def rule(t, process, lo, hi, table, gap, root, angle, width, cap, root_cap):
        Rule.objects.create(template=t, process=process, thickness_min=lo, thickness_max=hi,
            source_table=table, parameters={'gap':gap, 'root_1':root, 'root_2':root,
            'angle_1':angle, 'angle_2':angle, 'weld_width':width, 'reinforcement':cap,
            'root_reinforcement':root_cap})
    t = template('С2', 'I')
    zero = dim(0,0,0)
    for lo,hi,b,e,g,g1 in [(.5,.9,.1,6,.1,.1),(1,1.4,.2,7,.3,.5),
                            (1.5,1.9,.2,7,.5,.5),(2,2.8,.3,8,.5,1),(3,4,.3,9,1,1)]:
        rule(t,'ИН',lo,hi,5,dim(0,0,b),zero,zero,{'maximum':e},dim(0,-g,g),dim(0,0,g1))
    for process in ('ИНп','ИП','УП'):
        for lo,hi,b,e,g,g1min,g1max in [(.8,1.2,1,7,1,.5,2),(1.4,2,1,7,1,.5,2),
                                        (2.2,4,1.5,8,1.5,.5,2.5),(4.5,6,2,12,1.5,.5,2.5)]:
            rule(t,process,lo,hi,5,dim(0,0,b),zero,zero,{'maximum':e},dim(g,g-.5,g+.5),dim(g,g1min,g1max))
    t = template('С17', 'V')
    for process in ('ИНп','ИП'):
        for lo,hi,e,a in [(3,4,6,30),(4.5,5.5,7,30),(6,6,8,30),(7,7,10,30),(8,8,12,20),(9,10,14,20)]:
            rule(t,process,lo,hi,19,dim(1,0,2),dim(1,0,2),dim(a,a-2,a+2),dim(e,e-2,e+2),dim(1,0,2),dim(1,0,2))
    for lo,hi,e in [(3,4.5,6),(5,7,8),(8,10,10)]:
        rule(t,'УП',lo,hi,19,dim(1,0,2),dim(1,0,2),dim(20,18,22),dim(e,e-2,e+2),dim(1,0,2),dim(1,0,2))
    for lo,hi,e,d in [(11,14,13,3),(16,18,16,3),(20,22,20,4),(24,26,24,4),(28,30,28,4),
                      (32,34,32,4),(36,40,36,4),(42,45,40,5),(48,53,44,5),(56,60,50,5)]:
        rule(t,'УП',lo,hi,19,dim(2,0,3),dim(2,0,3),dim(20,18,22),dim(e,e-d,e+d),dim(1,0,2) if hi<=18 else dim(2,0,3),dim(1,0,2))


class Migration(migrations.Migration):
    dependencies = [('technology','0002_remove_part_drawing_no')]
    operations = [
        migrations.CreateModel(name='JointTemplate', fields=[
            ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('standard',models.CharField(blank=True,max_length=100)), ('designation',models.CharField(max_length=40)),
            ('revision',models.PositiveIntegerField(default=1)), ('joint_type',models.CharField(max_length=50)),
            ('shape',models.CharField(max_length=20)), ('source_edition',models.CharField(blank=True,max_length=100)),
        ], options={'constraints':[models.UniqueConstraint(fields=('standard','designation','revision'),name='joint_template_revision_unique')]}),
        migrations.CreateModel(name='JointTemplateRule',fields=[
            ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('process',models.CharField(choices=[(x,x) for x in ('ИН','ИНп','ИП','УП')],max_length=4)),
            ('thickness_min',models.DecimalField(decimal_places=2,max_digits=7)),('thickness_max',models.DecimalField(decimal_places=2,max_digits=7)),
            ('source_table',models.PositiveSmallIntegerField()),('parameters',models.JSONField()),
            ('template',models.ForeignKey(on_delete=deletion.PROTECT,related_name='rules',to='technology.jointtemplate')),
        ],options={'constraints':[
            models.CheckConstraint(condition=models.Q(thickness_min__gt=0,thickness_max__gte=models.F('thickness_min')),name='joint_rule_valid_thickness'),
            models.UniqueConstraint(fields=('template','process','thickness_min','thickness_max'),name='joint_rule_range_unique')]}),
        migrations.CreateModel(name='JointGeometry',fields=[
            ('id',models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name='ID')),
            ('variant',models.CharField(default='Основной',max_length=80)),('revision',models.PositiveIntegerField()),
            ('shape',models.CharField(max_length=20)),('context',models.JSONField()),('parameters',models.JSONField()),
            ('section',models.JSONField()),('svg',models.TextField()),('created_at',models.DateTimeField(auto_now_add=True)),
            ('rule',models.ForeignKey(blank=True,null=True,on_delete=deletion.PROTECT,to='technology.jointtemplaterule')),
            ('seam',models.ForeignKey(on_delete=deletion.PROTECT,related_name='geometries',to='technology.seamspec')),
        ],options={'ordering':['variant','-revision'],'constraints':[models.UniqueConstraint(fields=('seam','variant','revision'),name='joint_geometry_revision_unique')]}),
        migrations.RunPython(load_rules,migrations.RunPython.noop),
    ]
