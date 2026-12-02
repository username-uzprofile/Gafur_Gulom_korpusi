from pathlib import Path
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand
from corpus.models import DeletedWork, Genre, Language, Work

GENRES = ["Qissa", "Hikoya", "Şe’r", "Doston", "Qissa va hikoyalar", "Maqola", "Maktub", "Majmua"]
LANGUAGES = ["Özbekça", "Arabça", "Fors-tojikça", "Noma’lum qatlam", "Lotinça", "Rusça", "Yunonça", "Fransuzça", "Moğulça", "Usmonli turkça", "Nemisça", "Sanskritça", "Inglizça", "Italyança", "Xitoyça", "Yaponça"]

# Uchta asar nomi oldindan yaratiladi. Matnlarni foydalanuvchi özi kiritadi.
CATALOG = [
    ("Şum_bola", "Qissa", None),
    ("Afandi_ölmaydigan_böldi", "Hikoya", None),
    ("Mening_öğriğina_bolam", "Hikoya", None),
]

class Command(BaseCommand):
    help = "Janrlar, til qatlamlari, boshlang‘ich lemmalar va Ğafur Ğulom asarlari ro‘yxatini tayyorlaydi."

    def handle(self, *args, **opts):
        for i, g in enumerate(GENRES): Genre.objects.get_or_create(name=g, defaults={"order": i})
        for i, l in enumerate(LANGUAGES): Language.objects.get_or_create(name=l, defaults={"order": i})
        data_dir = Path(settings.BASE_DIR) / "data"
        lem = data_dir / "lemmas_starter.xlsx"
        if lem.exists(): call_command("import_lemmas")
        deleted = set(DeletedWork.objects.values_list("title", flat=True))
        for title, genre, year in CATALOG:
            if title not in deleted and not Work.objects.filter(title=title).exists():
                Work.objects.create(title=title, genre=Genre.objects.get(name=genre), year=year)
        works = data_dir / "works"
        if any(p for p in works.glob("*.txt") if not p.name.startswith("_")): call_command("import_works", str(works))
        call_command("reanalyze")
        self.stdout.write(self.style.SUCCESS("Ğafur Ğulom korpusi tayyor!"))
