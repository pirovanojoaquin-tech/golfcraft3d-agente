/* Cesto con forma de pelota de golf (198 × 197 mm; adentro, 189 de ancho arriba y piso a 5) */
import * as T from "three";
import { V, C, dice, ini, fin, suena, aroEn, chapa, vive, suave, mez, lim, azar, mezCam, malla, plast, geoPelota, matPelota } from "../motor.js";
import { elProducto, piso, entra, cae, junto, COSAS, RADIO } from "../golf.js";

const papel = (() => { let g; return () => { if (!g) { g = new T.IcosahedronGeometry(1, 3); const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const v = V(p.getX(i), p.getY(i), p.getZ(i)), k = 0.82 + 0.26 * azar(Math.round(v.x * 9) * 3.1 + Math.round(v.y * 9) * 7.7 + Math.round(v.z * 9) * 1.3); p.setXYZ(i, v.x * k, v.y * k, v.z * k); } g.computeVertexNormals(); } return g; }; })();
const bollo = (p, r) => { const m = malla(papel(), new T.MeshStandardMaterial({ color: 0xfaf8f2, roughness: 0.95, flatShading: true }), p); m.scale.setScalar(r); return m; };
let chica; const pelotita = (p, r) => { chica ??= geoPelota(1, 64); const m = malla(chica, matPelota(), p); m.scale.setScalar(r); return m; };
/* lugares de las pelotas cerca de la boca, en mm: [x, alto, z] */
const MONTON = (() => { const L = []; for (const [y, q, n, d] of [[118, 71, 10, 0.3], [122, 30, 4, 0], [150, 70, 10, 0], [155, 27, 4, 0.5], [184, 47, 6, 0.2], [206, 0, 1, 0]]) for (let i = 0; i < n; i++) { const a = (i / n) * Math.PI * 2 + d; L.push([Math.cos(a) * q, y, Math.sin(a) * q]); } return L; })();
/* para el cierre: con pelotas adentro */
export const lleno = (p, eje) => MONTON.forEach(([x, y, z]) => pelotita(eje, RADIO * p.e).position.set(x * p.e, y * p.e, z * p.e));

/* ln: el tacho común · ln+1: cae el de golf · ln+2: papeles o pelotas · ln+3: el tiro de papel */
export async function uso(g, ln) {
  await piso(g, "madera", { ancho: 11.5, largo: 11 }); const p = await elProducto(4.5, g), e = p.e, q = await elProducto(4.5, g, ["rojo"]), r = RADIO * e, s = COSAS.lampara(g); s.position.set(-3.7, 0, -3.6); const li = COSAS.libros(g); li.position.set(3.8, 0, -3.4); li.rotation.y = 0.4;
  const gris = malla(new T.LatheGeometry([[0, 0], [82, 0], [99, 195], [95, 195], [79, 5], [0, 5]].map(([x, y]) => new T.Vector2(x * e, y * e)), 64), plast(0x7d8288, { roughness: 0.85, clearcoat: 0, side: T.DoubleSide }), g);
  const tN = dice(ln, "nada"), tG = dice(ln + 1, "golf"), tP = dice(ln + 2, "papeles"), tO = dice(ln + 2, "pelotas"), u3 = ini(ln + 2), u4 = ini(ln + 3), tE = dice(ln + 3, "erro"), tS = dice(ln + 3, "ahora") + 0.35, f = fin(ln + 3);
  const c1 = chapa("…", "Dice"), c2 = chapa("¡Golf!", "Dice", true), c3 = chapa("Papeles", "", true), c4 = chapa("Pelotas", "", true), c5 = chapa("Afuera", "Papel 1"), c6 = chapa("¡Adentro!", "Papel 2", true); c1.style.fontSize = "96px"; c2.style.fontSize = "96px";
  suena(tN, "pop", 0.7); suena(tG, "golpe", 1.1); suena(tG + 0.1, "campana", 0.9); suena(tE, "clic", 1.6); suena(tE + 0.45, "tic", 1); suena(tS, "campana", 1.1); aroEn(tS, V(g.position.x, 4, 0), 620);
  const caen = [0, 1, 2].map((i) => ({ m: bollo(g, 0.62), t: tP - 0.15 + i * 0.22, x: (i - 1) * 0.75, z: (i % 2) * 0.7 - 0.3 })), pe = MONTON.map(([x, y, z], i) => ({ m: pelotita(g, r), x: x * e, y: y * e, z: z * e, t: tO - 0.25 + (i / MONTON.length) * 0.95 })); caen.forEach((c, i) => suena(c.t + 0.3, "tic", 1)); for (let i = 0; i < 9; i++) suena(tO - 0.05 + i * 0.11, i % 2 ? "clic" : "marimba" + (i % 5), 0.6);
  const A1 = V(0.6, 3.6, 9.5), b1 = bollo(g, 0.6), b2 = bollo(g, 0.6), borde = V(0.75, 4.75, 2.1), suelo = V(2.5, 0.55, 3.6), arco = (a, b, k, h) => a.clone().lerp(b, k).add(V(0, Math.sin(k * Math.PI) * h, 0));
  const lado = (t) => 2.55 * suave((t - u3 - 0.15) / 0.55) * (1 - suave((t - u4 + 0.1) / 0.5));
  return { cam: (t) => { const B = { p: V(3.5 - (t - ini(ln)) * 0.5, 8, 16), m: V(0, 2.4, 0), f: 36 }, D = { p: V(0.5, 14, 23), m: V(0, 2.5, 0), f: 42 }, F = { p: V(-4.5, 9.5, 17.5), m: V(0.3, 2.6, 0.8), f: 36 }; return t < u4 - 0.1 ? mezCam(B, D, suave((t - u3) / 0.6)) : mezCam(D, F, suave((t - u4 + 0.1) / 0.6)); },
    bola: (t) => ({ p: V(-3, r, 2.6), r, eje: V(1, 0, 0), gira: 0 }),
    pinta: (t) => { entra(p.g, t, tG); const v = t - tG; gris.visible = v < 0.9; if (v > 0) { gris.position.set(-v * 13, Math.sin(Math.min(1, v) * Math.PI) * 2.2, -v * 2); gris.rotation.z = v * 5; } else gris.position.set(0, 0, 0); gris.rotation.y = 0;
      const x = lado(t); p.g.position.x = -x; q.g.visible = x > 0.02 && t < u4 + 0.35; q.g.position.set(mez(9, x, lim(x / 2.55)), 0, 0); if (t > u4 - 0.1) q.g.position.x = 2.55 + suave((t - u4 + 0.1) / 0.45) * 9;
      caen.forEach(({ m, t: h, x: a, z }) => { const k = (t - h) / 0.32; m.visible = k > 0 && t < u4 + 0.2; m.position.set(-x + a, mez(10, 3.55 + (a ? 0 : 0.45), lim(k) ** 2), z); m.rotation.set(h * 9 + lim(k) * 4, h * 5, 0); });
      pe.forEach(({ m, t: h, x: a, y, z }) => { const k = (t - h) / 0.3; m.visible = k > 0 && q.g.visible; m.position.set(q.g.position.x + a, mez(y + 7, y, lim(k) ** 2), z); });
      const k1 = (t - tE + 0.6) / 0.6, k2 = (t - tE) / 0.45; b1.visible = k1 > 0; b1.position.copy(k1 < 1 ? arco(A1, borde, lim(k1), 3.2) : k2 < 1 ? arco(borde, suelo, lim(k2), 1.3) : suelo.clone().add(V(suave((t - tE - 0.45) / 0.6) * 0.35, 0, 0))); b1.rotation.set(Math.min(t, tE + 1.05) * 8, Math.min(t, tE + 1.05) * 5, 0);
      const k3 = (t - tS + 0.62) / 0.62, k4 = (t - tS) / 0.25; b2.visible = k3 > 0 && k4 < 1.1; b2.position.copy(k3 < 1 ? arco(A1, V(0, 4.9, 0), lim(k3), 3.6) : V(0, mez(4.9, 2, lim(k4)), 0)); b2.rotation.set(t * 8, t * 5, 0);
      junto(c1, V(g.position.x, 5.1, 0), 200, -130, vive(t, tN, tG - 0.2)); junto(c2, V(g.position.x, 5.1, 0), 200, -130, vive(t, tG + 0.08, u3)); junto(c3, V(g.position.x - 2.55, 5, 0), 0, -200, vive(t, tP, u4 - 0.05)); junto(c4, V(g.position.x + 2.55, 5, 0), 0, -250, vive(t, tO, u4 - 0.05)); junto(c5, V(g.position.x + 2.6, 1, 3.6), -20, -420, vive(t, tE + 0.1, tS - 0.3)); junto(c6, V(g.position.x, 5, 0), -60, -250, vive(t, tS, f)); } };
}
