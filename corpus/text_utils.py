import re
from django.utils.html import escape
from django.utils.safestring import mark_safe

_APOS = re.compile("[ʻʼ‘’`´]")
WORD_RE = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)*")
LETTERS = ["A", "B", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M", "N", "O", "P", "Q",
           "R", "S", "T", "U", "V", "X", "Y", "Z", "Ö", "Ğ", "Ş", "Ç"]

# ============================================================
# SÖZ TURKUMLARI VA QÖŞIMÇALAR
# ============================================================
# Yuklama, boğlovçi, kömakçi, undov (va modal, taqlid, ibora) maxsus söroqlarga javob bermaydi
# va qöşimça olmaydi: ular faqat AYNAN luğatdagi şaklida topiladi.
CLOSED_POS = {"Kömakçi", "Boğlovçi", "Yuklama", "Undov", "Modal söz", "Taqlid", "Iboralar"}

N_POS = frozenset({"Ot", "Sifat", "Son", "Sifatdoş", ""})      # kim? nima? / qanday? / qança?
NP_POS = N_POS | {"Olmoş"}
V_POS = frozenset({"Fe'l"})                                        # nima qildi? nima qiladi?
ALL_POS = NP_POS | V_POS | {"Raviş"} | CLOSED_POS

# Bir şakl bir neça turkumga mos kelsa, şu tartibda tanlanadi
POS_PRIORITY = ["Olmoş", "Yuklama", "Boğlovçi", "Kömakçi", "Undov", "Modal söz", "Son",
                "Raviş", "Sifat", "Ot", "Sifatdoş", "", "Fe'l", "Taqlid", "Iboralar"]
_PRIO = {p: i for i, p in enumerate(POS_PRIORITY)}

# qöşimça -> [(qaysi turkumlarga qöşila oladi, fe'ldan ot/sifat yasaydimi)]
_ROLES = {}


def _add(sufs, hosts, converts=False):
    for s in sufs.split():
        _ROLES.setdefault(s, []).append((frozenset(hosts), converts))


# --- Ot / sifat / son / olmoş qöşimçalari ---
_add("lar", NP_POS | V_POS)                                         # köplik (kitoblar, keldilar)
_add("ning ni ga ka qa da dan dagi gaça niki", NP_POS)            # kelişik
_add("im ing i si m ng imiz ingiz miz ngiz lari", NP_POS)          # egalik (mening, özi, kitobim)
_add("lik ligi çilik li siz çi ça day dek gina dor", N_POS)     # söz yasovçi / öxşatiş
_add("gi ki qi", NP_POS | {"Raviş"})                               # bugungi, keçagi, hozirgi
_add("roq", {"Sifat", "Raviş"})                                   # qiyosiy daraja (yaxşiroq)
_add("man san dir miz siz", N_POS | V_POS)                         # kesim şakli (talabaman, bilasiz)
_add("ta taça inçi nçi lab ov ala", {"Son"})                    # sanoq / tartib son (ikkita, birinçi)
# --- Fe'l qöşimçalari (faqat fe'lga qöşiladi) ---
_add("di dim ding dik dingiz ti tim ting tik tingiz adi ydi ar ur a ay ayin aylik gin sin sa sam sang "
     "sak sangiz ib ip b gaç gunça ganda ma mas may moqda ayap yap yotir ayotir yotgan ayotgan ajak "
     "il in tir giz ing ingiz iş gan kan qan moqçi uv digan uvçi moq", V_POS)
# --- Fe'ldan ot/sifat yasovçilar: şundan keyin ot qöşimçalari (kelişik, egalik) qöşilişi mumkin ---
_add("iş uv moq gan kan qan ma ar digan uvçi moqçi", V_POS, converts=True)

SUFFIXES = sorted(_ROLES, key=len, reverse=True)
_MAX_STEPS = 4


def norm(s):
    """Barça apostrof turlarini ' ga keltiradi va kiçik harfga ötkazadi."""
    return _APOS.sub("'", s).lower()


def letter_of(form):
    return form[:1].upper()  # ö->Ö, ğ->Ğ, ş->Ş, ç->Ç ham shu qoida bilan chiqadi


def _variants(stem):
    yield stem
    if stem.endswith("ğ"):
        yield stem[:-1] + "q"
    elif stem.endswith("g"):
        yield stem[:-1] + "k"


def _pick(entries, allowed):
    """entries: [(id, pos)]. `allowed` içidagi turkumlardan eng ustuvorini tanlaydi."""
    best = None
    for lid, pos in entries:
        if pos in allowed or (pos == "" and "" in allowed):
            key = (_PRIO.get(pos, 99), lid)
            if best is None or key < best[0]:
                best = (key, lid)
    return best


def lemmatize(form, lemma_map):
    """Sözning lemmasini (id) qaytaradi, topilmasa None.

    Faqat luğatdagi (lemmas_starter.xlsx) lemmalar qaytariladi. Qöşimçalar turkumga qarab kesiladi:
      * yuklama/boğlovçi/kömakçi/undov — qöşimça olmaydi, faqat aynan topiladi;
      * fe'l qöşimçalari (-di, -yapti, -gan, -moqçi ...) faqat FE'L lemmasiga (-moq) olib boradi:
        qildi -> qilmoq (nima qildi?), yozdi -> yozmoq ("yoz" ot emas);
      * kelişik/egalik/köplik qöşimçalari ot, sifat, son, olmoşga olib boradi;
      * -ta, -inçi kabilar faqat songa; -roq faqat sifat/ravişga.
    """
    seen = {(form, ALL_POS)}
    frontier = [(form, ALL_POS)]
    for depth in range(_MAX_STEPS + 1):
        found = None
        for stem, allowed in frontier:
            # g -> k, g' -> q almaşinuvi faqat qöşimça kesilgandan keyin (kitobi, bilagi)
            for v in (_variants(stem) if depth else (stem,)):
                nominal = allowed - V_POS
                if nominal and v in lemma_map:
                    ents = lemma_map[v]
                    if len(v) < 2:
                        ents = [e for e in ents if e[1] == "Olmoş"]  # u, o (faqat olmoş)
                    cand = _pick(ents, nominal)
                    if cand and (found is None or cand < found):
                        found = cand
                if depth and "Fe'l" in allowed and len(v) >= 2 and (v + "moq") in lemma_map:
                    cand = _pick(lemma_map[v + "moq"], V_POS)
                    if cand and (found is None or cand < found):
                        found = cand
            # olmoş + n (unga, buni, şunga): u/bu/şu + n + ga/ni
            if depth and stem.endswith("n") and "Olmoş" in allowed and stem[:-1] in lemma_map:
                cand = _pick(lemma_map[stem[:-1]], {"Olmoş"})
                if cand and (found is None or cand < found):
                    found = cand
        if found:
            return found[1]
        if depth == _MAX_STEPS:
            break
        nxt = []
        for stem, allowed in frontier:
            for suf in SUFFIXES:
                if not stem.endswith(suf) or len(stem) - len(suf) < 1:
                    continue
                s2 = stem[:-len(suf)]
                for hosts, converts in _ROLES[suf]:
                    if converts:
                        if not (allowed & N_POS):
                            continue
                        new_allowed = V_POS
                    else:
                        new_allowed = allowed & hosts
                        if not new_allowed:
                            continue
                    key = (s2, new_allowed)
                    if key not in seen:
                        seen.add(key)
                        nxt.append(key)
        frontier = nxt
        if not frontier:
            break
    return None


def reduces_to(form, target):
    """Söz şaklidan qöşimçalarni ketma-ket kesganda `target` (asos söz) hosil böladimi?
    Masalan: hammasi, hammangizdan, hammalari -> hamma. Lemma luğatiga boğliq emas."""
    if target in _variants(form):
        return True
    seen, frontier = {form}, [form]
    for _ in range(4):
        nxt = []
        for stem in frontier:
            for suf in SUFFIXES:
                if stem.endswith(suf) and len(stem) - len(suf) >= 2:
                    s = stem[:-len(suf)]
                    if s in seen:
                        continue
                    seen.add(s)
                    if target in _variants(s):
                        return True
                    nxt.append(s)
        frontier = nxt
        if not frontier:
            break
    return False


def build_lemma_map():
    """söz -> [(id, turkum), ...]. Bir söz bir neça turkumda bölsa, hammasi saqlanadi."""
    from .models import Lemma
    m = {}
    for lid, word, pos in Lemma.objects.order_by("id").values_list("id", "word", "pos"):
        m.setdefault(word, []).append((lid, pos))
    return m


def rebuild_tokens(work, lemma_map=None):
    from .models import Token
    work.tokens.all().delete()
    if not work.text:
        return 0
    if lemma_map is None:
        lemma_map = build_lemma_map()
    cache, batch = {}, []
    for ln, line in enumerate(work.text.splitlines(), 1):
        for m in WORD_RE.finditer(norm(line)):
            form = m.group()
            if form not in cache:
                cache[form] = lemmatize(form, lemma_map)
            batch.append(Token(work=work, form=form, letter=letter_of(form), line=ln, lemma_id=cache[form]))
    Token.objects.bulk_create(batch, batch_size=500)
    return len(batch)


def highlight_line(line, pred):
    """Qatordagi pred(form) True bölgan sözlarni <mark> bilan ajratadi."""
    out, pos = [], 0
    for m in WORD_RE.finditer(norm(line)):
        s, e = m.span()
        out.append(escape(line[pos:s]))
        chunk = escape(line[s:e])
        out.append("<mark>%s</mark>" % chunk if pred(m.group()) else chunk)
        pos = e
    out.append(escape(line[pos:]))
    return mark_safe("".join(out))
