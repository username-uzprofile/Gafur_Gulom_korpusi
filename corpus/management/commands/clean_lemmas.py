from django.core.management.base import BaseCommand

from corpus.models import Lemma
from corpus.management.commands.import_lemmas import (
    LEMMA_SOURCE, clean_db, load_source_entries, reanalyze_all,
)


class Command(BaseCommand):
    help = ("Bazadagi lemmalarni tozalaydi: (1) bitta harfli 'Ot' yozuvlar öçiriladi; "
            "(2) takror qatorlardan data/lemmas_starter.xlsx dagisi saqlanadi. "
            "Tozalaşdan söng asarlar qayta tahlil qilinadi.")

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true", help="Faqat nima öçirilişini körsatadi")

    def handle(self, *args, **opts):
        entries, _, _ = load_source_entries()
        keys = set(entries)
        self.stdout.write("Asosiy fayl: %s (%d ta yozuv)" % (LEMMA_SOURCE.name, len(keys)))

        noise, dups = clean_db(keys, dry_run=opts["dry_run"])

        fmt = lambda l: "%s (%s, %s)" % (l.word, l.language.name, l.pos or "-")
        self.stdout.write("Bitta harfli yozuvlar: %d  -> %s" % (len(noise), ", ".join(fmt(l) for l in noise[:12])))
        self.stdout.write("Takrorlangan qatorlar:  %d  -> %s" % (len(dups), ", ".join(fmt(l) for l in dups[:6])))

        if opts["dry_run"]:
            self.stdout.write(self.style.WARNING("--dry-run: bazaga tegilmadi."))
            return

        if noise or dups:
            n = reanalyze_all()
            self.stdout.write("Asarlar qayta tahlil qilindi: %d ta söz şakli." % n)
        self.stdout.write(self.style.SUCCESS("Tayyor. Bazada jami lemma: %d" % Lemma.objects.count()))
