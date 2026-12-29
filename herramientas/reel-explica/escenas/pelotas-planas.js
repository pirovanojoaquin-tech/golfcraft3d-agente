/* Pelotas de putt con caras planas (diseño propio): ruedan si el golpe llega derecho y se acuestan si llega torcido.
   Medidas de disenos/pelotas-de-putt-con-caras-planas-x3/generar.py: radio 21,335 y anchos 29, 24 y 19 mm; en la vista están cada 52 mm. */
import * as T from "three";
import { V, R, C, dice, ini, fin, suena, aroEn, chapa, vive, suave, sale, lim, mez, mezCam, malla, plast, pieza } from "../motor.js";
import { rodada, putter, piso, junto, COSAS, RADIO } from "../golf.js";

const ANCHO = [29, 24, 19], CADA = 52, R0 = 21.335;
/* las tres por separado, con el eje en x (la cara con el número mira a +x) y centradas en su centro. e = unidades por mm */
async function sueltas(p, e, colores) {
  const tam = (CADA * 2 + R0 * 2) * e, pz = await pieza(R.producto, R.modelo.piezas, tam);
  return ANCHO.map((w, i) => { const g = new T.Group(); p.add(g); pz.gs.forEach((geo, k) => { const q = geo.index ? geo.toNonIndexed() : geo, a = q.attributes.position, n = q.attributes.normal, v = [], m = [], cx = (i - 1) * CADA * e; for (let j = 0; j < a.count; j += 3) { if (Math.abs((a.getX(j) + a.getX(j + 1) + a.getX(j + 2)) / 3 - cx) > (CADA / 2) * e) continue; for (let s = 0; s < 3; s++) { v.push(a.getX(j + s) - cx, a.getY(j + s) - R0 * e, a.getZ(j + s)); m.push(n.getX(j + s), n.getY(j + s), n.getZ(j + s)); } }
      const h = new T.BufferGeometry(); h.setAttribute("position", new T.Float32BufferAttribute(v, 3)); h.setAttribute("normal", new T.Float32BufferAttribute(m, 3)); h.rotateY(Math.PI / 2); malla(h, plast(C[colores[i][k]]), g); });
    g.rotation.order = "YZX"; const b = Math.asin(w / 2 / R0), r = R0 * e;
    /* rueda `gira` radianes, mira a `yaw` y se acuesta `a` radianes para el lado s (geometría exacta: esfera y después el canto) */
    g.pose = (x, z, { gira = 0, yaw = 0, a = 0, s = 1, alto = 0 } = {}) => { const y = a <= b ? r : r * Math.cos(a - b), d = -s * r * (a <= b ? a : b + Math.sin(a - b)); g.position.set(x + Math.cos(yaw) * d, y + alto, z - Math.sin(yaw) * d); g.rotation.set(-gira, yaw, a * s); }; return g; });
}
/* caída de costado: primero cabecea y después se acuesta, con un rebotito */
const vuelca = (t, t0) => { const u = t - t0; if (u < 0) return 0; const k = lim(u / 0.42); return (Math.PI / 2) * (k < 1 ? k * k * k : 1 - Math.abs(Math.sin((u - 0.42) * 15)) * Math.exp(-(u - 0.42) * 9) * 0.22); };

/* el putter entra deslizando desde el lado de la cámara, no desde arriba: con la cámara alta, al bajar cruzaba por delante de las pelotas */
const entra = (p, t, t0, antes, e) => { const k = 1 - suave((t - t0 + antes) / 0.28); if (p.visible && k > 0) { const c = p.children[0].position; c.y += k * (0.6 - 600 * e); c.z += k * 7; } };

/* "yo le dije derecho": la línea va al hoyo, la pelota se va para el otro lado y se cae del borde */
export async function gancho(g, ln) {
  await piso(g, "pasto", { ancho: 7.4, largo: 11.4 }); const r = 0.42, e = r / RADIO, I = 3.9, Z = -3.7, b = COSAS.bandera(g, "", 0xc9211e), td = dice(ln, "derecho"), tP = td + 0.35, te = dice(ln, "entendio"), BX = -3.7, tB = tP + 1.05; b.position.z = Z; b.scale.setScalar(0.85);
  const guia = Array.from({ length: 9 }, (_, i) => { const m = malla(new T.PlaneGeometry(0.16, 0.44), new T.MeshBasicMaterial({ color: 0xffd21a, transparent: true }), g); m.rotation.x = -Math.PI / 2; m.position.set(0, 0.17, mez(I - 0.9, Z + 1, i / 8)); m.castShadow = false; return m; });
  const palo = putter(g, e, { lado: 1 }), dir = V(BX, 0, -1.1 - I), ruta = rodada([[tP, 0, I], [tB, BX, -1.1, "lin"]], () => r, r), vel = dir.clone().divideScalar(tB - tP), e1 = chapa("Derecho", "Yo", true), e2 = chapa("Otra cosa", "El putter"); suena(td, "campana", 0.7); suena(tP, "clic", 1.4); suena(tB + 0.12, "viento", 0.8); suena(tB + 0.75, "golpe", 0.8);
  const A = { p: V(5.6, 10.5, 16.5), m: V(0, 1.4, -0.2), f: 38 }, B = { p: V(1.6, 9.4, 15.5), m: V(-1.5, 0.8, -0.6), f: 40 };
  return { cam: (t) => mezCam(A, B, suave((t - tP) / 1)),
    bola: (t) => { if (t < tP) return { p: V(0, r + (1 - suave((t - ini(ln) + 0.1) / 0.4)) * 4, I), r, ...(t > ini(ln) + 0.4 ? { eje: V(1, 0, 0), gira: 0 } : {}) }; if (t < tB) return ruta(t); const u = Math.min(t - tB, 1.3), q = ruta(tB); return { ...q, p: V(BX + vel.x * u * 0.8, r - 11 * u * u, -1.1 + vel.z * u * 0.8), gira: q.gira + u * 9 }; },
    pinta: (t) => { b.flamea(t); guia.forEach((m, i) => { const k = suave((t - td + 0.25 - i * 0.03) / 0.18) * (1 - suave((t - tP - 0.5) / 0.3)); m.visible = k > 0.01; m.material.opacity = k; }); palo.pinta(t, tP, 0, I, { amp: 130, antes: 0.6, dura: 0.7 });
      junto(e1, V(g.position.x, 0.4, -0.6), 210, -40, vive(t, td, te - 0.05)); junto(e2, V(g.position.x + BX, 0.4, -1.1), 90, -190, vive(t, te, fin(ln)), -3); } };
}
/* un golpe derecho que rueda y uno torcido que se acuesta; después los tres niveles y la 3, que no perdona */
export async function uso(g, ln) {
  const r = 0.66, e = r / R0, a = ini(ln + 1), I = 3.6, col = R.modelo.colores[0], P = await sueltas(g, e, [col, col, col]), [q2] = await sueltas(g, e, [col, col, col]), D = await sueltas(g, e, [col, col, col]); P[1].visible = P[2].visible = false; g.children.slice().forEach((c) => { if (c.isGroup && c !== P[0] && c !== q2 && !D.includes(c)) c.visible = false; });
  await piso(g, "alfombra", { ancho: 8.6, largo: 15.4, tonos: ["#2f6f86", "#f1e3c4"] });
  const tp = dice(ln, "pelotas"), tc = dice(ln, "costados"), tD = dice(ln, "derecho") + 0.1, tT = dice(ln, "torcido") + 0.25, tr = dice(ln, "rueda"), tQ = dice(ln, "cae") - 0.05, X1 = -1.05, X2 = 1.25, TOR = 0.3, sale1 = rodada([[tD, X1, I - 0.6], [tD + 2, X1, -6.6, "sale"]], () => r, r), v2 = 4.4;
  const p1 = putter(g, e, { lado: -1 }), p2 = putter(g, e, { lado: 1, dir: TOR }), e1 = chapa("Rueda", "Golpe derecho", true), e2 = chapa("Se cae", "Golpe torcido"), eC = chapa("Costado plano", ""); suena(tp + 0.05, "golpe", 1); suena(tD, "clic", 1.4); suena(tr, "campana", 0.8); suena(tT, "clic", 1.4); suena(tQ + 0.42, "golpe", 1.1); suena(tQ + 0.6, "tecla", 1.1); aroEn(tc, V(g.position.x + X1 + (ANCHO[0] / 2) * e, r, I - 0.6), 420);
  const tU = dice(ln + 1, "uno"), tA = dice(ln + 1, "ancha"), t3 = dice(ln + 1, "tres"), tN = dice(ln + 1, "perdona"), tG = tN - 0.12, L = [-2, 0, 2], p3 = putter(g, e, { lado: 1, dir: 0.12 }), n = ANCHO.map((w, i) => chapa(`${w} mm`, `Nivel ${i + 1}`, i === 0)), tn = [tU, tA + 0.1, t3]; tn.forEach((t, i) => suena(t, "marimba" + (4 - i * 2), 0.9)); suena(a - 0.02, "golpe", 0.8); suena(tG, "clic", 1.4); suena(tG + 0.75, "golpe", 1.1);
  const A = { p: V(6.6, 6, 14), m: V(-0.9, 0.3, 2.4), f: 25 }, B = { p: V(5.2, 10.2, 16.5), m: V(0.05, 0.2, -0.9), f: 37 }, D1 = { p: V(2.6, 5.8, 14.6), m: V(0, 0.3, 0.2), f: 34 }, D2 = { p: V(4.6, 6.4, 13), m: V(1, 0.2, -0.3), f: 30 };
  return { cam: (t) => (t < a - 0.12 ? mezCam(A, B, suave((t - tD + 0.4) / 0.9)) : mezCam(D1, D2, suave((t - t3 + 0.1) / 0.8))), bola: () => null,
    pinta: (t) => { const u = t < a - 0.12, pasa = t >= tD;
      P[0].visible = u && t > tp - 0.35; if (P[0].visible) { const k = lim((t - tp + 0.32) / 0.37), al = (1 - k * k) * 7; if (!pasa) P[0].pose(X1, I - 0.6, { alto: al, yaw: 0 }); else { const q = sale1(t); P[0].pose(X1, q.p.z, { gira: q.gira }); } }
      q2.visible = u && t > tD + 0.35; if (q2.visible) { const k = suave((t - tD - 0.35) / 0.35), w = Math.max(0, t - tT), f = tQ + 0.1 - tT, s = v2 * (w < f ? w : f + (1 - Math.exp(-(w - f) * 5)) / 5), an = vuelca(t, tQ - 0.02); q2.pose(X2 - Math.sin(TOR) * s, I - 0.6 - Math.cos(TOR) * s, { alto: (1 - k) * 6, yaw: TOR * suave(w / 0.2), gira: s / r, a: an, s: 1 }); }
      if (u) { p1.pinta(t, tD, X1, I - 0.6, { amp: 60, antes: 0.6, dura: 0.55 }); p2.pinta(t, tT, X2, I - 0.6, { amp: 60, antes: 0.5, dura: 0.55 }); entra(p2, t, tT, 0.5, e); } else p1.visible = p2.visible = false;
      D.forEach((d, i) => { d.visible = !u; const k = lim((t - a + 0.2 - i * 0.08) / 0.3), y = 0.5 * (1 - (i === 2 ? suave((t - t3) / 0.35) : 0)); let s = 0, an = 0; if (i === 2 && t > tG) { const w = t - tG; s = w < 0.33 ? w * 4 : 1.32 + (1 - Math.exp(-(w - 0.33) * 5)) * 0.7; an = vuelca(t, tG + 0.33); } d.pose(L[i], 0.4 - s, { alto: (1 - k * k) * 6, yaw: -y, gira: s / r, a: an, s: 1 }); });
      if (!u) p3.pinta(t, tG, L[2], 0.4, { amp: 60, antes: 0.5, dura: 0.6 }); else p3.visible = false;
      const G = g.position.x; junto(eC, V(G + X1 + 0.6, r * 2, I - 0.6), -120, -110, vive(t, tc, tD + 0.1)); junto(e1, V(G + X1, r * 2, -1.5), -140, -110, vive(t, tr, tT + 0.1)); junto(e2, V(G + 0.6, 0.9, 0.6), 150, -170, vive(t, tQ + 0.35, a - 0.14), 3);
      n.forEach((c, i) => junto(c, V(G + L[i], r * 2, 0.4), i === 2 ? 40 : 0, -110, vive(t, tn[i], i === 2 ? tG + 0.3 : tG - 0.35))); } };
}
