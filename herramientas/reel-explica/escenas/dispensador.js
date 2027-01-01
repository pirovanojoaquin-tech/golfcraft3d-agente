/* Dispensador de 5 pelotas para el putt. En el mundo: el frente (bolsillo) mira a la cámara y el costado abierto da a +x.
   La salida de la pelota sale del modelo real: hay que llevarla en diagonal (sube 4 mm); derecho al costado subiría 19. */
import * as T from "three";
import { V, C, dice, ini, fin, suena, aroEn, chapa, vive, suave, mez, lim, sale, mezCam, malla, plast } from "../motor.js";
import { elProducto, rodada, putter, piso, junto, otraPelota, COSAS, RADIO } from "../golf.js";

const MED = 114.8, PASO = 43.2, X0 = 24.3;                                   // mm del diseño: centro del largo, pelota a pelota, y la primera
const riel = (x) => (x < 52 ? 10 : 10 + (24 * (x - 52)) / 177.6), alto = (x) => riel(x) + 16.9;
const SALE = [[24.3, 0, 26.9], [27, 4, 29.8], [30, 8, 31], [31, 12, 31.3], [32, 16, 31.2], [33, 20, 30.5], [32, 24, 28.8], [31, 28, 26.1], [29, 32, 23.2], [28, 38, 21.4], [27, 52, 21.4], [26, 78, 21.4], [26, 112, 21.4]];
const LARGO = SALE.reduce((a, p, i) => (a.push(i ? a[i - 1] + Math.hypot(p[0] - SALE[i - 1][0], p[1] - SALE[i - 1][1]) : 0), a), []);
const salida = (k) => { const d = lim(k) * LARGO.at(-1); let i = LARGO.findIndex((x) => x >= d); i = Math.max(1, i); const q = (d - LARGO[i - 1]) / (LARGO[i] - LARGO[i - 1]), a = SALE[i - 1], b = SALE[i]; return [mez(a[0], b[0], q), mez(a[1], b[1], q), mez(a[2], b[2], q), d]; };

/* el producto apoyado, sus cinco lugares y la pasada de mm del diseño a mundo */
async function armado(g, tam, x = 0, z = 0) {
  const p = await elProducto(tam, g), e = p.e, r = RADIO * e; p.g.position.set(x, 0, z); if (p.g.children[2]) p.g.children[2].visible = false; /* las pelotas del modelo son solo para el cierre */
  return { ...p, r, x, z, m: (a, b, c) => V(x + b * e, c * e, z - (a - MED) * e), frente: z + MED * e };
}
const girada = (d, r) => ({ eje: V(1, 0, 0), gira: d / r });

/* alguien que se agacha por cada pelota */
export async function gancho(g, ln) {
  await piso(g, "pasto", { ancho: 8.6, largo: 11, sin: () => false }); const r = 0.3, tA = dice(ln, "agachas"), f = fin(ln), n = 3, a = ini(ln) + 0.25, paso = (f - a - 0.1) / n;
  const m = new T.Group(); g.add(m); m.position.set(-1.1, 0, 0); m.rotation.y = 0.35;
  const cap = (p, l, q, c, x, y, z) => { const o = malla(new T.CapsuleGeometry(q, l, 10, 24), plast(c, { roughness: 0.7, clearcoat: 0 }), p); o.position.set(x, y, z); return o; };
  for (const s of [-1, 1]) { cap(m, 2, 0.27, C.blanco, 0, 1.35, s * 0.42); const z = cap(m, 0.35, 0.2, C.negro, 0.16, 0.2, s * 0.42); z.rotation.z = Math.PI / 2; }
  const cad = new T.Group(); m.add(cad); cad.position.y = 2.6; cap(cad, 0.5, 0.42, C.negro, 0, 0, 0).rotation.x = Math.PI / 2; const to = cap(cad, 1.25, 0.56, C.azul, 0, 1.05, 0); to.scale.z = 1.15;
  const cab = malla(new T.SphereGeometry(0.52, 40, 28), plast(0xe8b58a, { roughness: 0.7, clearcoat: 0 }), cad); cab.position.set(0.1, 2.75, 0); const go = malla(new T.SphereGeometry(0.56, 40, 20, 0, 7, 0, 1.5), plast(C.rojo), cad); go.position.set(0.1, 2.83, 0); const vi = malla(new T.CylinderGeometry(0.5, 0.5, 0.07, 32), plast(C.rojo), cad); vi.position.set(0.55, 2.86, 0);
  const br = [-1, 1].map((s) => { const h = new T.Group(); cad.add(h); h.position.set(0, 1.75, s * 0.78); cap(h, 1.5, 0.2, 0xe8b58a, 0, -0.85, 0); cap(h, 0.3, 0.27, C.azul, 0, -0.12, 0); return h; });
  const caja = chapa("×1", "Agachadas", true); caja.style.fontSize = "92px"; const dol = chapa("¡Ay!", "La espalda"); const pel = [0, 1, 2].map(() => otraPelota(g, r)), baja = (t) => { const u = (t - a) / paso, i = Math.floor(u), v = u - i; return u < 0 || i >= n ? [0, Math.min(n - 1, Math.max(0, i))] : [Math.sin(lim(v / 0.86) * Math.PI) ** 0.8, i]; };
  for (let i = 0; i < n; i++) { suena(a + (i + 0.42) * paso, "pop", 0.9); suena(a + (i + 0.1) * paso, "viento", 0.5); } suena(f - 0.55, "golpe", 0.7);
  return { cam: (t) => ({ p: V(7.5 - (t - ini(ln)) * 0.8, 6.2, 17), m: V(0.2, 2.6, 0), f: 36 }), bola: (t) => ({ p: V(2.6, r, 1.6), r }),
    pinta: (t) => { const [k, i] = baja(t); cad.rotation.z = -1.5 * k; cad.position.y = 2.6 - 0.12 * k; br.forEach((h) => (h.rotation.z = 1.5 * k + 0.12)); cab.position.y = 2.75; pel.forEach((q, j) => { const q0 = V(0.75, r, 0.6 - j * 1.1), v = (t - a) / paso - j; if (v < 0.43) q.poner({ p: q0 }); else q.poner(null); });
      caja.innerHTML = `<small>Agachadas</small>×${(t - a) / paso > i + 0.42 ? i + 1 : Math.max(1, i)}`; junto(caja, V(g.position.x + 1.2, 6.2, 0), 60, 10, vive(t, a + 0.42 * paso, f)); junto(dol, V(g.position.x - 1.1, 3.4, 0), -250, 40, vive(t, Math.max(tA + 0.3, f - 1), f)); } };
}

/* ln: se cargan cinco y bajan solas · ln+1: saca una con la punta, pega, baja otra · ln+2: otra y otra */
export async function uso(g, ln) {
  const P = await armado(g, 6.6, -1.05, 1.6), { e, r, m } = P, H = -8.2, tiroX = P.x + 112 * e, tiroZ = m(26, 112, 0).z; await piso(g, "pasto", { ancho: 9, largo: 24, sin: (x, z) => Math.abs(x - P.x) < 33 * e && Math.abs(z - P.z) < 118 * e });
  const ho = COSAS.bandera(g, "", 0xc9211e); ho.position.set(tiroX, 0, H); ho.scale.setScalar(0.9);
  const tC = dice(ln, "cargas"), tB = dice(ln, "bajan"), tF = fin(ln), bs = Array.from({ length: 5 }, () => otraPelota(g, r)), cae0 = ini(ln) + 0.35, ritmo = (tB - cae0 + 0.25) / 5, cinco = chapa("×1", "Cargadas", true); cinco.style.fontSize = "92px";
  const entra = (i) => cae0 + i * ritmo, lugar = (i) => X0 + i * PASO, baja = (i) => 0.25 + 0.5 * (1 - i / 5);          // tarda en rodar hasta su lugar
  for (let i = 0; i < 5; i++) { suena(entra(i) + 0.2, "clic", 1.2); suena(entra(i) + 0.2 + baja(i), "marimba" + i, 0.9); }
  /* turnos: [empieza a arrastrar, la pelota queda afuera, golpe, entra al hoyo] */
  const tP = dice(ln + 1, "punta"), tG = dice(ln + 1, "pegas") + 0.12, tL = dice(ln + 1, "lista"), o1 = dice(ln + 2, "otra", 0), o2 = dice(ln + 2, "otra", 1), G2 = o1 + 0.5, G3 = o2 + 0.62, tA = dice(ln + 2, "agradecida"), G4 = tA + 0.1;
  const turnos = [[tP - 0.35, tP + 0.5, tG], [tL + 0.65, Math.min(o1 + 0.02, G2 - 0.42), G2], [G2 + 0.34, G3 - 0.42, G3], [G3 + 0.4, G4 - 0.5, G4]].map(([a, b, c]) => ({ a, b, c, d: c + 0.62 }));
  const rutas = turnos.map((q) => rodada([[q.c, tiroX, tiroZ], [q.d, tiroX, H, "sale"]], () => r, r)), corre = (q, t) => salida(suave((t - q.a) / (q.b - q.a)));
  turnos.forEach((q, i) => { suena(q.a + 0.1, "tic", 1.4); suena(q.c, "clic", 1.5); suena(q.d, "campana", i ? 0.8 : 1); aroEn(q.d, V(g.position.x + tiroX, 0.1, H), 420); });
  const palo = putter(g, e, { lado: -1 }), lis = chapa("Ya está", "La próxima", true), punta = chapa("Con la punta", "Del putter"), cero = chapa("×0", "Agachadas", true); cero.style.fontSize = "92px"; suena(tL, "pop", 1); suena(tA, "pop", 1);
  /* dónde está la pelota i de la fila (mm de diseño) en t: la de adelante empuja a las demás y, cuando se va, bajan */
  const fila = (i, t) => { let x = lugar(i); for (let j = 0; j < Math.min(i, turnos.length); j++) { const q = turnos[j]; if (t < q.a) break; const [bx, by] = corre(q, t), v = Math.sqrt(Math.max(0, PASO * PASO - by * by)), tope = by < PASO ? bx + v : -1e9, libre = lugar(i - j - 1), cero = lugar(i - j), emp = tope + (i - j - 1) * PASO; x = Math.max(libre, Math.min(Math.max(cero, emp), emp)); if (by >= PASO || emp < libre) x = libre; } return x; };
  return {
    cam: (t) => { const A = { p: V(7.5 - (t - ini(ln)) * 0.7, 10.5, 14.5), m: V(-0.75, 0.5, 0.6), f: 35 }, B = { p: V(3.6, 7.2, 15.5), m: V(-0.15, 0.1, 2.3), f: 33 }, D = { p: V(4.6, 11.5, 19), m: V(0.35, 0.2, -1), f: 38 }; const k1 = suave((t - tF + 0.25) / 0.6), k2 = suave((t - tP - 0.35) / 0.6); return k2 > 0 ? mezCam(B, D, k2) : mezCam(A, B, k1); },
    bola: (t) => { const q = turnos[0]; if (t < entra(0) - 0.1) return { p: V(P.x + Math.cos(t * 4) * 1.2, 4.4, m(205, 0, 0).z), r }; return pone(0, t) ?? { p: V(0, -9, 0), r }; },
    pinta: (t) => {
      ho.flamea(t); for (let i = 1; i < 5; i++) bs[i].poner(pone(i, t)); bs[0].poner(null);
      const n = Array.from({ length: 5 }, (_, i) => entra(i) + 0.2).filter((h) => t >= h).length; cinco.innerHTML = `<small>Cargadas</small>×${Math.max(1, n)}`; junto(cinco, V(g.position.x + P.x, 1.6, m(205, 0, 0).z), 60, -330, vive(t, entra(0) + 0.2, tF - 0.05));
      const q = turnos.find((w) => t < w.c + 0.34) ?? turnos.at(-1); palo.visible = false;
      if (t > q.a - 0.4 && t < q.b + 0.16) {                       // la punta entra por arriba de la pared y arrastra la pelota hacia afuera
        const [bx, by, bz] = corre(q, t), sube = 1 - suave((t - q.a + 0.4) / 0.36) + suave((t - q.b) / 0.16) * 0.12, v = Math.max(0, 36 - bz), toca = Math.sqrt(Math.max(1, RADIO * RADIO - v * v));
        palo.visible = true; palo.rotation.y = 0; palo.position.set(0, 0, 0); const c = palo.children[0]; c.rotation.x = 0; c.position.set(P.x + (by - toca - 53) * e, (33 + sube * 150) * e, m(bx, 0, 0).z - 15 * e);
      } else if (t >= q.b + 0.16 && t < q.c + 0.34) { const u = t - q.c, c = palo.children[0]; c.position.x = 0; palo.pose(u < -0.1 ? -suave((t - q.b - 0.16) / Math.max(0.05, q.c - 0.1 - q.b - 0.16)) : u < 0 ? -Math.pow(-u / 0.1, 1.5) : 0.75 * sale(u / 0.3), tiroX, tiroZ, 120, suave((u - 0.2) / 0.14) * 0.9); }
      junto(punta, V(g.position.x + P.x + 1, 1.2, P.frente), 360, -470, vive(t, tP, tP + 1)); junto(cero, V(g.position.x, 3, H), -230, 60, vive(t, tA, fin(ln + 2))); junto(lis, V(g.position.x + P.x, 1, P.frente), 330, -40, vive(t, tL, tL + 0.8)); } };
  function pone(i, t) {
    if (t < entra(i) - 0.1) return null;
    const h = entra(i) + 0.2; if (t < h) { const k = (t - entra(i) + 0.1) / 0.3; return { p: m(205, 0, alto(205) + 170 * (1 - k * k)), r, ...girada(0, r) }; }
    const k = lim((t - h) / baja(i)), q = turnos[i];
    if (k < 1 || t < turnos[0].a) { const x = mez(205, lugar(i), k * k), g0 = k >= 1 ? Math.abs(Math.sin((t - h - baja(i)) * 16)) * Math.exp(-(t - h - baja(i)) * 12) * 5 : 0; return { p: m(x + g0, 0, alto(x + g0)), r, ...girada((205 - x) * e, r) }; }
    if (q && t >= q.a) { if (t < q.c) { const [x, y, z, d] = corre(q, t); return { p: m(x, y, z), r, eje: V(0, 0, -1), gira: (d * e) / r }; } if (t < q.d) return rutas[i](t); const u = (t - q.d) / 0.16; return u > 1 ? null : { p: V(tiroX, r - u * 1.3 * r, H - u * 0.2), r: r * (1 - u * 0.5), eje: V(1, 0, 0), gira: 0 }; }
    const x = fila(i, t); return { p: m(x, 0, alto(x)), r, ...girada((205 - x) * e, r) };
  }
}
