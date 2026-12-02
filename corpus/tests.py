from io import BytesIO

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import (
    FavoriteWork, Genre, QuizAttempt, ReadingProgress, SearchHistory, Work,
    WorkAnnotation, WorkHighlight, WorkReview,
)


class FeatureWorkflowTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="reader", password="safe-test-password")
        self.other_user = get_user_model().objects.create_user(username="other", password="safe-test-password")
        self.genre = Genre.objects.create(name="Hikoya")
        self.work = Work.objects.create(
            title="Birinchi asar",
            genre=self.genre,
            text="Bu asarda sinov uchun yetarlicha uzun birinchi matn qatori mavjud.\nIkkinchi qator ham mavjud.",
        )
        self.second_work = Work.objects.create(
            title="Ikkinchi asar",
            genre=self.genre,
            text="Ikkinchi asarning mazmunini bildiradigan boshqa uzun matn qatori mavjud.",
        )

    def test_registration_dashboard_and_analytics_pages_render(self):
        self.assertEqual(self.client.get(reverse("login")).status_code, 200)
        self.assertEqual(self.client.get(reverse("analytics")).status_code, 200)
        response = self.client.post(reverse("register"), {
            "username": "new-reader",
            "password1": "Strong-test-password-932!",
            "password2": "Strong-test-password-932!",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse("account_dashboard")).status_code, 200)

    def test_favorite_toggle_is_authenticated_and_idempotent(self):
        url = reverse("favorite_toggle", args=[self.work.pk])
        self.assertEqual(self.client.post(url).status_code, 302)
        self.client.force_login(self.user)
        self.client.post(url)
        self.assertTrue(FavoriteWork.objects.filter(user=self.user, work=self.work).exists())
        self.client.post(url)
        self.assertFalse(FavoriteWork.objects.filter(user=self.user, work=self.work).exists())

    def test_annotations_are_private_and_line_bounded(self):
        self.client.force_login(self.user)
        url = reverse("work_annotations", args=[self.work.pk])
        bad = self.client.post(url, {"line": "999", "body": "outside"})
        self.assertContains(bad, "Qator raqami", status_code=200)
        self.client.post(url, {"line": "1", "body": "Mening shaxsiy izohim"})
        self.assertEqual(WorkAnnotation.objects.filter(user=self.user, work=self.work).count(), 1)

        self.client.force_login(self.other_user)
        response = self.client.get(url)
        self.assertNotContains(response, "Mening shaxsiy izohim")

    def test_search_history_is_scoped_to_logged_in_user(self):
        self.client.force_login(self.user)
        self.client.get(reverse("concordance"), {"q": "sinov", "mode": "exact"})
        self.assertTrue(SearchHistory.objects.filter(user=self.user, query="sinov").exists())
        self.assertFalse(SearchHistory.objects.filter(user=self.other_user).exists())

    def test_quiz_scores_are_calculated_and_saved_on_server(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("quiz"))
        self.assertEqual(response.status_code, 200)
        quiz_data = self.client.session["corpus_quiz_answers"]
        answers = {"answer_" + question_id: str(work_id) for question_id, work_id in quiz_data.items()}
        response = self.client.post(reverse("quiz"), answers)
        attempt = QuizAttempt.objects.get(user=self.user)
        self.assertEqual(attempt.score, attempt.total)
        self.assertContains(response, "Natija")

    def test_read_only_api_rejects_bad_limits_and_supports_search(self):
        response = self.client.get(reverse("api_works"), {"limit": "invalid"})
        self.assertEqual(response.status_code, 400)
        response = self.client.get(reverse("api_concordance"), {"q": "sinov", "mode": "contains"})
        self.assertEqual(response.status_code, 200)
        self.assertIn("results", response.json())

    def test_reading_progress_and_recommendations_use_account_activity(self):
        self.client.force_login(self.user)
        self.client.post(reverse("save_reading_progress", args=[self.work.pk]), {"line": "1"})
        self.assertTrue(ReadingProgress.objects.filter(user=self.user, work=self.work, line=1).exists())
        response = self.client.get(reverse("account_dashboard"))
        self.assertContains(response, self.second_work.title)
        self.assertContains(response, "line-1")

    def test_highlights_are_private_and_can_be_updated(self):
        self.client.force_login(self.user)
        url = reverse("work_annotations", args=[self.work.pk])
        self.client.post(url, {"action": "highlight", "line": "1", "body": "Eslatma"})
        self.client.post(url, {"action": "highlight", "line": "1", "body": "Yangilangan"})
        self.assertEqual(WorkHighlight.objects.filter(user=self.user, work=self.work).count(), 1)
        self.assertEqual(WorkHighlight.objects.get(user=self.user, work=self.work).note, "Yangilangan")
        self.client.force_login(self.other_user)
        self.assertNotContains(self.client.get(reverse("work_detail", args=[self.work.pk])), "highlight-label")

    def test_reviews_require_admin_approval_before_publication(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("work_detail", args=[self.work.pk]))
        self.assertEqual(response.status_code, 200)
        self.client.post(reverse("submit_review", args=[self.work.pk]), {"rating": "5", "body": "Yaxshi asar"})
        review = WorkReview.objects.get(user=self.user, work=self.work)
        self.assertEqual(review.status, "pending")
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("work_detail", args=[self.work.pk])), "Yaxshi asar")
        review.status = "approved"
        review.save()
        self.assertContains(self.client.get(reverse("work_detail", args=[self.work.pk])), "Yaxshi asar")

    def test_text_analysis_comparison_and_exports(self):
        response = self.client.get(reverse("text_analysis"), {
            "n": "2", "work_a": self.work.pk, "work_b": self.second_work.pk,
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Jaccard")
        self.assertContains(response, "5 ta umumiy so‘z shakli")
        self.assertContains(response, "29,4%")
        csv_response = self.client.get(reverse("export_ngrams", args=["csv"]), {"n": "2"})
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("sinov uchun", csv_response.content.decode("utf-8-sig"))
        xlsx_response = self.client.get(reverse("export_ngrams", args=["xlsx"]), {"n": "3"})
        self.assertEqual(
            xlsx_response["Content-Type"],
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        from openpyxl import load_workbook

        sheet = load_workbook(BytesIO(xlsx_response.content), read_only=True).active
        self.assertEqual(sheet["A1"].value, "Iboralar")
        self.assertGreater(sheet.max_row, 1)
