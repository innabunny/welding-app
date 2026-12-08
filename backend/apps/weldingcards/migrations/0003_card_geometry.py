import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('weldingcards','0002_card_revisions'),('technology','0003_joint_geometry')]
    operations = [migrations.AddField(model_name='weldingcard',name='geometry',field=models.ForeignKey(
        'technology.JointGeometry', on_delete=django.db.models.deletion.PROTECT, null=True, blank=True,
        related_name='cards',verbose_name='Геометрия соединения'))]
