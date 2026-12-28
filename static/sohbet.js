// Soruyu sayfayı yenilemeden gönderir. JavaScript kapalıysa form olağan yoldan çalışır.
(() => {
  const kutu = document.getElementById("soru"), form = document.getElementById("soru-formu");
  const sohbet = () => document.getElementById("sohbet");

  const balon = (sinif, metin) => Object.assign(document.createElement("div"), { className: sinif, textContent: metin });

  async function gonder(olay) {
    if (olay.submitter?.name === "temizle") return;
    olay.preventDefault();
    const dugme = form.querySelector(".dugme");
    if (dugme.disabled || !kutu.value.trim()) return;
    const veri = new FormData(form);
    dugme.disabled = true;
    sohbet().querySelector(".ornekler")?.previousElementSibling.remove();
    sohbet().querySelector(".ornekler")?.remove();
    sohbet().querySelector(".errorlist")?.remove();
    sohbet().append(balon("soru", kutu.value.trim()), balon("cevap ikincil", "Kaynaklara bakıyorum…"));
    sohbet().lastElementChild.scrollIntoView({ block: "nearest" });
    try {
      const cevap = await fetch(location.pathname, { method: "POST", body: veri });
      const yeni = new DOMParser().parseFromString(await cevap.text(), "text/html");
      if (!cevap.ok || !yeni.getElementById("sohbet")) throw new Error(cevap.status);
      sohbet().replaceChildren(...yeni.getElementById("sohbet").childNodes);
      form.querySelector(".islemler").replaceChildren(...yeni.querySelector("#soru-formu .islemler").childNodes);
      kutu.value = yeni.getElementById("soru").value;
      ornekleriBagla();
      [...sohbet().querySelectorAll(".soru")].at(-1)?.scrollIntoView({ block: "start" });
      kutu.focus({ preventScroll: true });
    } catch {
      sohbet().lastElementChild.textContent = "Cevap alınamadı. Bağlantınızı denetleyip yeniden deneyin.";
      dugme.disabled = false;
    }
  }

  function ornekleriBagla() {
    for (const d of document.querySelectorAll(".ornekler button")) d.onclick = () => { kutu.value = d.textContent; form.requestSubmit(); };
  }

  form.addEventListener("submit", gonder);
  kutu.addEventListener("keydown", olay => {
    if (olay.key === "Enter" && !olay.shiftKey && !olay.isComposing) { olay.preventDefault(); form.requestSubmit(); }
  });
  ornekleriBagla();
})();
