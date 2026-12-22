from django.core.management.base import BaseCommand

from orders.services import release_unpaid


class Command(BaseCommand):
    help = "Cancel online orders that were never paid and return their stock. Run every few minutes from cron."

    def add_arguments(self, parser):
        parser.add_argument("--minutes", type=int, default=30)

    def handle(self, *args, **options):
        count = release_unpaid(options["minutes"])
        self.stdout.write(f"Released {count} unpaid order(s).")
