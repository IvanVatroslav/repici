from django.db import migrations, models
from django.db.models.functions import Coalesce


def date_reports_hidden_now(apps, schema_editor):
    # A report hidden before this field existed was hidden when it went off
    # public pages; one hidden and put back since then cannot be told apart.
    Report = apps.get_model("reports", "Report")
    Report.objects.filter(status="hidden").update(
        hidden_at=Coalesce("taken_down_at", "updated_at")
    )


class Migration(migrations.Migration):

    dependencies = [
        ("reports", "0008_report_outcome"),
    ]

    operations = [
        migrations.AddField(
            model_name="report",
            name="hidden_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="last hidden"),
        ),
        migrations.RunPython(date_reports_hidden_now, migrations.RunPython.noop),
    ]
