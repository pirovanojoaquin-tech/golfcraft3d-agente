/* Soporte para guante. Medidas del STL (mm): 100 x 192 x 10,2; dedos hacia +y, manija abajo (y de -96 a -57) con una ranura para colgarla.
   El guante es una malla propia (medios/guante.stl) en las mismas coordenadas: c = 1 lo hace un bollo, c = 0 lo deja abierto. */
import * as T from "three";
import { mergeVertices } from "/repo/assets/vendor/three/BufferGeometryUtils.js";
import { V, dice, ini, fin, suena, aroEn, chapa, vive, suave, sale, mez, lim, azar, mezCam, rebota, malla, plast, cargador, luz } from "../motor.js";
import { elProducto, piso, junto, salto, RADIO } from "../golf.js";
import { bolsa } from "./portatees.js";

const TELA = { roughness: 0.85, clearcoat: 0 }, METAL = { metalness: 0.9, roughness: 0.28, clearcoat: 0 }, quieta = { eje: V(1, 0, 0), gira: 0 };
const dibujo = () => { const c = document.createElement("canvas"), k = 6; c.width = 120 * k; c.height = 190 * k; const x = c.getContext("2d"), X = (v) => (v + 60) * k, Y = (v) => (110 - v) * k;
  x.fillStyle = "#f4f1ea"; x.fillRect(0, 0, c.width, c.height); x.lineCap = "round"; x.strokeStyle = "#c9c2b4"; x.lineWidth = 5;
  for (const [a, b, d, f] of [[-43.4, 12, -43.3, 60], [-25.8, 12, -25.1, 80], [-6.5, 12, -6.3, 88], [11, 12, 11, 78], [27, -22, 41, 22], [-34, -22, -34, -6], [-16, -22, -16, -6], [2, -22, 2, -6]]) { x.beginPath(); x.moveTo(X(a), Y(b)); x.lineTo(X(d), Y(f)); x.stroke(); }
  x.fillStyle = "#1b1d1f"; x.beginPath(); x.roundRect(X(-32), Y(-39), 52 * k, 15 * k, 7 * k); x.fill(); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return t; };
/* contorno del soporte a cada altura: por dónde tiene que ensancharse el guante cuando entra */
const lados = (y) => { const h = (a, b) => suave((y - a) / (b - a)); return y < -40 ? [mez(-30, -50, h(-62, -40)), mez(8, 31, h(-62, -44))] : y < 35 ? [-50, mez(31, 50, h(-44, 33))] : y < 68 ? [-50, 18] : y < 97 ? [-33, 18] : [-11, -11]; };
async function guante(p) {
  const g = mergeVertices((await cargador.loadAsync("/repo/herramientas/reel-explica/medios/guante.stl")).deleteAttribute("normal"), 0.01), b = g.attributes.position.clone(), q = g.attributes.position, uv = new Float32Array(q.count * 2);
  for (let i = 0; i < q.count; i++) { uv[2 * i] = (b.getX(i) + 60) / 120; uv[2 * i + 1] = (b.getY(i) + 80) / 190; } g.setAttribute("uv", new T.BufferAttribute(uv, 2));
  const m = malla(g, new T.MeshPhysicalMaterial({ map: dibujo(), side: T.DoubleSide, ...TELA }), p); m.frustumCulled = false;
  let antes = ""; m.forma = (c, corre = null) => { const id = `${c.toFixed(3)} ${corre?.toFixed(1)}`; if (id === antes) return; antes = id; let piso0 = 0; const kx = Math.max(1e-5, c * 0.014);
    for (let i = 0; i < q.count; i++) { let x = b.getX(i), y = b.getY(i), z = b.getZ(i);
      if (corre !== null && y < 20) { const l5 = [-24, -12, 0, 12, 24].map((d) => lados(y - corre + d)), [L, D] = [0, 1].map((n) => l5.reduce((s, q) => s + q[n], 0) / 5), f = suave((20 - y) / 38), a = x < -11 ? (-11 - L + 9) / 33 : (D + 20) / 33, tope = Math.min(x, 22), n = -11 + (tope + 11) * mez(1, Math.max(1, a), f); x = x > 22 ? Math.max(x, n + (x - 22) * 0.2) : n; }
      z *= 1 - c * 0.35; z += c * 4 * Math.sin(x * 0.17 + y * 0.09) * Math.sin(y * 0.14 - x * 0.06 + 1);
      z = -z; const w = kx * (x + 11); x = -11 + Math.sin(w) / kx - z * Math.sin(w); z = (1 - Math.cos(w)) / kx + z * Math.cos(w); /* primero se ahueca a lo ancho, después se enrolla */
      const s = y + 18, k = Math.max(1e-5, c * (s > 0 ? 0.031 * (1 + 0.16 * Math.sin(x * 0.21)) : 0.014)), a = k * s; y = -18 + Math.sin(a) / k - z * Math.sin(a); z = (1 - Math.cos(a)) / k + z * Math.cos(a);
      z = -z; if (z < piso0) piso0 = z; q.setXYZ(i, x, y, z); } const sube = -11.9 - piso0; for (let i = 0; i < q.count; i++) q.setZ(i, q.getZ(i) + sube); /* se cierra hacia la palma y apoya en la mesa */ q.needsUpdate = true; g.computeVertexNormals(); };
  m.forma(0); return m;
}
/* guante acostado: dedos hacia -z, dorso hacia arriba; las unidades de adentro son mm */
const acostado = async (p, e) => { const o = new T.Group(); p.add(o); o.scale.setScalar(e); const eje = new T.Group(); o.add(eje); eje.rotation.x = -Math.PI / 2; const m = await guante(eje); o.forma = m.forma; return o; };
const empanada = (p) => { const g = new T.Group(); p.add(g); const s = new T.SphereGeometry(1, 64, 40), q = s.attributes.position; for (let i = 0; i < q.count; i++) { const x = q.getX(i), y = q.getY(i), z = q.getZ(i); q.setXYZ(i, x * 1.42, Math.max(0, y) * 0.62 + 0.03 * Math.sin(x * 7 + z * 4) * Math.max(0, y), z < 0 ? z * 0.34 : z); } s.computeVertexNormals();
  malla(s, plast(0xdd9a45, { roughness: 0.6, clearcoat: 0.3 }), g); const m = plast(0xc27a2c, { roughness: 0.6, clearcoat: 0.3 });
  for (let i = 0; i <= 15; i++) { const a = (i / 15) * Math.PI, r = malla(new T.SphereGeometry(0.17, 16, 12), m, g); r.scale.set(1.35, 0.75, 0.8); r.position.set(Math.cos(a) * 1.44, 0.1, Math.sin(a) * 1.02); r.rotation.y = -a + 0.9; }
  for (let i = 0; i < 9; i++) { const k = malla(new T.SphereGeometry(0.13 + azar(i) * 0.1, 12, 8), plast(0xb5661f, { roughness: 0.7, transparent: true, opacity: 0.55 }), g); const a = azar(i + 4) * 5, r = azar(i + 9) * 0.6, x = Math.cos(a) * r * 1.3, z = 0.25 + Math.sin(a) * r * 0.5; k.scale.y = 0.12; k.castShadow = false; k.position.set(x, 0.62 * Math.sqrt(Math.max(0, 1 - (x / 1.42) ** 2 - (z > 0 ? z : z / 0.34) ** 2)) + 0.005, z); } return g; };

/* de la bolsa sale volando el guante, hecho un bollo, y cae en el plato de las empanadas */
export async function gancho(g, ln) {
  await piso(g, "madera", { ancho: 11, largo: 13 }); const bo = bolsa(g); bo.position.set(0, 0, -2.6);
  const tG = dice(ln, "guante"), tS = dice(ln, "salio") - 0.1, tE = dice(ln, "empanada"), tC = Math.min(tE - 0.05, tS + 0.95), r = 0.42, e = 0.0205;
  const plato = malla(new T.LatheGeometry([[0, 0], [1.9, 0], [3.1, 0.32], [3.2, 0.4], [3, 0.4], [1.8, 0.12], [0, 0.12]].map((q) => new T.Vector2(...q)), 72), plast(0xf1eee6, { roughness: 0.3 }), g); plato.position.set(0, 0, 2.7);
  const E1 = empanada(g); E1.position.set(-1.15, 0.13, 1.7); E1.rotation.y = 0.35; E1.scale.setScalar(0.92); const E2 = empanada(g); E2.position.set(1.25, 0.13, 1.75); E2.rotation.y = -0.5; E2.scale.setScalar(0.92);
  const gu = await acostado(g, e); gu.forma(1); const BOCA = V(0, 4.6, -2.2), META = V(0.25, 0.32, 4), e1 = chapa("Mi guante", "Sin repulgue", true), e2 = chapa("Empanada", "De carne");
  suena(tG, "pop", 1); suena(tS, "viento", 0.8); suena(tC, "golpe", 1.1); suena(tE + 0.1, "campana", 0.8);
  return { cam: (t) => mezCam({ p: V(3, 11, 17), m: V(0, 2.6, -0.4), f: 38 }, { p: V(1.2, 12.5, 14.5), m: V(0, 0.2, 3.3), f: 37 }, suave((t - tS - 0.15) / 0.8)), bola: () => ({ p: V(-3.9, r, 0.2), r, ...quieta }),
    pinta: (t) => { const k = lim((t - tS) / (tC - tS)), u = t - tC, asoma = suave((t - tG + 0.1) / 0.25); gu.visible = t > tG - 0.1; gu.position.copy(k > 0 ? salto(BOCA, META, k, 3.4) : BOCA.clone().add(V(0, mez(-1.5, 0.2, asoma) + Math.abs(Math.sin((t - tG) * 9)) * 0.25, 0)));
      gu.rotation.set(k < 1 ? -k * Math.PI * 2 : 0, mez(2.4, -0.3, k), 0); const a = u > 0 ? Math.exp(-u * 9) * Math.cos(u * 24) * 0.2 : 0; gu.scale.set(e * (1 + a), e * (1 - a), e * (1 + a)); [E1, E2, plato].forEach((o, i) => { o.position.y = (i < 2 ? 0.13 : 0) + (u > 0 ? Math.abs(Math.sin(u * 11 + i)) * Math.exp(-u * 7) * 0.25 : 0); });
      junto(e1, V(g.position.x + 0.3, 0.6, 4), 330, -60, vive(t, tE + 0.1, fin(ln)), 3); junto(e2, V(g.position.x - 1.1, 0.8, 1.7), -170, -150, vive(t, tE + 0.35, fin(ln)), -4); } };
}
/* el soporte entra por el puño y el guante se abre */
export async function uso(g, ln) {
  const e = 0.046, r = RADIO * e, a = ini(ln), tM = dice(ln, "mano"), tA = dice(ln, "adentro"), tQ = dice(ln, "queda"), tO = dice(ln, "abierto"); await piso(g, "oscura", { ancho: 13, largo: 15 });
  const pz = new T.Group(); g.add(pz); const p = await elProducto(192 * e, pz); const gu = await acostado(g, e); gu.position.y = 11 * e;
  const t0 = tA - 0.25, t1 = Math.max(tA + 0.55, tQ + 0.1), corre = (t) => mez(-205, 0, suave((t - t0) / (t1 - t0)));
  suena(tM, "pop", 1); suena(t0 + 0.1, "viento", 0.9); suena(t1, "golpe", 1); suena(tO, "campana", 1); aroEn(tO, V(g.position.x, 0.6, 0), 900);
  const e1 = chapa("Un bollo", "Antes"), e2 = chapa("Abierto", "Sin arrugas", true);
  const A = { p: V(4, 17, 17), m: V(0, 0, 1.4), f: 38 }, B = { p: V(-2, 17, 12.5), m: V(0, 0, 0.2), f: 38 };
  return { cam: (t) => mezCam(A, B, suave((t - tA + 0.2) / 1.6)), bola: () => ({ p: V(4.4, r, -3.6), r, ...quieta }),
    pinta: (t) => { const s = corre(t), k = suave((t - t0) / (t1 - t0)), c = mez(1, 0, suave((k - 0.12) / 0.75)), u = t - t1, a2 = u > 0 ? Math.exp(-u * 8) * Math.sin(u * 24) * 0.05 : 0; gu.forma(c, k > 0 && k < 1 ? s : null); gu.scale.setScalar(e * (1 + a2)); gu.rotation.y = c * 0.35 * suave((t0 - t + 0.4) / 0.4);
      const en = rebota((t - tM + 0.05) / 0.4); pz.visible = t > tM - 0.05; pz.position.set(0, mez(0, 6 * e, suave((t - t0 + 0.2) / 0.2)) + (1 - en) * 5, -s * e * 1); if (t < t0) pz.position.z = 205 * e * mez(0.62, 1, suave((t - t0 + 0.25) / 0.25));
      junto(e1, V(g.position.x, 0.6, 0), -190, -420, vive(t, a + 0.15, t0), -4); junto(e2, V(g.position.x, 0.6, 0), -20, -640, vive(t, tO, fin(ln)), 3); } };
}
/* colgado de la bolsa: el sol lo seca y queda con su forma */
export async function colgado(g, ln) {
  const e = 0.046, r = RADIO * e, tC = dice(ln, "colgas"), tB = dice(ln, "bolsa"), tS = dice(ln, "seca"), tF = dice(ln, "forma"), Z = 0;
  const pi = await piso(g, "pasto", { ancho: 20, largo: 21 }); pi.position.z = -4; const bo = new T.Group(); g.add(bo); bo.position.set(0, 0, -7.2); const cil = (R, h, y, c) => { const q = malla(new T.CylinderGeometry(R, R, h, 64), plast(c, TELA), bo); q.position.y = y; };
  cil(5.6, 17, 8.5, 0x7a2230); cil(5.75, 1, 0.5, 0x14181c); cil(5.72, 1.2, 17.2, 0x14181c); cil(5.68, 0.5, 15.6, 0xf1eee6); for (const [x, h] of [[-2.6, 4], [0, 5], [2.6, 3.6]]) { const v = malla(new T.CylinderGeometry(0.16, 0.16, h, 12), plast(0xb8bfc4, METAL), bo); v.position.set(x, 17.5 + h / 2, -1); const q = malla(new T.CapsuleGeometry(0.55, 0.8, 8, 20), plast(0x8f979d, METAL), bo); q.rotation.z = Math.PI / 2; q.position.set(x + 0.5, 17.6 + h, -1); }
  const ARGO = V(0, 14.6, Z), lengua = malla(new T.BoxGeometry(0.9, 0.25, 1.75), plast(0x14181c, TELA), g); lengua.position.set(0, ARGO.y + 0.55, -0.95); const argolla = malla(new T.TorusGeometry(0.62, 0.1, 14, 48), plast(0xc9ced2, METAL), g); argolla.position.copy(ARGO); argolla.rotation.y = Math.PI / 2;
  /* la barra de la manija (y = -91 mm, x = -10) queda adentro de la argolla */
  const mano = new T.Group(); g.add(mano); const dentro = new T.Group(); mano.add(dentro); dentro.position.set(10 * e, 0, -91 * e); const p = await elProducto(192 * e, dentro); p.g.position.y = -5.1 * e; const gu = await acostado(dentro, e); gu.forma(0);
  const HAY = V(0, ARGO.y - 0.42, Z), tL = Math.max(tC + 0.35, tB - 0.05); suena(tC, "viento", 0.7); suena(tL, "golpe", 0.9); suena(tL + 0.05, "tecla", 1.3); suena(tS, "pop", 1); suena(tF, "campana", 1);
  const sol = new T.Group(); g.add(sol); sol.position.set(4, 17.2, 3); const disco = malla(new T.SphereGeometry(1.25, 40, 28), new T.MeshBasicMaterial({ color: 0xffc928 }), sol); disco.castShadow = false; luz(sol, 7, 0.75); const rayos = Array.from({ length: 10 }, (_, i) => { const m = malla(new T.CapsuleGeometry(0.13, 0.55, 6, 12), new T.MeshBasicMaterial({ color: 0xffc928 }), sol), a = (i / 10) * Math.PI * 2; m.castShadow = false; m.userData.a = a; return m; });
  const gotas = Array.from({ length: 14 }, (_, i) => { const m = malla(new T.SphereGeometry(0.2, 18, 14), plast(0x6fd0ff, { transparent: true, opacity: 0.85, roughness: 0.1 }), g); m.castShadow = false; return { m, x: (azar(i) - 0.5) * 4, y: 5.6 + azar(i + 20) * 6, f: azar(i + 40) * 0.75 }; });
  const e1 = chapa("En la bolsa", "Colgado", true), e2 = chapa("Listo", "Para el próximo hoyo", true);
  return { cam: (t) => mezCam({ p: V(6, 13, 27), m: V(0.4, 9.8, Z), f: 41 }, { p: V(-3, 12, 26.5), m: V(0.7, 10.6, Z), f: 41 }, suave((t - ini(ln)) / (fin(ln) - ini(ln)))), bola: () => ({ p: V(-4.6, r, 3.2), r, ...quieta }),
    pinta: (t) => { const k = suave((t - tC + 0.1) / (tL - tC + 0.1)), u = t - tL, bal = u > 0 ? Math.sin(u * 6) * Math.exp(-u * 1.3) * 0.16 : 0; mano.position.copy(salto(V(9, 6, 9), HAY, k, 3)); mano.rotation.set(-Math.PI / 2, Math.PI + (1 - k) * 1.6, 0, "YXZ"); mano.rotateY(bal);
      const s = rebota((t - tS + 0.15) / 0.45); sol.visible = t > tS - 0.15; sol.scale.setScalar(Math.max(0.001, s)); rayos.forEach((m) => { const a = m.userData.a + t * 0.6, R = 1.95 + Math.sin(t * 7 + m.userData.a * 5) * 0.1; m.position.set(Math.cos(a) * R, Math.sin(a) * R, 0); m.rotation.z = a - Math.PI / 2; });
      gotas.forEach(({ m, x, y, f }) => { const w = (t - tS - f * 0.5) / 0.8; m.visible = t > tL - 0.05 && w < 1; const q = lim(w); m.position.set(x, y + q * 2.4, 0.75 + q * 0.5); m.scale.setScalar(Math.max(0.001, (1 - q) * rebota((t - tL + 0.05) / 0.3))); });
      junto(e1, V(g.position.x, 9, Z), -270, 330, vive(t, tL + 0.1, tS - 0.05), -3); junto(e2, V(g.position.x, 9, Z), 0, 760, vive(t, tF, fin(ln)), 3); } };
}
