import csv
import io
import re
from bisect import bisect_right
from collections import defaultdict

import datetime
import random
from pathlib import Path

from django.conf import settings
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.db.models.functions import Length
from django.http import HttpResponse
from django.templatetags.static import static
from django.urls import reverse
from django.shortcuts import render, get_object_or_404
from django.utils.html import escape
from django.utils.safestring import mark_safe

from . import author_data
from .covers import cover_svg
from .models import (
    FavoriteWork, Genre, Language, Lemma, ReadingProgress, SearchHistory, Token,
    Work, WorkHighlight, WorkReview,
)
from .text_utils import WORD_RE, build_lemma_map, lemmatize, norm


# ============================================================
# PAGINATION
# ============================================================

def _paginate(request, qs, per):
    page = Paginator(qs, per).get_page(
        request.GET.get("page")
    )

    params = request.GET.copy()
    params.pop("page", None)

    return page, params.urlencode()


# ============================================================
# ASOSIY SAHIFA
# ============================================================

_SENT_SPLIT = re.compile(r"(?<=[.!?…])\s+")


def _top_words(qs, limit=12, min_len=4):
    """Eng köp uçraydigan söz şakllari (qisqa yordamçi sözlar çiqarib tashlanadi)."""
    return list(
        qs.annotate(n=Length("form")).filter(n__gte=min_len)
        .values("form").annotate(c=Count("id")).order_by("-c", "form")[:limit]
    )


def _quote_of_day():
    """Kunning iqtibosi: har kuni korpusdan bitta gap (kun bir xil bölsa — gap ham bir xil)."""
    rnd = random.Random(datetime.date.today().toordinal())
    pool = []
    for w in Work.objects.exclude(text="").only("id", "title", "text"):
        found = []
        for i, line in enumerate(w.text.splitlines(), 1):
            if "\ufffe" in line or line.lstrip().startswith("#"):
                continue
            for sent in _SENT_SPLIT.split(line.strip()):
                if 50 <= len(sent) <= 200 and sent[0].isupper() and sent[-1] in ".!?…\"”»":
                    found.append((i, sent))
        if found:
            pool.append((w, found))
    if not pool:
        return None
    w, found = rnd.choice(pool)
    line_no, sent = rnd.choice(found)
    return {"work": w, "line": line_no, "text": sent}


def home(request):
    tokens = Token.objects.count()
    top = _top_words(Token.objects, 10)
    return render(request, "corpus/home.html", {
        "works_count": Work.objects.count(),
        "genres": Genre.objects.all(),
        "latest": Work.objects.select_related(
            "genre"
        ).order_by("-id")[:6],
        "tokens_total": tokens,
        "unique_total": Token.objects.values("form").distinct().count() if tokens else 0,
        "lemmas_total": Lemma.objects.count(),
        "top_words": top,
        "quote": _quote_of_day(),
        "facts": author_data.FACTS,
        "timeline": author_data.TIMELINE,
    })


# ============================================================
# HAQIDA
# ============================================================

def about(request):
    return render(request, "corpus/about.html")


# ============================================================
# MUALLIF
# ============================================================

def author(request):
    return render(request, "corpus/author.html", {
        "facts": author_data.FACTS,
        "timeline": author_data.TIMELINE,
        "groups": author_data.WORK_GROUPS,
        "works": Work.objects.select_related("genre"),
    })


# ============================================================
# GALEREYA
# ============================================================

_ILLUSTRATIONS = [
    ("corpus/img/ill_tashkent.svg", "Eski Toşkent", "Illyustratsiya: madrasa, chinor va mahalla manzarasi."),
    ("corpus/img/ill_mahalla.svg", "Mahalla darvozasi", "Illyustratsiya: “Şum bola” dunyosini eslatuvçi mahalla köçasi."),
    ("corpus/img/ill_books.svg", "Kitob va qalam", "Illyustratsiya: adib stoli — kitoblar, siyohdon va qalam."),
]
_PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}


def gallery(request):
    items = [{
        "src": static("corpus/img/portrait.png"),
        "title": "Ğafur Ğulom portreti",
        "caption": "Loyiha bilan berilgan portret fotosurati.",
        "kind": "Foto",
    }]
    # foydalanuvçi qöşgan suratlar: corpus/static/corpus/img/gallery/ papkasiga tashlang
    folder = Path(settings.BASE_DIR) / "corpus" / "static" / "corpus" / "img" / "gallery"
    if folder.is_dir():
        for f in sorted(folder.iterdir()):
            if f.suffix.lower() in _PHOTO_EXT:
                name = f.stem.replace("_", " ").replace("-", " ").strip()
                items.append({
                    "src": static("corpus/img/gallery/" + f.name),
                    "title": name[:1].upper() + name[1:],
                    "caption": "Foto: " + f.name,
                    "kind": "Foto",
                })
    for path, title, caption in _ILLUSTRATIONS:
        items.append({"src": static(path), "title": title, "caption": caption, "kind": "Illyustratsiya"})
    for w in Work.objects.select_related("genre"):
        items.append({
            "src": reverse("work_cover", args=[w.pk]),
            "title": w.title.replace("_", " "),
            "caption": "Muqova: " + str(w.genre),
            "kind": "Muqova",
        })
    return render(request, "corpus/gallery.html", {"items": items})


def work_cover(request, pk):
    """Asar muqovasi (SVG) — har bir asar uçun avtomatik yasaladi."""
    work = get_object_or_404(Work.objects.select_related("genre"), pk=pk)
    year = (author_data.info_for(work).get("year_note") or "")[:4] or work.year
    resp = HttpResponse(cover_svg(work.title, year, str(work.genre)), content_type="image/svg+xml")
    resp["Cache-Control"] = "public, max-age=3600"
    return resp


# ============================================================
# ASARLAR
# ============================================================

def works(request):

    qs = Work.objects.select_related("genre")

    g = request.GET.get("genre", "")
    t = request.GET.get("title", "").strip()
    y = request.GET.get("year", "").strip()

    if g.isdigit():
        qs = qs.filter(
            genre_id=g
        )

    if t:
        qs = qs.filter(
            title__icontains=t
        )

    if y.isdigit():
        qs = qs.filter(
            year=int(y)
        )

    page, params = _paginate(
        request,
        qs,
        12
    )

    return render(
        request,
        "corpus/works.html",
        {
            "page": page,
            "qs": params,
            "genres": Genre.objects.all(),
            "total": page.paginator.count,
        }
    )


# ============================================================
# BIRTA ASAR
# ============================================================

def work_detail(request, pk):

    work = get_object_or_404(
        Work.objects.select_related(
            "genre"
        ),
        pk=pk
    )

    lines = work.text.splitlines()
    pos_stats, token_total, unique_forms = _work_pos_stats(work)
    is_favorite = (
        request.user.is_authenticated
        and FavoriteWork.objects.filter(user=request.user, work=work).exists()
    )
    progress = (
        ReadingProgress.objects.filter(user=request.user, work=work).first()
        if request.user.is_authenticated else None
    )
    highlighted_lines = list(
        WorkHighlight.objects.filter(user=request.user, work=work).values_list("line", flat=True)
    ) if request.user.is_authenticated else []
    approved_reviews = work.reviews.filter(status="approved").select_related("user")
    review_stats = approved_reviews.aggregate(average=Avg("rating"), count=Count("id"))
    user_review = (
        WorkReview.objects.filter(user=request.user, work=work).first()
        if request.user.is_authenticated else None
    )

    avg_len = 0
    if token_total:
        total_chars = sum(len(r["form"]) * r["c"] for r in
                          work.tokens.values("form").annotate(c=Count("id")))
        avg_len = round(total_chars / token_total, 1)

    return render(
        request,
        "corpus/work_detail.html",
        {
            "work": work,
            "lines": lines,
            "is_favorite": is_favorite,
            "progress": progress,
            "highlighted_lines": highlighted_lines,
            "reviews": approved_reviews,
            "review_average": review_stats["average"],
            "review_count": review_stats["count"],
            "user_review": user_review,
            "info": author_data.info_for(work),
            "pos_stats": pos_stats,
            "token_total": token_total,
            "unique_forms": unique_forms,
            "avg_len": avg_len,
            "lines_count": sum(1 for x in lines if x.strip()),
            "text_line_count": len(lines),
            "top_words": _top_words(work.tokens, 12) if token_total else [],
        }
    )


# ============================================================
# GAPLAR BÖYIÇA GURUHLAŞ
# ============================================================

_SENT_END = re.compile(r"[.!?…]+(?:[\"'”’»)\]]+)?")


def _work_index(work):
    """Asar matnini gaplarga böladi.

    Qaytaradi: (qatorlar, töliq matn, qator boşlaniş pozitsiyalari,
    gap oraliqlari, gap boşlaniş pozitsiyalari).
    """
    lines = (work.text or "").splitlines()
    full = "\n".join(lines)

    line_starts, pos = [], 0
    for ln in lines:
        line_starts.append(pos)
        pos += len(ln) + 1

    spans, start = [], 0
    for m in _SENT_END.finditer(full):
        spans.append((start, m.end()))
        start = m.end()
    if start < len(full):
        spans.append((start, len(full)))

    return lines, full, line_starts, spans, [a for a, _ in spans]


def _group_by_sentence(works, pairs, forms):
    """Topilgan sözlarni gaplar böyiça guruhlaydi.

    Bitta gapda qidirilgan söz neça marta uçrasa ham, natijada şu gap
    BIR marta çiqadi va undagi barça mos sözlar belgilanadi.

    works  - {work_id: Work}
    pairs  - topilgan (work_id, qator) juftliklari
    forms  - topilgan söz şakllari töplami
    """
    by_work = defaultdict(set)
    for wid, ln in pairs:
        by_work[wid].add(ln)

    groups = {}

    for wid, line_numbers in by_work.items():

        work = works.get(wid)
        if work is None:
            continue

        lines, full, line_starts, spans, span_starts = _work_index(work)

        for ln in sorted(line_numbers):

            if not 1 <= ln <= len(lines):
                continue

            # Tokenlar aynan şu usulda (norm + WORD_RE) hosil qilingan
            for m in WORD_RE.finditer(norm(lines[ln - 1])):

                if m.group() not in forms:
                    continue

                a = line_starts[ln - 1] + m.start()
                b = line_starts[ln - 1] + m.end()

                idx = bisect_right(span_starts, a) - 1
                if idx < 0:
                    continue

                g = groups.get((wid, idx))
                if g is None:
                    g = groups[(wid, idx)] = {
                        "work": work,
                        "span": spans[idx],
                        "full": full,
                        "line_starts": line_starts,
                        "matches": [],
                        "forms": [],
                    }

                g["matches"].append((a, b))
                if m.group() not in g["forms"]:
                    g["forms"].append(m.group())

    return sorted(
        groups.items(),
        key=lambda kv: (kv[1]["work"].title, kv[0][1])
    )


def _render_group(g):
    """Bitta gapni HTML ga ötkazadi: barça topilgan sözlar <mark> bilan."""

    full = g["full"]
    s, e = g["span"]

    raw = full[s:e]
    s += len(raw) - len(raw.lstrip())
    sentence = full[s:e].rstrip()
    e = s + len(sentence)

    out, pos = [], s
    for a, b in sorted(set(g["matches"])):
        if a < pos or b > e:
            continue
        out.append(escape(full[pos:a]))
        out.append("<mark>%s</mark>" % escape(full[a:b]))
        pos = b
    out.append(escape(full[pos:e]))

    ls = g["line_starts"]
    first_match = min(a for a, _ in g["matches"])

    return {
        "work": g["work"],
        "forms": g["forms"],
        "count": len(g["matches"]),
        "sentence": sentence,
        "html": mark_safe("".join(out)),
        "line": bisect_right(ls, first_match),
        "line_from": bisect_right(ls, s),
        "line_to": bisect_right(ls, max(e - 1, s)),
    }


# ============================================================
# KONKORDANS
# ============================================================

def concordance(request):

    # --------------------------------------------------------
    # PARAMETRLAR
    # --------------------------------------------------------

    q_original = request.GET.get(
        "q",
        ""
    )

    q = norm(
        q_original
    ).strip()

    mode = request.GET.get(
        "mode",
        "lemma"
    )
    if q and request.user.is_authenticated:
        SearchHistory.objects.create(user=request.user, query=q_original[:300], mode=mode[:30])

    genre = request.GET.get(
        "genre",
        ""
    )

    # --------------------------------------------------------
    # CONTEXT
    # --------------------------------------------------------

    ctx = {
        "genres": Genre.objects.all(),
        "mode": mode,
        "q": q_original,
        "genre": genre,
    }

    # --------------------------------------------------------
    # BARÇA TOKENLAR
    #
    # 5 TA ASARNING BARÇA SÖZLARI ŞU YERDAN
    # QIDIRILADI
    # --------------------------------------------------------

    base = Token.objects.select_related(
        "work",
        "work__genre"
    )

    # Janr böyiça filtr
    if genre.isdigit():

        base = base.filter(
            work__genre_id=genre
        )

    # ========================================================
    # SÖZ QIDIRILGAN HOLAT
    # ========================================================

    if q:

        if mode == "lemma":

            # Asos söz böyiça: FAQAT lemma bazasida (lemmas_starter.xlsx) bor sözlar.
            # Söz bazada bölmasa (yoki uning asosi bazada topilmasa) natija çiqmaydi.
            lemma_ids = list(
                Lemma.objects.filter(word=q).values_list("id", flat=True)
            )

            if not lemma_ids:
                # Foydalanuvçi qöşimçali şakl yozgan bölişi mumkin (masalan: kitoblarning)
                found_id = lemmatize(q, build_lemma_map())
                if found_id:
                    lemma_ids = [found_id]

            qs = base.filter(lemma_id__in=lemma_ids)

        elif mode == "exact":

            qs = base.filter(
                form=q
            )

        elif mode == "prefix":

            qs = base.filter(
                form__startswith=q
            )

        else:

            qs = base.filter(
                form__contains=q
            )

        # Topilgan (asar, qator) juftliklari va söz şakllari
        flat = qs.order_by()

        pairs = list(flat.values_list("work_id", "line").distinct())

        found_forms = set(
            flat.values_list("form", flat=True).distinct()
        )

        works_map = {
            w.id: w
            for w in Work.objects.filter(
                id__in={wid for wid, _ in pairs}
            ).select_related("genre")
        }

        # Har bir gap BIR marta çiqadi (içida barça mos sözlar belgilanadi)
        groups = _group_by_sentence(
            works_map,
            pairs,
            found_forms
        )

        # Har bir sahifada 30 ta gap
        page, params = _paginate(
            request,
            groups,
            30
        )

        hits = [
            _render_group(g)
            for _, g in page
        ]

        ctx.update({
            "page": page,

            "qs": params,

            "hits": hits,

            "total": page.paginator.count,

            "searched": True,

        })

    # --------------------------------------------------------
    # SAHIFANI ÇIQARIŞ
    # --------------------------------------------------------

    return render(
        request,
        "corpus/concordance.html",
        ctx
    )


# ============================================================
# KENGAYTIRILGAN QIDIRUV
# ============================================================

def advanced_search(request):

    qs = Work.objects.select_related(
        "genre"
    )

    g = request.GET.get(
        "genre",
        ""
    )

    yf = request.GET.get(
        "year_from",
        ""
    ).strip()

    yt = request.GET.get(
        "year_to",
        ""
    ).strip()

    q = norm(
        request.GET.get(
            "q",
            ""
        )
    ).strip()
    if q and request.user.is_authenticated:
        SearchHistory.objects.create(user=request.user, query=q[:300], mode="advanced")

    submitted = bool(
        request.GET
    )

    if g.isdigit():

        qs = qs.filter(
            genre_id=g
        )

    if yf.isdigit():

        qs = qs.filter(
            year__gte=int(yf)
        )

    if yt.isdigit():

        qs = qs.filter(
            year__lte=int(yt)
        )

    if q:

        qs = (
            qs
            .filter(
                tokens__form__contains=q
            )
            .annotate(
                hits=Count(
                    "tokens"
                )
            )
            .order_by(
                "-hits"
            )
        )

    page, params = (
        _paginate(
            request,
            qs,
            12
        )
        if submitted
        else
        (None, "")
    )

    return render(
        request,
        "corpus/advanced_search.html",
        {
            "genres": Genre.objects.all(),

            "page": page,

            "qs": params,

            "submitted": submitted,

            "total": (
                page.paginator.count
                if page
                else 0
            ),
        }
    )


# ============================================================
# LEMMALAR
# ============================================================

def lemmalar(request):

    qs = Lemma.objects.order_by(
        "word",
        "pos"
    )

    q = norm(
        request.GET.get(
            "q",
            ""
        )
    ).strip()

    if q:

        qs = qs.filter(
            word__contains=q
        )

    page, params = _paginate(
        request,
        qs,
        50
    )

    return render(
        request,
        "corpus/lemmalar.html",
        {
            "page": page,

            "qs": params,

            "total": page.paginator.count,
        }
    )


# ============================================================
# TIL STATISTIKASI
# ============================================================

def _lang_rows():

    rows = list(
        Lemma.objects
        .values(
            "language__name"
        )
        .annotate(
            c=Count("id")
        )
        .order_by(
            "-c",
            "language__name"
        )
    )

    total = sum(
        r["c"]
        for r in rows
    )

    return [
        {
            "name": r["language__name"],

            "count": r["c"],

            "pct": (
                r["c"] * 100 / total
                if total
                else 0
            ),
        }
        for r in rows
    ], total


def _work_pos_stats(work):
    """Bitta asardagi sözlarning turkumlar böyiça statistikasi."""

    merged = {}

    for r in work.tokens.values("lemma__pos").annotate(c=Count("id")):
        name = r["lemma__pos"] or "Aniqlanmagan"
        merged[name] = merged.get(name, 0) + r["c"]

    total = sum(merged.values())

    pos_stats = [
        {"name": k, "count": v, "pct": v * 100 / total}
        for k, v in sorted(merged.items(), key=lambda kv: -kv[1])
    ] if total else []

    unique_forms = work.tokens.values("form").distinct().count()

    return pos_stats, total, unique_forms


def language_stats(request):
    """Umumiy til statistikasi + asarlar röyxati (har biri öz statistikasiga olib boradi)."""

    rows, total = _lang_rows()

    return render(
        request,
        "corpus/language_stats.html",
        {
            "rows": rows,
            "total": total,
            "works_list": Work.objects.select_related("genre"),
        }
    )


def _work_pos_words(work, pos):
    """Asarda berilgan söz turkumiga kiruvçi sözlar: (şakl, lemma, neça marta)."""

    if pos == "Aniqlanmagan":
        cond = Q(lemma__isnull=True) | Q(lemma__pos="")
    else:
        cond = Q(lemma__pos=pos)

    return (
        work.tokens.filter(cond)
        .values("form", "lemma__word")
        .annotate(c=Count("id"))
        .order_by("-c", "form")
    )


def language_stats_work(request, pk):
    """Bitta asarning faqat til statistikasi (matnsiz). ?pos=... bölsa, şu turkumdagi sözlar ham çiqadi."""

    work = get_object_or_404(
        Work.objects.select_related("genre"),
        pk=pk
    )

    pos_stats, token_total, unique_forms = _work_pos_stats(work)

    ctx = {
        "work": work,
        "pos_stats": pos_stats,
        "token_total": token_total,
        "unique_forms": unique_forms,
    }

    # Tanlangan söz turkumi (faqat şu asarda mavjud turkumlardan biri bölişi mumkin)
    pos = request.GET.get("pos", "").strip()
    row = next((r for r in pos_stats if r["name"] == pos), None)

    if row:
        page, params = _paginate(request, _work_pos_words(work, pos), 50)
        ctx.update({
            "selected_pos": row,
            "words_page": page,
            "qs": params,
        })

    return render(request, "corpus/language_stats_work.html", ctx)


# ============================================================
# TIL STATISTIKASINI EKSPORT QILIŞ
# ============================================================

def language_stats_export(
    request,
    fmt
):

    rows, _ = _lang_rows()

    header = [
        "Til",
        "Soni",
        "Foizda"
    ]

    data = [
        [
            r["name"],
            r["count"],
            (
                "%.1f%%" % r["pct"]
            ).replace(
                ".",
                ","
            )
        ]
        for r in rows
    ]

    # XLSX
    if fmt == "xlsx":

        try:

            from openpyxl import Workbook

            wb = Workbook()

            ws = wb.active

            ws.title = (
                "Til statistikasi"
            )

            ws.append(
                header
            )

            for row in data:

                ws.append(
                    row
                )

            buf = io.BytesIO()

            wb.save(
                buf
            )

            resp = HttpResponse(
                buf.getvalue(),

                content_type=(
                    "application/"
                    "vnd.openxmlformats-officedocument."
                    "spreadsheetml.sheet"
                )
            )

            resp[
                "Content-Disposition"
            ] = (
                'attachment; '
                'filename="til_statistikasi.xlsx"'
            )

            return resp

        except ImportError:

            pass

    # CSV
    resp = HttpResponse(
        content_type=(
            "text/csv; charset=utf-8"
        )
    )

    resp[
        "Content-Disposition"
    ] = (
        'attachment; '
        'filename="til_statistikasi.csv"'
    )

    resp.write(
        "\ufeff"
    )

    w = csv.writer(
        resp
    )

    w.writerow(
        header
    )

    w.writerows(
        data
    )

    return resp