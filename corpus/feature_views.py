import random
import uuid

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.db.models import Count
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .models import (
    FavoriteWork, QuizAttempt, ReadingProgress, SearchHistory, Token, Work,
    WorkAnnotation, WorkHighlight, WorkReview,
)


def register(request):
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("account_dashboard")
    return render(request, "corpus/register.html", {"form": form})


@login_required
def account_dashboard(request):
    seen_genres = list(FavoriteWork.objects.filter(user=request.user).values_list("work__genre_id", flat=True))
    seen_genres.extend(
        ReadingProgress.objects.filter(user=request.user).values_list("work__genre_id", flat=True)
    )
    from collections import Counter
    genre_weights = Counter(seen_genres)
    seen_work_ids = set(FavoriteWork.objects.filter(user=request.user).values_list("work_id", flat=True))
    seen_work_ids.update(ReadingProgress.objects.filter(user=request.user).values_list("work_id", flat=True))
    candidates = list(
        Work.objects.exclude(pk__in=seen_work_ids).select_related("genre")
        .annotate(token_count=Count("tokens"))
    )
    recommendations = sorted(
        candidates,
        key=lambda work: (-genre_weights.get(work.genre_id, 0), -work.token_count, work.title),
    )[:6]
    return render(request, "corpus/account.html", {
        "favorites": FavoriteWork.objects.filter(user=request.user).select_related("work", "work__genre")[:50],
        "searches": SearchHistory.objects.filter(user=request.user)[:50],
        "attempts": QuizAttempt.objects.filter(user=request.user)[:10],
        "progress_items": ReadingProgress.objects.filter(user=request.user).select_related("work")[:10],
        "recommendations": recommendations,
    })


@login_required
@require_POST
def logout_view(request):
    logout(request)
    return redirect("home")


@login_required
@require_POST
def favorite_toggle(request, pk):
    work = get_object_or_404(Work, pk=pk)
    favorite, created = FavoriteWork.objects.get_or_create(user=request.user, work=work)
    if not created:
        favorite.delete()
    return redirect("work_detail", pk=work.pk)


@login_required
@require_POST
def save_reading_progress(request, pk):
    work = get_object_or_404(Work, pk=pk)
    try:
        line = int(request.POST.get("line", ""))
    except (TypeError, ValueError):
        line = 0
    if not 1 <= line <= len(work.text.splitlines()):
        messages.error(request, "Qator raqami asar matni chegarasida bo‘lishi kerak.")
        return redirect("work_detail", pk=work.pk)
    ReadingProgress.objects.update_or_create(
        user=request.user, work=work, defaults={"line": line},
    )
    messages.success(request, "O‘qish joyingiz saqlandi.")
    return redirect("{}#line-{}".format(reverse("work_detail", args=[work.pk]), line))


@login_required
def work_annotations(request, pk):
    work = get_object_or_404(Work, pk=pk)
    error = ""
    if request.method == "POST":
        try:
            line = int(request.POST.get("line", ""))
        except (TypeError, ValueError):
            line = 0
        body = request.POST.get("body", "").strip()
        line_count = len(work.text.splitlines())
        if not 1 <= line <= line_count:
            error = "Qator raqami asar matni chegarasida bo‘lishi kerak."
        elif request.POST.get("action") == "highlight":
            if len(body) > 500:
                error = "Belgi izohi 500 belgidan oshmasligi kerak."
            else:
                WorkHighlight.objects.update_or_create(
                    user=request.user, work=work, line=line, defaults={"note": body},
                )
                messages.success(request, "Matn qatori shaxsiy belgilaringizga saqlandi.")
                return redirect("work_annotations", pk=work.pk)
        elif not body:
            error = "Izoh matnini kiriting."
        elif len(body) > 5000:
            error = "Izoh 5000 belgidan oshmasligi kerak."
        else:
            WorkAnnotation.objects.create(user=request.user, work=work, line=line, body=body)
            messages.success(request, "Shaxsiy izoh saqlandi.")
            return redirect("work_annotations", pk=work.pk)

    annotations = WorkAnnotation.objects.filter(user=request.user, work=work)
    highlights = WorkHighlight.objects.filter(user=request.user, work=work)
    lines = work.text.splitlines()
    rows = [{
        "annotation": annotation,
        "excerpt": lines[annotation.line - 1] if 0 < annotation.line <= len(lines) else "",
    } for annotation in annotations]
    highlight_rows = [{
        "highlight": highlight,
        "excerpt": lines[highlight.line - 1] if 0 < highlight.line <= len(lines) else "",
    } for highlight in highlights]
    return render(request, "corpus/work_annotations.html", {
        "work": work,
        "rows": rows,
        "highlights": highlight_rows,
        "line_count": len(lines),
        "error": error,
    })


@login_required
@require_POST
def delete_annotation(request, pk):
    annotation = get_object_or_404(WorkAnnotation, pk=pk, user=request.user)
    work_id = annotation.work_id
    annotation.delete()
    messages.success(request, "Izoh o‘chirildi.")
    return redirect("work_annotations", pk=work_id)


@login_required
@require_POST
def delete_highlight(request, pk):
    highlight = get_object_or_404(WorkHighlight, pk=pk, user=request.user)
    work_id = highlight.work_id
    highlight.delete()
    messages.success(request, "Belgilangan qator o‘chirildi.")
    return redirect("work_annotations", pk=work_id)


@login_required
@require_POST
def submit_review(request, pk):
    work = get_object_or_404(Work, pk=pk)
    try:
        rating = int(request.POST.get("rating", ""))
    except (TypeError, ValueError):
        rating = 0
    body = request.POST.get("body", "").strip()
    if rating not in range(1, 6):
        messages.error(request, "Baho 1 dan 5 gacha bo‘lishi kerak.")
    elif not body or len(body) > 2000:
        messages.error(request, "Sharh 1–2000 belgi oralig‘ida bo‘lishi kerak.")
    else:
        WorkReview.objects.update_or_create(
            user=request.user,
            work=work,
            defaults={"rating": rating, "body": body, "status": "pending"},
        )
        messages.success(request, "Sharhingiz admin tasdig‘iga yuborildi.")
    return redirect("work_detail", pk=work.pk)


def analytics(request):
    total_tokens = Token.objects.count()
    unique_forms = Token.objects.values("form").distinct().count() if total_tokens else 0
    top_words = list(
        Token.objects.values("form").annotate(count=Count("id"))
        .order_by("-count", "form")[:15]
    )
    pos_stats = list(
        Token.objects.values("lemma__pos").annotate(count=Count("id"))
        .order_by("-count", "lemma__pos")
    )
    return render(request, "corpus/analytics.html", {
        "work_count": Work.objects.count(),
        "total_tokens": total_tokens,
        "unique_forms": unique_forms,
        "lemma_count": Token.objects.filter(lemma__isnull=False).values("lemma_id").distinct().count(),
        "top_words": top_words,
        "pos_stats": pos_stats,
    })


def _quiz_sources():
    sources = []
    for work in Work.objects.exclude(text="").order_by("title"):
        candidates = [
            line.strip() for line in work.text.splitlines()
            if len(line.strip()) >= 35 and not line.lstrip().startswith("#")
        ]
        if candidates:
            sources.append((work, candidates))
    return sources


@login_required
def quiz(request):
    if request.method == "POST":
        answer_map = request.session.pop("corpus_quiz_answers", None)
        question_data = request.session.pop("corpus_quiz_questions", None)
        if not answer_map or not question_data:
            return HttpResponseBadRequest("Test seansi topilmadi. Yangi viktorinani boshlang.")
        score = sum(
            request.POST.get("answer_" + question_id) == str(correct_id)
            for question_id, correct_id in answer_map.items()
        )
        total = len(answer_map)
        attempt = QuizAttempt.objects.create(user=request.user, score=score, total=total)
        return render(request, "corpus/quiz.html", {
            "result": attempt,
            "questions": question_data,
            "submitted": True,
        })

    sources = _quiz_sources()
    if len(sources) < 2:
        return render(request, "corpus/quiz.html", {"available": False})

    selected_sources = random.sample(sources, min(5, len(sources)))
    questions = []
    answer_map = {}
    for work, lines in selected_sources:
        question_id = uuid.uuid4().hex
        other_works = [item[0] for item in sources if item[0].pk != work.pk]
        distractors = random.sample(other_works, min(3, len(other_works)))
        choices = [{"id": item.pk, "title": item.title} for item in [work, *distractors]]
        random.shuffle(choices)
        answer_map[question_id] = work.pk
        questions.append({
            "id": question_id,
            "excerpt": random.choice(lines)[:240],
            "choices": choices,
        })

    request.session["corpus_quiz_answers"] = answer_map
    request.session["corpus_quiz_questions"] = questions
    return render(request, "corpus/quiz.html", {"questions": questions, "available": True})
