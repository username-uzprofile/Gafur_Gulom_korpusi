import csv
import io
from collections import Counter

from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, render

from .models import Work
from .text_utils import WORD_RE, norm


def _ngram_counts(size):
    counts = Counter()
    for work in Work.objects.only("text").order_by("id"):
        for line in work.text.splitlines():
            words = [norm(word) for word in WORD_RE.findall(line)]
            if len(words) >= size:
                counts.update(" ".join(words[index:index + size]) for index in range(len(words) - size + 1))
    return counts


def _word_counts(work):
    counts = Counter()
    for line in work.text.splitlines():
        counts.update(norm(word) for word in WORD_RE.findall(line))
    return counts


def text_analysis(request):
    raw_size = request.GET.get("n", "2")
    try:
        size = int(raw_size)
    except (TypeError, ValueError):
        return HttpResponseBadRequest("n qiymati 2 yoki 3 bo‘lishi kerak.")
    if size not in (2, 3):
        return HttpResponseBadRequest("n qiymati 2 yoki 3 bo‘lishi kerak.")

    counts = _ngram_counts(size)
    works = Work.objects.order_by("title")
    work_a = work_b = None
    comparison = None
    raw_a, raw_b = request.GET.get("work_a", ""), request.GET.get("work_b", "")
    if raw_a and raw_b:
        work_a = get_object_or_404(Work, pk=raw_a)
        work_b = get_object_or_404(Work, pk=raw_b)
        if work_a.pk == work_b.pk:
            return HttpResponseBadRequest("Taqqoslash uchun ikki xil asarni tanlang.")
        counts_a, counts_b = _word_counts(work_a), _word_counts(work_b)
        words_a, words_b = set(counts_a), set(counts_b)
        union = words_a | words_b
        shared = words_a & words_b
        comparison = {
            "shared_count": len(shared),
            "jaccard": round(len(shared) / len(union) * 100, 1) if union else 0,
            "shared_words": sorted(shared, key=lambda word: (-min(counts_a[word], counts_b[word]), word))[:30],
        }

    return render(request, "corpus/text_analysis.html", {
        "size": size,
        "ngrams": [{"phrase": phrase, "count": count} for phrase, count in counts.most_common(30)],
        "works": works,
        "work_a": work_a,
        "work_b": work_b,
        "comparison": comparison,
    })


def _safe_export_text(value):
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text


def export_ngrams(request, fmt):
    try:
        size = int(request.GET.get("n", "2"))
    except (TypeError, ValueError):
        return HttpResponseBadRequest("n qiymati 2 yoki 3 bo‘lishi kerak.")
    if size not in (2, 3) or fmt not in {"csv", "xlsx"}:
        return HttpResponseBadRequest("Eksport formati csv yoki xlsx, n esa 2 yoki 3 bo‘lishi kerak.")

    rows = _ngram_counts(size).most_common(1000)
    filename = "korpus-{}grammalar".format(size)
    if fmt == "csv":
        stream = io.StringIO(newline="")
        writer = csv.writer(stream)
        writer.writerow(["Iboralar", "Uchrash soni"])
        writer.writerows([[_safe_export_text(phrase), count] for phrase, count in rows])
        response = HttpResponse("\ufeff" + stream.getvalue(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="{}.csv"'.format(filename)
        return response

    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "N-grammalar"
    sheet.append(["Iboralar", "Uchrash soni"])
    for phrase, count in rows:
        sheet.append([_safe_export_text(phrase), count])
    output = io.BytesIO()
    workbook.save(output)
    response = HttpResponse(
        output.getvalue(),
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    response["Content-Disposition"] = 'attachment; filename="{}.xlsx"'.format(filename)
    return response
