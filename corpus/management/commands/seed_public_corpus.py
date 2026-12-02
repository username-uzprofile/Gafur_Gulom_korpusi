from django.core.management import call_command
from django.core.management.base import BaseCommand

from corpus.models import Work


class Command(BaseCommand):
    help = "Populate a new database from the project's corpus files once."

    def handle(self, *args, **options):
        if Work.objects.filter(text__gt="").exists():
            self.stdout.write("Existing corpus data found; skipping initial setup.")
            return

        call_command("setup_site")
        self.stdout.write(self.style.SUCCESS("Initial corpus setup completed."))
