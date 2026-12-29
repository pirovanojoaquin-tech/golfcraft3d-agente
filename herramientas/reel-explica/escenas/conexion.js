/* Pelota de conexión (diseño propio): va entre los antebrazos, colgada del cuello. La usa un muñeco golfista hecho con formas simples.
   1 mm = E unidades. El muñeco mira a la cámara: su brazo derecho queda a la izquierda de la pantalla y pega hacia +x. */
import * as T from "three";
import { V, dice, ini, fin, suena, aroEn, chapa, vive, suave, lim, mez, mezCam, malla, plast, gPelota, matPelota } from "../motor.js";
import { elProducto, piso, junto } from "../golf.js";

const E = 0.0078, PIEL = 0xd9a15f, UNION = 0x8a5a2c, INC = 0.5, ARR = V(0, 1, 0);
const largo = (p, r1, r2, mat) => { const g = new T.CylinderGeometry(r1, r2, 1, 28), m = malla(g, mat, p); m.va = (a, b) => { const d = b.clone().sub(a); m.position.copy(a).addScaledVector(d, 0.5); m.scale.set(1, d.length(), 1); m.quaternion.setFromUnitVectors(ARR, d.normalize()); }; return m; };
const bolita = (p, r, mat) => malla(new T.SphereGeometry(r, 28, 20), mat, p);

/* muñeco: `pose(giro, {codo, saluda})`. giro = radianes alrededor de la columna (negativo = para atrás); codo = cuánto se abre el codo derecho; saluda = 0 a 1, el brazo derecho suelta el palo */
async function muneco(g, { conPelota = true, tam = 257.5 * E } = {}) {
  const u = new T.Group(); g.add(u); const piel = plast(PIEL, { roughness: 0.55 }), un = plast(UNION, { roughness: 0.6 }), remera = plast(0x0b7a4b, { roughness: 0.75, clearcoat: 0 }), pant = plast(0xe9e2d0, { roughness: 0.8, clearcoat: 0 }), zap = plast(0xf6f5f0), ac = new T.MeshPhysicalMaterial({ color: 0xb8bfc4, metalness: 0.9, roughness: 0.26 }), ne = plast(0x15181a);
  const CAD = V(0, 880 * E, -0.4), H = 490 * E, HOM = 185 * E; // cadera, altura de los hombros sobre la cadera, medio ancho de hombros
  for (const s of [-1, 1]) { const ro = V(s * 1.35, 470 * E, 0.15), pie = V(s * 1.6, 0.35, -0.35), m = largo(u, 0.42, 0.62, pant), n = largo(u, 0.3, 0.4, pant); m.va(ro, CAD.clone().add(V(s * 0.62, 0, 0))); n.va(pie, ro); bolita(u, 0.44, pant).position.copy(ro); const z = malla(new T.CapsuleGeometry(0.34, 1.05, 8, 20), zap, u); z.rotation.x = Math.PI / 2; z.position.set(s * 1.7, 0.3, 0.2); }
  const cad = bolita(u, 0.98, pant); cad.scale.set(1.12, 0.75, 0.85); cad.position.copy(CAD);
  const inc = new T.Group(), gi = new T.Group(); inc.position.copy(CAD); inc.rotation.x = INC; u.add(inc); inc.add(gi);
  const tor = malla(new T.LatheGeometry([[0, -0.15], [0.95, 0], [0.98, 0.7], [1.15, 1.9], [1.32, 2.9], [1.15, 3.55], [0.5, 3.95], [0, 4]].map((p) => new T.Vector2(...p)), 48), remera, gi); tor.scale.z = 0.66; const cue = malla(new T.CylinderGeometry(0.4, 0.44, 0.7, 28), piel, inc); cue.position.set(0, H + 0.45, 0.05);
  const cab = new T.Group(); cab.position.set(0, H + 1.45, 0.3); cab.rotation.x = 0.12; inc.add(cab); bolita(cab, 0.85, piel).scale.set(0.88, 1.08, 0.95); const go = malla(new T.SphereGeometry(0.92, 32, 16, 0, Math.PI * 2, 0, Math.PI / 2), remera, cab); go.position.y = 0.2; go.scale.set(0.95, 0.85, 1); const vi = malla(new T.CylinderGeometry(0.82, 0.82, 0.09, 36, 1, false, -Math.PI / 2, Math.PI), remera, cab); vi.position.set(0, 0.24, 0.55); vi.scale.z = 1.1; for (const s of [-1, 1]) bolita(cab, 0.09, ne).position.set(s * 0.29, 0, 0.8);
  /* en el marco inclinado, "para abajo" es este vector */
  const AB = V(0, -Math.cos(INC), Math.sin(INC)), S = [-1, 1].map((s) => V(s * HOM, H - 0.15, 0.1)), MAN = V(0, H - 0.15, 0.1).addScaledVector(AB, 545 * E).add(V(0, 0, 0.35)), K = 0.63;
  const br = [0, 1].map(() => ({ a: largo(gi, 0.33, 0.3, piel), m: largo(gi, 0.46, 0.44, remera), b: largo(gi, 0.24, 0.32, piel), c: bolita(gi, 0.33, un), h: bolita(gi, 0.42, remera), n: bolita(gi, 0.32, ne) }));
  const palo = new T.Group(); gi.add(palo); const v = largo(palo, 0.045, 0.06, ac), gr = largo(palo, 0.12, 0.1, ne), DP = MAN.clone().add(V(0, -5.55, 4.05).applyAxisAngle(V(1, 0, 0), -INC)); v.va(DP, MAN); gr.va(MAN.clone().lerp(DP, 0.2), MAN.clone().lerp(DP, -0.06)); const ca = malla(new T.BoxGeometry(0.62, 0.42, 0.16), ac, palo); ca.position.copy(DP); ca.rotation.x = -INC;
  const cosa = conPelota ? await elProducto(tam, gi) : null, gc = plast(0xb9bec2), cor = conPelota ? [0, 1].map(() => ({ a: largo(inc, 0.055, 0.055, gc), b: largo(inc, 0.055, 0.055, gc) })) : [];
  if (cosa) { inc.add(cosa.g); cosa.g.children[2].visible = false; for (const c of cosa.g.children) c.position.set(0, -73 * E, -55.75 * E); } // la vista trae el cordón apoyado en la mesa: acá va al cuello y la pelota queda centrada
  const CEN = S[0].clone().add(S[1]).multiplyScalar(0.5).lerp(MAN, K), r = 73 * E, NUCA = [-1, 1].map((s) => V(s * 0.44, H + 0.25, 0.1)), PECHO = [-1, 1].map((s) => V(s * 0.3, H - 0.75, 0.98));
  u.pose = (giro, { codo = 0, saluda = 0, pon = 1, cae = 0, t = 0 } = {}) => { gi.rotation.y = giro; const manos = [V(-0.12, 0, 0).add(MAN), V(0.12, 0.28, 0).add(MAN)];
    br.forEach((x, i) => { const s = i ? 1 : -1; let h = manos[i].clone(), c = S[i].clone().lerp(h, 0.5).add(V(s * 0.06, 0, -0.06)); if (!i) { c.add(V(-1.25, 0.35, -0.35).multiplyScalar(codo)); if (saluda) { const w = Math.sin(t * 9) * 0.32; c.lerp(S[0].clone().add(V(-1.75, 0.95, 0.5)), saluda); h.lerp(S[0].clone().add(V(-2.1 + w, 3, 0.8)), saluda); } } x.a.va(S[i], c); x.m.va(S[i], S[i].clone().lerp(c, 0.55)); x.b.va(c, h); x.c.position.copy(c); x.h.position.copy(S[i]); x.n.position.copy(h); });
    if (cosa) { const p = CEN.clone().applyAxisAngle(ARR, giro), a = V(0, H + 0.1, 0.4).addScaledVector(AB, 3.35), q = p.clone(), f = cae > 0 ? 1 - Math.exp(-cae * 7) * Math.cos(cae * 15) : 0; q.lerp(a, Math.min(1.12, f)); q.x += cae > 0 ? Math.sin(cae * 5) * Math.exp(-cae * 1.6) * 0.75 : 0; q.lerp(V(0, H + 1, 9), 1 - pon); cosa.g.visible = pon > 0.02; cosa.g.position.copy(q); cosa.g.quaternion.setFromAxisAngle(V(1, 0, 0), -Math.asin(AB.z) * 1); if (cae <= 0) cosa.g.quaternion.premultiply(new T.Quaternion().setFromAxisAngle(ARR, giro)); else cosa.g.rotation.z += Math.sin(cae * 6) * Math.exp(-cae * 2) * 0.35;
      const b = V(0, r * 0.62, -r * 0.3).applyQuaternion(cosa.g.quaternion).add(cosa.g.position); cor.forEach((c, k) => { c.a.visible = c.b.visible = pon > 0.97; c.a.va(NUCA[k], PECHO[k]); c.b.va(PECHO[k], b); }); } };
  u.pose(0); u.updateMatrixWorld(true); const q = DP.clone(); gi.localToWorld(q); g.worldToLocal(q); u.bolaEn = V(q.x + 0.3, 0.17, q.z); return u;
}
/* medio swing: t0 = golpe. Devuelve el giro de los hombros */
const medio = (t, t0, atras = 0.95, sigue = 1) => { const x = t - t0; if (x < -1.05) return 0; if (x < -0.32) return -atras * suave((x + 1.05) / 0.73); if (x < 0) { const k = 1 + x / 0.32; return -atras * (1 - k * k); } if (x < 0.42) return sigue * (1 - Math.pow(1 - x / 0.42, 2)); return sigue * (1 - suave((x - 0.95) / 0.55)); };
const tiro = (t, t0, S, r, vx, vy) => { const x = t - t0; return x < 0 ? { p: S, r, eje: V(1, 0, 0), gira: 0 } : { p: V(S.x + vx * x, Math.max(r, S.y + vy * x - 9 * x * x), S.z - x * 1.5), r }; };

/* el brazo derecho se va de vacaciones: suelta el palo y saluda; el otro pega como puede */
export async function gancho(g, ln) {
  await piso(g, "pasto", { ancho: 8.4, largo: 11 }); const m = await muneco(g, { conPelota: false }); m.position.z = -1.4; const S = m.bolaEn.clone(), tf = dice(ln, "fue"), tv = dice(ln, "vacaciones"), tP = tv + 0.75, e1 = chapa("De vacaciones", "Brazo derecho", true), e2 = chapa("Trabajando", "Brazo izquierdo"); suena(tf, "pop", 1); suena(tv, "campana", 0.7); suena(tP, "clic", 1.2);
  const A = { p: V(3.4, 10, 24), m: V(0, 7, 0), f: 52 }, B = { p: V(-1.6, 11, 21), m: V(-0.6, 8.4, 0), f: 46 };
  return { cam: (t) => mezCam(A, B, suave((t - tf + 0.2) / 1.1)), bola: (t) => tiro(t, tP, S, 0.2, 9, 2.4), pinta: (t) => { const s = suave((t - tf + 0.1) / 0.5); m.pose(medio(t, tP, 0.75, 0.7), { saluda: s, t }); const G = g.position.x; junto(e1, V(G - 2.8, 9.4, 1), -40, -190, vive(t, tv, fin(ln))); junto(e2, V(G + 1.6, 7.4, 1), 190, 40, vive(t, tv + 0.35, fin(ln)), 3); } };
}
/* la pelota viene, queda entre los antebrazos; un medio swing con los brazos juntos y otro en el que se abre el codo y se cae */
export async function uso(g, ln) {
  await piso(g, "pasto", { ancho: 8.8, largo: 12 }); const m = await muneco(g), b = ini(ln + 1), S = m.bolaEn.clone(), tA = dice(ln, "antebrazos"), tC = dice(ln, "cuello"), t1 = dice(ln + 1, "swing") + 0.75, tJ = dice(ln + 1, "juntos"), tK = dice(ln + 1, "cae"), tE = dice(ln + 1, "escapo"), t2 = tK + 0.55, tS = t2 - 0.62;
  const e0 = chapa("Mide 14,6 cm", "Pelota de conexión", true), e1 = chapa("Cordón incluido", "Al cuello"), e2 = chapa("Juntos", "Los dos brazos", true), e3 = chapa("¡Se cayó!", "Se abrió el codo"); suena(tA - 0.05, "golpe", 0.8); suena(tC, "tecla", 1.2); suena(t1, "clic", 1.4); suena(tJ, "campana", 0.8); suena(tS + 0.1, "pop", 1.2); suena(tS + 0.35, "golpe", 0.8);
  const A = { p: V(3, 9.4, 17), m: V(0, 7.6, 1), f: 34 }, B = { p: V(2.6, 10.5, 27), m: V(0, 6.1, 0.6), f: 37 }, D = { p: V(-1.6, 9.6, 18), m: V(-0.2, 7.5, 1), f: 38 }, S2 = S.clone();
  return { cam: (t) => (t < tS - 0.6 ? mezCam(A, B, suave((t - b + 0.25) / 0.7)) : mezCam(B, D, suave((t - tS + 0.6) / 0.7))), bola: (t) => (t < t1 + 1 ? tiro(t, t1, S, 0.2, 13, 7) : { p: S2, r: 0.2, eje: V(1, 0, 0), gira: 0 }),
    pinta: (t) => { const c = Math.max(0, t - tS), k = suave((t - tS + 0.12) / 0.3) * (1 - 0.35 * suave((t - tS - 0.9) / 0.5)); const gi = t < tS - 0.6 ? medio(t, t1) : -0.8 * suave((t - tS + 0.45) / 0.6) * (1 - suave((t - tS - 0.45) / 0.6)); m.pose(gi, { codo: k, pon: suave((t - tA + 0.45) / 0.5), cae: c, t }); const G = g.position.x;
      junto(e0, V(G, 6.6, 2), 300, 190, vive(t, tA + 0.05, tC - 0.02)); junto(e1, V(G, 9, 1.6), 300, -40, vive(t, tC, b)); junto(e2, V(G, 6.6, 2), 250, 60, vive(t, tJ, tS - 0.5)); junto(e3, V(G, 6, 2), 240, 60, vive(t, tS + 0.2, fin(ln + 1)), 3); } };
}
