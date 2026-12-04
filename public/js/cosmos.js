/* Universo da ANÚBIS: buraco negro, planeta e órbitas desenhados em Canvas 2D (sem imagens, sem bibliotecas).
   - Tudo é gerado por código: o planeta e o disco são texturas procedurais criadas uma única vez; por quadro só se compõe e gira.
   - Respeita prefers-reduced-motion (desenha um quadro só), pausa fora da tela/aba, e se o aparelho ficar lento reduz sozinho a qualidade.
   - Sem canvas/JS o CSS mostra um fundo estático (ver .cena-fallback). */
(function () {
  "use strict";
  var TAU = Math.PI * 2;
  var reduzir = window.matchMedia && matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* ---------- ruído ---------- */
  function mulberry(seed) { return function () { seed |= 0; seed = (seed + 0x6D2B79F5) | 0; var t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
  function hash3(x, y, z, s) { var h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 2147483647) ^ Math.imul(s, 1274126177); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 4294967296; }
  function suave(t) { return t * t * (3 - 2 * t); }
  function ruido3(x, y, z, s) {
    var xi = Math.floor(x), yi = Math.floor(y), zi = Math.floor(z), xf = suave(x - xi), yf = suave(y - yi), zf = suave(z - zi);
    var c = function (a, b, d) { return hash3(xi + a, yi + b, zi + d, s); };
    var x00 = c(0, 0, 0) + (c(1, 0, 0) - c(0, 0, 0)) * xf, x10 = c(0, 1, 0) + (c(1, 1, 0) - c(0, 1, 0)) * xf;
    var x01 = c(0, 0, 1) + (c(1, 0, 1) - c(0, 0, 1)) * xf, x11 = c(0, 1, 1) + (c(1, 1, 1) - c(0, 1, 1)) * xf;
    var y0 = x00 + (x10 - x00) * yf, y1 = x01 + (x11 - x01) * yf;
    return y0 + (y1 - y0) * zf;
  }
  function fbm(x, y, z, s, o) { var v = 0, a = 0.5, f = 1; for (var i = 0; i < o; i++) { v += a * ruido3(x * f, y * f, z * f, s + i); f *= 2.03; a *= 0.5; } return v; }
  function mix(a, b, t) { return a + (b - a) * t; }
  function rampa(paradas, t) {
    t = Math.max(0, Math.min(1, t));
    for (var i = 1; i < paradas.length; i++) if (t <= paradas[i][0]) { var p = paradas[i - 1], q = paradas[i], k = (t - p[0]) / (q[0] - p[0]); return [mix(p[1], q[1], k), mix(p[2], q[2], k), mix(p[3], q[3], k)]; }
    var u = paradas[paradas.length - 1]; return [u[1], u[2], u[3]];
  }

  /* ---------- planeta procedural ---------- */
  var PALETAS = {
    anubis: { base: [[0, 6, 16, 40], [0.4, 16, 56, 104], [0.6, 30, 96, 146], [0.8, 74, 128, 150], [1, 150, 176, 168]], quente: [255, 168, 80], atmos: [120, 170, 235], bandas: 0.35, nuvens: 0.85 },
    vulpus: { base: [[0, 40, 14, 8], [0.4, 120, 48, 18], [0.65, 196, 104, 36], [0.85, 232, 156, 66], [1, 248, 208, 138]], quente: [255, 190, 100], atmos: [255, 160, 80], bandas: 0.9 },
    sonhe: { base: [[0, 14, 12, 40], [0.4, 48, 40, 104], [0.65, 104, 88, 168], [0.85, 160, 144, 214], [1, 214, 204, 240]], quente: [220, 190, 255], atmos: [160, 140, 235], bandas: 0.5 }
  };
  // luz vinda do buraco negro: lx,ly em tela (y para baixo); lz = quanto a luz bate de frente
  function criarPlaneta(diam, paleta, luz, semente) {
    var c = document.createElement("canvas"); c.width = c.height = diam; var g = c.getContext("2d");
    var img = g.createImageData(diam, diam), d = img.data, r = diam / 2, L = luz, P = PALETAS[paleta];
    for (var py = 0; py < diam; py++) {
      for (var px = 0; px < diam; px++) {
        var nx = (px + 0.5 - r) / r, ny = (py + 0.5 - r) / r, q = nx * nx + ny * ny, i = (py * diam + px) * 4;
        if (q >= 1) { d[i + 3] = 0; continue; }
        var nz = Math.sqrt(1 - q), borda = Math.min(1, (1 - Math.sqrt(q)) * r / 1.5);
        var u = nx * 2.2 + semente, v = ny * 2.2, w = nz * 2.2;
        var faixa = Math.sin(ny * 7 + fbm(u, v, w, semente, 3) * 4) * 0.5 + 0.5;
        var t = mix(fbm(u * 1.4, v * 1.4, w * 1.4, semente + 9, 5), faixa, P.bandas * 0.55);
        var cor = rampa(P.base, t * 1.15);
        if (P.nuvens) {
          var cn = Math.max(0, Math.min(1, (fbm(u * 1.9 + 4, v * 2.6, w * 1.9, semente + 40, 5) - 0.5) / 0.2)) * P.nuvens;
          cor = [mix(cor[0], 238, cn), mix(cor[1], 242, cn), mix(cor[2], 250, cn)];
        }
        var lam = Math.max(0, nx * L[0] + ny * L[1] + nz * L[2]);
        var luzamb = 0.05;
        var dif = luzamb + Math.pow(lam, 0.8) * 1.35;
        var aro = Math.pow(1 - nz, 2.6);                       // atmosfera na beirada
        var cheio = Math.max(0, nx * L[0] + ny * L[1]);        // lado voltado para o buraco negro
        var rr = cor[0] * dif, gg = cor[1] * dif, bb = cor[2] * dif;
        var q1 = Math.pow(Math.max(0, lam), 2.4) * 0.42;         // brilho quente do disco no hemisfério iluminado
        rr += P.quente[0] * q1; gg += P.quente[1] * q1; bb += P.quente[2] * q1;
        var at = aro * (0.25 + 1.7 * Math.pow(Math.max(0, lam + 0.15), 1.4)) + aro * 0.06;
        rr += P.atmos[0] * at * 0.55; gg += P.atmos[1] * at * 0.55; bb += P.atmos[2] * at * 0.55;
        d[i] = Math.min(255, rr); d[i + 1] = Math.min(255, gg); d[i + 2] = Math.min(255, bb);
        d[i + 3] = 255 * Math.min(1, borda * 1.4 + 0.0);
      }
    }
    g.putImageData(img, 0, 0);
    return c;
  }

  /* ---------- disco de acreção: textura polar, criada uma vez ---------- */
  function criarAnel(tam, semente, rin) {
    // textura quadrada tam×tam; raio 0.5*tam. rin = raio interno relativo. Perfil radial: branco-quente e fino por dentro, laranja e difuso por fora.
    var c = document.createElement("canvas"); c.width = c.height = tam; var g = c.getContext("2d");
    var img = g.createImageData(tam, tam), d = img.data, r = tam / 2, rout = 1.0;
    var quente = [[0, 255, 248, 228], [0.07, 255, 226, 160], [0.26, 255, 164, 66], [0.55, 205, 84, 26], [1, 84, 26, 12]];
    for (var y = 0; y < tam; y++) for (var x = 0; x < tam; x++) {
      var dx = (x + 0.5 - r) / r, dy = (y + 0.5 - r) / r, rad = Math.sqrt(dx * dx + dy * dy), i = (y * tam + x) * 4;
      if (rad < rin || rad > rout) { d[i + 3] = 0; continue; }
      var k = (rad - rin) / (rout - rin);                          // 0 dentro, 1 fora
      var ang = Math.atan2(dy, dx);
      var estria = fbm(Math.cos(ang) * 2.6 + k * 4.0, Math.sin(ang) * 2.6 + k * 4.0, k * 7, semente, 4);
      var fino = ruido3(Math.cos(ang) * 9, Math.sin(ang) * 9, k * 30, semente + 3);
      var br = Math.pow(1 - k, 2.3) * (0.62 + 0.62 * estria) * (0.82 + 0.3 * fino);
      br *= Math.min(1, (rad - rin) / 0.03) * Math.min(1, (rout - rad) / 0.22);
      var cor = rampa(quente, k * 0.9 + (1 - Math.min(1, br * 1.5)) * 0.2);
      d[i] = cor[0]; d[i + 1] = cor[1]; d[i + 2] = cor[2]; d[i + 3] = Math.min(255, 255 * br * 1.5);
    }
    g.putImageData(img, 0, 0);
    return c;
  }

  /* ---------- campo de estrelas ---------- */
  function criarEstrelas(w, h, dpr, semente, densidade) {
    var c = document.createElement("canvas"); c.width = Math.ceil(w * dpr); c.height = Math.ceil(h * dpr); var g = c.getContext("2d"), rnd = mulberry(semente);
    g.scale(dpr, dpr);
    var n = Math.floor(w * h / densidade);
    for (var i = 0; i < n; i++) {
      var x = rnd() * w, y = rnd() * h, m = Math.pow(rnd(), 5), tam = 0.35 + m * 1.7, a = 0.25 + m * 0.75 + rnd() * 0.15;
      var t = rnd(), cor = t < 0.14 ? [255, 214, 170] : t < 0.28 ? [176, 200, 255] : [236, 238, 250];
      g.fillStyle = "rgba(" + cor[0] + "," + cor[1] + "," + cor[2] + "," + Math.min(1, a) + ")";
      g.beginPath(); g.arc(x, y, tam, 0, TAU); g.fill();
      if (m > 0.55) { var gr = g.createRadialGradient(x, y, 0, x, y, tam * 5); gr.addColorStop(0, "rgba(" + cor.join(",") + ",0.22)"); gr.addColorStop(1, "rgba(" + cor.join(",") + ",0)"); g.fillStyle = gr; g.beginPath(); g.arc(x, y, tam * 5, 0, TAU); g.fill(); }
    }
    return c;
  }

  /* ---------- buraco negro ---------- */
  function desenharBuracoNegro(g, cx, cy, R, anel, halo, t, buf, qualidade) {
    // R = raio da sombra (horizonte aparente). Tudo em px de CSS. Ordem: brilho -> parte de trás do disco + halo -> sombra -> parte da frente -> anel de fótons.
    var inclin = 0.23, rext = R * 3.0, B = Math.ceil(R * 6.4), bx = B / 2, bg = buf.getContext("2d"), rot = t * 0.00024;
    var amb = g.createRadialGradient(cx, cy, R * 0.9, cx, cy, R * 5.2);
    amb.addColorStop(0, "rgba(255,160,70,0.16)"); amb.addColorStop(0.3, "rgba(210,100,44,0.06)"); amb.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = amb; g.fillRect(cx - R * 5.2, cy - R * 5.2, R * 10.4, R * 10.4);
    if (buf.width !== B || buf.height !== B) { buf.width = B; buf.height = B; }

    function limpar() { bg.setTransform(1, 0, 0, 1, 0, 0); bg.globalCompositeOperation = "source-over"; bg.clearRect(0, 0, B, B); bg.globalCompositeOperation = "lighter"; }
    function faixa(raioExt, achatar, fase) {
      bg.save(); bg.translate(bx, bx); bg.scale(1, achatar); bg.rotate(fase); bg.drawImage(anel, -raioExt, -raioExt, raioExt * 2, raioExt * 2); bg.restore();
    }
    function metade(parte) {                              // fica só com a metade de trás (-1) ou da frente (1), com transição suave no meio
      var f = Math.max(1.5, R * 0.05), m = bg.createLinearGradient(0, bx - f, 0, bx + f);
      m.addColorStop(0, parte < 0 ? "rgba(0,0,0,1)" : "rgba(0,0,0,0)"); m.addColorStop(1, parte < 0 ? "rgba(0,0,0,0)" : "rgba(0,0,0,1)");
      bg.globalCompositeOperation = "destination-in"; bg.fillStyle = m; bg.fillRect(0, 0, B, B); bg.globalCompositeOperation = "lighter";
    }
    function aureola(raio, fase, alfa) { bg.save(); bg.globalAlpha = alfa; bg.translate(bx, bx); bg.rotate(fase); bg.drawImage(halo, -raio, -raio, raio * 2, raio * 2); bg.restore(); }
    function doppler() {
      bg.globalCompositeOperation = "destination-in";
      var d = bg.createLinearGradient(bx - R * 3.0, 0, bx + R * 3.0, 0);
      d.addColorStop(0, "rgba(0,0,0,1)"); d.addColorStop(0.45, "rgba(0,0,0,0.85)"); d.addColorStop(0.58, "rgba(0,0,0,0.5)"); d.addColorStop(1, "rgba(0,0,0,0.16)");
      bg.fillStyle = d; bg.fillRect(0, 0, B, B); bg.globalCompositeOperation = "source-over";
    }
    function levar() { g.save(); g.globalCompositeOperation = "lighter"; g.drawImage(buf, cx - bx, cy - bx); g.restore(); }

    // atrás: halo lenteado (face de trás do disco, dobrada por cima e por baixo da sombra) + metade de cima da faixa
    limpar();
    faixa(rext, inclin, rot);
    if (qualidade > 0) faixa(rext * 0.9, inclin * 0.97, rot * 1.5 + 2.2);
    metade(-1);
    aureola(R * 1.52, rot * 0.8 + 1.1, 1);
    aureola(R * 1.52, -rot * 0.6 + 4.2, 0.8);
    doppler(); levar();

    // sombra do horizonte
    g.fillStyle = "#000"; g.beginPath(); g.arc(cx, cy, R, 0, TAU); g.fill();

    // frente: metade de baixo da faixa passa por cima da sombra
    limpar();
    faixa(rext, inclin, rot);
    if (qualidade > 0) faixa(rext * 0.9, inclin * 0.97, rot * 1.5 + 2.2);
    metade(1);
    doppler(); levar();

    // anel de fótons: linha fina e quente rente à sombra
    g.save(); g.globalCompositeOperation = "lighter";
    g.shadowColor = "rgba(255,196,120,0.8)"; g.shadowBlur = R * 0.16; g.lineWidth = Math.max(0.8, R * 0.007);
    var pf = g.createLinearGradient(cx - R, cy, cx + R, cy); pf.addColorStop(0, "rgba(255,244,214,0.75)"); pf.addColorStop(1, "rgba(255,196,120,0.3)");
    g.strokeStyle = pf; g.beginPath(); g.arc(cx, cy, R * 1.004, 0, TAU); g.stroke(); g.restore();
  }

  /* ---------- cena ---------- */
  function Cena(canvas) {
    this.cv = canvas; this.g = canvas.getContext("2d", { alpha: true });
    this.tipo = canvas.getAttribute("data-cena") || "hero";
    this.buf = document.createElement("canvas");
    this.t0 = performance.now(); this.visivel = true; this.q = 1; this.lentos = 0; this.ult = 0;
    this.ptr = { x: 0, y: 0, alvoX: 0, alvoY: 0 };
    this.orbitas = []; this.dica = null; this.alvos = []; this.convites = {}; this.cad = null; this.proxCad = 6000 + Math.random() * 6000;
    this.cinturao = criarCinturao(reduzir ? 0 : 64, 21); this.brilhos = criarBrilhos(reduzir ? 0 : 20, 77);
    var self = this;
    this.ro = new ResizeObserver(function () { self.medir(); });
    this.ro.observe(canvas.parentElement || canvas);
    if ("IntersectionObserver" in window) new IntersectionObserver(function (e) { self.visivel = e[0].isIntersecting; if (self.visivel) self.agendar(); }).observe(canvas);
    document.addEventListener("visibilitychange", function () { if (!document.hidden) self.agendar(); });
    if (!reduzir) window.addEventListener("pointermove", function (e) { var b = canvas.getBoundingClientRect(); self.ptr.alvoX = (e.clientX - b.left) / Math.max(1, b.width) - 0.5; self.ptr.alvoY = (e.clientY - b.top) / Math.max(1, b.height) - 0.5; }, { passive: true });
    if (this.tipo === "orrery") {
      canvas.addEventListener("click", function (e) {
        var a = self.alvoEm(e); if (!a) return;
        if (a.slug === "anubis") { var c = self.convites.anubis; if (c) window.open(c, "_blank", "noopener"); return; }
        location.href = a.href;
      });
      canvas.addEventListener("pointermove", function (e) { var a = self.alvoEm(e); canvas.style.cursor = a && (a.slug !== "anubis" || self.convites.anubis) ? "pointer" : "default"; self.dica = a; });
      this.convites = {};
      fetch("/api/publico/projetos").then(function (r) { return r.json(); }).then(function (j) {
        j.projetos.forEach(function (p) { if (/^https:\/\/discord\.(gg|com\/invite)\//.test(p.convite)) self.convites[p.slug] = p.convite; });
      }).catch(function () {});
      canvas.addEventListener("pointerleave", function () { self.dica = null; });
    }
    this.medir();
  }
  Cena.prototype.alvoEm = function (e) {
    var b = this.cv.getBoundingClientRect(), x = e.clientX - b.left, y = e.clientY - b.top;
    for (var i = 0; i < this.alvos.length; i++) { var a = this.alvos[i]; if (Math.hypot(x - a.x, y - a.y) <= a.r + 8) return a; }
    return null;
  };
  Cena.prototype.medir = function () {
    var pai = this.cv.parentElement, w = Math.max(1, pai.clientWidth), h = Math.max(1, pai.clientHeight);
    this.dpr = Math.min(window.devicePixelRatio || 1, this.q > 0 ? 1.75 : 1);
    this.w = w; this.h = h; this.cv.width = Math.floor(w * this.dpr); this.cv.height = Math.floor(h * this.dpr);
    this.cv.style.width = w + "px"; this.cv.style.height = h + "px";
    var estreito = w < 720;
    if (this.tipo === "hero") {
      this.R = Math.min(w * (estreito ? 0.17 : 0.15), h * (estreito ? 0.13 : 0.215));
      this.bx = w * (estreito ? 0.56 : 0.71); this.by = h * (estreito ? 0.25 : 0.42);
      var rp = this.R * (estreito ? 0.72 : 1.02);
      this.px = this.bx - this.R * (estreito ? 2.35 : 2.45); this.py = this.by + this.R * (estreito ? 2.35 : 2.75); this.rp = rp;
      var dx = this.bx - this.px, dy = this.by - this.py, l = Math.hypot(dx, dy);
      this.luz = [dx / l * 0.82, dy / l * 0.82, 0.58];
      this.planeta = criarPlaneta(Math.max(64, Math.round(rp * 2 * this.dpr)), "anubis", this.luz, 3);
      var self0 = this, dir0 = [-0.55, -0.1, 0.83];
      this.mundosH = [
        { cor: "224,144,43", a: this.R * 4.1, fase: 0.8, vel: 0.00011, r: Math.max(5, this.R * 0.22), tex: criarPlaneta(Math.max(24, Math.round(Math.max(5, this.R * 0.22) * 2 * this.dpr)), "vulpus", dir0, 5) },
        { cor: "155,140,217", a: this.R * 5.9, fase: 3.6, vel: 0.000062, r: Math.max(4.5, this.R * 0.19), tex: criarPlaneta(Math.max(24, Math.round(Math.max(4.5, this.R * 0.19) * 2 * this.dpr)), "sonhe", dir0, 11) }
      ];
    } else {
      this.R = Math.min(w * 0.08, h * 0.115); this.bx = w / 2; this.by = h * 0.47;
      this.mundos = [
        { slug: "vulpus", nome: "VULPUS", frase: "Raposas, blocos e uma comunidade que se encontra", href: "/projetos/vulpus/", a: this.R * 4.3, fase: 0.8, vel: 0.00011, r: Math.max(13, this.R * 0.62), cor: "#E0902B" },
        { slug: "sonhe", nome: "SONHE", frase: "Um subúrbio onírico para explorar sem pressa", href: "/projetos/sonhe/", a: this.R * 6.6, fase: 3.6, vel: 0.000062, r: Math.max(12, this.R * 0.54), cor: "#9B8CD9" }
      ];
      var self = this;
      this.mundos.forEach(function (m) {
        var dir = [-0.55, -0.1, 0.83]; m.tex = criarPlaneta(Math.max(48, Math.round(m.r * 2 * self.dpr)), m.slug, dir, m.slug === "vulpus" ? 5 : 11);
      });
      this.mundoEstacao = null;
    }
    this.anel = this.anel || criarAnel(520, 7, 0.34);
    this.halo = this.halo || criarAnel(420, 13, 0.66);
    this.estrelas = criarEstrelas(w * 1.1, h * 1.1, this.dpr, 1234, estreito ? 4200 : 3000);
    this.desenhar(performance.now());
  };

  /* ---------- movimento discreto ---------- */
  function criarCinturao(n, semente) {
    var rnd = mulberry(semente), l = [];
    for (var i = 0; i < n; i++) { var d = 0.93 + rnd() * 0.14; l.push({ d: d, ang: rnd() * TAU, vel: 0.00006 / Math.pow(d, 1.5), tam: 0.8 + rnd() * 1.1, alfa: 0.14 + rnd() * 0.3 }); }
    return l;
  }
  function desenharCinturao(g, l, t, a, ach, lado) {            // lado -1: metade de trás; 1: metade da frente
    g.fillStyle = "rgb(214,192,168)";
    for (var i = 0; i < l.length; i++) {
      var p = l[i], ang = p.ang + t * p.vel, sn = Math.sin(ang);
      if ((sn < 0 ? -1 : 1) !== lado) continue;
      g.globalAlpha = p.alfa * (lado > 0 ? 1 : 0.7);
      g.fillRect(Math.cos(ang) * a * p.d, sn * a * p.d * ach, p.tam, p.tam);
    }
    g.globalAlpha = 1;
  }
  function desenharLua(g, x, y, r) {
    var gr = g.createRadialGradient(x - r * 0.4, y - r * 0.4, 0, x, y, r * 1.25);
    gr.addColorStop(0, "#ece6dc"); gr.addColorStop(1, "#5d5a68");
    g.fillStyle = gr; g.beginPath(); g.arc(x, y, r, 0, TAU); g.fill();
  }
  function criarBrilhos(n, semente) {
    var rnd = mulberry(semente), l = [];
    for (var i = 0; i < n; i++) l.push({ x: rnd(), y: rnd(), fase: rnd() * TAU, vel: 0.0005 + rnd() * 0.0012, tam: 0.8 + rnd() * 0.9 });
    return l;
  }
  Cena.prototype.brilhar = function (g, t, px, py) {
    var l = this.brilhos, w = this.w, h = this.h;
    for (var i = 0; i < l.length; i++) {
      var b = l[i], a = 0.12 + 0.6 * (0.5 + 0.5 * Math.sin(t * b.vel + b.fase)), x = b.x * w - px * 14, y = b.y * h - py * 9;
      g.fillStyle = "rgba(236,238,252," + a.toFixed(3) + ")"; g.beginPath(); g.arc(x, y, b.tam, 0, TAU); g.fill();
      g.fillStyle = "rgba(236,238,252," + (a * 0.16).toFixed(3) + ")"; g.beginPath(); g.arc(x, y, b.tam * 4.2, 0, TAU); g.fill();
    }
  };
  Cena.prototype.cadente = function (g, t) {                    // raríssima: uma a cada 12-24 s
    var c = this.cad, w = this.w, h = this.h;
    if (!c) {
      if (t < this.proxCad) return;
      this.cad = c = { x: w * (0.15 + Math.random() * 0.45), y: h * (0.05 + Math.random() * 0.25), t0: t, dur: 1300, dx: w * 0.2, dy: h * 0.11 };
    }
    var k = (t - c.t0) / c.dur;
    if (k >= 1) { this.cad = null; this.proxCad = t + 12000 + Math.random() * 12000; return; }
    var x = c.x + c.dx * k, y = c.y + c.dy * k, a = Math.sin(k * Math.PI) * 0.5, gr = g.createLinearGradient(x, y, x - c.dx * 0.16, y - c.dy * 0.16);
    gr.addColorStop(0, "rgba(240,244,255," + a.toFixed(3) + ")"); gr.addColorStop(1, "rgba(240,244,255,0)");
    g.strokeStyle = gr; g.lineWidth = 1.3; g.beginPath(); g.moveTo(x, y); g.lineTo(x - c.dx * 0.16, y - c.dy * 0.16); g.stroke();
  };
  Cena.prototype.agendar = function () { if (!this.rodando && this.visivel && !reduzir) { this.rodando = true; var s = this; requestAnimationFrame(function f(t) { if (!s.visivel || document.hidden) { s.rodando = false; return; } s.quadro(t); requestAnimationFrame(f); }); } };
  Cena.prototype.quadro = function (t) {
    if (this.ult) { var dt = t - this.ult; if (dt > 42) this.lentos++; else if (this.lentos > 0) this.lentos -= 0.2; }
    this.ult = t;
    if (this.lentos > 40 && this.q > 0) { this.q = 0; this.lentos = 0; this.medir(); }       // aparelho lento: menos resolução e menos camadas
    this.ptr.x += (this.ptr.alvoX - this.ptr.x) * 0.04; this.ptr.y += (this.ptr.alvoY - this.ptr.y) * 0.04;
    this.desenhar(t);
  };
  Cena.prototype.desenhar = function (t) {
    var g = this.g, w = this.w, h = this.h, dpr = this.dpr, px = this.ptr.x, py = this.ptr.y;
    g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h);
    // estrelas com paralaxe leve
    g.globalAlpha = 1; g.drawImage(this.estrelas, -w * 0.05 - px * 14, -h * 0.05 - py * 9, w * 1.1, h * 1.1);
    var t1 = t - this.t0;
    if (!reduzir) { this.brilhar(g, t1, px, py); this.cadente(g, t1); }
    if (this.tipo === "hero") this.heroi(g, t1, px, py); else this.orrery(g, t1, px, py);
  };
  Cena.prototype.heroi = function (g, t, px, py) {
    var R = this.R, bx = this.bx - px * 8, by = this.by - py * 5, ach = 0.27, self = this, ocultos = this.q > 0 ? 1 : 0;
    // órbitas discretas, cinturão fraquinho e os mundos pequenos (os de trás, antes do buraco)
    g.save(); g.translate(bx, by); g.rotate(-0.06); g.lineWidth = 1;
    this.mundosH.forEach(function (m) { g.strokeStyle = "rgba(" + m.cor + ",0.13)"; g.beginPath(); g.ellipse(0, 0, m.a, m.a * ach, 0, 0, TAU); g.stroke(); });
    if (ocultos) desenharCinturao(g, this.cinturao, t, R * 5.0, ach, -1);
    var pos = this.mundosH.map(function (m) { var ang = t * m.vel + m.fase; return { m: m, x: Math.cos(ang) * m.a, y: Math.sin(ang) * m.a * ach, sn: Math.sin(ang) }; });
    function mundo(o) {
      var r = o.m.r * (0.9 + 0.1 * o.sn), gl = g.createRadialGradient(o.x, o.y, r * 0.8, o.x, o.y, r * 2.4);
      gl.addColorStop(0, "rgba(" + o.m.cor + ",0.3)"); gl.addColorStop(1, "rgba(" + o.m.cor + ",0)");
      g.fillStyle = gl; g.beginPath(); g.arc(o.x, o.y, r * 2.4, 0, TAU); g.fill();
      g.drawImage(o.m.tex, o.x - r, o.y - r, r * 2, r * 2);
    }
    pos.filter(function (o) { return o.sn < 0; }).forEach(mundo);
    g.restore();
    desenharBuracoNegro(g, bx, by, R, this.anel, this.halo, t, this.buf, this.q);
    g.save(); g.translate(bx, by); g.rotate(-0.06);
    pos.filter(function (o) { return o.sn >= 0; }).forEach(mundo);
    if (ocultos) desenharCinturao(g, this.cinturao, t, R * 5.0, ach, 1);
    g.restore();
    // planeta em primeiro plano, iluminado pelo disco, com uma lua
    var cx = this.px - px * 16, cy = this.py - py * 10 + Math.sin(t * 0.0004) * 1.2, rp = this.rp;
    var la = t * 0.00045 + 1.2, lx = Math.cos(la) * rp * 1.75, ly = Math.sin(la) * rp * 0.5 - rp * 0.15, lr = Math.max(3, rp * 0.13);
    if (Math.sin(la) < 0) desenharLua(g, cx + lx, cy + ly, lr);
    var halo = g.createRadialGradient(cx, cy, rp * 0.92, cx, cy, rp * 1.4);
    halo.addColorStop(0, "rgba(130,180,240,0.34)"); halo.addColorStop(1, "rgba(130,180,240,0)");
    g.fillStyle = halo; g.beginPath(); g.arc(cx, cy, rp * 1.4, 0, TAU); g.fill();
    g.drawImage(this.planeta, cx - rp, cy - rp, rp * 2, rp * 2);
    if (Math.sin(la) >= 0) desenharLua(g, cx + lx, cy + ly, lr * 1.12);
  };
  Cena.prototype.orrery = function (g, t, px, py) {
    var R = this.R, cx = this.bx, cy = this.by + R * 0.1, ach = 0.4, self = this, ocultos = this.q > 0 ? 1 : 0; this.alvos = [];
    this.mundos.forEach(function (m) {
      g.strokeStyle = m.cor + "30"; g.lineWidth = 1; g.beginPath(); g.ellipse(cx, cy, m.a, m.a * ach, 0, 0, TAU); g.stroke();
      // rastro curto atrás do mundo
      var ang = t * m.vel + m.fase;
      for (var k = 0; k < 14; k++) {
        var a0 = ang - (k + 1) * 0.045, a1 = ang - k * 0.045;
        g.strokeStyle = m.cor + ("0" + Math.round(70 * (1 - k / 14)).toString(16)).slice(-2); g.lineWidth = 1.6;
        g.beginPath(); g.moveTo(cx + Math.cos(a0) * m.a, cy + Math.sin(a0) * m.a * ach); g.lineTo(cx + Math.cos(a1) * m.a, cy + Math.sin(a1) * m.a * ach); g.stroke();
      }
    });
    var atras = [], frente = [];
    this.mundos.forEach(function (m) {
      var ang = t * m.vel + m.fase, x = cx + Math.cos(ang) * m.a, y = cy + Math.sin(ang) * m.a * ach, esc = 0.86 + 0.14 * Math.sin(ang);
      var o = { m: m, x: x, y: y, esc: esc }; (Math.sin(ang) < 0 ? atras : frente).push(o);
    });
    var desenharMundo = function (o) {
      var r = o.m.r * o.esc, hover = self.dica && self.dica.slug === o.m.slug, vulpus = o.m.slug === "vulpus";
      // aura: a da VULPUS é quente e crepita; a do SONHE respira devagar
      var respira = vulpus ? 1 + Math.sin(t * 0.004) * 0.04 + Math.sin(t * 0.011) * 0.03 : 1 + Math.sin(t * 0.0013) * 0.14;
      var raioAura = r * (hover ? 2.7 : 1.95) * respira;
      var gr = g.createRadialGradient(o.x, o.y, r * 0.8, o.x, o.y, raioAura); gr.addColorStop(0, o.m.cor + (hover ? "66" : "38")); gr.addColorStop(1, o.m.cor + "00");
      g.fillStyle = gr; g.beginPath(); g.arc(o.x, o.y, raioAura, 0, TAU); g.fill();
      // luas: VULPUS tem uma e um anel dourado inclinado (a "estola" da raposa); SONHE tem duas, uma maior e outra miúda
      var luas = vulpus ? [{ v: 0.0007, f: o.m.fase * 3, a: 2.0, k: 0.2 }] : [{ v: 0.0005, f: 1.1, a: 2.1, k: 0.2 }, { v: 0.0011, f: 4.0, a: 1.55, k: 0.11 }];
      var ls = luas.map(function (l) { var la = t * l.v + l.f; return { x: o.x + Math.cos(la) * r * l.a, y: o.y + Math.sin(la) * r * l.a * 0.34, sn: Math.sin(la), r: Math.max(2, r * l.k) }; });
      ls.forEach(function (l) { if (l.sn < 0) desenharLua(g, l.x, l.y, l.r); });
      if (vulpus) { g.save(); g.translate(o.x, o.y); g.rotate(-0.32); g.strokeStyle = "rgba(245,185,66,0.55)"; g.lineWidth = Math.max(1, r * 0.07); g.beginPath(); g.ellipse(0, 0, r * 1.55, r * 0.34, 0, Math.PI, TAU); g.stroke(); g.restore(); }
      g.drawImage(o.m.tex, o.x - r, o.y - r, r * 2, r * 2);
      if (vulpus) {
        g.save(); g.translate(o.x, o.y); g.rotate(-0.32); g.strokeStyle = "rgba(245,185,66,0.85)"; g.lineWidth = Math.max(1, r * 0.07); g.beginPath(); g.ellipse(0, 0, r * 1.55, r * 0.34, 0, 0, Math.PI); g.stroke(); g.restore();
        // brasas que sobem e somem
        for (var k = 0; k < 7; k++) { var ph = ((t * 0.00045 + k / 7) % 1), bx = o.x + Math.sin(k * 2.4 + t * 0.001) * r * 0.9, by = o.y - r * 0.6 - ph * r * 1.8; g.fillStyle = "rgba(255," + (150 + (k % 3) * 25) + ",70," + (0.7 * (1 - ph)).toFixed(3) + ")"; g.beginPath(); g.arc(bx, by, Math.max(0.8, r * 0.05 * (1 - ph * 0.5)), 0, TAU); g.fill(); }
      } else {
        // cintilações de sonho em volta
        for (var q = 0; q < 6; q++) { var ang = q * 1.05 + t * 0.0002, dist = r * (1.5 + (q % 3) * 0.35), a2 = 0.15 + 0.6 * (0.5 + 0.5 * Math.sin(t * 0.0021 + q * 1.7)), sx = o.x + Math.cos(ang) * dist, sy = o.y + Math.sin(ang) * dist * 0.8, tam = Math.max(1.2, r * 0.09);
          g.strokeStyle = "rgba(200,190,255," + a2.toFixed(3) + ")"; g.lineWidth = 1; g.beginPath(); g.moveTo(sx - tam, sy); g.lineTo(sx + tam, sy); g.moveTo(sx, sy - tam); g.lineTo(sx, sy + tam); g.stroke(); }
      }
      ls.forEach(function (l) { if (l.sn >= 0) desenharLua(g, l.x, l.y, l.r * 1.1); });
      self.alvos.push({ slug: o.m.slug, href: o.m.href, x: o.x, y: o.y, r: r * 1.3, nome: o.m.nome, frase: o.m.frase });
      g.font = "600 11px Sora, system-ui, sans-serif"; g.textAlign = "center"; g.fillStyle = hover ? "#fff" : "rgba(235,232,245,0.78)";
      g.fillText(o.m.nome, o.x, o.y + r + 16);
    };
    if (ocultos) { g.save(); g.translate(cx, cy); desenharCinturao(g, this.cinturao, t, R * 5.4, ach, -1); g.restore(); }
    atras.forEach(desenharMundo);
    desenharBuracoNegro(g, cx, cy, R, this.anel, this.halo, t, this.buf, this.q);
    frente.forEach(desenharMundo);
    if (ocultos) { g.save(); g.translate(cx, cy); desenharCinturao(g, this.cinturao, t, R * 5.4, ach, 1); g.restore(); }
    var anubisHover = this.dica && this.dica.slug === "anubis";
    this.alvos.push({ slug: "anubis", href: "", x: cx, y: cy, r: R * 1.35, nome: "ANÚBIS", frase: this.convites.anubis ? "Organização matriz · clique para entrar no servidor" : "Organização matriz · o convite chega em breve" });
    if (anubisHover) {
      var gl = g.createRadialGradient(cx, cy, R * 1.05, cx, cy, R * 2.3); gl.addColorStop(0, "rgba(255,190,90,0.28)"); gl.addColorStop(1, "rgba(255,190,90,0)");
      g.fillStyle = gl; g.beginPath(); g.arc(cx, cy, R * 2.3, 0, TAU); g.fill();
    }
    g.font = "600 11px Sora, system-ui, sans-serif"; g.textAlign = "center"; g.fillStyle = anubisHover ? "#fff" : "rgba(245,185,66,0.9)";
    if (!anubisHover) g.fillText("ANÚBIS", cx, cy - R * 1.95);   // no hover o cartão já traz o nome
    if (this.dica) this.cartao(g, this.dica);
  };
  Cena.prototype.cartao = function (g, a) {                     // cartão de dica ao passar o mouse
    g.font = "400 11px Inter, system-ui, sans-serif"; var t1 = a.nome, t2 = a.frase || "", w = Math.max(g.measureText(t2).width, 120) + 28, h = 46, x = Math.min(Math.max(8, a.x - w / 2), this.w - w - 8), y;
    // buraco negro: cartão acima; planetas: abaixo (não cobre o centro); inverte se faltar espaço
    if (a.slug === "anubis") { y = a.y - a.r - h - 14; if (y < 6) y = a.y + a.r + 14; }
    else { y = a.y + a.r + 28; if (y + h > this.h - 6) y = a.y - a.r - h - 14; }
    g.save(); g.fillStyle = "rgba(10,12,22,0.92)"; g.strokeStyle = "rgba(255,255,255,0.14)"; g.lineWidth = 1;
    g.beginPath(); if (g.roundRect) g.roundRect(x, y, w, h, 12); else g.rect(x, y, w, h); g.fill(); g.stroke();
    g.textAlign = "left"; g.fillStyle = "#fff"; g.font = "600 12px Sora, system-ui, sans-serif"; g.fillText(t1, x + 14, y + 19);
    g.fillStyle = "rgba(220,220,235,0.8)"; g.font = "400 11px Inter, system-ui, sans-serif"; g.fillText(t2, x + 14, y + 36); g.restore();
  };

  function cena2d(c, cenas) {
    try { var s = new Cena(c); cenas.push(s); s.agendar(); c.parentElement.classList.add("cena-ativa"); }
    catch (e) { c.parentElement.classList.add("cena-fallback"); }
  }
  function temWebGL() {
    try { var t = document.createElement("canvas"); return !!(window.WebGLRenderingContext && (t.getContext("webgl2") || t.getContext("webgl"))); } catch (e) { return false; }
  }
  function iniciar() {
    var cenas = [];
    document.querySelectorAll("canvas[data-cena]").forEach(function (c) {
      if (c.getAttribute("data-cena") === "orrery" && !reduzir && temWebGL()) {   // sistema orbital em 3D (WebGL); a versão 2D fica de reserva
        var opc = { convites: {}, frases: { vulpus: "Raposas, blocos e uma comunidade que se encontra", sonhe: "Um subúrbio onírico para explorar sem pressa" } };
        fetch("/api/publico/projetos").then(function (r) { return r.json(); }).then(function (j) {
          j.projetos.forEach(function (p) { if (/^https:\/\/discord\.(gg|com\/invite)\//.test(p.convite)) opc.convites[p.slug] = p.convite; });
        }).catch(function () {});
        import("/js/orrery3d.js").then(function (m) { window.__orrery3d = m.montar(c, opc); c.parentElement.classList.add("cena-ativa", "cena-3d"); })
          .catch(function () { var n = c.cloneNode(false); c.parentNode.replaceChild(n, c); cena2d(n, cenas); });
        return;
      }
      cena2d(c, cenas);
    });
    window.__cenas = cenas;
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar); else iniciar();
})();
