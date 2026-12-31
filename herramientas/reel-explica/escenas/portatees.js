/* Portatees colgante. Medidas del STL (mm): 75 x 24 x 8,4; seis agujeros de 5 mm a lo ancho (eje Y del STL) y una orejita con ranura en una punta */
import * as T from "three";
import { V, dice, ini, fin, suena, aroEn, chapa, vive, suave, sale, mez, lim, azar, mezCam, rebota, malla, plast } from "../motor.js";
import { elProducto, piso, junto, otraPelota, teeMadera, salto, RADIO } from "../golf.js";

const caps = (r, l, col, p, o) => malla(new T.CapsuleGeometry(r, l, 8, 20), plast(col, o), p);
const tubo = (puntos, r, col, p, o) => malla(new T.TubeGeometry(new T.CatmullRomCurve3(puntos), 60, r, 10), plast(col, o), p);
const METAL = { metalness: 0.9, roughness: 0.28, clearcoat: 0 }, TELA = { roughness: 0.85, clearcoat: 0 };

/* banana acostada, curvada, con puntas oscuras y manchas marrones */
function banana(p) {
  const c = document.createElement("canvas"); c.width = 512; c.height = 256; const x = c.getContext("2d"); x.fillStyle = "#f2c81f"; x.fillRect(0, 0, 512, 256);
  for (let i = 0; i < 90; i++) { x.fillStyle = `rgba(92,52,14,${0.45 + azar(i + 2) * 0.5})`; x.beginPath(); x.ellipse(azar(i) * 512, azar(i + 1) * 256, 3 + Math.pow(azar(i + 3), 3) * 24, 3 + Math.pow(azar(i + 4), 3) * 17, azar(i + 5) * 3, 0, 7); x.fill(); }
  for (const [a, w] of [[0, 30], [484, 28]]) { x.fillStyle = "#3d2a10"; x.fillRect(a, 0, w, 256); }
  const map = new T.CanvasTexture(c); map.colorSpace = T.SRGBColorSpace;
  const curva = new T.CatmullRomCurve3([V(-1.45, 0, -0.5), V(-0.75, 0, 0.12), V(0, 0, 0.33), V(0.75, 0, 0.12), V(1.45, 0, -0.5)]), N = 60, M = 20, pos = [], uv = [], ix = [];
  for (let i = 0; i <= N; i++) { const u = i / N, q = curva.getPointAt(u), tg = curva.getTangentAt(u), lado = V(-tg.z, 0, tg.x), r = 0.1 + 0.27 * Math.pow(Math.sin(Math.PI * lim(u * 0.9 + 0.05)), 0.6) - (u < 0.07 || u > 0.93 ? 0.07 : 0);
    for (let j = 0; j <= M; j++) { const a = (j / M) * Math.PI * 2, f = 1 - 0.05 * Math.pow(Math.cos(a * 2.5), 8), v = q.clone().addScaledVector(lado, Math.cos(a) * r * f); v.y = 0.37 + Math.sin(a) * r * f; pos.push(v.x, v.y, v.z); uv.push(u, j / M); if (i < N && j < M) { const k = i * (M + 1) + j; ix.push(k, k + M + 1, k + 1, k + 1, k + M + 1, k + M + 2); } } }
  const g = new T.BufferGeometry(); g.setAttribute("position", new T.Float32BufferAttribute(pos, 3)); g.setAttribute("uv", new T.Float32BufferAttribute(uv, 2)); g.setIndex(ix); g.computeVertexNormals();
  const o = new T.Group(); p.add(o); malla(g, new T.MeshPhysicalMaterial({ map, roughness: 0.55, side: T.DoubleSide }), o); return o;
}
/* bolsa de golf sin marcas, con tres palos */
export function bolsa(p) {
  const g = new T.Group(); p.add(g); const cuerpo = 0x1d3a5f, vivo = 0xf1eee6, c = (r1, r2, h, y, col) => { const m = malla(new T.CylinderGeometry(r1, r2, h, 48, 1, true), plast(col, { ...TELA, side: T.DoubleSide }), g); m.position.y = y; return m; };
  c(1.35, 1.2, 4.2, 2.35, cuerpo); c(1.3, 1.3, 0.5, 0.25, 0x14181c); c(1.37, 1.36, 0.3, 3.7, vivo); c(1.44, 1.4, 0.42, 4.55, 0x14181c);
  const aro = malla(new T.TorusGeometry(1.42, 0.12, 14, 60), plast(vivo), g); aro.rotation.x = Math.PI / 2; aro.position.y = 4.76; const fondo = malla(new T.CircleGeometry(1.3, 40), new T.MeshBasicMaterial({ color: 0x05080b }), g); fondo.rotation.x = -Math.PI / 2; fondo.position.y = 4.2;
  const b = caps(0.62, 1.3, 0x274d7a, g, TELA); b.scale.set(1.35, 1, 0.55); b.position.set(0, 1.85, 1.24); tubo([V(-0.55, 2.75, 1.6), V(0, 2.9, 1.66), V(0.55, 2.75, 1.6)], 0.05, vivo, g);
  tubo([V(1.34, 4.1, 0), V(2.1, 3.3, 0.2), V(1.9, 1.9, 0.2), V(1.24, 1.2, 0)], 0.14, 0x14181c, g, TELA);
  for (const [x, z, h, k] of [[-0.7, -0.6, 2.1, -0.16], [0.05, -0.85, 2.6, 0.02], [0.75, -0.55, 1.9, 0.17]]) { const v = malla(new T.CylinderGeometry(0.06, 0.06, h + 1, 12), plast(0xb8bfc4, METAL), g); v.position.set(x - Math.sin(k) * 0, 4.2 + h / 2 - 0.2, z); v.rotation.z = -k; const q = caps(0.22, 0.34, 0x8f979d, g, METAL); q.rotation.z = Math.PI / 2 - k; q.position.set(x + Math.sin(k) * (h / 2 + 0.3) + 0.2, 4.2 + h + 0.2, z); }
  return g;
}
const guante = (p) => { const g = new T.Group(); p.add(g); const b = 0xf1eee6, pon = (r, l, x, z, a = 0) => { const m = caps(r, l, b, g, TELA); m.rotation.set(Math.PI / 2, 0, a, "YXZ"); m.rotation.set(Math.PI / 2, 0, a); m.position.set(x, 0.17, z); return m; };
  const palma = pon(0.45, 0.4, 0, 0); palma.scale.set(1, 1, 0.36); for (let i = 0; i < 4; i++) pon(0.115, [0.5, 0.66, 0.62, 0.45][i], -0.34 + i * 0.227, -0.82); pon(0.13, 0.42, 0.56, -0.18, -0.75); const t = malla(new T.BoxGeometry(0.84, 0.36, 0.24), plast(0x14181c, TELA), g); t.position.set(0, 0.17, 0.62); return g; };
const llaves = (p) => { const g = new T.Group(); p.add(g); const aro = malla(new T.TorusGeometry(0.34, 0.055, 12, 40), plast(0xc9ced2, METAL), g); aro.rotation.x = Math.PI / 2; aro.position.y = 0.07;
  [[-0.5, 0xc9a23a], [0.55, 0xb8bfc4]].forEach(([a, col], i) => { const k = new T.Group(); g.add(k); k.rotation.y = a; const m = plast(col, METAL), h = malla(new T.TorusGeometry(0.19, 0.075, 12, 30), m, k); h.rotation.x = Math.PI / 2; h.position.set(0, 0.09 + i * 0.05, 0.5); const v = malla(new T.BoxGeometry(0.12, 0.07, 0.8), m, k); v.position.set(0, 0.09 + i * 0.05, 1.05); for (let j = 0; j < 3; j++) { const d = malla(new T.BoxGeometry(0.11, 0.07, 0.1), m, k); d.position.set(0.11, 0.09 + i * 0.05, 1.05 + j * 0.17); } }); return g; };

/* buscando un tee en la bolsa van saliendo cosas, y al final la banana del torneo pasado */
export async function gancho(g, ln) {
  await piso(g, "madera", { ancho: 11, largo: 13 }); const bo = bolsa(g); bo.position.set(0, 0, -1.6);
  const r = 0.3, boca = V(0, 4.9, -1.2), tT = dice(ln, "tee"), tB = dice(ln, "bolsa"), tE = dice(ln, "encontre"), tBa = dice(ln, "banana") - 0.1, tP = dice(ln, "pasado");
  const cosas = [{ o: guante(g), t: tB - 0.1, a: V(2.45, 0, 0.3), g: -0.4, s: 1 }, { o: llaves(g), t: tE, a: V(-2.3, 0, 1.5), g: 2.3, s: 1 }, { o: banana(g), t: tBa, a: V(0.55, 0, 2.9), g: 0.12, s: 1.15, dura: 0.7 }];
  const caeB = V(-2.3, r, -0.3), e1 = chapa("Un tee", "Yo buscaba", true), e2 = chapa("Torneo pasado", "Banana", true);
  suena(tT, "pop", 1); for (const c of cosas) { suena(c.t, "pop", 1); suena(c.t + (c.dura ?? 0.55), "golpe", 0.6); } suena(tP, "marimba0", 1);
  const A = { p: V(3.8, 13.5, 24), m: V(0, 3.9, 0), f: 36 }, B = { p: V(1.5, 11, 14), m: V(0.1, 1.3, 1.6), f: 34 };
  return { cam: (t) => mezCam(A, B, suave((t - tBa - 0.25) / 0.9)),
    bola: (t) => { const u = (t - tT) / 0.6; return u < 0 ? { p: V(boca.x, 4, boca.z), r: 0.001 } : { p: salto(boca, caeB, u, 4), r, ...(u > 1 ? { eje: V(1, 0, 0), gira: 0 } : {}) }; },
    pinta: (t) => { bo.rotation.z = Math.sin(t * 17) * 0.035 * (t < tBa ? 1 : 0); cosas.forEach((c) => { const u = (t - c.t) / (c.dura ?? 0.55), k = lim(u); c.o.visible = u > 0; c.o.position.copy(salto(boca, c.a, k, 4.5)); c.o.rotation.set((1 - k) * 4, c.g + (1 - k) * 2, 0); c.o.scale.setScalar(c.s * mez(0.4, 1, sale(k * 1.6))); });
      junto(e1, V(g.position.x, 5.2, -1.2), 300, 0, vive(t, tT, tBa - 0.15), 3); junto(e2, V(g.position.x + 0.5, 0.5, 2.9), 0, -330, vive(t, tP - 0.15, fin(ln)), -3); } };
}

/* se cargan seis tees, se cuelga de la bolsa, sale uno y se pega el primer tiro */
export async function uso(g, ln) {
  const e = 0.075, r = RADIO * e, a = ini(ln), Z = -18, ALTO = 4.22 * e, X = [-32.75, -20.75, -8.75, 3.25, 15.25, 27.25].map((x) => x * e);
  await piso(g, "oscura", { ancho: 11, largo: 12 });
  const pz = new T.Group(); g.add(pz); const dentro = new T.Group(); pz.add(dentro); dentro.position.y = -ALTO; const p = await elProducto(75.22 * e, dentro);
  const colores = [0xe2c9a0, 0xc9211e, 0xe2c9a0, 0xf8c400, 0xe2c9a0, 0x1450b8];
  /* el tee va acostado, con la cabeza hacia +z: la parte acampanada apoya en la cara de la pieza */
  const Z0 = (12 - 42.9) * e, tees = X.map((x, i) => { const o = teeMadera(dentro, e, colores[i]); o.rotation.x = Math.PI / 2; o.position.set(x, ALTO, Z0); return o; });
  const tS = dice(ln, "seis") + 0.05, paso = Math.max(0.14, (dice(ln, "colgados") - tS - 0.4) / 5), tC = dice(ln, "colgados"), tBo = dice(ln, "bolsa"), tU = dice(ln, "sacas"), tSa = dice(ln, "salis");
  const tLl = tBo + 0.05, tPl = tU + 0.85, tBa = tU + 1.15, tG = Math.max(tSa + 0.45, tBa + 0.3);
  X.forEach((_, i) => suena(tS + i * paso + 0.22, "tecla", 1.2)); suena(tC, "pop", 1); suena(tLl, "golpe", 0.8); suena(tU, "clic", 1.2); suena(tPl, "tecla", 1.4); suena(tBa, "pop", 0.8); suena(tG, "golpe", 1.4); suena(tG + 0.1, "campana", 0.9);
  /* la bolsa, parada en el pasto, con la argolla y el cordón */
  const PUNTA = V(3.6, 0, Z + 7.5);
  const pi = await piso(g, "pasto", { ancho: 20, largo: 23, sin: (x, z) => Math.hypot(x, z + 7.6) < 6.3 || Math.hypot(x - PUNTA.x, z - 6.5) < 0.3 }); pi.position.z = Z + 1;
  const bo = new T.Group(); g.add(bo); bo.position.set(0, 0, Z - 7.2); const tela = plast(0x1d3a5f, TELA), cil = (R2, h, y, m) => { const q = malla(new T.CylinderGeometry(R2, R2, h, 64), m, bo); q.position.y = y; };
  cil(5.6, 14, 7, tela); cil(5.75, 1, 0.5, plast(0x14181c, TELA)); cil(5.72, 1.2, 14.2, plast(0x14181c, TELA)); cil(5.68, 0.5, 12.6, plast(0xf1eee6, TELA));
  for (const [x, h] of [[-2.6, 4], [0, 5], [2.6, 3.6]]) { const v = malla(new T.CylinderGeometry(0.16, 0.16, h, 12), plast(0xb8bfc4, METAL), bo); v.position.set(x, 14.5 + h / 2, -1); const q = caps(0.55, 0.8, 0x8f979d, bo, METAL); q.rotation.z = Math.PI / 2; q.position.set(x + 0.5, 14.6 + h, -1); }
  const ARGO = V(0, 12.3, Z), lengua = malla(new T.BoxGeometry(0.9, 0.25, 1.55), plast(0x14181c, TELA), g); lengua.position.set(0, ARGO.y + 0.4, Z - 0.95);
  const argolla = malla(new T.TorusGeometry(0.42, 0.1, 14, 40), plast(0xc9ced2, METAL), g); argolla.position.copy(ARGO).add(V(0, 0.05, 0));
  const COLGADO = V(0, 6.4, Z), yR = COLGADO.y + 35.6 * e, c0 = ARGO.y - 0.36;
  const cordon = tubo([V(0, c0, Z + 0.06), V(0.02, c0 - 1.4, Z + 0.34), V(0, yR + 0.12, Z + 0.34), V(0, yR, Z), V(0, yR + 0.12, Z - 0.34), V(-0.02, c0 - 1.4, Z - 0.34), V(0, c0, Z - 0.06)], 0.06, 0xf1eee6, g, TELA);
  /* el tee que se saca (el de abajo), el que queda clavado, la pelota y el palo */
  const PICADO = 30 * e, ARRIBA = PICADO + r - 0.1, palo = new T.Group(); g.add(palo);
  /* madera: cara plana hacia la pelota (x = 0) y panza hacia atrás */
  const perfil = new T.Shape(); perfil.moveTo(0, -0.9); perfil.lineTo(2.3, -0.9); perfil.quadraticCurveTo(3.9, -0.6, 3.6, 0.4); perfil.quadraticCurveTo(3, 1.5, 1.2, 1.45); perfil.lineTo(0, 1.1); perfil.closePath();
  const cab = new T.ExtrudeGeometry(perfil, { depth: 2.4, bevelEnabled: true, bevelSize: 0.18, bevelThickness: 0.3, bevelSegments: 4 }); cab.translate(0.18, 0, -1.2); malla(cab, plast(0x23282d, { metalness: 0.6, roughness: 0.3 }), palo); malla(new T.BoxGeometry(0.12, 1.7, 2.4), plast(0xc9ced2, METAL), palo).position.set(0.03, 0.05, 0); const vara = malla(new T.CylinderGeometry(0.19, 0.19, 34, 14), plast(0xb8bfc4, METAL), palo), q = -0.5; vara.position.set(1.7 - Math.sin(q) * 17, 0.9 + Math.cos(q) * 17, 0); vara.rotation.z = q;
  const e1 = chapa("Seis tees", "En fila", true), e2 = chapa("Siempre a mano", "En la bolsa", true), e3 = chapa("¡A jugar!", "Uno menos en la fila");
  const BANCO = { p: V(5.5, 14, 14), m: V(0, 0.2, 0), f: 37 }, BOLSA = { p: V(9, 10, Z + 23), m: V(0, 7.2, Z), f: 37 }, TIRO = { p: V(-1.5, 13, Z + 39), m: V(2.8, 4.2, Z + 5), f: 36 };
  const vuela = (t) => suave((t - tC + 0.05) / (tLl - tC));
  const S = V(-3.6, r, -3.9), quieta = { eje: V(1, 0, 0), gira: 0 }, DONDE = V(PUNTA.x, ARRIBA, PUNTA.z);
  const sacado = new T.Group(); g.add(sacado); const libre = teeMadera(sacado, e, colores[0]); libre.position.y = -27 * e;
  const ESPERA = V(PUNTA.x + 9, r, PUNTA.z - 3), i0 = 0, deTee = V(X[i0] * 0, COLGADO.y + X[i0], Z);
  return { cam: (t) => mezCam(mezCam(BANCO, BOLSA, suave((t - tC + 0.05) / 1)), TIRO, suave((t - tU - 0.1) / 0.75)),
    bola: (t) => { if (t < tC - 0.1) return { p: S.clone(), r: Math.max(0.001, r * rebota((t - a) / 0.4)), ...quieta }; if (t < tBa - 0.35) return { p: salto(S, ESPERA, (t - tC + 0.1) / 1, 5), r, ...quieta };
      if (t < tG) return { p: salto(ESPERA, DONDE, (t - tBa + 0.35) / 0.35, 3.2), r, ...quieta }; const u = t - tG; return { p: DONDE.clone().add(V(-u * 40, u * 22 - u * u * 8, -u * 18)), r }; },
    pinta: (t) => {
      const k = vuela(t), arco = Math.sin(lim(k) * Math.PI); pz.position.set(0, mez(ALTO, COLGADO.y, k) + arco * 4, mez(0, COLGADO.z, k) + arco * 3); pz.rotation.set(0, (k * Math.PI) / 2, (k * Math.PI) / 2, "YXZ");
      const m = (t - tLl) / 0.9; if (m > 0 && m < 1 && t < tU) pz.rotation.x = Math.sin(m * 12) * (1 - m) * 0.05;
      tees.forEach((o, i) => { const u = lim((t - tS - i * paso) / 0.24); o.visible = t > tS + i * paso - 0.02; o.position.z = Z0 + (1 - u * u) * 7; if (i === i0 && t > tU) { o.position.z = Z0 + suave((t - tU) / 0.3) * (48 * e); o.visible = t < tU + 0.3; } });
      /* sale derecho por donde entró (hacia +x), gira con la punta hacia abajo y se clava */
      const s = t - tU - 0.3; sacado.visible = s >= 0; if (s >= 0) { const de = V(deTee.x + (Z0 + 48 * e + 27 * e), deTee.y, deTee.z), alto = V(PUNTA.x, PICADO + 3, PUNTA.z), h = suave(s / 0.4), baja = suave((t - tPl + 0.15) / 0.15); libre.position.y = -27 * e;
        const meta = V(PUNTA.x, PICADO - 27 * e, PUNTA.z); sacado.position.copy(salto(de, alto, h, 1.5)).lerp(meta, baja); sacado.rotation.z = mez(-Math.PI / 2, 0, h); }
      cordon.visible = argolla.visible = t > tLl - 0.02;
      const w = t - tG; palo.visible = t > tG - 0.75 && t < tG + 0.55; const x = w < 0 ? (w < -0.25 ? mez(2.5, 5, suave((w + 0.75) / 0.45)) : mez(0, 5, Math.pow(-w / 0.25, 0.8))) : -sale(w / 0.5) * 4; palo.position.set(PUNTA.x + r + x, ARRIBA + (x * x) / 14, PUNTA.z); palo.rotation.z = x / 18;
      junto(e1, V(0, 0.6, 0), 0, -470, vive(t, dice(ln, "fila") - 0.1, tC), -3); junto(e2, V(g.position.x, COLGADO.y, Z), -290, 330, vive(t, tBo + 0.15, tU), -3); junto(e3, V(g.position.x + PUNTA.x, ARRIBA, PUNTA.z), -100, 330, vive(t, tG - 0.1, fin(ln)), 3);
    } };
}

/* los de atrás, que ya estaban suspirando, se relajan */
export async function atras(g, ln) {
  await piso(g, "pasto", { ancho: 12, largo: 12, sin: (x, z) => Math.abs(z) < 1 && Math.abs(Math.abs(x) - 2.3) < 1.2 || Math.hypot(x, z) < 1.2 });
  const r = 1, tA = dice(ln, "atras"), tD = dice(ln, "dejan"), tS = dice(ln, "suspirar"), XS = [-2.3, 0, 2.3], otras = [otraPelota(g, r), null, otraPelota(g, r)], negro = plast(0x14181c);
  const caras = XS.map((x, i) => { const c = new T.Group(); g.add(c); const sobre = (ax, ay) => V(Math.sin(ax) * Math.cos(ay), Math.sin(ay), Math.cos(ax) * Math.cos(ay)).multiplyScalar(r * 1.01);
    const ojos = [-1, 1].map((s) => { const o = malla(new T.SphereGeometry(0.13, 20, 14), negro, c); o.position.copy(sobre(s * 0.36, 0.3)); return o; });
    const boca = (s) => tubo([-1, -0.5, 0, 0.5, 1].map((k) => sobre(k * 0.34, -0.22 + s * (k * k - 0.5) * 0.2).multiplyScalar(1.01)), 0.045, 0x14181c, c);
    const soplo = [0, 1, 2].map(() => malla(new T.SphereGeometry(0.28, 16, 12), new T.MeshStandardMaterial({ color: 0xffffff, transparent: true, roughness: 1 }), g)); return { c, x, ojos, triste: boca(-1), feliz: boca(1), soplo, f: i * 0.45 }; });
  const reloj = new T.Group(); g.add(reloj); reloj.position.set(0, 4.5, -1); const esf = malla(new T.CylinderGeometry(1.35, 1.35, 0.25, 64), plast(0xfbf6e9), reloj); esf.rotation.x = Math.PI / 2; malla(new T.TorusGeometry(1.4, 0.15, 14, 64), plast(0xc9211e), reloj);
  for (let i = 0; i < 12; i++) { const m = malla(new T.BoxGeometry(0.07, 0.22, 0.06), negro, reloj), q = (i / 12) * Math.PI * 2; m.position.set(Math.sin(q) * 1.08, Math.cos(q) * 1.08, 0.16); m.rotation.z = -q; }
  const agujas = [[0.95, 0.09, 0.2], [0.65, 0.13, 0.27]].map(([l, w, z]) => { const h = new T.Group(); reloj.add(h); h.position.z = z; const m = malla(new T.BoxGeometry(w, l, 0.06), negro, h); m.position.y = l / 2 - 0.08; return h; });
  const e1 = chapa("¿Y? ¿Sale hoy?", "Los de atrás"), e2 = chapa("Sin apuro", "Los de atrás", true); suena(tA, "pop", 1); for (let i = 0; i < 4; i++) suena(ini(ln) + 0.15 + i * 0.22, "tic", 1.4); suena(tD, "campana", 0.9); suena(tS, "marimba2", 0.8);
  const salta = (t, i) => (t > tD ? Math.abs(Math.sin((t - tD) * 7 - i * 0.6)) * Math.exp(-(t - tD) * 2.2) * 0.45 : 0), pos = (t, i) => V(XS[i], r + salta(t, i), 0), quieta = { eje: V(1, 0, 0), gira: 0 };
  const A = { p: V(1.5, 7, 21), m: V(0, 2.3, 0), f: 36 }, B = { p: V(-1.5, 6, 19), m: V(0, 2.3, 0), f: 36 };
  return { cam: (t) => mezCam(A, B, suave((t - ini(ln)) / (fin(ln) - ini(ln)))), bola: (t) => ({ p: pos(t, 1), r, ...quieta }),
    pinta: (t) => { const calma = t > tD; otras.forEach((o, i) => o?.poner({ p: pos(t, i), r, ...quieta }));
      caras.forEach((c, i) => { c.c.position.copy(pos(t, i)); c.triste.visible = !calma; c.feliz.visible = calma; c.ojos.forEach((o) => o.scale.set(1, calma ? 0.3 : 1, 1));
        c.soplo.forEach((s, j) => { const u = ((t - ini(ln) - c.f - j * 0.09) % 1.2) / 0.7; s.visible = !calma && u > 0 && u < 1; s.position.set(c.x + 0.45 + u * 0.55 + j * 0.16, 1.25 + u * 0.9 + j * 0.12, 0.8); s.scale.setScalar(0.5 + u * 0.7 - j * 0.12); s.material.opacity = 0.75 * (1 - lim(u)); }); });
      const giro = calma ? tD - ini(ln) : t - ini(ln); agujas[0].rotation.z = -giro * 6; agujas[1].rotation.z = -giro * 0.9 - 1; reloj.scale.setScalar(1 + (calma ? 0 : Math.abs(Math.sin(t * 9)) * 0.04));
      junto(e1, V(g.position.x, 4.5, -1), 0, -250, vive(t, ini(ln) + 0.05, tD), -3); junto(e2, V(g.position.x, 4.5, -1), 0, -250, vive(t, tD + 0.1, fin(ln)), 3); } };
}
