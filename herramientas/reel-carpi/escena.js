/* Reel de producto con Carpi hablando y animado, sin créditos de video: cada cuadro se dibuja con `cuadro(t)`.
   Lo que se ve sale de guion.json, que arma agente/reel_carpi.py. Las fotos son las del producto en uso. */
import { preparar, POSES } from "./carpi.js";
const R = await (await fetch("/guion.json")).json(), $ =(c, p = document.body, t = "div") => { const e = document.createElement(t); e.className = c; p.append(e); return e; };
const lim = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), sale = (x) => 1 - Math.pow(1 - lim(x), 3), rebota = (x) => { x = lim(x); return 1 + 2.4 * Math.pow(x - 1, 3) + 1.4 * Math.pow(x - 1, 2); }, mez = (a, b, k) => a + (b - a) * k;
const px = (e, o) => { for (const k in o) e.style[k] = typeof o[k] === "number" && !["opacity", "zIndex"].includes(k) ? o[k] + "px" : o[k]; };
const imgs = new Map(), foto = (s) => { if (!imgs.has(s)) { const i = new Image(); i.src = s; imgs.set(s, i.decode().then(() => i)); } return imgs.get(s); };
// ---- voz: cada línea se reparte en palabras; la boca sale de las sílabas (o del audio, cuando esté)
const PAL = R.palabras.map((p, i) => ({ ...p, i, l: R.dice[p.n] }));
const grupos = []; for (const p of PAL) { const g = grupos.at(-1), largo = g ? g.map((x) => x.p).join(" ").length + p.p.length : 99; if (g && g[0].l === p.l && g.length < 3 && largo < 15 && !/[.?!…,:]$/.test(g.at(-1).p)) g.push(p); else grupos.push([p]); }
function boca(t) { if (R.volumen) return 0.12 + 0.95 * (R.volumen[Math.round(t * 30)] ?? 0); const q = PAL.find((x) => t >= x.t && t < x.f); if (!q) return 0.12; const s = Math.max(1, (q.p.match(/[aeiouáéíóúü]+/gi) ?? []).length), k = ((t - q.t) / (q.f - q.t)) * s, v = (q.p.match(/[aeiouáéíóúü]+/gi) ?? ["e"])[Math.min(s - 1, Math.floor(k))] ?? "e"; return 0.14 + Math.sin(Math.PI * (k % 1)) * (/[aáoó]/i.test(v) ? 1 : /[eé]/i.test(v) ? 0.8 : 0.55); }
const habla = (t) => PAL.some((x) => t >= x.t - 0.05 && t < x.f + 0.12);
// ---- fondo pintado: cielo, sol y lomas
function cielo(l, t, q) { const c = l.getContext("2d"), W = 1080, H = 1920, g = c.createLinearGradient(0, 0, 0, H), P = { tarde: ["#12404b", "#5a7b78", "#f0a45c", "#f6c88a"], noche: ["#01271c", "#033b2a", "#06553c", "#0a6a4b"], dia: ["#6fb9d6", "#a9d9e6", "#dff1ea", "#f6f0d8"] }[q]; P.forEach((x, i) => g.addColorStop(i / 3 * (q === "noche" ? 1 : 0.72), x)); c.fillStyle = g; c.fillRect(0, 0, W, H);
  if (q === "noche") { const r = c.createRadialGradient(540, 760, 60, 540, 760, 980); r.addColorStop(0, "rgb(18 130 92 / .55)"); r.addColorStop(1, "rgb(18 130 92 / 0)"); c.fillStyle = r; c.fillRect(0, 0, W, H); for (let i = 0; i < 7; i++) { c.strokeStyle = `rgb(255 255 255 / ${0.045 - i * 0.004})`; c.lineWidth = 3; c.beginPath(); c.arc(540, 2050, 500 + i * 190 + Math.sin(t * 0.6 + i) * 8, 0, 7); c.stroke(); } return; }
  c.fillStyle = q === "dia" ? "rgb(255 246 205 / .95)" : "#ffe3a4"; c.beginPath(); c.arc(810, 760 - t * 3, 170, 0, 7); c.fill(); const loma = (y, a, f, col, v) => { c.fillStyle = col; c.beginPath(); c.moveTo(0, H); for (let x = 0; x <= W; x += 20) c.lineTo(x, y + Math.sin(x / f + v + t * 0.03) * a); c.lineTo(W, H); c.fill(); };
  loma(1150, 46, 210, q === "dia" ? "#6fae7a" : "#2f6b52", 1); loma(1270, 58, 300, q === "dia" ? "#3f8f5c" : "#17533c", 3.1); loma(1430, 40, 240, q === "dia" ? "#1f7347" : "#063d2a", 5); }
const FAB = {
  /* Carpi: x,y = esquina de abajo a la izquierda, w = ancho */
  async carpi(z, c) {
    const q = POSES[z.pose], e = $("carpi", c), l = document.createElement("canvas"), h = (z.w * q.h) / q.w; l.width = Math.min(1500, Math.round(z.w * 1.14)); l.height = Math.round((l.width * q.h) / q.w); e.append(l); px(e, { left: z.x, top: z.y - h, width: z.w, height: h }); if (z.z) e.style.zIndex = z.z;
    const m = preparar(l, await foto(q.src), q); if (!m) throw new Error("sin WebGL"); const mira = z.espejo ? -1 : 1;
    return (u, t) => { const en = z.entra ? rebota((u - (z.en ?? 0)) / 0.45) : 1, b = boca(t), h2 = habla(t), p = (t * 0.41) % 1, parp = p < 0.045 ? Math.sin((p / 0.045) * Math.PI) : 0;
      const al = z.alza ? z.alza * sale((u - (z.alzaEn ?? 0.2)) / 0.5) + (h2 ? Math.sin(t * 5.2) * 4 : 0) : 0;
      m.pintar([b, parp, Math.sin(t * 1.1) * 0.014 + (h2 ? Math.sin(t * 2.7) * 0.024 : 0), Math.sin(t * 2) * 0.8 - (b - 0.12) * 2.6, (-al * Math.PI) / 180, (Math.sin(t * 2) * 0.5 + 0.5) * 0.01]);
      const zo = 1 + (z.acerca ?? 0) * u; e.style.transform = `translate(${(1 - en) * (z.deX ?? 0)}px, ${(1 - en) * (z.deY ?? 700)}px) scale(${zo * mira}, ${zo})`; };
  },
  /* Foto del producto en uso, arriba de todo, con la cámara que se mueve: de/a = [centro x, centro y, zoom] */
  async foto(z, c) {
    const m = $("foto", c), i = document.createElement("img"), f = await foto("/repo/" + z.src); i.src = f.src; m.append(i); $("sombra", c); const W0 = 1080, H0 = z.alto ?? 1390, r = f.naturalHeight / f.naturalWidth; px(m, { height: H0 });
    return (u, t, D) => { const k = lim(u / D), s = k * k * (3 - 2 * k), [x, y, zo] = [0, 1, 2].map((n) => mez(z.de[n], z.a[n], s)), W = Math.max(W0, H0 / r) * zo, H = W * r; px(i, { width: W, left: lim(540 - x * W, W0 - W, 0), top: lim(H0 * 0.5 - y * H, H0 - H, 0) }); };
  },
  /* Lugar desenfocado detrás de Carpi */
  async lugar(z, c) { const i = $("lugar", c, "img"); i.src = (await foto("/repo/" + z.src)).src; return (u) => { i.style.transform = `scale(${1.12 + u * 0.012})`; }; },
  /* Producto recortado que flota en el cierre */
  async producto(z, c) { const i = $("producto", c, "img"); i.src = (await foto(z.src)).src; px(i, { top: z.y, height: z.alto }); return (u, t) => { const k = rebota((u - 0.1) / 0.45); i.style.opacity = lim((u - 0.1) / 0.15); i.style.transform = `translateX(-50%) translateY(${(1 - k) * 200 + Math.sin(t * 1.8) * 9}px) rotate(${(1 - k) * -7 + Math.sin(t * 1.1) * 1.2}deg)`; }; },
  async tit(z, c) { const e = $("tit", c); e.innerHTML = z.x; px(e, { top: z.y }); if (z.tam) e.style.fontSize = z.tam + "px"; return (u) => { const k = rebota((u - (z.en ?? 0)) / 0.35); e.style.opacity = lim((u - (z.en ?? 0)) / 0.15); e.style.transform = `translateY(${(1 - k) * 60}px)`; }; },
  async pas(z, c) { const e = $("pas", c); e.textContent = z.x; px(e, { top: z.y }); e.style.left = "50%"; return (u) => { const k = rebota((u - (z.en ?? 0)) / 0.35), l = z.late ? 1 + Math.sin(u * 6) * 0.018 : 1; e.style.opacity = lim((u - (z.en ?? 0)) / 0.12); e.style.transform = `translateX(-50%) scale(${mez(0.6, 1, k) * l})`; }; },
};
// ---- armado: cada toma tiene desde/hasta y sus piezas
const fondoL = document.createElement("canvas"); fondoL.width = 1080; fondoL.height = 1920; $("capa fondo").append(fondoL);
const tomas = []; for (const s of R.tomas) { const c = $("capa"), piezas = []; c.style.display = "none";
  for (const z of s.piezas) piezas.push(await FAB[z.que](z, c)); tomas.push({ s, c, piezas }); }
const sub = $("sub"); sub.style.zIndex = 50;
await document.fonts.ready; await Promise.all(['900 82px M', '400 124px S', '600 300px O', '800 50px M'].map((f) => document.fonts.load(f, "áé¿"))); await Promise.all(imgs.values());
window.dura = R.dura;
window.cuadro = (t) => {
  const act = tomas.find((x) => t >= x.s.a && t < x.s.b) ?? tomas.at(-1); for (const x of tomas) x.c.style.display = x === act ? "" : "none";
  const u = t - act.s.a, D = act.s.b - act.s.a; cielo(fondoL, t, act.s.cielo ?? "noche"); for (const p of act.piezas) p(u, t, D);
  const g = grupos.find((q, i) => t >= q[0].t && t < Math.min(q.at(-1).f + 0.35, grupos[i + 1]?.[0].t ?? 1e9)), pos = act.s.sub ?? { left: 70, right: 70, top: 1330 };
  if (!g || act.s.sinSub) sub.style.display = "none"; else { sub.style.cssText = "z-index:50"; px(sub, pos); sub.innerHTML = g.map((x) => (t >= x.t && t < x.f + 0.05 ? `<b>${x.p}</b>` : x.p)).join(" "); const k = rebota((t - g[0].t) / 0.16); sub.style.transform = `scale(${mez(0.82, 1, k)})`; }
};
window.lista = true;
