from django.db import migrations

NEW = "Özbekça"
OLD = ["Turkiy", "Öz"]


def merge_languages(apps, schema_editor):
    """'Turkiy' va "Öz" tillarini bitta "Özbekça" qatlamiga birlaştiradi (lemmalar yöqolmaydi)."""
    Language = apps.get_model("corpus", "Language")
    Lemma = apps.get_model("corpus", "Lemma")
    target = Language.objects.filter(name=NEW).first()
    for old_name in OLD:
        old = Language.objects.filter(name=old_name).first()
        if old is None:
            continue
        if target is None:
            old.name = NEW
            old.save()
            target = old
            continue
        have = set(Lemma.objects.filter(language=target).values_list("word", "pos"))
        move, drop = [], []
        for lid, word, pos in Lemma.objects.filter(language=old).values_list("id", "word", "pos"):
            if (word, pos) in have:
                drop.append(lid)
            else:
                move.append(lid)
                have.add((word, pos))
        for i in range(0, len(move), 500):
            Lemma.objects.filter(id__in=move[i:i + 500]).update(language=target)
        for i in range(0, len(drop), 500):
            Lemma.objects.filter(id__in=drop[i:i + 500]).delete()
        old.delete()
    if target is not None and target.order != 0:
        target.order = 0
        target.save()


class Migration(migrations.Migration):

    dependencies = [
        ("corpus", "0002_lemma_unique_with_pos"),
    ]

    operations = [
        migrations.RunPython(merge_languages, migrations.RunPython.noop),
    ]