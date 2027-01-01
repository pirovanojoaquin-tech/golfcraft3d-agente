/* Valija para 6 pelotas. Eje de la tapa medido en el modelo: y -51,6, z 35; abierta, 105°. Cada pelota encaja a presión con el centro a 24,7 mm.
   En el mundo el frente (broches) mira a la cámara con giro 180. Piezas: cuerpo, tapa-cerrada (la tapa en su lugar) y broches-vista (los pernos en la tapa y los brazos trabados en el cuerpo, medido). */
import * as T from "three";
import { R, V, C, dice, ini, fin, suena, aroEn, chapa, vive, suave, mez, lim, pieza, malla, plast, mezCam } from "../motor.js";
import { piso, junto, otraPelota, COSAS, RADIO } from "../golf.js";

const HUECOS = [[-50, -21], [0, -21], [50, -21], [-50, 24], [0, 24], [50, 24]], ALTO = 24.7, EJE = [-51.63, 35.05], BRO = [51.12, 45.05], CY = 0;   // CY: centro del largo de las tres piezas juntas
async function valija(g, tam, [c1, c2] = ["negro", "blanco"]) {
  const pz = await pieza(R.producto, ["cuerpo", "tapa-cerrada", "broches-vista"], tam, 180), e = pz.e, v = new T.Group(); g.add(v); const w = (x, y, z) => V(-x * e, z * e, (y - CY) * e);
  const mate = { roughness: 0.55 }, tapa = new T.Group(), bro = new T.Group(), q = w(0, ...EJE), b = w(0, ...BRO); malla(pz.gs[0], plast(C[c1], mate), v); v.add(tapa); tapa.position.copy(q); malla(pz.gs[1], plast(C[c1], mate), tapa).position.copy(q).negate(); tapa.add(bro); bro.position.copy(b).sub(q); malla(pz.gs[2], plast(C[c2], mate), bro).position.copy(b).negate();
  return { v, e, r: RADIO * e, w, abre: (k) => { tapa.rotation.x = (-105 * k * Math.PI) / 180; }, broche: (k) => { bro.rotation.x = -1.9 * k; } };
}
/* sueltas: se van rodando de la mesa */
export async function gancho(g, ln) {
  await piso(g, "oscura", { ancho: 6.6, largo: 6.6 }); const r = 0.55, tS = dice(ln, "sueltas"), tP = dice(ln, "pierden"), f = fin(ln), D = [[-1.3, -0.9, 200], [0.1, -1.2, 260], [1.4, -0.7, 330], [-1.2, 0.8, 150], [0.2, 0.6, 70], [1.4, 0.9, 20]], bs = D.map(() => otraPelota(g, r)), c = chapa("×6", "Quedan", true); c.style.fontSize = "92px";
  const sale1 = D.map((_, i) => tS + 0.05 + [0, 3, 1, 4, 2, 5][i] * 0.2), ru = D.map(([x, z, a], i) => { const d = V(Math.cos((a * Math.PI) / 180), 0, Math.sin((a * Math.PI) / 180)); const bor = Math.min(d.x ? (Math.sign(d.x) * 3.4 - x) / d.x : 99, d.z ? (Math.sign(d.z) * 3.4 - z) / d.z : 99); return { d, bor }; }), v = (s) => 2.4 * s * s + 1.6 * s, cuando = ru.map(({ bor }, i) => sale1[i] + (-1.6 + Math.sqrt(1.6 * 1.6 + 4 * 2.4 * bor)) / 4.8); cuando.forEach((t) => suena(t, "tic", 1.4)); suena(tP, "golpe", 0.5);
  return { cam: (t) => ({ p: V(5 - (t - ini(ln)) * 0.8, 9.5, 15.5), m: V(0, 1, 0), f: 37 }), bola: () => ({ p: V(0, -30, 0), r: 0.01 }),
    pinta: (t) => { bs.forEach((b, i) => { const [x, z] = D[i], { d, bor } = ru[i], s = Math.max(0, t - sale1[i]), l = v(s), u = Math.max(0, t - cuando[i]), y = r - 14 * u * u; b.poner(y < -14 ? null : { p: V(x, y, z).addScaledVector(d, l), r, eje: V(d.z, 0, -d.x), gira: l / r }); }); const n = 6 - cuando.filter((h) => t > h + 0.05).length; c.innerHTML = `<small>Quedan</small>×${n}`; junto(c, V(g.position.x, 2.4, 0), 0, -330, vive(t, ini(ln) + 0.3, f)); } };
}

/* ln: entran las seis · ln+1: tapa, broches y al bolsillo de la bolsa */
export async function uso(g, ln) {
  const mesa = await piso(g, "madera", { ancho: 10, largo: 9 }), K = await valija(g, 6), { v, e, r, w } = K, bs = HUECOS.map(() => otraPelota(v, r)); const tE = dice(ln, "entran"), tL = dice(ln, "lugar"), tC = dice(ln + 1, "cerras"), tT = dice(ln + 1, "trabas") + 0.1, tB = dice(ln + 1, "bolsa", 0), f = fin(ln + 1), h0 = tE - 0.05, paso = (tL - h0) / 5;
  const ho = HUECOS.map((_, i) => h0 + i * paso), c = chapa("×1", "Adentro", true); c.style.fontSize = "92px"; ho.forEach((t, i) => { suena(t, "clic", 1.5); suena(t + 0.02, "marimba" + (i % 5), 0.7); }); suena(tC + 0.42, "golpe", 1); suena(tT, "clic", 1.8); suena(tT + 0.14, "clic", 1.8); aroEn(tT, V(g.position.x, 1.4, 2.3), 940);
  const ma = new T.Group(); g.add(ma); const tela = (a, h, d, x, y, z, col) => { const q = malla(new T.BoxGeometry(a, h, d, 1, 1, 1), plast(col, { roughness: 0.9, clearcoat: 0 }), ma); q.position.set(x, y, z); return q; }; ma.position.set(0, -14, 0); // el costado de la bolsa, con su bolsillo abierto arriba
  malla(new T.CapsuleGeometry(4.4, 13, 12, 48), plast(0x1450b8, { roughness: 0.9, clearcoat: 0 }), ma).position.set(0, 2, -5.6); tela(7.6, 5.4, 0.3, 0, 0, 1.9, 0x0e3d90); tela(0.3, 5.4, 3, -3.75, 0, 0.5, 0x0e3d90); tela(0.3, 5.4, 3, 3.75, 0, 0.5, 0x0e3d90); tela(7.6, 0.3, 3, 0, -2.6, 0.5, 0x0e3d90); tela(7.7, 0.28, 0.42, 0, 2.6, 1.92, 0xf8c400); for (const [x, q] of [[-2.2, 0.1], [0, -0.05], [2.1, -0.12]]) { const s = malla(new T.CylinderGeometry(0.13, 0.13, 8, 14), plast(0xb8bfc4, { metalness: 0.8, roughness: 0.3 }), ma); s.position.set(x, 13.5, -5.6); s.rotation.z = q; const k = malla(new T.BoxGeometry(1.7, 0.9, 0.5), plast(0x9aa1a8, { metalness: 0.8, roughness: 0.3 }), ma); k.position.set(x - q * 4 + 0.6, 17.6, -5.6); }
  const sube = (t) => suave((t - tB + 0.55) / 0.5), cb = chapa("Al bolsillo", "De la bolsa");
  return { cam: (t) => { const A = { p: V(4.5 - (t - ini(ln)) * 0.8, 9.5, 14.5), m: V(0, 2.4, -0.3), f: 45 }, B = { p: V(-3, 7, 15), m: V(0, 1.5, 0), f: 41 }, D = { p: V(3.5, 8.5, 21), m: V(0, 2.6, 0), f: 46 }; const k = sube(t); return k > 0 ? mezCam(B, D, k) : mezCam(A, B, suave((t - tC) / 0.6)); },
    bola: () => ({ p: V(0, -30, 0), r: 0.01 }),
    pinta: (t) => { K.abre(1 - suave((t - tC) / 0.45)); K.broche(1 - suave((t - tT + 0.12) / 0.14)); bs.forEach((b, i) => { const [x, y] = HUECOS[i], u = t - ho[i], k = (u + 0.34) / 0.34, p = w(x, y, ALTO); if (k < 0) return b.poner(null); p.y += k < 1 ? 7 * (1 - k * k) : Math.sin(Math.min(1, u / 0.12) * Math.PI) * -0.07; b.poner({ p, r, eje: V(1, 0.3, 0).normalize(), gira: k < 1 ? (1 - k) * 5 : 0 }); });
      const k = sube(t), d = suave((t - tB - 0.02) / 0.42); mesa.position.y = -14 * k; mesa.visible = k < 0.99; ma.position.y = mez(-16, 1, k); ma.visible = k > 0.01; v.rotation.x = (Math.PI / 2) * k; v.position.set(0, mez(0, 7.6, k) - 4.4 * d, mez(0, -0.45, k)); if (t > tB + 0.44) v.position.y += Math.abs(Math.sin((t - tB - 0.44) * 16)) * Math.exp(-(t - tB - 0.44) * 9) * 0.25;
      const n = ho.filter((h) => t >= h).length; c.innerHTML = `<small>Adentro</small>×${Math.max(1, n)}`; junto(c, V(g.position.x, 4.6, -2), 330, -330, vive(t, ho[0], tC - 0.05)); junto(cb, V(g.position.x + 2, 3.6, 2), 90, -260, vive(t, tB + 0.3, f)); } };
}
/* la vuelta de la cancha: de seis, dos */
export async function vuelta(g, ln) {
  await piso(g, "madera", { ancho: 10, largo: 9 }); const K = await valija(g, 6), { v, r, w } = K, quedan = [1, 5], bs = HUECOS.map(() => otraPelota(v, r)), t6 = dice(ln, "seis"), tV = dice(ln, "vuelven"), tQ = dice(ln, "quieren"), f = fin(ln), se = HUECOS.map((_, i) => tV + [0, 9, 1, 2, 3, 9][i] * 0.16), c1 = chapa("×6", "Salieron"), c2 = chapa("×2", "Volvieron", true); c1.style.fontSize = c2.style.fontSize = "92px"; suena(t6, "marimba4", 1); se.forEach((t, i) => quedan.includes(i) || suena(t, "pop", 0.9)); suena(tQ + 0.1, "marimba0", 1.1);
  return { cam: (t) => ({ p: V(-4 + (t - ini(ln)) * 1, 10.5, 14), m: V(0, 2.5, -0.3), f: 46 }), bola: () => ({ p: V(0, -30, 0), r: 0.01 }),
    pinta: (t) => { K.abre(suave((t - ini(ln) + 0.15) / 0.5)); K.broche(1); bs.forEach((b, i) => { const p = w(...HUECOS[i], ALTO), u = t - se[i]; if (!quedan.includes(i) && u > 0) { const [x, y] = HUECOS[i]; p.add(V(-Math.sign(x || 1) * u * 7, 9 * u - 7 * u * u, u * (4 + i))); if (u > 1.2) return b.poner(null); } b.poner({ p, r, eje: V(1, 0, 0), gira: Math.max(0, u) * 6 }); });
      junto(c1, V(g.position.x, 4.4, -2), -340, -330, vive(t, t6, f)); junto(c2, V(g.position.x, 4.4, -2), 340, -330, vive(t, tQ + 0.1, f)); } };
}
