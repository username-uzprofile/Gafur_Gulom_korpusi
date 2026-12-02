from pathlib import Path
from django.core.management.base import BaseCommand
from corpus.models import DeletedWork, Genre, Work


class Command(BaseCommand):
    help = "Papkadagi .txt fayllardan asarlarni yuklaydi (data/works). '_' bilan boşlangan fayllar ötkazib yuboriladi."

    def add_arguments(self, parser):
        parser.add_argument("folder", nargs="?", default="data/works")
        parser.add_argument("--include-deleted", action="store_true",
                            help="Admin orqali öçirilgan asarlarni ham qayta yuklaydi")

    def handle(self, *args, **opts):
        n = 0
        deleted = set() if opts["include_deleted"] else set(DeletedWork.objects.values_list("title", flat=True))
        for p in sorted(Path(opts["folder"]).glob("*.txt")):
            if p.name.startswith("_"):
                continue
            raw = p.read_text(encoding="utf-8-sig").replace("\r\n", "\n")
            meta, body, in_head = {}, [], True
            for line in raw.split("\n"):
                if in_head and line.startswith("#") and ":" in line:
                    k, v = line[1:].split(":", 1)
                    meta[k.strip().lower()] = v.strip()
                elif in_head and not line.strip() and meta:
                    in_head = False
                else:
                    in_head = False
                    body.append(line)
            if not "".join(body).strip():
                self.stdout.write(self.style.WARNING("Ötkazib yuborildi (matn yöq): %s" % p.name))
                continue
            title = meta.get("title") or p.stem
            if title in deleted:
                self.stdout.write("Ötkazib yuborildi (admin orqali öçirilgan): %s" % title)
                continue
            year = meta.get("year", "")
            # Yangi asar bölsa janr kerak (körsatilmasa "Şe'r"); mavjud asarda esa
            # faqat fayl boşida aniq yozilgan maydonlar yangilanadi — katalogdagi
            # janr/yil/töplam sözsiz öçib ketmaydi.
            w = Work.objects.filter(title=title).first()
            if w is None:
                genre, _ = Genre.objects.get_or_create(name=meta.get("genre") or "Şe'r")
                w = Work(title=title, genre=genre)
            elif meta.get("genre"):
                w.genre, _ = Genre.objects.get_or_create(name=meta["genre"])
            if "collection" in meta:
                w.collection = meta["collection"]
            if year.isdigit():
                w.year = int(year)
            w.text = "\n".join(body).strip()
            w.save()
            n += 1
        self.stdout.write(self.style.SUCCESS("Yuklangan asarlar: %d" % n))
