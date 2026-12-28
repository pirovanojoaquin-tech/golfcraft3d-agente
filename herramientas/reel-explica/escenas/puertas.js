/* Puertas de putt x3. Medidas de los STL (mm): luz entre patas 60 (ancha), 55 (mediana) y 50 (chica); patas de 3 mm de alto con un agujero de 6 mm */
import * as T from "three";
import { R, V, C, dice, ini, fin, suena, aroEn, chapa, vive, suave, sale, mez, lim, mezCam, pieza, malla, plast } from "../motor.js";
import { rodada, putter, piso, junto, otraPelota, teeMadera, COSAS, RADIO } from "../golf.js";

/* "no le pego torcido": la pelota se va del green y sale de paseo alrededor de la casa */
export async function gancho(g, ln) {
  const r = 0.42, e = r / RADIO, I = 3.6, tP = dice(ln, "pego") + 0.1, tC = dice(ln, "conocer"), tF = fin(ln) - 0.15;
  const pt = await piso(g, "patio", { ancho: 16, largo: 19 }); pt.position.set(0, -0.2, -1); await piso(g, "pasto", { ancho: 6.2, largo: 8.6, sin: (x, z) => Math.hypot(x, z + 2.6) < 0.75 }).then((q) => (q.position.z = 0.8));
  const b = COSAS.bandera(g, "", 0xc9211e); b.scale.setScalar(0.62); b.position.set(0, 0, -1.8);
  const pon = (o, x, z, s = 1, giro = 0) => { o.position.set(x, -0.2, z); o.scale.setScalar(s); o.rotation.y = giro; return o; };
  pon(COSAS.taza(g, 0x1450b8), 4.9, 1, 1.15, -0.6); pon(COSAS.libros(g), 5.6, -4.3, 1, 0.4); pon(COSAS.sillon(g, 0xf06a12), -0.3, -8, 0.95); pon(COSAS.lampara(g), -5.4, -5, 0.95); pon(COSAS.hueso(g), -4.8, 0.3, 1.2, 1.1);
  const alt = (x, z) => r - 0.2 * suave((Math.max(Math.abs(x) - 3.1, -3.5 - z) + 0.12) / 0.3);
  const d = (tF - tP - 0.2) / 7, q = (i) => tP + 0.2 + d * i, ruta = rodada([[tP, 0, I], [q(0.5), 0.5, 1.2, "lin"], [q(1.7), 2.2, -0.4, "lin"], [q(2.7), 4, -2.2, "lin"], [q(3.6), 2.8, -5, "lin"], [q(4.7), -0.6, -5.6, "lin"], [q(5.8), -3.6, -3.4, "lin"], [q(7), -2.7, -0.2, "sale"]], alt, r);
  const palo = putter(g, e, { lado: -1, dir: -0.17 }), e1 = chapa("Salió derecho", "Según yo", true), e2 = chapa("De turismo", "La pelota", true);
  suena(tP, "clic", 1.4); suena(q(2.2), "pop", 1); suena(tC, "marimba2", 1); suena(q(4.5), "marimba3", 0.9); suena(q(6), "marimba4", 0.9);
  const bola = (t) => (t < tP ? { p: V(0, r + (1 - suave((t - ini(ln) + 0.1) / 0.4)) * 4, I), r, ...(t > ini(ln) + 0.4 ? { eje: V(1, 0, 0), gira: 0 } : {}) } : ruta(t));
  /* la cámara acompaña a la pelota, con un poco de atraso para que no tiemble */
  const sigue = (t) => { const s = V(); for (let i = 0; i < 9; i++) s.add(bola(Math.max(0, t - i * 0.07)).p); return s.multiplyScalar(1 / 9); };
  return { cam: (t) => { const k = suave((t - tP) / 1), s = sigue(t), m = V(mez(0, s.x * 0.62, k), 0.9, mez(0.8, s.z * 0.6, k)); return { p: m.clone().add(V(0.6, 10.5, 14)), m, f: 39 }; }, bola,
    pinta: (t) => { b.flamea(t); palo.pinta(t, tP, 0, I, { amp: 40, antes: 0.6, dura: 0.6 }); const p = bola(t).p.clone().add(g.position);
      junto(e1, V(g.position.x, 0.5, I), 270, -560, vive(t, tP + 0.05, tC - 0.45)); junto(e2, p, 0, -190, vive(t, tC - 0.35, fin(ln)), -3); } };
}
/* tres puertas clavadas con tees: un putt por cada una, de la ancha a la chica */
export async function uso(g, ln) {
  const e = 0.047, r = RADIO * e, I = 4.6, ALTO = 35.2 * e;
  const M = [{ a: "grande", w: 100, luz: 60, x: -5.4, z: 2.4, n: "La ancha", cm: "6 cm de ancho" }, { a: "mediana", w: 95, luz: 55, x: 0, z: 0, n: "La mediana", cm: "5,5 cm de ancho" }, { a: "chica", w: 90, luz: 50, x: 5.4, z: -2.4, n: "La chica", cm: "5 cm de ancho" }];
  await piso(g, "pasto", { ancho: 23, largo: 25, sin: (x, z) => M.some((q) => Math.abs(x - q.x) < q.w * e * 0.5 + 0.12 && Math.abs(z - q.z) < 6 * e + 0.16) });
  const tF = dice(ln, "puertas") - 0.1, tT = dice(ln, "clavan") - 0.05, tA = dice(ln, "ancha"), l2 = ln + 1, tL = dice(l2, "limpia"), tV = dice(l2, "vas"), tD = dice(l2, "despues");
  const golpes = [dice(ln, "pateas") + 0.1, dice(l2, "mediana") + 0.1, dice(l2, "chica") + 0.15];
  const color = plast(C.blanco), P = [];
  for (const [i, q] of M.entries()) {
    /* el STL viene acostado: se para sobre las patas, con el arco vertical */
    const geo = (await pieza(R.producto, [q.a], q.w * e)).gs[0]; geo.rotateX(Math.PI / 2); geo.translate(0, ALTO, -5.22 * e);
    const o = new T.Group(); o.position.set(q.x, 0, q.z); g.add(o); const cuerpo = malla(geo, color, o);
    const tees = [-1, 1].map((s) => teeMadera(g, e, [0xc9211e, 0xf8c400, 0x1450b8][i])), hx = (q.w / 2 - 8) * e;
    const b = i ? otraPelota(g, r) : null, ruta = rodada([[golpes[i], q.x, q.z + I], [golpes[i] + 0.27, q.x, q.z, "lin"], [golpes[i] + 0.9, q.x, q.z - 8, "sale"]], () => r, r);
    const ch = chapa(q.cm, q.n, true); P.push({ ...q, o, cuerpo, tees, hx, b, ruta, ch, palo: putter(g, e, { lado: -1 }) });
    suena(tF + i * 0.16, "golpe", 0.9); suena(golpes[i], "clic", 1.4); suena(golpes[i] + 0.3, "campana", 0.7 + i * 0.12); aroEn(golpes[i] + 0.27, V(g.position.x + q.x, 1.3, q.z), 460);
  }
  for (let i = 0; i < 6; i++) suena(tT + i * 0.12 + 0.22, "tecla", 1.1);
  const limpio = chapa("¡Limpia!", "Sin tocar"), bola = chapa("4,3 cm", "La pelota"); suena(tL, "pop", 1); suena(tA - 0.3, "pop", 0.8); suena(golpes[1] - 1, "pop", 0.7); suena(golpes[2] - 1, "pop", 0.7);
  const vista = (i) => ({ p: V(M[i].x + 8.5, 12.5, M[i].z + 18), m: V(M[i].x, 0.9, M[i].z + 1.3), f: 36 }), A = { p: V(7, 24, 37), m: V(0, 0.5, 0.6), f: 37 }, B = { p: V(3, 22, 35), m: V(0, 0.5, 0.8), f: 37 };
  const k0 = (t) => suave((t - tA + 0.45) / 0.8), k1 = (t) => suave((t - tV + 0.1) / 0.7), k2 = (t) => suave((t - tD + 0.05) / 0.65);
  const quieta = { eje: V(1, 0, 0), gira: 0 };
  return { cam: (t) => mezCam(mezCam(mezCam(mezCam(A, B, suave((t - tF) / 2)), vista(0), k0(t)), vista(1), k1(t)), vista(2), k2(t)),
    bola: (t) => (t < golpes[0] ? { p: V(M[0].x, r, M[0].z + I), r: Math.max(0.001, r * sale((t - tA + 0.3) / 0.3)), ...quieta } : { ...P[0].ruta(t), r: Math.max(0.001, r * (1 - suave((t - tV + 0.25) / 0.25))) }),
    pinta: (t) => {
      P.forEach((q, i) => {
        const t0 = tF + i * 0.16, u = t - t0; q.o.visible = u > -0.3; q.o.position.y = u < 0 ? (u / 0.3) ** 2 * 9 : Math.abs(Math.sin(u * 13)) * Math.exp(-u * 9) * 0.5;
        q.tees.forEach((m, j) => { const tt = tT + (i * 2 + j) * 0.12, k = lim((t - tt) / 0.24); m.visible = t > tt; m.position.set(q.x + (j ? 1 : -1) * q.hx, (3 - 44.3) * e + (1 - k * k) * 6, q.z); });
        /* el putter aparece apoyado con su pelota (bajarlo de golpe cruzaba la cámara) y se va por el costado antes del que sigue */
        const w = t - golpes[i]; if (w < (i ? -0.95 : tA - 0.2 - golpes[0])) q.palo.visible = false; else q.palo.pose(w < -0.24 ? -suave((w + 0.6) / 0.36) : w < 0 ? -Math.pow(-w / 0.24, 1.5) : 0.75 * sale(w / 0.4), q.x - 26 * suave((t - [tV - 0.1, tD - 0.05, 1e9][i]) / 0.55), q.z + I, 60);
        if (q.b) { const k = sale((t - golpes[i] + 1) / 0.3); q.b.poner(k > 0 ? (t < golpes[i] ? { p: V(q.x, r, q.z + I), r, eje: V(1, 0, 0), gira: 0 } : q.ruta(t)) : null); q.b.scale.setScalar(Math.max(0.001, r * (t < golpes[i] ? k : i > 1 ? 1 : 1 - suave((t - tD) / 0.25)))); }
        const desde = [tA - 0.1, tV + 0.4, tD + 0.35][i], hasta = [tV - 0.15, tD - 0.05, fin(l2)][i];
        junto(q.ch, V(g.position.x + q.x, 70.4 * e, q.z), 0, -130, vive(t, desde, hasta));
      });
      junto(limpio, V(g.position.x + M[0].x, 0.2, M[0].z), 230, 190, vive(t, tL, tV - 0.1), 4); junto(bola, V(g.position.x + M[1].x, r, M[1].z + I), 300, 40, vive(t, golpes[1] - 0.45, golpes[1]), 3);
    } };
}
