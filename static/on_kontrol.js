// Belge okunurken durumu gösterir ve ikinci isteği önler.
for (const form of document.querySelectorAll("form.on-kontrol")) {
  form.addEventListener("submit", () => {
    form.querySelector("button").disabled = true;
    form.querySelector("[role=status]").hidden = false;
  });
}
// Geri tuşuyla dönülünce düğme kapalı kalmasın.
addEventListener("pageshow", olay => { if (olay.persisted) location.reload(); });
