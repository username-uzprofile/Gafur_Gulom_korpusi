from django.contrib.auth.views import LoginView
from django.urls import path

from . import analysis_views, api_views, feature_views

urlpatterns = [
    path("account/register/", feature_views.register, name="register"),
    path("account/login/", LoginView.as_view(template_name="corpus/login.html"), name="login"),
    path("account/logout/", feature_views.logout_view, name="logout"),
    path("account/", feature_views.account_dashboard, name="account_dashboard"),
    path("work/<int:pk>/favorite/", feature_views.favorite_toggle, name="favorite_toggle"),
    path("work/<int:pk>/progress/", feature_views.save_reading_progress, name="save_reading_progress"),
    path("work/<int:pk>/annotations/", feature_views.work_annotations, name="work_annotations"),
    path("work/annotations/<int:pk>/delete/", feature_views.delete_annotation, name="delete_annotation"),
    path("work/highlights/<int:pk>/delete/", feature_views.delete_highlight, name="delete_highlight"),
    path("work/<int:pk>/review/", feature_views.submit_review, name="submit_review"),
    path("analytics/", feature_views.analytics, name="analytics"),
    path("text-analysis/", analysis_views.text_analysis, name="text_analysis"),
    path("text-analysis/export/<str:fmt>/", analysis_views.export_ngrams, name="export_ngrams"),
    path("quiz/", feature_views.quiz, name="quiz"),
    path("api/works/", api_views.api_works, name="api_works"),
    path("api/analytics/", api_views.api_analytics, name="api_analytics"),
    path("api/concordance/", api_views.api_concordance, name="api_concordance"),
]
