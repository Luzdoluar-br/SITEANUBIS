/* Página de parcerias: formulário (validação no navegador só como conforto; quem valida de verdade é o servidor) e vitrine de parceiros. */
(function () {
  "use strict";
  var form = document.getElementById("form-parceria");
  if (!form) return;
  var botao = document.getElementById("enviar-form"), saida = document.getElementById("resultado-form");

  // ?projeto=vulpus marca o projeto no formulário
  var pre = new URLSearchParams(location.search).get("projeto");
  if (pre) { var c = form.querySelector('input[name="projetos"][value="' + pre.replace(/[^a-z]/g, "") + '"]'); if (c) c.checked = true; }

  function limparErros() {
    form.querySelectorAll("[data-erro]").forEach(function (p) { p.textContent = ""; });
    form.querySelectorAll(".campo.erro").forEach(function (c) { c.classList.remove("erro"); });
  }
  function mostrarErros(campos) {
    var primeiro = null;
    Object.keys(campos || {}).forEach(function (k) {
      var p = form.querySelector('[data-erro="' + k + '"]'); if (!p) return;
      p.textContent = campos[k]; var campo = p.closest(".campo"); if (campo) campo.classList.add("erro");
      if (!primeiro) primeiro = form.querySelector('[name="' + k + '"]') || campo;
    });
    if (primeiro && primeiro.focus) primeiro.focus();
  }
  function aviso(tipo, texto) {
    saida.textContent = ""; var d = document.createElement("div"); d.className = "aviso " + tipo; d.textContent = texto; saida.appendChild(d);
  }
  function dados() {
    var f = new FormData(form);
    return {
      nome_servidor: f.get("nome_servidor"), convite: f.get("convite"), responsavel: f.get("responsavel"), discord: f.get("discord"), descricao: f.get("descricao"),
      tipo_comunidade: f.get("tipo_comunidade"), modalidade: f.get("modalidade") || "", projetos: f.getAll("projetos"), motivo: f.get("motivo"), extra: f.get("extra"),
      concordo: form.querySelector("#concordo").checked, site_web: f.get("site_web")
    };
  }

  form.addEventListener("submit", function (e) {
    e.preventDefault(); limparErros(); saida.textContent = "";
    botao.disabled = true; botao.textContent = "Enviando…";
    fetch("/api/parcerias/solicitar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(dados()) })
      .then(function (r) { return r.json().then(function (j) { return { r: r, j: j }; }); })
      .then(function (x) {
        if (x.r.ok) {
          form.reset();
          aviso("ok", "Pedido recebido! Seu protocolo é " + x.j.protocolo + ". A equipe vai analisar e falar com você pelo Discord.");
          saida.scrollIntoView({ behavior: "smooth", block: "center" });
        } else if (x.j.campos) { mostrarErros(x.j.campos); aviso("mau", x.j.erro || "Revise os campos destacados."); }
        else aviso("mau", x.j.erro || "Não foi possível enviar agora. Tente novamente em instantes.");
      })
      .catch(function () { aviso("mau", "Sem conexão com o servidor. Verifique a internet e tente de novo."); })
      .then(function () { botao.disabled = false; botao.textContent = "Enviar pedido"; });
  });

  // vitrine de parceiros que autorizaram a divulgação
  var vit = document.getElementById("parceiros");
  var ROT = { anubis: "ANÚBIS", vulpus: "VULPUS", sonhe: "SONHE" };
  fetch("/api/publico/parceiros").then(function (r) { return r.json(); }).then(function (j) {
    vit.textContent = "";
    if (!j.parceiros.length) { var s = document.createElement("span"); s.className = "vazio"; s.textContent = "Os parceiros que autorizarem a divulgação pública aparecem aqui."; vit.appendChild(s); return; }
    j.parceiros.forEach(function (p) {
      var c = document.createElement("span"); c.className = "chip-parceiro" + (p.destaque ? " destaque" : ""); c.textContent = p.nome;
      var m = document.createElement("small"); m.textContent = p.projetos.map(function (x) { return ROT[x] || x; }).join(" · "); c.appendChild(m); vit.appendChild(c);
    });
  }).catch(function () { vit.textContent = ""; });
})();
