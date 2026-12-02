import csv
import io
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from corpus.models import Language, Lemma, Work
from corpus.text_utils import build_lemma_map, norm, rebuild_tokens

# Excel/Windows da lotin söz içiga tasodifan kirib qoladigan, körinişi bir xil kirill harflar.
LOOKALIKES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "с": "c", "р": "p", "х": "x", "у": "y", "і": "i",
    "т": "t", "к": "k", "н": "n", "м": "m",
    "А": "A", "Е": "E", "О": "O", "С": "C", "Р": "P", "Х": "X", "У": "Y", "І": "I",
    "Т": "T", "К": "K", "Н": "H", "М": "M", "В": "B",
})

# YAGONA lemma manbasi. Lemma bazasi faqat şu fayldan töldiriladi (boşqa fayl qabul qilinmaydi).
LEMMA_SOURCE = Path(settings.BASE_DIR) / "data" / "lemmas_starter.xlsx"

POS_CANON = {norm(code): code for code, _ in Lemma.POS}

# Til nomi sinonimlari: Excel'da qaysi yozilgan bölsa ham bazaga öng tomondagi nom tuşadi.
LANG_ALIASES = {"turkiy": "Özbekça", "öz": "Özbekça", "özbekça": "Özbekça"}


def fix(s):
    """Kirill 'öxşaş' harflarni lotinga almaştiradi, böş joylarni (NBSP ham) tozalaydi."""
    return str(s if s is not None else "").replace("\u00a0", " ").strip().translate(LOOKALIKES)


def canon_pos(s):
    """'fe’l', "FE'L" kabi yozuvlarni 'Fe'l' körinişiga keltiradi. Noma'lum bölsa özini qaytaradi."""
    s = fix(s)
    return POS_CANON.get(norm(s), s)


def ensure_source(path=None):
    """Lemma manbasi faqat data/lemmas_starter.xlsx. Boşqa fayl berilsa — rad etiladi."""
    if path is not None:
        given = Path(str(path)).resolve()
        if given != LEMMA_SOURCE.resolve():
            raise CommandError(
                "Faqat %s fayli qabul qilinadi. Boşqa fayl (%s) rad etildi." % (LEMMA_SOURCE.name, given.name))
    if not LEMMA_SOURCE.exists():
        raise CommandError("Lemma bazasi topilmadi: %s" % LEMMA_SOURCE)
    return LEMMA_SOURCE


def load_source_entries():
    """lemmas_starter.xlsx ("Lemmalar" varaği) dan tozalangan [(söz, til, turkum)] röyxatini qaytaradi."""
    rows, info = read_xlsx(ensure_source())
    if not rows or "word" not in rows[0]:
        found = list(rows[0].keys()) if rows else []
        raise CommandError("'Lemmalar' varağining 1-qatorida 'word' (va 'pos') sarlavhasi bölişi kerak. Topildi: %s" % found)
    entries, st = parse_rows(rows, default_lang="Özbekça")
    return entries, st, info


def read_xlsx(path):
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise CommandError("Excel (.xlsx) öqiş uçun: pip install openpyxl")
    wb = load_workbook(path, read_only=True, data_only=True)
    # lemmas_starter.xlsx da bir neçta varaq bor (Lemmalar, Rad_etilgan, Tuzatişlar, Statistika):
    # faqat "Lemmalar" varaği olinadi, bölmasa birinçi (faol) varaq.
    ws = wb["Lemmalar"] if "Lemmalar" in wb.sheetnames else wb.active
    it = ws.iter_rows(values_only=True)
    head = next(it, None)
    if not head:
        return [], "xlsx (böş fayl)"
    names = [str(h or "").strip().lower() for h in head]
    rows = []
    for r in it:
        if r is None or all(c is None or str(c).strip() == "" for c in r):
            continue
        rows.append({names[i]: r[i] for i in range(min(len(names), len(r)))})
    wb.close()
    return rows, "xlsx (varaq: %s)" % ws.title


def read_csv(path):
    raw = Path(path).read_bytes()
    text, enc = None, None
    for e in ("utf-8-sig", "cp1251", "cp1252"):
        try:
            text, enc = raw.decode(e), e
            break
        except UnicodeDecodeError:
            continue
    if text is None:
        text, enc = raw.decode("utf-8", errors="replace"), "utf-8 (xatolar almaştirildi)"
    text = text.lstrip("\ufeff")

    head = text.split("\n", 1)[0]
    delim = ","
    for d in (",", ";", "\t"):  # Excel ba'zan vergul örniga ; yoki Tab işlatadi
        if head.count(d) > head.count(delim):
            delim = d

    reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delim)
    reader.fieldnames = [(h or "").strip().lower() for h in (reader.fieldnames or [])]
    return list(reader), "%s, ajratgiç %r" % (enc, delim)


def is_noise(word, pos):
    """Bitta harfli 'Ot' yozuvlar (a, i, m, n, o, s ...) lemma emas, harfning özi.
    Haqiqiy bir harfli sözlar (u - olmoş, e - undov) saqlanadi."""
    return len(word) == 1 and pos == "Ot"


def parse_rows(rows, default_lang=None):
    """Fayl qatorlarini tozalab [(söz, til, turkum)] röyxatiga aylantiradi."""
    known_pos = {code for code, _ in Lemma.POS}
    entries, seen = [], set()
    st = {"total": 0, "empty": 0, "dup": 0, "fixed": 0, "cyr": 0, "noise": 0,
          "unknown_pos": 0, "cyr_examples": [], "pos_examples": set()}

    for row in rows:
        st["total"] += 1
        raw_word = str(row.get("word") if row.get("word") is not None else "").strip()
        word = fix(raw_word)
        if word != raw_word:
            st["fixed"] += 1
        word = norm(word).strip()
        lang_name = fix(row.get("language")) or (default_lang or "")
        lang_name = LANG_ALIASES.get(norm(lang_name), lang_name)
        if not word or not lang_name:
            st["empty"] += 1
            continue
        if any("\u0400" <= ch <= "\u04ff" for ch in word):
            st["cyr"] += 1
            if len(st["cyr_examples"]) < 5:
                st["cyr_examples"].append(raw_word)

        pos = canon_pos(row.get("pos"))
        if pos and pos not in known_pos:
            st["unknown_pos"] += 1
            st["pos_examples"].add(pos)

        if is_noise(word, pos):
            st["noise"] += 1
            continue

        key = (word, lang_name, pos)
        if key in seen:
            st["dup"] += 1  # söz + til + turkum aynan bir xil
            continue
        seen.add(key)
        entries.append(key)

    return entries, st


def reanalyze_all():
    """Lemma röyxati özgargaç barça asarlarni qayta tahlil qiladi."""
    lm = build_lemma_map()
    return sum(rebuild_tokens(w, lm) for w in Work.objects.all())


def _delete_lemmas(ids):
    ids = list(ids)
    for i in range(0, len(ids), 500):
        Lemma.objects.filter(id__in=ids[i:i + 500]).delete()


def clean_db(keys=None, dry_run=False):
    """Bazadagi butun lemma jadvalini tozalaydi.

    1) bitta harfli 'Ot' yozuvlar (a, i, m, n, o, s ...) öçiriladi;
    2) bir söz bir neça marta bölsa: `keys` (Excel) dagi qator(lar) saqlanadi,
       Excelda yöq bölsa lemmatizator işlatib kelgan qator (eng kiçik id) qoladi.
    Qaytaradi: (bitta harfli qatorlar, takrorlangan qatorlar).
    """
    keys = keys or set()
    by_word, noise, dups = defaultdict(list), [], []
    for lem in Lemma.objects.select_related("language").order_by("id"):
        if is_noise(lem.word, lem.pos):
            noise.append(lem)
        else:
            by_word[lem.word].append(lem)

    for word, rows in by_word.items():
        if len(rows) < 2:
            continue
        keep = [r for r in rows if (word, r.language.name, r.pos) in keys] or [rows[0]]
        keep_ids = {r.id for r in keep}
        dups.extend(r for r in rows if r.id not in keep_ids)

    if not dry_run:
        _delete_lemmas(l.id for l in noise + dups)
    return noise, dups


def sync_entries(entries, replace=True):
    """Lemma jadvalini Excel faylga tenglaydi: baza faqat fayldagi yozuvlardan iborat böladi.

    Fayl yagona manba: bazada şu sözning boşqa (eski/xato) varianti bölsa, u yangilanadi
    yoki öçiriladi; faylda umuman yöq sözlar ham öçiriladi (replace=True).
    Fayldagi söz bir neçta qator bölsa (bir söz, turli turkum), hammasi saqlanadi.
    replace=False bölsa, faylda yöq sözlarga tegilmaydi.
    """
    if not entries:
        raise CommandError("Faylda yaroqli lemma topilmadi. Baza özgartirilmadi.")

    langs = {l.name: l for l in Language.objects.all()}
    for _, lang_name, _ in entries:
        if lang_name not in langs:
            langs[lang_name] = Language.objects.create(name=lang_name)

    desired = defaultdict(list)
    for word, lang_name, pos in entries:
        desired[word].append((lang_name, pos))

    existing = defaultdict(list)
    to_create, to_update, to_delete, unchanged = [], [], [], 0
    for lem in Lemma.objects.select_related("language").order_by("id"):
        if lem.word in desired:
            existing[lem.word].append(lem)
        elif replace:
            to_delete.append(lem)  # faylda yöq söz

    for word, want in desired.items():
        want_set, used, spare = set(want), set(), []
        for lem in existing.get(word, []):
            key = (lem.language.name, lem.pos)
            if key in want_set and key not in used:
                used.add(key)
                unchanged += 1
            else:
                spare.append(lem)
        for key in want:
            if key in used:
                continue
            if spare:  # eski variantni örniga yangilaymiz, takror hosil qilmaymiz
                lem = spare.pop(0)
                lem.language, lem.pos = langs[key[0]], key[1]
                to_update.append(lem)
            else:
                to_create.append(Lemma(word=word, language=langs[key[0]], pos=key[1]))
        to_delete.extend(spare)

    with transaction.atomic():
        _delete_lemmas(l.id for l in to_delete)
        if to_update:
            Lemma.objects.bulk_update(to_update, ["language", "pos"], batch_size=500)
        if to_create:
            Lemma.objects.bulk_create(to_create, batch_size=500)

    return {"created": len(to_create), "updated": len(to_update),
            "removed": len(to_delete), "unchanged": unchanged}


class Command(BaseCommand):
    help = ("Lemma bazasini data/lemmas_starter.xlsx ('Lemmalar' varaği) bilan tenglaydi. "
            "Faqat şu fayl qabul qilinadi: faylda yöq lemmalar bazadan öçiriladi, eski variantlar yangilanadi.")

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default=None,
                            help="Ixtiyoriy. Berilsa, faqat data/lemmas_starter.xlsx bölişi şart.")

    def handle(self, *args, **opts):
        ensure_source(opts["path"])
        entries, st, info = load_source_entries()
        res = sync_entries(entries, replace=True)
        noise, dups = clean_db(set(entries))
        res["cleaned"] = len(noise) + len(dups)

        self.stdout.write("Manba: %s | %s" % (LEMMA_SOURCE.name, info))
        self.stdout.write("Qatorlar: %d | böş/yaroqsiz: %d | aynan takroriy: %d | bitta harfli (ötkazib yuborildi): %d | kirill harfi töğrilandi: %d"
                          % (st["total"], st["empty"], st["dup"], st["noise"], st["fixed"]))
        if st["cyr"]:
            self.stdout.write(self.style.WARNING(
                "Diqqat: %d ta sözda kirill harflari qolib ketdi (masalan: %s). Ularni faylda töğrilang."
                % (st["cyr"], ", ".join(st["cyr_examples"]))))
        if st["unknown_pos"]:
            self.stdout.write(self.style.WARNING(
                "Diqqat: %d ta qatorda noma'lum söz turkumi (%s). models.py dagi POS röyxatiga qöşing."
                % (st["unknown_pos"], ", ".join(sorted(st["pos_examples"])))))
        self.stdout.write("Yangi: %(created)d | yangilandi: %(updated)d | Excelda yöq (öçirildi): %(removed)d | özgarmadi: %(unchanged)d" % res)
        self.stdout.write("Bazadagi bitta harfli/takror yozuvlar tozalandi: %d" % res["cleaned"])

        if res["created"] or res["updated"] or res["removed"] or res["cleaned"]:
            n = reanalyze_all()
            self.stdout.write("Asarlar qayta tahlil qilindi: %d ta söz şakli." % n)
        self.stdout.write(self.style.SUCCESS("Bazada jami lemma: %d" % Lemma.objects.count()))
