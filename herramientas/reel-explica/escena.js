/* Entrada: arma las estaciones del guion y dibuja cada cuadro. La cámara viaja de una a otra y la pelota une todo. */
import * as T from "three";
import { preparar, POSES } from "/carpi.js";
import { R, W, H, $, nuevo, lim, mez, suave, sale, rebota, V, azar, E, fin, suena, rend, copia, esc, cam, sol, contra, PASO, pelota, halo, estela, capa, panel, enPantalla, aros, imagen, FONDO, mezCam } from "./motor.js";

// ---------- qué estación toca en cada línea y cómo queda la pantalla (0 = animación entera, 1 = partida, 2 = Carpi solo)
const estaciones = [], DE = [], MODO = E.map((e) => ({ entera: 0, partida: 1, carpi: 2 })[e.pantalla ?? "entera"]), CAMBIO = 0.55;
/* cada escena recibe (g, n, o): su grupo 3D, el número de su primera línea y los datos del guion; devuelve cam(t), bola(t) y pinta(t) */
for (const [n, e] of E.entries()) { if (e.escena) { const [arch, f] = e.escena.split("."), g = new T.Group(); g.position.x = estaciones.length * PASO; esc.add(g); const m = await import(arch.startsWith("/") ? `${arch}.js` : `./escenas/${arch}.js`); if (!m[f]) throw new Error(`No existe la escena ${e.escena}`); estaciones.push({ g, ...(await m[f](g, n, e)) }); } DE.push(estaciones.length - 1); }
const ULT = estaciones.length - 1, FIN = E.length - 1;
const linea = (t) => { let n = 0; E.forEach((e, i) => { if (t >= e.a) n = i; }); return n; };
const mundo = (e, o) => ({ ...o, p: o.p.clone().add(e.g.position), m: o.m?.clone().add(e.g.position) });
/* estado del viaje: de la estación x a la z, con k de 0 a 1; el último tramo vuelve al primer cuadro para que el reel se repita sin corte */
function viaje(t) { const n = linea(t), z = DE[n], x = DE[Math.max(0, n - 1)], v = fin(FIN) - 0.4; if (t > v) return { x: ULT, z: 0, k: suave((t - v) / 0.38), tz: 0, tx: t }; return x === z || n === 0 ? { x: z, z, k: 1, tz: t, tx: t } : { x, z, k: suave((t - E[n].a + 0.12) / CAMBIO), tz: t, tx: t }; }
const camara = (v) => { const e = estaciones[v.z], b = mundo(e, e.cam(v.tz)); if (v.k >= 1) return b; const q = estaciones[v.x], a = mundo(q, q.cam(v.tx)), k = v.k; if (Math.abs(v.x - v.z) > 1) { return k < 0.5 ? { ...a, p: a.p.clone().add(V(0, k * k * 60, -k * 24)), m: a.m.clone().add(V(0, k * k * 60, 0)) } : { ...b, p: b.p.clone().add(V(0, -(1 - k) * (1 - k) * 60, 0)), m: b.m.clone().add(V(0, -(1 - k) * (1 - k) * 60, 0)) }; } const c = mezCam(a, b, k), s = Math.sin(k * Math.PI); c.p.z += s * 9; c.p.y += s * 3; return c; };
/* punto del mundo que cae en ese pixel (para escenas planas, como la de los comentarios) */
const aMundo = (x, y) => { const v = V((x / W) * 2 - 1, -((y / H) * 2 - 1), 0.5).unproject(cam).sub(cam.position).normalize(), k = (4 - cam.position.z) / v.z; return cam.position.clone().addScaledVector(v, k); };
function donde(t) { const v = viaje(t), f = (n, tt) => { const e = estaciones[n], o = e.bola(tt); if (!o) return null; if (o.pantalla) return { p: aMundo(...o.pantalla), r: o.r }; return mundo(e, o); }; const b = f(v.z, v.tz); if (v.k >= 1) return b; const a = f(v.x, v.tx) ?? mundo(estaciones[v.x], estaciones[v.x].deDonde ?? { p: V(0, 0, 0), r: 0.01 }); if (!b) return { p: a.p.clone().add(V(0, v.k * 40, 0)), r: a.r }; const p = a.p.clone().lerp(b.p, v.k); p.y += Math.sin(v.k * Math.PI) * 2.5; p.z += Math.sin(v.k * Math.PI) * 6; return { p, r: mez(a.r, b.r, v.k) }; }
E.forEach((e, n) => { if (n && DE[n] !== DE[n - 1]) suena(e.a - 0.12, "viento", 1); }); suena(fin(FIN) - 0.42, "viento", 0.9);

// ---------- Carpi en su rincón de madera
const pared = nuevo("pared", panel, "", "img"); pared.src = (await imagen("/repo/" + (R.rincon ?? "fondos/madera-oscura.jpg"))).src; const luzP = nuevo("luz", panel), q = POSES.frente, cE = nuevo("carpi", panel), cL = document.createElement("canvas"); cL.width = 1300; cL.height = Math.round((1300 * q.h) / q.w); cE.append(cL); const carpi = preparar(cL, await imagen("/" + q.src), q);
const PAL = R.palabras, boca = (t) => { if (R.volumen) return 0.12 + 0.95 * (R.volumen[Math.round(t * 30)] ?? 0); const w = PAL.find((x) => t >= x.t && t < x.f); if (!w) return 0.12; const s = Math.max(1, (w.p.match(/[aeiouáéíóúü]+/gi) ?? []).length), k = ((t - w.t) / (w.f - w.t)) * s; return 0.16 + 0.72 * Math.pow(Math.sin((k % 1) * Math.PI), 0.8) * (0.7 + 0.3 * azar(w.t * 7 + Math.floor(k))); }, habla = (t) => PAL.some((x) => t >= x.t - 0.05 && t < x.f + 0.12);
const ALTO = [0, 800, 1920]; // alto del panel en cada modo
const modo = (t) => { const n = linea(t), a = MODO[Math.max(0, n - 1)], b = MODO[n]; return a === b ? b : [a, b, suave((t - E[n].a + 0.1) / 0.42)]; }, altoPanel = (t) => { const m = modo(t); return Array.isArray(m) ? mez(ALTO[m[0]], ALTO[m[1]], m[2]) : ALTO[m]; };
function pintarCarpi(t) { const al = altoPanel(t); panel.style.display = al < 2 ? "none" : ""; if (al < 2) return; panel.style.height = al + "px"; const k = lim((al - 800) / 1120), w = mez(745, 1010, k), h = (w * q.h) / q.w, b = boca(t), hb = habla(t), p = (t * 0.41 + 0.3) % 1, parp = p < 0.045 ? Math.sin((p / 0.045) * Math.PI) : 0;
  pared.style.cssText = `top:${-420 * (1 - k)}px;filter:blur(9px) brightness(.62) saturate(1.25) sepia(.25);transform:scale(1.08)`; luzP.style.background = `radial-gradient(70% 90% at 50% 38%,rgb(255 176 74/.42),transparent 70%),linear-gradient(transparent 55%,rgb(28 12 4/.6)),linear-gradient(rgb(18 8 2/.35),transparent 18%)`;
  Object.assign(cE.style, { left: (W - w) / 2 + "px", width: w + "px", height: h + "px", bottom: mez(-72, -40, k) + "px" }); carpi.pintar([b, parp, Math.sin(t * 1.1) * 0.016 + (hb ? Math.sin(t * 2.7) * 0.03 : 0), Math.sin(t * 2) * 0.8 - (b - 0.12) * 2.8, 0, (Math.sin(t * 2) * 0.5 + 0.5) * 0.01]); }

// ---------- subtítulos: de a dos o tres palabras, la clave en la cajita amarilla
const sub = $("sub"), grupos = []; for (const p of PAL) { const g = grupos.at(-1), largo = g ? g.reduce((s, x) => s + x.p.length + 1, 0) + p.p.length : 99; if (g && g[0].n === p.n && g.length < 3 && largo <= 19 && !/[.?!:,]$/.test(g.at(-1).p)) g.push(p); else grupos.push([p]); }
function pintarSub(t) { const i = grupos.findIndex((g, j) => t >= g[0].t - 0.04 && t < Math.min(g.at(-1).f + 0.4, (grupos[j + 1]?.[0].t ?? 1e9) - 0.04)); if (i < 0) { sub.style.display = "none"; return; } const g = grupos[i], al = altoPanel(t), k = rebota((t - g[0].t + 0.04) / 0.18), k2 = lim((al - 800) / 1120), y = al < 800 ? mez(1440, 1920 - 800 - 78, al / 800) : mez(1042, 330, k2);
  sub.style.display = ""; sub.innerHTML = g.map((x) => { const l = x.p.replace(/[.,:]$/, ""); return x.clave ? `<b><i>${l}</i></b>` : `<span>${l}</span>`; }).join(""); sub.style.top = y - 45 + "px"; sub.style.fontSize = "76px"; const an = [...sub.children].reduce((s, e) => s + e.offsetWidth, 0) + 18 * (g.length - 1), aj = Math.min(1, 940 / an); sub.style.transform = `scale(${(0.86 + 0.14 * k) * aj})`; sub.style.opacity = lim((t - g[0].t + 0.04) / 0.08); }
// ---------- fondo
const fx = $("fondo").getContext("2d"); function pintarFondo(t, cx) { const g = fx.createRadialGradient(270, cx / 2, 20, 270, cx / 2, 620); FONDO.forEach((c, i) => g.addColorStop(i / 2, c)); fx.fillStyle = g; fx.fillRect(0, 0, 540, 960); fx.fillStyle = "rgb(255 255 255/.022)"; for (let y = (t * 6) % 8; y < 960; y += 8) fx.fillRect(0, y, 540, 2); for (let i = 0; i < 46; i++) { const v = 6 + azar(i) * 16, y = 960 - ((azar(i + 9) * 960 + t * v) % 960), x = azar(i + 3) * 540 + Math.sin(t * 0.5 + i) * 9; fx.fillStyle = `rgb(255 220 120/${0.05 + azar(i + 5) * 0.2})`; fx.beginPath(); fx.arc(x, y, 0.8 + azar(i + 7) * 1.7, 0, 7); fx.fill(); } }

let cp; const frente = $("frente"), fr = frente.getContext("2d"); // en la última estación la pelota pasa por delante de las tarjetas
window.dura = R.dura;
function ponerCam(t) { const v = viaje(t), c = camara(v), al = Math.min(800, altoPanel(t)), cy = mez(850, 540, al / 800); cam.fov = c.f; cam.position.copy(c.p); cam.lookAt(c.m); cam.setViewOffset(W, H, 0, 960 - cy, W, H); cam.updateMatrixWorld(); cam.updateProjectionMatrix(); return { v, c, cy }; }
window.cuadro = (t) => {
  // estela: se recorren los momentos anteriores con la cámara de cada uno (la última estación ubica la pelota en pantalla)
  const pts = []; for (let i = 0; i < estela.n; i++) { const s = Math.max(0, t - i * 0.011); ponerCam(s); pts.push(donde(s)); }
  const { v, c, cy } = ponerCam(t), b = donde(t); pelota.visible = halo.visible = estela.m.visible = !!b;
  if (b) { pelota.position.copy(b.p); pelota.scale.setScalar(b.r); if (b.eje) pelota.setRotationFromAxisAngle(b.eje, b.gira); else pelota.rotation.set(t * 5, t * 2, -t * 7); halo.visible = !b.eje; halo.position.copy(b.p); halo.scale.setScalar(b.r * 7); const d = V(), n = V(); for (let i = 0; i < estela.n; i++) { const p = pts[i]?.p ?? b.p, z = pts[Math.min(estela.n - 1, i + 1)]?.p ?? p, a = pts[Math.max(0, i - 1)]?.p ?? p, k = 1 - i / (estela.n - 1); d.subVectors(a, z); n.subVectors(cam.position, p).cross(d).normalize().multiplyScalar(b.r * 0.62 * k); if (!isFinite(n.x)) n.set(0, 0, 0); estela.pos.set([p.x + n.x, p.y + n.y, p.z + n.z, p.x - n.x, p.y - n.y, p.z - n.z], i * 6); const q = k * k * 0.85; estela.col.set([1, 0.66, 0.05, q, 1, 0.66, 0.05, q], i * 8); } estela.g.attributes.position.needsUpdate = estela.g.attributes.color.needsUpdate = true; }
  const delante = !!(estaciones[v.z].delante || (v.k < 1 && estaciones[v.x].delante));
  capa.querySelectorAll(".h").forEach((e) => { e.style.visibility = "hidden"; });
  estaciones.forEach((e, i) => { const va = i === v.z || (v.k < 1 && i === v.x); e.g.visible = va; if (va) e.pinta(i === v.z ? v.tz : v.tx); });
  sol.target.position.copy(c.m); sol.position.copy(c.m).add(V(7, 17, 12)); contra.target.position.copy(c.m); contra.position.copy(c.m).add(V(-9, 5, -12)); esc.fog.near = c.p.distanceTo(c.m) + 8; esc.fog.far = esc.fog.near + 60;
  for (const a of aros) { if (a.v && t >= a.t && t <= a.t + 0.5) [a.x, a.y] = enPantalla(a.v); const u = (t - a.t) / 0.5; a.e.style.display = u < 0 || u > 1 ? "none" : ""; if (u >= 0 && u <= 1) { const d = sale(u) * a.tam; Object.assign(a.e.style, { left: a.x + "px", top: a.y + "px", width: d + "px", height: d + "px", opacity: 1 - u, borderWidth: 18 * (1 - u) + 2 + "px" }); } }
  pintarFondo(t, cy); rend.render(esc, cam); frente.style.display = delante ? "" : "none"; $("mundo").style.visibility = delante ? "hidden" : ""; const x2 = delante ? fr : (cp ??= copia.getContext("2d")); x2.clearRect(0, 0, W, H); x2.drawImage(rend.domElement, 0, 0); pintarCarpi(t); pintarSub(t);
};
for (let i = 0; i < 2; i++) cuadro(0.1);

window.lista = true;
