from django.db import migrations, models


def store_how_reports_ended(apps, schema_editor):
    # Until now the only way to resolve a lost report said "my pet is home",
    # and pages read a resolved lost report as home; anything else as closed.
    Report = apps.get_model("reports", "Report")
    said = Report.objects.filter(resolved_at__isnull=False)
    said.filter(report_type="lost").update(outcome="home")
    said.exclude(report_type="lost").update(outcome="closed")
    Report.objects.filter(status="resolved", outcome="").update(outcome="closed")


class Migration(migrations.Migration):

    dependencies = [
        ("reports", "0007_verbose_names"),
    ]

    operations = [
        migrations.AddField(
            model_name="report",
            name="outcome",
            field=models.CharField(
                blank=True,
                choices=[("home", "Home"), ("closed", "Closed")],
                max_length=10,
                verbose_name="how it ended",
            ),
        ),
        migrations.RunPython(store_how_reports_ended, migrations.RunPython.noop),
    ]
