/* Entrenador de línea de putt (diseño propio). Medidas del modelo (disenos/entrenador-de-linea-de-putt/comun.scad), en mm desde el centro de la placa */
import * as T from "three";
import { V, dice, ini, fin, suena, aroEn, chapa, vive, suave, lim, mezCam, rebota, malla } from "../motor.js";
import { elProducto, campo, apoyo, rodada, putter, piso, entra, junto, salto, COSAS, RADIO } from "../golf.js";

const BOLA = 86, NIVEL = { 2: [29.9, -59], 3: [27.4, -84] }, TOCA = 21.35 + 2.65; // centro de la bola y de cada tope; distancia a la que la bola toca el tope
/* "salió perfecto, se corrió el hoyo": la pelota va derecho y el hoyo se aparta */
export async function gancho(g, ln) {
  await piso(g, "pasto", { ancho: 7.2, largo: 12.6 }); const b = COSAS.bandera(g, "", 0xf06a12), r = 0.42, e = r / RADIO, I = 4.2, Z = -3.6, tP = dice(ln, "putt") + 0.15, tf = dice(ln, "perfecto"), th = dice(ln, "hoyo"), tc = dice(ln, "corrio"); b.scale.setScalar(0.85);
  const palo = putter(g, e, { lado: -1 }), ruta = rodada([[tP, 0, I], [tc, 0, Z + 1.1, "lin"], [tc + 0.9, 0, Z - 1.9, "sale"]], () => r, r), e1 = chapa("Perfecto", "Mi putt", true), e2 = chapa("Se corrió", "El hoyo"); suena(tP, "clic", 1.4); suena(tf, "campana", 0.8); suena(tc - 0.05, "pop", 1.2); suena(tc + 0.28, "golpe", 0.8);
  const A = { p: V(-6, 11.5, 18), m: V(0, 1.8, 0), f: 40 }, B = { p: V(-3.5, 9.5, 14.5), m: V(0.7, 1.9, -1.6), f: 40 };
  return { cam: (t) => mezCam(A, B, suave((t - th + 0.3) / 1)), bola: (t) => (t < tP ? { p: V(0, r + (1 - suave((t - ini(ln) + 0.1) / 0.4)) * 4, I), r, ...(t > ini(ln) + 0.4 ? { eje: V(1, 0, 0), gira: 0 } : {}) } : ruta(t)),
    pinta: (t) => { b.flamea(t); const k = suave((t - tc + 0.05) / 0.34); b.position.set(k * 2.1, Math.sin(lim((t - tc + 0.05) / 0.34) * Math.PI) * 1, Z); b.rotation.z = Math.sin(lim((t - tc + 0.05) / 0.34) * Math.PI) * -0.22; palo.pinta(t, tP, 0, I, { amp: 130, antes: 0.6, dura: 0.7 });
      junto(e1, V(g.position.x, 1, 1), -230, -60, vive(t, tf, th)); junto(e2, V(g.position.x + 2.1, 2.4, Z), 150, -40, vive(t, tc + 0.1, fin(ln)), 3); } };
}
/* tres putts: uno limpio en el nivel 2, uno torcido que voltea un tope, y uno limpio en el nivel 3 */
export async function uso(g, ln) {
  const Z = -0.5, p = await elProducto(7.6, g), e = p.e, r = RADIO * e, [, , gt] = p.pz.gs, alt = apoyo(campo(p.pz.gs.slice(0, 2)), r, 0, Z), I = Z + BOLA * e, F = -6.9, zN = (n) => Z + NIVEL[n][1] * e, xN = (n) => NIVEL[n][0] * e, piso0 = 2.6 * e; p.g.position.z = Z;
  await piso(g, "alfombra", { ancho: 8.4, largo: 15.6, tonos: ["#cdb48a", "#7a2f22"] }); p.g.children[2].visible = false;
  const topes = [-1, 1].map((s) => { const q = gt.index ? gt.toNonIndexed() : gt.clone(), a = q.attributes.position, v = []; for (let i = 0; i < a.count; i += 3) if (Math.sign(a.getX(i)) === s) for (let k = 0; k < 3; k++) v.push(a.getX(i + k) - s * xN(2), a.getY(i + k) - piso0, a.getZ(i + k) - NIVEL[2][1] * e); const h = new T.BufferGeometry(); h.setAttribute("position", new T.Float32BufferAttribute(v, 3)); h.computeVertexNormals(); const o = new T.Group(); g.add(o); malla(h, p.g.children[2].material, o); return { o, s }; });
  const a = ini(ln + 1), c = ini(ln + 2), tA = dice(ln, "placa") - 0.1, tB = dice(ln, "bola") + 0.1, tT = tA + 0.5, tP = dice(ln, "pateas") + 0.05, tU = dice(ln, "topes"), tr = dice(ln + 1, "toca") + 0.1, tt = dice(ln + 1, "torcida"), h2 = tr - 0.5, tn = dice(ln + 2, "nivel") - 0.15, h3 = dice(ln + 2, "tres") + 0.1, x2 = xN(2) - TOCA * e, S = V(0, alt(0, I), I);
  const q1 = rodada([[tP, 0, I], [tP + 0.55, 0, zN(2), "lin"], [tP + 1.3, 0, F, "sale"]], alt, r), q2 = rodada([[h2, 0, I], [tr, x2, zN(2) + 2 * e, "lin"], [tr + 1, -1.3, F + 0.5, "sale"]], alt, r), q3 = rodada([[h3, 0, I], [h3 + 0.6, 0, zN(3), "lin"], [h3 + 1.3, 0, F, "sale"]], alt, r), P = [putter(g, e, { lado: -1 }), putter(g, e, { lado: -1, dir: -0.04 }), putter(g, e, { lado: -1 })];
  const e1 = chapa("Pasó limpia", "Nivel 2", true), e2 = chapa("¡Tac!", "Tocó el tope"), e3 = chapa("Salió torcida", ""), e4 = chapa("Nivel 3", "Más angosto", true);
  suena(tA, "golpe", 1); suena(tB, "pop", 0.8); suena(tT, "tecla", 1); suena(tT + 0.12, "tecla", 1); for (const t of [tP, h2, h3]) suena(t, "clic", 1.4); suena(tP + 0.55, "campana", 0.8); suena(tr, "golpe", 1.2); suena(tr + 0.3, "tecla", 1.4); suena(tn + 0.35, "tecla", 1.2); suena(h3 + 0.6, "campana", 1); aroEn(tr, V(g.position.x + xN(2), 0.7, zN(2)), 480, "#ff5a47"); aroEn(h3 + 0.6, V(g.position.x, 0.5, zN(3)), 480);
  const quieta = { eje: V(1, 0, 0), gira: 0 }, vuelve = (t, t0, de) => ({ p: salto(de, S, (t - t0) / 0.42, 3), r, ...(t > t0 + 0.42 ? quieta : {}) }), f1 = q1(tP + 9).p, f2 = q2(tr + 9).p;
  const A = { p: V(5.6, 11.5, 17.5), m: V(0, 0.5, 0), f: 36 }, B = { p: V(-3.6, 8.6, 13), m: V(0.4, 0.5, -1.9), f: 38 }, D = { p: V(0.2, 8.4, 14.5), m: V(0, 0.4, -1.6), f: 36 };
  return { cam: (t) => (t < c - 0.2 ? mezCam(A, B, suave((t - a + 0.35) / 0.7)) : mezCam(B, D, suave((t - c + 0.2) / 0.7))),
    bola: (t) => (t < tP ? { p: V(0, S.y + (1 - suave((t - tB + 0.45) / 0.45)) * 7, I), r, ...(t > tB ? quieta : {}) } : t < a - 0.15 ? q1(t) : t < h2 ? vuelve(t, a - 0.15, f1) : t < c - 0.1 ? q2(t) : t < h3 ? vuelve(t, c - 0.1, f2) : q3(t)),
    pinta: (t) => { entra(p.g, t, tA); const cae = lim((t - tr) / 0.34), k = suave((t - tn) / 0.4), arco = Math.sin(lim((t - tn) / 0.4) * Math.PI) * 1.1;
      topes.forEach(({ o, s }) => { const v = s > 0 ? rebota(cae) * (cae > 0 ? 1 : 0) * (1 - k) : 0, u = t - tT - (s > 0 ? 0.12 : 0); o.visible = u > -0.3; o.position.set(s * (xN(2) + (xN(3) - xN(2)) * k) + v * 24 * e, piso0 + v * 4.6 * e + (u < 0 ? (u / 0.3) ** 2 * 5 : 0) + arco, zN(2) + (zN(3) - zN(2)) * k - v * 10 * e); o.rotation.set(-v * 0.5, 0, -v * 1.5); });
      P[0].pinta(t, tP, 0, I, { amp: 120, antes: 0.6, dura: 0.6 }); if (t > a - 0.1) P[0].visible = false; P[1].pinta(t, h2, 0, I, { amp: 120, antes: 0.45, dura: 0.6 }); P[2].pinta(t, h3, 0, I, { amp: 120, antes: 0.6, dura: 0.7 });
      const X = g.position.x; junto(e1, V(X - xN(2), 0.8, zN(2)), -250, -120, vive(t, Math.max(tU, tP + 0.5), a - 0.05)); junto(e2, V(X + xN(2), 1, zN(2)), 130, -170, vive(t, tr, tt - 0.05)); junto(e3, V(X, 0.8, zN(2)), 40, -250, vive(t, tt, c)); junto(e4, V(X + xN(3), 0.8, zN(3)), 230, -110, vive(t, tn + 0.3, fin(ln + 2))); } };
}
