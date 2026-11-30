from django.core.management.base import BaseCommand

from reports.services import expire_due_reports


class Command(BaseCommand):
    help = (
        "Mark active reports past their expiry date as expired (the worker also runs this hourly)."
    )

    def handle(self, *args, **options):
        count = expire_due_reports()
        self.stdout.write(f"Expired {count} report(s)")
