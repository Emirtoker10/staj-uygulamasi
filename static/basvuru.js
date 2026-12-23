// Formu doldururken sunucudaki kuralları çağırır ve sonucu alanın altında gösterir.
(() => {
  const form = document.getElementById("basvuru");
  const katki = ["ucret_tutari", "vergi_no", "vergi_dairesi", "banka", "iban"];
  const kutu = ad => form.querySelector(`[data-alan="${ad}"]`);
  const secili = ad => form.elements[ad].value;
  const dolu = ad => [...form.querySelectorAll(`[name="${ad}"]`)].some(g => /radio|checkbox/.test(g.type) ? g.checked : g.value);
  const bakilan = new Set();  // Henüz gelinmemiş boş alana "zorunlu" denmez.
  let istek, bekleyen;

  function gorunurluk() {
    const donemIci = secili("donem") === "donem_ici";
    for (const ad of ["calisma_gunleri", "ders_cakismasi"]) kutu(ad).hidden = !donemIci;
    kutu("yaz_ogretimi").hidden = donemIci;
    const katkiSorulur = secili("ucret") === "True" && secili("yurt_disi") !== "True";
    kutu("devlet_katkisi").hidden = !katkiSorulur;
    for (const ad of katki) kutu(ad).hidden = !(katkiSorulur && secili("devlet_katkisi") === "True");
    kutu("firma_sgk_no").hidden = secili("yurt_disi") === "True" ||
      !(donemIci || (katkiSorulur && secili("devlet_katkisi") === "True"));
  }

  function yaz(ad, hatalar, uyarilar, bilgi) {
    const satirlar = [["errorlist", hatalar], ["uyari", uyarilar], ["helptext", bilgi]].flatMap(([sinif, metinler]) =>
      metinler.map(m => Object.assign(document.createElement("p"), { className: sinif, textContent: m })));
    kutu(ad).querySelector(".bildirim").replaceChildren(...satirlar);
    for (const g of kutu(ad).querySelectorAll("input")) g.setAttribute("aria-invalid", hatalar.length > 0);
  }

  async function denetle() {
    istek?.abort();
    istek = new AbortController();
    let s;
    try {
      const cevap = await fetch(form.dataset.denetle, { method: "POST", body: new FormData(form), signal: istek.signal });
      if (!cevap.ok || cevap.redirected) return;
      s = await cevap.json();
    } catch { return; }  // Bağlantı yoksa form kaydedilirken yine denetlenir.
    for (const el of form.querySelectorAll("[data-alan]")) {
      const ad = el.dataset.alan;
      const goster = bakilan.has(ad) || dolu(ad);
      const oneri = ad === "bitis" && s.onerilen_bitis ? [`${s.staj_gunu} iş gününün dolduğu gün: ${s.onerilen_bitis}`] : [];
      yaz(ad, goster ? s.hatalar[ad] ?? [] : [], goster ? s.uyarilar[ad] ?? [] : [], oneri);
    }
  }

  form.addEventListener("change", e => {
    if (!e.target.name) return;
    bakilan.add(e.target.name);
    gorunurluk();
    clearTimeout(bekleyen);
    bekleyen = setTimeout(denetle, 150);
  });
  if (form.querySelector(".hatali")) for (const el of form.querySelectorAll("[data-alan]")) bakilan.add(el.dataset.alan);
  gorunurluk();
  denetle();
})();
