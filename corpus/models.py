from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.urls import reverse


class Genre(models.Model):
    name = models.CharField("Janr", max_length=60, unique=True)
    order = models.PositiveSmallIntegerField("Tartib", default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Janr"
        verbose_name_plural = "Janrlar"

    def __str__(self):
        return self.name


class Language(models.Model):
    name = models.CharField("Til (etimologiya)", max_length=60, unique=True)
    order = models.PositiveSmallIntegerField("Tartib", default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name = "Til qatlami"
        verbose_name_plural = "Til qatlamlari"

    def __str__(self):
        return self.name


class Lemma(models.Model):
    POS = [
        ("Ot", "Ot"), ("Sifat", "Sifat"), ("Son", "Son"), ("Fe'l", "Fe'l"),
        ("Olmoş", "Olmoş"), ("Raviş", "Raviş"), ("Kömakçi", "Kömakçi"),
        ("Boğlovçi", "Boğlovçi"), ("Yuklama", "Yuklama"), ("Undov", "Undov"),
        ("Modal söz", "Modal söz"), ("Iboralar", "Iboralar"),
        ("Taqlid", "Taqlid"), ("Sifatdoş", "Sifatdoş"),
    ]
    word = models.CharField("Söz", max_length=120, db_index=True)
    language = models.ForeignKey(Language, on_delete=models.PROTECT, verbose_name="Til")
    pos = models.CharField("Söz turkumi", max_length=20, blank=True, choices=POS)

    class Meta:
        ordering = ["word"]
        unique_together = [("word", "language", "pos")]
        verbose_name = "Lemma"
        verbose_name_plural = "Lemmalar"

    def __str__(self):
        return self.word


class Work(models.Model):
    title = models.CharField("Asar nomi", max_length=250)
    genre = models.ForeignKey(Genre, on_delete=models.PROTECT, verbose_name="Janr")
    year = models.PositiveSmallIntegerField("Yozilgan / naşr yili", null=True, blank=True)
    collection = models.CharField("Töplam / manba", max_length=250, blank=True)
    text = models.TextField("Matn", blank=True, help_text="Har bir misra yangi qatordan yoziladi.")
    created_at = models.DateTimeField("Qöşilgan sana", auto_now_add=True)
    updated_at = models.DateTimeField("Sönggi yangilaniş", auto_now=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "Asar"
        verbose_name_plural = "Asarlar"

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("work_detail", args=[self.pk])

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        from .text_utils import rebuild_tokens
        rebuild_tokens(self)


class Token(models.Model):
    """Asar matnidagi har bir söz şakli (konkordans uçun)."""
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="tokens")
    form = models.CharField(max_length=120, db_index=True)
    letter = models.CharField(max_length=3, db_index=True)
    line = models.PositiveIntegerField()
    lemma = models.ForeignKey(Lemma, null=True, blank=True, on_delete=models.SET_NULL)


class DeletedWork(models.Model):
    """Admin orqali öçirilgan asarlar nomi. setup_site / import_works ularni qayta yaratmasligi uçun."""
    title = models.CharField("Asar nomi", max_length=250, unique=True)
    deleted_at = models.DateTimeField("Öçirilgan sana", auto_now_add=True)

    class Meta:
        ordering = ["-deleted_at"]
        verbose_name = "Öçirilgan asar"
        verbose_name_plural = "Öçirilgan asarlar (qayta yaratilmaydi)"

    def __str__(self):
        return self.title


class FavoriteWork(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorite_works")
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="saved_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "work"], name="unique_user_favorite_work"),
        ]


class SearchHistory(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="corpus_searches")
    query = models.CharField(max_length=300)
    mode = models.CharField(max_length=30, default="concordance")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]


class WorkAnnotation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="work_annotations")
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="annotations")
    line = models.PositiveIntegerField()
    body = models.TextField(max_length=5000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["line", "-created_at"]


class QuizAttempt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="quiz_attempts")
    score = models.PositiveSmallIntegerField()
    total = models.PositiveSmallIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class ReadingProgress(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reading_progress")
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="reading_progress")
    line = models.PositiveIntegerField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "work"], name="unique_user_work_progress"),
        ]


class WorkHighlight(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="work_highlights")
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="highlights")
    line = models.PositiveIntegerField()
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["line", "-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "work", "line"], name="unique_user_work_highlight_line"),
        ]


class WorkReview(models.Model):
    STATUS = [
        ("pending", "Kutilmoqda"),
        ("approved", "Tasdiqlangan"),
        ("rejected", "Rad etilgan"),
    ]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="work_reviews")
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    body = models.TextField(max_length=2000)
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "work"], name="unique_user_work_review"),
            models.CheckConstraint(condition=models.Q(rating__gte=1, rating__lte=5), name="work_review_rating_1_to_5"),
        ]


@receiver(post_delete, sender=Work)
def remember_deleted_work(sender, instance, **kwargs):
    """Asar qanday yöl bilan öçirilsa ham (bitta, ommaviy, buyruq) — nomi eslab qolinadi."""
    DeletedWork.objects.get_or_create(title=instance.title)


@receiver(post_save, sender=Work)
def forget_deleted_work(sender, instance, **kwargs):
    """Şu nomli asar qaytadan qöşilsa (admin yoki fayl orqali), belgi olib taşlanadi."""
    DeletedWork.objects.filter(title=instance.title).delete()
