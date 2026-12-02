from django.core.management.base import BaseCommand
from corpus.models import Work
from corpus.text_utils import build_lemma_map, rebuild_tokens


class Command(BaseCommand):
    help = "Barça asarlarni qayta tahlil qiladi (lemma röyxati özgargandan keyin)."

    def handle(self, *args, **opts):
        lm = build_lemma_map()
        total = sum(rebuild_tokens(w, lm) for w in Work.objects.all())
        self.stdout.write(self.style.SUCCESS("Tahlil tugadi: %d ta söz şakli." % total))
