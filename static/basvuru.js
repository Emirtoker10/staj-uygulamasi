// Formu doldururken sunucudaki kuralları çağırır ve sonucu alanın altında gösterir.
(() => {
  const form = document.getElementById("basvuru");
  const katki = ["ucret_tutari", "vergi_no", "vergi_dairesi", "banka", "iban"];
  const kutu = ad => form.querySelector(`[data-alan="${ad}"]`);
  const secili = ad => form.elements[ad].value;
  const dolu = ad => [...kutu(ad).querySelectorAll("input, select, textarea")].some(g => /radio|checkbox/.test(g.type) ? g.checked : g.value);
  const bakilan = new Set();  // Henüz gelinmemiş boş alana "zorunlu" denmez.
  let istek, bekleyen;

  function gorunurluk() {
    const donemIci = secili("donem") === "donem_ici";
    for (const ad of ["calisma_gunleri", "ogrenim"]) kutu(ad).hidden = !donemIci;
    for (const ad of ["dersler", "ders_cakismasi"]) kutu(ad).hidden = !donemIci || secili("ogrenim") !== "ders";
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
    kutu("baslama_gerekcesi").hidden = !s.gerekce_gerekli;
    for (const el of form.querySelectorAll("[data-alan]")) {
      const ad = el.dataset.alan;
      const goster = bakilan.has(ad) || dolu(ad);
      const oneri = ad === "bitis" && s.onerilen_bitis ? [`${s.staj_gunu} iş gününün dolduğu gün: ${s.onerilen_bitis}`] : [];
      yaz(ad, goster ? s.hatalar[ad] ?? [] : [], goster ? s.uyarilar[ad] ?? [] : [], oneri);
    }
  }

  form.addEventListener("change", e => {
    if (!e.target.name) return;
    bakilan.add(e.target.closest("[data-alan]").dataset.alan);
    gorunurluk();
    clearTimeout(bekleyen);
    bekleyen = setTimeout(denetle, 150);
  });
  if (form.querySelector(".hatali")) for (const el of form.querySelectorAll("[data-alan]")) bakilan.add(el.dataset.alan);
  // Ders tablosunda boş satırların çoğu kapalıdır; düğme sıradakini açar.
  const dersEkle = form.querySelector("[data-ders-ekle]");
  dersEkle.hidden = false;
  form.querySelectorAll("[data-ders]").forEach((satir, i) => { satir.hidden = i >= dersEkle.dataset.dersEkle; });
  dersEkle.addEventListener("click", () => {
    const [satir, ...kalan] = form.querySelectorAll("[data-ders][hidden]");
    if (!satir) return;
    satir.hidden = false;
    satir.querySelector("input").focus();
    dersEkle.hidden = !kalan.length;
  });
  kutu("baslama_gerekcesi").hidden = !dolu("baslama_gerekcesi");
  gorunurluk();
  denetle();
})();
