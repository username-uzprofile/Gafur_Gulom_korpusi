from django.contrib import admin, messages
from django.urls import path
from django.shortcuts import render, redirect
from .models import DeletedWork, Genre, Language, Lemma, Work, WorkReview
from .text_utils import build_lemma_map, rebuild_tokens, norm
from .management.commands.import_lemmas import LEMMA_SOURCE, clean_db, load_source_entries, reanalyze_all, sync_entries

admin.site.site_header = "Ğafur Ğulom korpusi — boshqaruv"
admin.site.site_title = "Korpus admin"

@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    list_display = ("name", "order")
    list_editable = ("order",)


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin):
    list_display = ("name", "order")
    list_editable = ("order",)


@admin.register(Lemma)
class LemmaAdmin(admin.ModelAdmin):
    list_display = ("word", "language", "pos")
    list_filter = ("language", "pos")
    search_fields = ("word",)
    change_list_template = "admin/corpus/lemma/change_list.html"

    # Lemmalar faqat Excel fayldan keladi: qölda qöşiş/özgartiriş/öçiriş yopiq,
    # çunki keyingi Excel yuklaşda baza baribir fayl bilan tenglaştiriladi.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path('import-excel/', self.admin_site.admin_view(self.import_excel), name='corpus_lemma_import'),
        ]
        return custom_urls + urls

    def import_excel(self, request):
        """Fayl yuklanmaydi: baza faqat serverdagi data/lemmas_starter.xlsx bilan sinxronlanadi."""
        if request.method == "POST":
            try:
                entries, _, _ = load_source_entries()
                res = sync_entries(entries, replace=True)
                noise, dups = clean_db(set(entries))
                res["cleaned"] = len(noise) + len(dups)
                if res["created"] or res["updated"] or res["removed"] or res["cleaned"]:
                    reanalyze_all()
                messages.success(
                    request,
                    f"Muvaffaqiyatli! Yangi: {res['created']}, yangilandi: {res['updated']}, "
                    f"Excelda yöq (öçirildi): {res['removed']}, özgarmadi: {res['unchanged']}. "
                    f"Bitta harfli/takror yozuvlar tozalandi: {res['cleaned']}."
                )
                return redirect("..")
            except Exception as e:
                messages.error(request, f"Xatolik yuz berdi: {e}")

        context = {
            "title": "Lemma bazasini yangilaş",
            "opts": self.model._meta,
            "source_name": LEMMA_SOURCE.name,
            "source_exists": LEMMA_SOURCE.exists(),
        }
        return render(request, "admin/corpus/lemma/import_excel.html", context)


@admin.register(Work)
class WorkAdmin(admin.ModelAdmin):
    list_display = ("title", "genre", "year", "collection", "has_text", "updated_at")
    list_filter = ("genre", "year")
    search_fields = ("title", "collection")
    actions = ["reanalyze"]

    @admin.display(boolean=True, description="Matn bor")
    def has_text(self, obj):
        return bool(obj.text)

    @admin.action(description="Tanlangan asarlarni qayta tahlil qiliş (konkordans)")
    def reanalyze(self, request, queryset):
        lm = build_lemma_map()
        n = sum(rebuild_tokens(w, lm) for w in queryset)
        self.message_user(request, "Tahlil tugadi: %d ta söz şakli." % n, messages.SUCCESS)


@admin.register(WorkReview)
class WorkReviewAdmin(admin.ModelAdmin):
    list_display = ("work", "user", "rating", "status", "created_at")
    list_filter = ("status", "rating", "created_at")
    search_fields = ("work__title", "user__username", "body")
    list_editable = ("status",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(DeletedWork)
class DeletedWorkAdmin(admin.ModelAdmin):
    """Bu röyxatdagi asarlar setup_site va import_works tomonidan qayta yaratilmaydi.
    Asarni qayta tiklamoqçi bölsangiz — şu yerdan yozuvni öçiring."""
    list_display = ("title", "deleted_at")
    search_fields = ("title",)
    readonly_fields = ("deleted_at",)
