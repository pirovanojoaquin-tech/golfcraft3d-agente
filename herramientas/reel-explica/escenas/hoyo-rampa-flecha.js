/* Hoyo de putt con rampa y flecha */
import * as T from "three";
import { V, dice, ini, fin, suena, aroEn, chapa, vive, sale, rebota, suave, mez, lim, mezCam } from "../motor.js";
import { elProducto, campo, apoyo, fondoDe, rodada, putter, piso, entra, cae, junto, COSAS, RADIO } from "../golf.js";

/* la alfombra se llena de cosas... y falta el hoyo */
export async function gancho(g, ln) {
  await piso(g, "alfombra", { ancho: 9.4, largo: 8.4 }); const t0 = dice(ln, "alfombra"), t1 = dice(ln, "menos"), t2 = dice(ln, "hoyo");
  const L = [["libros", -2.7, -1.9, 0.4], ["taza", 2.5, -2.4, 0.5], ["bloque", -2.9, 1.5, -0.5], ["control", 2.8, 1.2, 0.5], ["hueso", 0.1, -2.7, 0.3], ["bloque", 0.4, 2.5, 0.9, 0x1450b8]].map(([q, x, z, r, c], i) => { const o = COSAS[q](g, c); o.position.set(x, 0, z); o.rotation.y = r; const t = t0 - 0.3 + i * 0.17; suena(t, i % 2 ? "pop" : "tic", 0.8); return { o, t, x, z }; });
  const d = new T.Group(); g.add(d); const m = new T.MeshBasicMaterial({ color: 0xffd21a }); for (let i = 0; i < 18; i++) { const a = (i / 18) * Math.PI * 2, q = new T.Mesh(new T.BoxGeometry(0.34, 0.05, 0.12), m); q.position.set(Math.cos(a) * 1.25, 0.05, Math.sin(a) * 1.25); q.rotation.y = -a + Math.PI / 2; d.add(q); } const e = chapa("¿Y el hoyo?", "", true); suena(t2, "golpe", 1); aroEn(t2, V(g.position.x, 0, 0.2), 700);
  const r = 0.62;
  return { cam: (t) => ({ p: V(Math.sin(0.45 + t * 0.09) * 19, 13, Math.cos(0.45 + t * 0.09) * 19), m: V(0, 0.1, 0), f: 37 }),
    bola: (t) => { const a = t * 2.1, k = suave((t - t1) / 0.8), q = mez(4.1, 0.0, k); return { p: V(Math.cos(a) * q, r + Math.abs(Math.sin(t * 5)) * 0.35 * (1 - k) , Math.sin(a) * q + 0.2 * k), r }; },
    pinta: (t) => { L.forEach(({ o, t: a, x, z }, i) => { entra(o, t, a, 0, 9); const f = suave((t - t1) / 0.55); o.position.x = x * (1 + f * 0.12); o.position.z = z * (1 + f * 0.12); }); const k = rebota((t - t2) / 0.3); d.visible = t > t2; d.scale.setScalar(Math.max(0.001, k)); d.rotation.y = t * 0.6; junto(e, V(g.position.x, 0.9, 0), 0, -120, vive(t, t2 + 0.05, fin(ln) + 0.02)); } };
}
/* se apoya, se sigue la flecha, se patea y entra; después cambia de piso */
export async function uso(g, ln) {
  const vuelta = new T.Group(); g.add(vuelta); const pisos = [await piso(vuelta, "alfombra", { ancho: 9, largo: 17, tonos: ["#d9c7a4", "#7c4a2a"] }), await piso(vuelta, "patio", { ancho: 9, largo: 17 }), await piso(vuelta, "pasto", { ancho: 9, largo: 17, sin: (x, z) => Math.abs(x) < 1.9 && z < 0.5 && z > -4.8 })];
  const Z = -2.2, p = await elProducto(5.4, g), r = RADIO * p.e, alt = apoyo(campo(p.pz.gs), r, 0, Z), hoyo = fondoDe(alt, Z - 8 * p.e, Z - 36 * p.e); p.g.position.z = Z;
  const tA = dice(ln, "apoyas") + 0.25, tF = dice(ln, "flecha"), tP = dice(ln, "pateas") + 0.2, tR = dice(ln, "rampa"), tD = dice(ln, "adentro") + 0.1, ruta = rodada([[tP, 0, 4.4], [Math.max(tP + 0.5, tR), 0, Z + 2.6, "lin"], [tD, 0, hoyo, "sale"]], alt, r), palo = putter(g, p.e, { lado: -1 });
  const fl = [0, 1, 2].map((i) => { const s = new T.Shape(); s.moveTo(-0.62, -0.1); s.lineTo(0, 0.42); s.lineTo(0.62, -0.1); s.lineTo(0.62, 0.2); s.lineTo(0, 0.72); s.lineTo(-0.62, 0.2); const m = new T.Mesh(new T.ShapeGeometry(s), new T.MeshBasicMaterial({ color: 0xffd21a, transparent: true, side: T.DoubleSide, depthWrite: false })); m.rotation.x = -Math.PI / 2; m.position.set(0, 0.09, 3.6 - i * 1.15); g.add(m); return m; });
  const e = chapa("¡Adentro!", "", true); suena(tA, "golpe", 1); suena(tP, "clic", 1.4); suena(tD, "campana", 1); suena(tF, "marimba1", 0.8); suena(tF + 0.14, "marimba2", 0.8); suena(tF + 0.28, "marimba4", 0.8); aroEn(tD, V(g.position.x, 0.6, hoyo), 760);
  const nombres = [["alfombra", "La alfombra"], ["patio", "El patio"], ["pasto", "Pasto sintético"]].map(([w, x]) => ({ t: dice(ln + 1, w), e: chapa(x, "Va en", true) })), giros = [nombres[1].t - 0.28, nombres[2].t - 0.28]; nombres.forEach((q) => suena(q.t, "pop", 0.9)); giros.forEach((q) => suena(q, "viento", 0.9));
  const fin2 = fin(ln + 1);
  return { cam: (t) => { const a = { p: V(6.5, 13, 21), m: V(0, 0.4, 0.9), f: 38 }, b = { p: V(3.2, 5.2, 8.6), m: V(0, 0.5, Z), f: 42 }, c = { p: V(-9 + (t - ini(ln + 1)) * 1.3, 11.5, 15.5), m: V(0, 0, -0.6), f: 42 }; return t < ini(ln + 1) - 0.2 ? mezCam(a, b, suave((t - tP - 0.1) / Math.max(0.6, tD - tP))) : mezCam(b, c, suave((t - ini(ln + 1) + 0.2) / 0.7)); },
    bola: (t) => { if (t < tP) { const k = suave((t - ini(ln)) / 0.7); return { p: V(0, r + (1 - k) * 5, 4.4), r, ...(k >= 1 ? { eje: V(1, 0, 0), gira: 0 } : {}) }; } const q = ruta(t); if (t > ini(ln + 1)) { const s = giros.reduce((h, w) => h + Math.sin(lim((t - w) / 0.55) * Math.PI), 0); q.p.y += s * 3.4; } return q; },
    pinta: (t) => { entra(p.g, t, tA); const w = giros.map((q) => suave((t - q) / 0.55)); vuelta.rotation.z = (w[0] + w[1]) * Math.PI; const v = (w[0] >= 0.5 ? 1 : 0) + (w[1] >= 0.5 ? 1 : 0); pisos.forEach((q, i) => { q.visible = i === v; q.rotation.z = i === 1 ? Math.PI : 0; }); p.g.position.y += giros.reduce((h, q) => h + Math.sin(lim((t - q) / 0.55) * Math.PI), 0) * 3.4;
      fl.forEach((m, i) => { const u = t - tF - i * 0.14; m.material.opacity = u < 0 || t > tP + 0.25 ? 0 : 0.55 + 0.45 * Math.sin(t * 14 - i * 1.6); }); palo.pinta(t, tP, 0, 4.4, { amp: 120 }); junto(e, V(g.position.x, 1.4, hoyo), 0, -190, vive(t, tD, fin(ln) + 0.05)); nombres.forEach((q, i) => junto(q.e, V(g.position.x, 2.4, Z), 0, -210, vive(t, q.t, i < 2 ? nombres[i + 1].t - 0.12 : fin2))); } };
}
