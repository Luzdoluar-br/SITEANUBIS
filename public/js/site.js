/* Comportamento comum: menu, navegação ao rolar, aparecer ao rolar, novidades. Sem dependências. */
(function () {
  "use strict";
  var nav = document.querySelector(".nav");
  function rolou() { if (nav) nav.classList.toggle("rolou", window.scrollY > 24); }
  rolou(); window.addEventListener("scroll", rolou, { passive: true });

  var hamb = document.querySelector(".hamb"), menu = document.querySelector(".menu");
  if (hamb && menu) {
    hamb.addEventListener("click", function () { var a = menu.classList.toggle("aberto"); hamb.setAttribute("aria-expanded", a ? "true" : "false"); });
    menu.addEventListener("click", function (e) { if (e.target.closest("a")) { menu.classList.remove("aberto"); hamb.setAttribute("aria-expanded", "false"); } });
    document.addEventListener("keydown", function (e) { if (e.key === "Escape") { menu.classList.remove("aberto"); hamb.setAttribute("aria-expanded", "false"); } });
  }

  var itens = document.querySelectorAll(".aparece");
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("vis"); io.unobserve(e.target); } }); }, { threshold: 0.12 });
    itens.forEach(function (i) { io.observe(i); });
  } else itens.forEach(function (i) { i.classList.add("vis"); });

  // novidades (data/novidades.json): só texto, montado com textContent
  var lista = document.getElementById("novidades");
  if (lista) {
    fetch("/data/novidades.json", { cache: "no-cache" }).then(function (r) { return r.ok ? r.json() : []; }).then(function (itens) {
      lista.textContent = "";
      itens.slice(0, 6).forEach(function (n) {
        var li = document.createElement("li"), t = document.createElement("time"), s = document.createElement("strong"), p = document.createElement("p");
        t.textContent = new Date(n.data + "T12:00:00").toLocaleDateString("pt-BR", { day: "2-digit", month: "long", year: "numeric" });
        s.textContent = n.titulo; p.textContent = n.texto;
        if (n.projeto) { var e = document.createElement("span"); e.className = "etq " + n.projeto; e.textContent = n.projeto.toUpperCase(); s.appendChild(e); }
        li.appendChild(t); li.appendChild(s); li.appendChild(p); lista.appendChild(li);
      });
    }).catch(function () { lista.textContent = ""; });
  }

  // convites dos projetos: o botão sempre aparece; fica 'em breve' até a equipe configurar o convite
  var convites = document.querySelectorAll("[data-convite]");
  if (convites.length) {
    fetch("/api/publico/projetos").then(function (r) { return r.json(); }).then(function (j) {
      var por = {}; j.projetos.forEach(function (p) { por[p.slug] = p; });
      convites.forEach(function (a) {
        var p = por[a.getAttribute("data-convite")];
        if (p && /^https:\/\/discord\.(gg|com\/invite)\//.test(p.convite)) { a.href = p.convite; a.removeAttribute("aria-disabled"); a.rel = "noopener"; a.target = "_blank"; }
      });
    }).catch(function () {});
  }
})();
