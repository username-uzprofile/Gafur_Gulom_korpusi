from urllib.parse import urlencode
from django import template
from django.urls import reverse
from django.utils.html import escape
from django.utils.safestring import mark_safe
from corpus.text_utils import WORD_RE, norm

register = template.Library()


@register.filter
def linkify_line(line):
    """Matndagi har bir sözni konkordansga havola qiladi."""
    base = reverse("concordance")
    out, pos = [], 0
    for m in WORD_RE.finditer(norm(line)):
        s, e = m.span()
        out.append(escape(line[pos:s]))
        out.append('<a class="w" href="%s?%s">%s</a>' % (
            base, urlencode({"q": m.group(), "mode": "exact"}), escape(line[s:e])))
        pos = e
    out.append(escape(line[pos:]))
    return mark_safe("".join(out))


@register.filter
def pct(value):
    return ("%.1f" % value).replace(".", ",") + "%"


@register.filter
def spaced(value):
    """12345 -> 12 345"""
    try:
        return "{:,}".format(int(value)).replace(",", " ")
    except (TypeError, ValueError):
        return value
