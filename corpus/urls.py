from django.urls import include, path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("muallif/", views.author, name="author"),
    path("galereya/", views.gallery, name="gallery"),
    path("cover/<int:pk>.svg", views.work_cover, name="work_cover"),
    path("concordance/", views.concordance, name="concordance"),
    path("advanced-search/", views.advanced_search, name="advanced_search"),
    path("works/", views.works, name="works"),
    path("work/<int:pk>/", views.work_detail, name="work_detail"),
    path("lemmalar/", views.lemmalar, name="lemmalar"),
    path("language-statistics/", views.language_stats, name="language_stats"),
    path("language-statistics/work/<int:pk>/", views.language_stats_work, name="language_stats_work"),
    path("language-statistics/export/<str:fmt>/", views.language_stats_export, name="language_stats_export"),
    path("", include("corpus.feature_urls")),
]
