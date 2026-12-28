"""Gemini API istemcisi. Belge ön incelemesi (basvuru/onkontrol.py) ve sohbet botu (bilgi/bot.py) kullanır.

Gönderilen içerik Google'a gider ve ücretsiz sürümde Google kullanabilir: gerçek kişisel veri gönderilmez.
"""
import http.client
import json
import time
import urllib.error
import urllib.request

from django.conf import settings

ADRES = "https://generativelanguage.googleapis.com/v1beta/interactions"
SURE = 30  # saniye, model başına
BEKLEMELER = (2, 4, 8)  # saniye; model yoğunken (503) turlar arasında


class GeminiHatasi(Exception):
    """Kullanıcıya gösterilebilir mesaj taşır."""


def acik():
    return bool(settings.GEMINI_ANAHTARI)


def _iste(model, girdi, sema):
    govde = {
        "model": model, "store": False, "input": girdi,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": sema},
        "generation_config": {"thinking_level": "low"},
    }
    istek = urllib.request.Request(ADRES, json.dumps(govde).encode(), {
        "Content-Type": "application/json", "x-goog-api-key": settings.GEMINI_ANAHTARI, "Api-Revision": "2026-05-20"})
    with urllib.request.urlopen(istek, timeout=SURE) as cevap:
        return json.load(cevap)


def _json(cevap):
    if cevap.get("status") != "completed":
        raise ValueError("tamamlanmadı")
    return json.loads("".join(p["text"] for a in cevap["steps"] if a.get("type") == "model_output"
                              for p in a["content"] if p.get("type") == "text"))


def sor(girdi, sema, coz, modeller=None, beklemeler=BEKLEMELER):
    """(coz(gelen JSON), model). Yanıt veremeyen modelden sonrakine geçilir; yoğunluk varsa kısa süre sonra baştan denenir.

    `coz` gelen JSON'u denetler; beklenmeyen biçimde ValueError, KeyError, TypeError ya da AttributeError verebilir.
    """
    kalan, mesaj = list(modeller or settings.GEMINI_MODELLERI), ""
    for bekleme in (0, *beklemeler):
        time.sleep(bekleme)
        for model in list(kalan):
            try:
                return coz(_json(_iste(model, girdi, sema))), model
            except urllib.error.HTTPError as hata:
                if hata.code == 503:
                    mesaj = "Gemini şu an çok yoğun. Birkaç dakika sonra yeniden deneyin."
                    continue
                if hata.code in (401, 403) or b"API_KEY_INVALID" in hata.read():  # geçersiz anahtarda 400 dönüyor
                    mesaj = "Gemini isteği kabul etmedi; API anahtarını denetleyin."
                elif hata.code == 429:  # dakikalık ya da günlük
                    mesaj = "Gemini'nin ücretsiz kullanım sınırı doldu. Birkaç dakika sonra yeniden deneyin; sürerse yarın açılır."
                else:
                    mesaj = f"Gemini yanıt veremedi (hata {hata.code}). Daha sonra yeniden deneyin."
            except (OSError, http.client.HTTPException):  # bağlantı kurulamadı ya da süre doldu
                mesaj = "Gemini'ye ulaşılamadı. Daha sonra yeniden deneyin."
            except (ValueError, KeyError, TypeError, AttributeError):
                mesaj = "Gemini'den anlaşılır bir sonuç gelmedi. Yeniden deneyin."
            kalan.remove(model)
        if not kalan:
            break
    raise GeminiHatasi(mesaj)
