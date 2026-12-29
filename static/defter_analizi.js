// Defteri adım adım okutur ve ilerlemeyi gösterir. JavaScript kapalıysa düğme her basışta bir adım okutur.
(() => {
  const form = document.querySelector("form.defter-analizi"), durum = form.querySelector("[role=status]");
  const dugme = form.querySelector("button");
  form.addEventListener("submit", async olay => {
    olay.preventDefault();
    const veri = new FormData(form);
    veri.append("adim", "1");
    dugme.disabled = true;
    durum.hidden = false;
    durum.textContent = "Sayfalar okunuyor…";
    try {
      for (;;) {
        const cevap = await fetch(form.action, { method: "POST", body: veri });
        if (!cevap.ok) throw new Error(cevap.status);
        const { hata, okunan, toplam, bitti } = await cevap.json();
        if (hata) { durum.textContent = hata + (okunan ? ` ${okunan}/${toplam} sayfa okundu; kaldığı yerden sürdürebilirsiniz.` : ""); break; }
        if (bitti) return location.reload();
        durum.textContent = okunan < toplam ? `${okunan}/${toplam} sayfa okundu…` : "Özet yazılıyor…";
      }
    } catch {
      durum.textContent = "Bağlantı kesildi. Yeniden basın; okunan sayfalar saklandı.";
    }
    dugme.disabled = false;
  });
})();
