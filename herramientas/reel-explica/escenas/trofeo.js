/* Trofeo: un hierro de 25,5 cm sobre su base (98 × 209 × 255 mm). Con giro 90 se ve de costado */
import * as T from "three";
import { V, C, dice, ini, fin, suena, aroEn, chapa, vive, suave, lim, mezCam, malla, plast, cartel, plataforma } from "../motor.js";
import { elProducto, piso, entra, cae, junto, COSAS, RADIO } from "../golf.js";
import { persona } from "./gente.js";

/* un escalón del podio con su número adelante */
function escalon(p, n, x, alto, ancho = 3.1) {
  const g = new T.Group(); p.add(g); g.position.x = x; malla(new T.BoxGeometry(ancho, alto, 3.6), plast(0xf1eee6, { roughness: 0.6 }), g).position.y = alto / 2;
  const num = malla(new T.PlaneGeometry(1.1, 1.1), new T.MeshBasicMaterial({ map: cartel(256, 256, (c) => { c.fillStyle = "#f1eee6"; c.fillRect(0, 0, 256, 256); c.fillStyle = "#4f1029"; c.font = "900 220px M"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(n, 128, 138); }) }), g); num.position.set(0, Math.min(alto / 2, 0.75), 1.81); num.castShadow = false; return g;
}
/* ganó, mira la mano vacía, lo aplauden */
export async function gancho(g, ln) {
  await piso(g, "pasto", { ancho: 9, largo: 9, sin: (x, z) => Math.abs(x) < 1.7 && Math.abs(z) < 1.9 }); escalon(g, "1", 0, 1.5); const { m, cad, br } = persona(g); m.position.y = 1.5; m.rotation.y = -Math.PI / 2 + 0.55;
  const tP = dice(ln, "premio"), tA = dice(ln, "aplauso"), f = fin(ln), c1 = chapa("¿Y?", "El premio"), claps = [0, 1, 2, 3].map((i) => ({ t: tA + i * 0.2, e: chapa("¡Clap!"), dx: [-300, 290, -250, 250][i], dy: [-40, -110, -250, -330][i] })); suena(ini(ln) + 0.25, "campana", 0.9); suena(tP, "pop", 1); claps.forEach((c) => suena(c.t, "clic", 1.6));
  const pap = Array.from({ length: 40 }, (_, i) => { const q = malla(new T.PlaneGeometry(0.16, 0.26), new T.MeshStandardMaterial({ color: [0xf8c400, 0xc9211e, 0x14aad2, 0xf1eee6][i % 4], side: T.DoubleSide }), g); q.castShadow = false; return { q, x: ((i * 37) % 80) / 10 - 4, z: ((i * 53) % 60) / 10 - 3, h: 7 + ((i * 29) % 50) / 10, v: 1.6 + (i % 5) * 0.3 }; });
  return { cam: (t) => ({ p: V(-3 + (t - ini(ln)) * 1.2, 7, 17), m: V(0, 3.1, 0), f: 42 }), bola: (t) => ({ p: V(2.6, RADIO * 0.0176 * 1.4, 2.6), r: RADIO * 0.0176 * 1.4 }),
    pinta: (t) => { const fe = suave((t - ini(ln) - 0.05) / 0.3) * (1 - suave((t - tP + 0.35) / 0.3)), mi = suave((t - tP + 0.2) / 0.3); br[0].rotation.z = 2.9 * fe + 0.1 + mi * 0; br[1].rotation.z = 2.9 * fe + 1.35 * mi + 0.1; br.forEach((b, i) => (b.rotation.x = (i ? -1 : 1) * 0.25 * fe)); cad.rotation.z = -0.22 * mi; m.position.y = 1.5 + Math.abs(Math.sin(t * 9)) * 0.28 * fe;
      pap.forEach(({ q, x, z, h, v }, i) => { const y = h - (t - ini(ln)) * v * 1.5; q.visible = y > 0.1; q.position.set(x + Math.sin(t * 2 + i) * 0.3, y, z); q.rotation.set(t * 3 + i, t * 2 + i * 2, 0); });
      junto(c1, V(g.position.x, 5, 0), 270, -60, vive(t, tP, tA - 0.05)); claps.forEach((c, i) => junto(c.e, V(g.position.x, 4.4, 0), c.dx, c.dy, vive(t, c.t, f), i % 2 ? 7 : -7)); } };
}

/* ln: cae el trofeo y se mide · ln+1: el podio con los tres colores */
export async function uso(g, ln) {
  await piso(g, "oscura", { ancho: 12, largo: 9 }); const TAM = 4.5, p = await elProducto(TAM, g, ["amarillo"]), e = p.e, r = RADIO * e, a = await elProducto(TAM, g, ["gris"]), b = await elProducto(TAM, g, ["blanco"]);
  const tE = dice(ln, "esto"), tV = dice(ln, "veinticinco"), u = ini(ln + 1), t1 = dice(ln + 1, "primero"), t2 = dice(ln + 1, "segundo"), t3 = dice(ln + 1, "tercero"), tC = dice(ln + 1, "color"), f = fin(ln + 1);
  const X = 3.25, po = [escalon(g, "1", 0, 2.1), escalon(g, "2", -X, 1.45), escalon(g, "3", X, 0.95)], alto = [2.1, 1.45, 0.95], regla = new T.Group(); g.add(regla); regla.position.set(-2.1, 0, 0); const H = 255 * e; malla(new T.BoxGeometry(0.09, H, 0.09), new T.MeshBasicMaterial({ color: 0xffd21a }), regla).position.y = H / 2; for (const y of [0, H]) malla(new T.BoxGeometry(0.7, 0.09, 0.09), new T.MeshBasicMaterial({ color: 0xffd21a }), regla).position.y = y;
  const c = chapa("25 cm", "De alto", true), cs = [["Oro", "1.º"], ["Plata", "2.º"], ["Blanco", "3.º"]].map(([x, n]) => chapa(x, n, true)); suena(tE, "golpe", 1.1); suena(tE + 0.1, "campana", 0.9); suena(tV, "tic", 1.4); [t1, t2, t3].forEach((t, i) => suena(t + 0.12, "marimba" + [4, 2, 0][i], 1)); suena(u, "golpe", 0.6); suena(tC, "campana", 0.8); aroEn(tE, V(g.position.x, 2.2, 0), 760);
  return { cam: (t) => { const A = { p: V(-3.5 + (t - ini(ln)) * 1.3, 6.5, 15), m: V(-0.1, 2.5, 0), f: 36 }, B = { p: V(2.5 - (t - u) * 0.9, 9, 24), m: V(0, 3.1, 0), f: 45 }; return mezCam(A, B, suave((t - u + 0.15) / 0.6)); },
    bola: (t) => ({ p: V(2.1, r, 2.9), r, eje: V(1, 0, 0), gira: 0 }),
    pinta: (t) => { const k = suave((t - u + 0.1) / 0.35); po.forEach((q, i) => { q.visible = k > 0.01; q.scale.y = Math.max(0.01, k); }); entra(p.g, t, tE); if (k > 0) p.g.position.y = 2.1 * k + (t > t1 ? Math.abs(Math.sin((t - t1 - 0.12) * 11)) * Math.exp(-Math.max(0, t - t1 - 0.12) * 6) * 0.5 * (t > t1 + 0.12 ? 1 : 0) : 0); a.g.position.x = -X; b.g.position.x = X; entra(a.g, t, t2 + 0.12, alto[1]); entra(b.g, t, t3 + 0.12, alto[2]);
      const gi = 0.35 * Math.sin((t - tE) * 1.2); p.g.rotation.y = gi; a.g.rotation.y = b.g.rotation.y = gi; const s = suave((t - tV + 0.05) / 0.35) * (1 - k); regla.visible = s > 0.01; regla.scale.y = Math.max(0.01, s);
      junto(c, V(g.position.x - 2.1, H, 0), 20, -130, vive(t, tV + 0.15, u - 0.1)); [[0, t1], [-X, t2], [X, t3]].forEach(([x, h], i) => junto(cs[i], V(g.position.x + x, alto[i] + H, 0), 0, -110, vive(t, h + 0.15, f))); } };
}
/* la repisa con el lugar reservado; por ahora, una pelota */
export async function repisa(g, ln) {
  const mad = plast(0x8a5a2e, { roughness: 0.7, clearcoat: 0.1 }); const ta = malla(new T.BoxGeometry(9.4, 0.4, 3.2), mad, g); ta.position.y = -0.2; for (const x of [-3, 3]) { const s = malla(new T.BoxGeometry(0.3, 1.3, 2.2), mad, g); s.position.set(x, -1, -0.4); }
  const li = COSAS.libros(g); li.position.set(-3, 0, 0); const ta2 = COSAS.taza(g, C.rojo); ta2.position.set(3.1, 0, 0.1); const tL = dice(ln, "lugar"), tR = dice(ln, "repisa"), tG = dice(ln, "ganar"), f = fin(ln), r = 0.42;
  const ar = malla(new T.TorusGeometry(1.25, 0.06, 10, 72), new T.MeshBasicMaterial({ color: 0xffd21a }), g); ar.rotation.x = Math.PI / 2; ar.position.y = 0.05; ar.castShadow = false; const c1 = chapa("Reservado", "Para el trofeo", true), c2 = chapa("Por ahora", "Una pelota"); suena(tL, "pop", 1); suena(tG + 0.05, "marimba1", 1); suena(tR, "tic", 1.2);
  const rueda = (t) => { const k = suave((t - tR - 0.1) / Math.max(0.5, tG - tR)); return { x: 7 * (1 - k), k }; };
  return { cam: (t) => ({ p: V(2.5 - (t - ini(ln)) * 0.9, 5.2, 17), m: V(0, 1.6, 0), f: 37 }), bola: (t) => { const { x } = rueda(t); return { p: V(x, r, x > 1.9 ? 0.9 : 0.9 * (x / 1.9)), r, eje: V(0, 0, 1), gira: -x / r }; },
    pinta: (t) => { ar.scale.setScalar(Math.max(0.001, suave((t - tL + 0.1) / 0.3)) * (1 + Math.sin(t * 5) * 0.03)); junto(c1, V(g.position.x, 1.5, 0), 0, -230, vive(t, tL, tG - 0.05)); junto(c2, V(g.position.x, 1.5, 0), 0, -230, vive(t, tG + 0.02, f)); } };
}
