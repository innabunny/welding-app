import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("welding", "0011_session_pause_annotation")]
    operations = [
        migrations.CreateModel(
            name="SourcePowerPeriod",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("node_id", models.CharField(max_length=64)),
                ("started_at", models.DateTimeField()),
                ("last_observed_at", models.DateTimeField()),
                ("start_observed", models.BooleanField(default=False)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("end_reason", models.CharField(blank=True, choices=[("off", "Выключение источника"), ("unknown", "Состояние источника неизвестно"), ("gap", "Пропадание данных"), ("restart", "Перезапуск приёмника"), ("stopped", "Остановка опроса")], max_length=16)),
                ("equipment", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="source_power_periods", to="equipment.equipment")),
            ],
            options={
                "verbose_name": "Период работы источника",
                "verbose_name_plural": "Периоды работы источников",
                "ordering": ["-started_at", "-id"],
                "indexes": [models.Index(fields=["equipment", "started_at"], name="source_period_equipment_idx")],
                "constraints": [
                    models.UniqueConstraint(fields=["node_id"], condition=models.Q(finished_at__isnull=True), name="one_open_source_period_per_node"),
                    models.CheckConstraint(condition=models.Q(last_observed_at__gte=models.F("started_at")), name="source_period_observed_order"),
                    models.CheckConstraint(condition=models.Q(finished_at__isnull=True, end_reason="") | models.Q(finished_at__isnull=False, finished_at__gte=models.F("last_observed_at"), end_reason__in=["off", "unknown", "gap", "restart", "stopped"]), name="source_period_end_valid"),
                ],
            },
        ),
        migrations.CreateModel(
            name="SourceAuthorizationEvent",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("at", models.DateTimeField()),
                ("allowed", models.BooleanField(null=True)),
                ("period", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="authorization_events", to="welding.sourcepowerperiod")),
            ],
            options={"ordering": ["at", "id"], "constraints": [models.UniqueConstraint(fields=["period", "at"], name="unique_source_authorization_at")]},
        ),
    ]
