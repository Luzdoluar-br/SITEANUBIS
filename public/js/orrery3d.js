/* Sistema orbital em 3D (WebGL / three.js) da página Ecossistema.
   Buraco negro no centro (ANÚBIS) com disco de acreção e anel de luz, VULPUS e SONHE em órbitas inclinadas, luas, cinturão de poeira e estrelas com profundidade.
   Arraste para girar a câmera; passe o mouse (ou toque) nos mundos: VULPUS e SONHE abrem a página do projeto, o buraco negro abre o convite da ANÚBIS.
   Sem inline: shaders e texturas são gerados aqui. Pausa fora da tela e com a aba escondida, reduz a qualidade sozinho se o aparelho ficar lento.
   Se algo falhar, quem chamou (cosmos.js) volta para a versão 2D. */
import * as THREE from "./vendor/three.module.min.js";

const TAU = Math.PI * 2;

// ------------------------------------------------------------------ ruído (texturas procedurais, sem emenda na horizontal)
function hash(x, y, s) { const h = Math.sin(x * 127.1 + y * 311.7 + s * 74.7) * 43758.5453; return h - Math.floor(h); }
function ruido(x, y, s, per) {
  const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi, u = xf * xf * (3 - 2 * xf), v = yf * yf * (3 - 2 * yf);
  const m = (i) => ((i % per) + per) % per;
  const a = hash(m(xi), yi, s), b = hash(m(xi + 1), yi, s), c = hash(m(xi), yi + 1, s), d = hash(m(xi + 1), yi + 1, s);
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}
function fbm(x, y, s, per) { let t = 0, a = 0.5, p = per; for (let o = 0; o < 4; o++) { t += a * ruido(x * (1 << o), y * (1 << o), s + o, p * (1 << o)); a *= 0.5; } return t; }
const mix = (a, b, t) => a + (b - a) * t;
const suave = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };

function texturaPlaneta(tipo) {
  const W = 512, H = 256, cv = document.createElement("canvas"); cv.width = W; cv.height = H;
  const g = cv.getContext("2d"), img = g.createImageData(W, H), d = img.data;
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) {
    const u = i / W, v = j / H; let r, gr, b;
    if (tipo === "vulpus") {                                   // faixas quentes, com tempestade
      const dist = fbm(u * 5, v * 3, 3, 5) * 1.5, banda = 0.5 + 0.5 * Math.sin((v * 11 + dist) * Math.PI);
      const t = suave(0.1, 0.9, banda * 0.75 + fbm(u * 9, v * 6, 8, 9) * 0.35);
      r = mix(190, 255, t); gr = mix(78, 196, t); b = mix(28, 112, t);
      const dx = (u - 0.3 + 1.5) % 1 - 0.5, dy = (v - 0.62) * 2, tem = Math.exp(-(dx * dx * 60 + dy * dy * 18));
      r = mix(r, 255, tem * 0.5); gr = mix(gr, 214, tem * 0.5); b = mix(b, 150, tem * 0.5);
    } else {                                                   // nuvens oníricas, lilás e azul
      const n = fbm(u * 5 + fbm(u * 3, v * 3, 1, 3) * 1.4, v * 4, 5, 5), t = suave(0.25, 0.8, n);
      r = mix(70, 150, t); gr = mix(52, 128, t); b = mix(168, 232, t);
      const w = suave(0.58, 0.8, fbm(u * 10 + n * 2, v * 6, 11, 10));
      r = mix(r, 236, w * 0.6); gr = mix(gr, 228, w * 0.6); b = mix(b, 255, w * 0.6);
    }
    const polo = 1 - 0.45 * suave(0.78, 1, Math.abs(v - 0.5) * 2); const k = (j * W + i) * 4;
    d[k] = r * polo; d[k + 1] = gr * polo; d[k + 2] = b * polo; d[k + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return t;
}

function texturaBrilho(cor) {
  const cv = document.createElement("canvas"); cv.width = cv.height = 128; const g = cv.getContext("2d");
  const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64); gr.addColorStop(0, cor + "ff"); gr.addColorStop(0.25, cor + "66"); gr.addColorStop(1, cor + "00");
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128); const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace; return t;
}

function rotulo(texto, cor) {
  const cv = document.createElement("canvas"); cv.width = 256; cv.height = 64; const g = cv.getContext("2d");
  g.font = "600 30px Sora, system-ui, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = cor; g.shadowColor = "rgba(0,0,0,.9)"; g.shadowBlur = 8; g.fillText(texto, 128, 34);
  const t = new THREE.CanvasTexture(cv); t.colorSpace = THREE.SRGBColorSpace;
  const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, transparent: true, depthTest: false, depthWrite: false })); s.scale.set(2.6, 0.65, 1); s.renderOrder = 20; return s;
}

// ------------------------------------------------------------------ shaders
const VERT_PLANO = "varying vec3 vP; void main(){ vP = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }";
const RUIDO_GLSL = "float h(vec2 p){ return fract(sin(dot(p, vec2(127.1,311.7))) * 43758.5453); } float n(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f); return mix(mix(h(i), h(i+vec2(1.0,0.0)), f.x), mix(h(i+vec2(0.0,1.0)), h(i+vec2(1.0,1.0)), f.x), f.y); }";

const FRAG_DISCO = `uniform float uT, uIn, uOut; varying vec3 vP; ${RUIDO_GLSL}
void main(){
  float r = length(vP.xy), a = atan(vP.y, vP.x), k = clamp((r - uIn) / (uOut - uIn), 0.0, 1.0);
  float giro = a + uT * (0.9 / (0.25 + k * 1.6));
  float tex = n(vec2(giro * 2.0, k * 5.0)) * 0.6 + n(vec2(giro * 5.0 - k * 3.0, k * 11.0)) * 0.4;
  float dop = 0.55 + 0.6 * cos(a - 0.6);
  float borda = smoothstep(0.0, 0.05, k) * (1.0 - smoothstep(0.3, 1.0, k));
  vec3 cor = mix(vec3(1.0, 0.40, 0.07), vec3(1.0, 0.93, 0.74), pow(1.0 - k, 2.2));
  float al = borda * (0.3 + tex * 0.95) * dop;
  gl_FragColor = vec4(cor * 1.25, al);
}`;
const FRAG_ANEL = `uniform float uIn, uOut; varying vec3 vP;
void main(){
  float r = length(vP.xy), a = atan(vP.y, vP.x), k = clamp((r - uIn) / (uOut - uIn), 0.0, 1.0);
  float fino = exp(-pow((k - 0.06) * 11.0, 2.0)), halo = exp(-k * 3.4) * 0.4, dop = 0.62 + 0.5 * cos(a - 0.6);
  float al = (fino * 1.15 + halo) * dop * (1.0 - smoothstep(0.82, 1.0, k));
  gl_FragColor = vec4(mix(vec3(1.0, 0.5, 0.12), vec3(1.0, 0.95, 0.8), fino), al);
}`;
const FRAG_ANEL_PLANETA = `uniform vec3 uC; uniform float uIn, uOut; varying vec3 vP; ${RUIDO_GLSL}
void main(){
  float r = length(vP.xy), k = clamp((r - uIn) / (uOut - uIn), 0.0, 1.0);
  float faixa = 0.55 + 0.45 * n(vec2(k * 28.0, 1.7)), vao = 1.0 - 0.85 * step(0.52, k) * step(k, 0.6);
  float al = faixa * vao * smoothstep(0.0, 0.06, k) * (1.0 - smoothstep(0.88, 1.0, k)) * 0.8;
  gl_FragColor = vec4(uC, al);
}`;
const VERT_ATM = "varying vec3 vN, vV; void main(){ vN = normalize(normalMatrix * normal); vec4 mv = modelViewMatrix * vec4(position, 1.0); vV = normalize(-mv.xyz); gl_Position = projectionMatrix * mv; }";
const FRAG_ATM = "uniform vec3 uC; uniform float uI; varying vec3 vN, vV; void main(){ float f = pow(1.0 - abs(dot(vN, vV)), 3.0); gl_FragColor = vec4(uC, f * uI); }";
const VERT_PONTOS = "attribute float aS, aF; attribute vec3 aC; uniform float uT, uPx, uEsc; varying vec3 vC; varying float vA; void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mv; float tw = 0.7 + 0.3 * sin(uT * aF + aS * 40.0); gl_PointSize = max(1.0, aS * uPx * tw * (uEsc / -mv.z)); vC = aC; vA = tw; }";
const FRAG_PONTOS = "varying vec3 vC; varying float vA; void main(){ float d = length(gl_PointCoord - 0.5); gl_FragColor = vec4(vC, smoothstep(0.5, 0.0, d) * vA); }";

function pontos(n, gerar, esc, px, uT) {
  const pos = new Float32Array(n * 3), s = new Float32Array(n), f = new Float32Array(n), c = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { const o = gerar(i); pos.set(o.p, i * 3); s[i] = o.s; f[i] = o.f || 1.2; c.set(o.c, i * 3); }
  const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.BufferAttribute(pos, 3)); geo.setAttribute("aS", new THREE.BufferAttribute(s, 1));
  geo.setAttribute("aF", new THREE.BufferAttribute(f, 1)); geo.setAttribute("aC", new THREE.BufferAttribute(c, 3));
  const mat = new THREE.ShaderMaterial({ uniforms: { uT, uPx: { value: px }, uEsc: { value: esc } }, vertexShader: VERT_PONTOS, fragmentShader: FRAG_PONTOS, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending });
  const p = new THREE.Points(geo, mat); p.frustumCulled = false; return p;
}

// ------------------------------------------------------------------ cena
export function montar(canvas, opcoes) {
  const container = canvas.parentElement.parentElement || canvas.parentElement;   // .orrery
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setClearColor(0x000000, 0);
  canvas.style.width = "100%"; canvas.style.height = "100%"; canvas.style.touchAction = "pan-y"; canvas.style.cursor = "grab";
  const pequena = Math.min(container.clientWidth, window.innerWidth) < 640;
  let escalaPx = Math.min(window.devicePixelRatio || 1, pequena ? 1.5 : 2);
  const uT = { value: 0 }, px = pequena ? 1.3 : 1.7;

  const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(38, 2, 0.1, 400);

  // luz do buraco negro (quente) + um fio de luz fria para a face escura não sumir
  const luz = new THREE.PointLight(0xffb06a, 3.0, 0, 0); scene.add(luz);
  scene.add(new THREE.AmbientLight(0x7f88c8, 0.7));
  const enchimento = new THREE.DirectionalLight(0xc4caff, 1.0); scene.add(enchimento);   // luz fria vinda da câmera: o lado de cá dos mundos não fica preto

  // estrelas: casca esférica distante, com cores levemente quentes e frias
  const estrelas = pontos(pequena ? 1500 : 2800, () => {
    const u = Math.random() * 2 - 1, a = Math.random() * TAU, rr = Math.sqrt(1 - u * u), R = 45 + Math.random() * 90, q = Math.random();
    const c = q < 0.15 ? [1, 0.82, 0.62] : q < 0.35 ? [0.74, 0.82, 1] : [0.95, 0.95, 1];
    return { p: [rr * Math.cos(a) * R, u * R, rr * Math.sin(a) * R], s: 0.35 + Math.pow(Math.random(), 3) * 1.6, f: 0.6 + Math.random() * 2.2, c };
  }, 60, px, uT); scene.add(estrelas);
  for (const [cor, x, y, z, e] of [["#5b3fb0", -40, 12, -70, 85], ["#d2691e", 48, -14, -80, 95]]) {   // duas nebulosas muito discretas, para dar profundidade
    const n = new THREE.Sprite(new THREE.SpriteMaterial({ map: texturaBrilho(cor), transparent: true, opacity: 0.16, depthWrite: false, blending: THREE.AdditiveBlending })); n.position.set(x, y, z); n.scale.set(e, e * 0.6, 1); scene.add(n);
  }

  // ---------------- buraco negro
  const buraco = new THREE.Group(); scene.add(buraco);
  const horizonte = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 48), new THREE.MeshBasicMaterial({ color: 0x000000 })); buraco.add(horizonte);
  const matDisco = new THREE.ShaderMaterial({ uniforms: { uT, uIn: { value: 1.25 }, uOut: { value: 3.6 } }, vertexShader: VERT_PLANO, fragmentShader: FRAG_DISCO, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
  const disco = new THREE.Mesh(new THREE.RingGeometry(1.25, 3.6, 160, 1), matDisco); disco.rotation.x = -Math.PI / 2 + 0.05; disco.rotation.y = 0.04; buraco.add(disco);
  const matAnel = new THREE.ShaderMaterial({ uniforms: { uIn: { value: 1.0 }, uOut: { value: 2.4 } }, vertexShader: VERT_PLANO, fragmentShader: FRAG_ANEL, transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending });
  const anel = new THREE.Mesh(new THREE.RingGeometry(1.0, 2.4, 128, 1), matAnel); anel.renderOrder = 5; buraco.add(anel);       // sempre de frente: a luz "dobrada" em volta da sombra
  const brilho = new THREE.Sprite(new THREE.SpriteMaterial({ map: texturaBrilho("#ffa04a"), transparent: true, opacity: 0.45, depthWrite: false, blending: THREE.AdditiveBlending })); brilho.scale.set(7, 7, 1); brilho.renderOrder = 4; buraco.add(brilho);
  const nomeBuraco = rotulo("ANÚBIS", "#f5b942"); nomeBuraco.position.set(0, 3.1, 0); buraco.add(nomeBuraco);
  const hitBuraco = new THREE.Mesh(new THREE.SphereGeometry(1.9, 16, 12), new THREE.MeshBasicMaterial({ visible: false })); buraco.add(hitBuraco);

  // ---------------- cinturão de poeira entre as órbitas
  const cinturao = pontos(pequena ? 500 : 900, () => {
    const a = Math.random() * TAU, r = 6.5 + (Math.random() + Math.random() - 1) * 0.5;
    return { p: [Math.cos(a) * r, (Math.random() - 0.5) * 0.25, Math.sin(a) * r], s: 0.4 + Math.random() * 0.9, f: 1 + Math.random() * 2, c: [0.72, 0.62, 0.55] };
  }, 24, px, uT); scene.add(cinturao);

  // ---------------- mundos
  const alvos = [], pivots = [];
  const frases = opcoes.frases;
  function criarMundo(c) {
    const orbita = new THREE.Group(); orbita.rotation.x = c.incl; orbita.rotation.z = c.incl2; scene.add(orbita);
    const linha = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(Array.from({ length: 200 }, (_, i) => new THREE.Vector3(Math.cos(i / 200 * TAU) * c.a, 0, Math.sin(i / 200 * TAU) * c.a))), new THREE.LineBasicMaterial({ color: c.corHex, transparent: true, opacity: 0.2 }));
    orbita.add(linha);
    const pivot = new THREE.Group(); orbita.add(pivot); pivot.rotation.y = c.fase;
    const g = new THREE.Group(); g.position.x = c.a; pivot.add(g);
    const corpo = new THREE.Mesh(new THREE.SphereGeometry(c.r, 56, 40), new THREE.MeshStandardMaterial({ map: texturaPlaneta(c.slug), roughness: 0.92, metalness: 0 }));
    corpo.rotation.z = c.inclina; g.add(corpo);
    const atm = new THREE.Mesh(new THREE.SphereGeometry(c.r * 1.09, 40, 28), new THREE.ShaderMaterial({ uniforms: { uC: { value: new THREE.Color(c.corHex) }, uI: { value: 0.9 } }, vertexShader: VERT_ATM, fragmentShader: FRAG_ATM, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending })); g.add(atm);
    const nome = rotulo(c.nome, "#ebe8f5"); nome.position.set(0, -c.r * 1.9, 0); g.add(nome);
    const hit = new THREE.Mesh(new THREE.SphereGeometry(c.r * 1.7, 14, 10), new THREE.MeshBasicMaterial({ visible: false })); g.add(hit);
    const m = { ...c, href: "/projetos/" + c.slug + "/", orbita, pivot, g, corpo, atm, nome, hit, esc: 1, luas: [], extra: null };
    if (c.slug === "vulpus") {                                                       // anel dourado e brasas que sobem
      const anelP = new THREE.Mesh(new THREE.RingGeometry(c.r * 1.5, c.r * 2.15, 96, 1), new THREE.ShaderMaterial({ uniforms: { uC: { value: new THREE.Color(0xf5b942) }, uIn: { value: c.r * 1.5 }, uOut: { value: c.r * 2.15 } }, vertexShader: VERT_PLANO, fragmentShader: FRAG_ANEL_PLANETA, transparent: true, depthWrite: false, side: THREE.DoubleSide }));
      anelP.rotation.x = -Math.PI / 2 + 0.38; anelP.rotation.y = -0.2; g.add(anelP);
      const brasas = pontos(12, (i) => ({ p: [0, 0, 0], s: 1.2, f: 3, c: [1, 0.6 + (i % 3) * 0.1, 0.28] }), 32, px, uT); g.add(brasas); m.extra = brasas;
    } else {                                                                         // cintilações de sonho
      const grupo = new THREE.Group(); g.add(grupo);
      const brilhos = pontos(10, (i) => { const a = i * 0.63, d = c.r * (1.5 + (i % 3) * 0.32); return { p: [Math.cos(a) * d, (Math.random() - 0.5) * c.r * 1.3, Math.sin(a) * d], s: 1.4, f: 1.5 + Math.random() * 2, c: [0.82, 0.76, 1] }; }, 30, px, uT);
      grupo.add(brilhos); m.extra = grupo;
    }
    for (const l of c.luas) {                                                        // luas
      const piv = new THREE.Group(); piv.rotation.x = l.incl; g.add(piv);
      const lua = new THREE.Mesh(new THREE.SphereGeometry(c.r * l.k, 24, 18), new THREE.MeshStandardMaterial({ color: 0xb9b6c4, roughness: 1 })); lua.position.x = c.r * l.a; piv.add(lua);
      m.luas.push({ piv, v: l.v, f: l.f });
    }
    alvos.push(m); pivots.push(pivot); return m;
  }
  criarMundo({ slug: "vulpus", nome: "VULPUS", corHex: 0xe0902b, a: 5.4, r: 0.78, incl: 0.1, incl2: -0.06, fase: 2.2, v: 0.2, spin: 0.35, inclina: 0.25, luas: [{ a: 2.2, k: 0.2, v: 0.8, f: 1, incl: 0.5 }] });
  criarMundo({ slug: "sonhe", nome: "SONHE", corHex: 0x9b8cd9, a: 8.6, r: 0.7, incl: -0.16, incl2: 0.08, fase: 5.0, v: 0.11, spin: 0.25, inclina: -0.3, luas: [{ a: 2.3, k: 0.2, v: 0.55, f: 0, incl: 0.3 }, { a: 1.75, k: 0.11, v: 1.1, f: 2, incl: -0.6 }] });
  const porSlug = {}; alvos.forEach((m) => { porSlug[m.slug] = m; m.hit.userData.slug = m.slug; }); hitBuraco.userData.slug = "anubis";
  const alvosHit = [hitBuraco, ...alvos.map((m) => m.hit)];

  // ---------------- câmera: balanço lento + arraste
  let az = 0, el = 0.42, dist = 16, userAz = 0, userEl = 0, velAz = 0, arrastando = false, ocioso = 0;
  function ajustar() {
    const w = container.clientWidth, h = container.clientHeight; if (!w || !h) return;
    renderer.setPixelRatio(escalaPx); renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix();
    const t = Math.tan((camera.fov * Math.PI) / 360) * camera.aspect;
    dist = Math.max(17, 12.4 / Math.max(t, 0.2));
  }
  new ResizeObserver(ajustar).observe(container); ajustar();

  // ---------------- interação
  const dica = document.createElement("div"); dica.className = "dica3d"; dica.innerHTML = "<b></b><span></span>"; container.appendChild(dica);
  const arraste = document.createElement("div"); arraste.className = "arraste3d"; arraste.textContent = "arraste para girar"; container.appendChild(arraste);
  const ray = new THREE.Raycaster(), pt = new THREE.Vector2(); let sobre = null, ini = null;
  const convites = opcoes.convites;
  function quem(e) {
    const r = canvas.getBoundingClientRect(); pt.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(pt, camera);
    const h = ray.intersectObjects(alvosHit, false)[0]; return h ? h.object.userData.slug : null;
  }
  function mostrar(slug, e) {
    sobre = slug; canvas.style.cursor = slug && (slug !== "anubis" || convites.anubis) ? "pointer" : (arrastando ? "grabbing" : "grab");
    if (!slug) { dica.classList.remove("vis"); return; }
    const f = slug === "anubis" ? (convites.anubis ? "Organização matriz · clique para entrar no servidor" : "Organização matriz · o convite chega em breve") : frases[slug];
    dica.firstChild.textContent = slug === "anubis" ? "ANÚBIS" : porSlug[slug].nome; dica.lastChild.textContent = f;
    const r = container.getBoundingClientRect(), w = dica.offsetWidth || 220;
    dica.style.left = Math.min(Math.max(8, e.clientX - r.left - w / 2), r.width - w - 8) + "px"; dica.style.top = Math.min(e.clientY - r.top + 22, r.height - 64) + "px"; dica.classList.add("vis");
  }
  canvas.addEventListener("pointerdown", (e) => { ini = { x: e.clientX, y: e.clientY, az: userAz, el: userEl, mov: false }; canvas.setPointerCapture(e.pointerId); });
  canvas.addEventListener("pointermove", (e) => {
    if (ini && e.pointerType !== "mouse" ? ini : (ini && e.buttons)) {
      const dx = e.clientX - ini.x, dy = e.clientY - ini.y;
      if (!ini.mov && Math.hypot(dx, dy) > 6) { ini.mov = true; arrastando = true; arraste.classList.add("some"); dica.classList.remove("vis"); canvas.style.cursor = "grabbing"; }
      if (ini.mov) { const novo = ini.az - dx * 0.006; velAz = novo - userAz; userAz = novo; userEl = Math.min(0.55, Math.max(-0.3, ini.el + dy * 0.004)); }
    } else if (e.pointerType === "mouse") mostrar(quem(e), e);
  });
  function soltar(e) {
    const clique = ini && !ini.mov; ini = null; arrastando = false; canvas.style.cursor = "grab";
    if (clique && e.type === "pointerup") {
      const s = quem(e); if (!s) return;
      if (s === "anubis") { if (convites.anubis) window.open(convites.anubis, "_blank", "noopener"); else mostrar(s, e); return; }
      if (e.pointerType !== "mouse" && sobre !== s) { mostrar(s, e); return; }       // no toque: o primeiro toque mostra o cartão, o segundo abre
      location.href = porSlug[s].href;
    }
  }
  canvas.addEventListener("pointerup", soltar); canvas.addEventListener("pointercancel", soltar);
  canvas.addEventListener("pointerleave", () => { if (!arrastando) mostrar(null); });

  // ---------------- laço
  let visivel = true, rodando = false, ultimo = 0, lentos = 0, t0 = performance.now(), emb = 0;
  new IntersectionObserver((es) => { visivel = es[0].isIntersecting; agendar(); }, { threshold: 0.02 }).observe(container);
  document.addEventListener("visibilitychange", agendar);
  function agendar() { if (!rodando && visivel && !document.hidden) { rodando = true; ultimo = 0; requestAnimationFrame(quadro); } }
  const alvoCam = new THREE.Vector3(), vtmp = new THREE.Vector3(), rotulos = [nomeBuraco, ...alvos.map((m) => m.nome)];
  function quadro(agora) {
    if (!visivel || document.hidden) { rodando = false; return; }
    const dt = ultimo ? Math.min(0.05, (agora - ultimo) / 1000) : 0.016; if (ultimo) { if (agora - ultimo > 36) lentos++; else if (lentos > 0) lentos -= 0.25; } ultimo = agora;
    if (lentos > 50 && escalaPx > 1) { escalaPx = Math.max(1, escalaPx - 0.25); lentos = 0; ajustar(); }
    const t = (agora - t0) / 1000; uT.value = t;
    if (!arrastando) { velAz *= 0.94; userAz += velAz * 0.5; ocioso += dt; } else ocioso = 0;
    az = Math.sin(t * 0.08) * 0.38 + userAz; el = 0.42 + userEl + Math.sin(t * 0.05) * 0.05;
    camera.position.set(dist * Math.cos(el) * Math.sin(az), dist * Math.sin(el), dist * Math.cos(el) * Math.cos(az)); camera.lookAt(alvoCam);
    enchimento.position.copy(camera.position);
    for (const rt of rotulos) { rt.getWorldPosition(vtmp); const d = vtmp.distanceTo(camera.position) * 0.165; rt.scale.set(d, d * 0.25, 1); }   // rótulos com tamanho constante na tela
    anel.quaternion.copy(camera.quaternion); disco.rotation.z += dt * 0.02;
    cinturao.rotation.y += dt * 0.025; estrelas.rotation.y += dt * 0.0025;
    for (const m of alvos) {
      m.pivot.rotation.y += dt * m.v * 0.5; m.corpo.rotation.y += dt * m.spin;
      const sobreEste = sobre === m.slug, alvoEsc = sobreEste ? 1.14 : 1; m.esc += (alvoEsc - m.esc) * 0.14; m.g.scale.setScalar(m.esc);
      m.atm.material.uniforms.uI.value += ((sobreEste ? 2.0 : 0.9 + Math.sin(t * (m.slug === "vulpus" ? 4 : 1.3)) * (m.slug === "vulpus" ? 0.12 : 0.25)) - m.atm.material.uniforms.uI.value) * 0.12;
      for (const l of m.luas) { l.piv.rotation.y += dt * l.v * 0.6; }
      if (m.slug === "vulpus") {
        const a = m.extra.geometry.attributes, r = m.r;
        for (let i = 0; i < 12; i++) { const p = (t * 0.28 + i / 12) % 1; a.position.setXYZ(i, Math.sin(i * 2.4 + t) * r * 0.9, r * 0.6 + p * r * 1.8, Math.cos(i * 2.4 + t) * r * 0.5); a.aS.setX(i, 1.4 * (1 - p)); }
        a.position.needsUpdate = true; a.aS.needsUpdate = true;
      } else m.extra.rotation.y += dt * 0.12;
    }
    const bh = sobre === "anubis"; brilho.material.opacity += ((bh ? 0.8 : 0.45) - brilho.material.opacity) * 0.1; nomeBuraco.visible = !bh;
    renderer.render(scene, camera);
    requestAnimationFrame(quadro);
  }
  // o buraco negro e os mundos também respondem ao teclado pelo menu da página; aqui só o visual
  agendar();
  return { renderer, scene, camera, alvos, desenhar: () => renderer.render(scene, camera) };
}
