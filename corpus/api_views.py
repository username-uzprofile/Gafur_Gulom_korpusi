from django.db.models import Count
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from .models import Token, Work
from .text_utils import norm


def _bounded_int(value, default, minimum, maximum):
    if value is None:
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    if not minimum <= parsed <= maximum:
        return None
    return parsed


@require_GET
def api_works(request):
    limit = _bounded_int(request.GET.get("limit"), 50, 1, 100)
    offset = _bounded_int(request.GET.get("offset"), 0, 0, 1000000)
    if limit is None or offset is None:
        return JsonResponse({"error": "limit 1–100, offset 0–1000000 oralig‘idagi butun son bo‘lishi kerak."}, status=400)
    qs = Work.objects.select_related("genre").order_by("id")
    results = [{
        "id": work.pk,
        "title": work.title,
        "genre": work.genre.name,
        "year": work.year,
        "collection": work.collection,
    } for work in qs[offset:offset + limit]]
    return JsonResponse({"count": qs.count(), "limit": limit, "offset": offset, "results": results})


@require_GET
def api_analytics(request):
    total_tokens = Token.objects.count()
    return JsonResponse({
        "works": Work.objects.count(),
        "tokens": total_tokens,
        "unique_forms": Token.objects.values("form").distinct().count() if total_tokens else 0,
        "lemmas": Token.objects.filter(lemma__isnull=False).values("lemma_id").distinct().count(),
        "top_words": list(
            Token.objects.values("form").annotate(count=Count("id"))
            .order_by("-count", "form")[:20]
        ),
    })


@require_GET
def api_concordance(request):
    query = norm(request.GET.get("q", "")).strip()
    mode = request.GET.get("mode", "exact")
    if not query:
        return JsonResponse({"error": "q parametri majburiy."}, status=400)
    if len(query) > 120:
        return JsonResponse({"error": "q 120 belgidan oshmasligi kerak."}, status=400)
    if mode not in {"exact", "prefix", "contains"}:
        return JsonResponse({"error": "mode exact, prefix yoki contains bo‘lishi kerak."}, status=400)
    lookup = {"exact": "form__exact", "prefix": "form__startswith", "contains": "form__contains"}[mode]
    qs = Token.objects.filter(**{lookup: query}).select_related("work", "work__genre").order_by("work_id", "line")
    total = qs.count()
    return JsonResponse({
        "query": query,
        "mode": mode,
        "count": total,
        "results": [{
            "work_id": token.work_id,
            "work": token.work.title,
            "genre": token.work.genre.name,
            "line": token.line,
            "form": token.form,
        } for token in qs[:100]],
        "truncated": total > 100,
    })
