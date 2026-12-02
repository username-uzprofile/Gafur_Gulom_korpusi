from django.core.management.base import BaseCommand
from corpus.models import Work


class Command(BaseCommand):
    help = "Matni kiritilmagan (böş) asarlarni bazadan butunlay öçiradi."

    def add_arguments(self, parser):
        parser.add_argument("--yes", action="store_true", help="Tasdiq söramasdan öçiriş")

    def handle(self, *args, **opts):
        empty = [w for w in Work.objects.all() if not (w.text or "").strip()]
        if not empty:
            self.stdout.write("Matnsiz asar yöq — öçiradigan narsa topilmadi.")
            return
        self.stdout.write("Öçiriladigan matnsiz asarlar:")
        for w in empty:
            self.stdout.write("  - %s (%s%s)" % (w.title, w.genre, ", %s" % w.year if w.year else ""))
        if not opts["yes"]:
            if input("Rostdan ham öçirilsinmi? Bu qaytarilmaydi. (ha/yöq): ").strip().lower() not in ("ha", "yes", "y"):
                self.stdout.write("Bekor qilindi.")
                return
        for w in empty:
            w.delete()   # tokenlari ham birga öçadi
        self.stdout.write(self.style.SUCCESS("Öçirildi: %d ta asar." % len(empty)))
