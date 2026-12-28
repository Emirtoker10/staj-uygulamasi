from django import template
from django.utils.html import escape, urlize
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def bicimle(metin):
    """Düz metni HTML yapar: "- " ile başlayan satırlar madde, adresler bağlantı olur. HTML yazılamaz."""
    parcalar, maddeler = [], []

    def listeyi_kapat():
        if maddeler:
            parcalar.append(f"<ul>{''.join(maddeler)}</ul>")
            maddeler.clear()

    for satir in (s.strip() for s in metin.splitlines()):
        if satir.startswith("- "):
            maddeler.append(f"<li>{urlize(escape(satir[2:]), nofollow=True)}</li>")
        else:
            listeyi_kapat()
            if satir:
                parcalar.append(f"<p>{urlize(escape(satir), nofollow=True)}</p>")
    listeyi_kapat()
    return mark_safe("".join(parcalar))
