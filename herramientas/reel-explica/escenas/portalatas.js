/* Portalatas con forma de bolsa. En el mundo el asa queda hacia +x. Hueco medido en el modelo: 66,6 mm a 13 mm del centro, piso a 12 mm; la lata común mide 66 × 122 */
import * as T from "three";
import { V, C, dice, ini, fin, suena, aroEn, chapa, vive, suave, mez, lim, mezCam, malla, plast, luz, rebota } from "../motor.js";
import { elProducto, piso, entra, junto, RADIO } from "../golf.js";

/* lata de 354 ml sin marca */
function lata(p, e, c = 0xc9211e) {
  const g = new T.Group(); p.add(g); const me = (col) => new T.MeshPhysicalMaterial({ color: col, metalness: 0.35, roughness: 0.3, envMapIntensity: 1.2, clearcoat: 0.6 }), to = (ps, m) => malla(new T.LatheGeometry(ps.map(([x, y]) => new T.Vector2(x * e, y * e)), 64), m, g);
  to([[0, 1], [24, 1], [28, 3], [33, 11], [33, 104], [27.5, 116]], me(c)); to([[33.15, 42], [33.15, 74]], me(0xf1eee6)); to([[27.5, 116], [28, 119], [27, 121], [26, 119], [26, 116.5], [0, 116.5]], me(0xc9ced2));
  const a = malla(new T.TorusGeometry(6 * e, 1.6 * e, 10, 28), me(0xc9ced2), g); a.rotation.x = Math.PI / 2; a.scale.set(1, 1.5, 1); a.position.set(0, 118 * e, 6 * e); return g;
}
const EJE = -13, PISO = 12;
/* para el cierre: con la lata puesta */
export const llena = (p, eje) => lata(eje, p.e).position.set(EJE * p.e, PISO * p.e, 0);

/* la lata al sol: se calienta y deja el charco */
export async function gancho(g, ln) {
  await piso(g, "madera", { ancho: 8.6, largo: 9 }); const e = 0.04, l = lata(g, e), tC = dice(ln, "calienta"), tM = dice(ln, "moja");
  const sol = new T.Group(); g.add(sol); sol.position.set(2.1, 7.2, -2.5); malla(new T.SphereGeometry(0.85, 40, 28), new T.MeshBasicMaterial({ color: 0xffc928 }), sol).castShadow = false; luz(sol, 5.5, 0.9); const ra = Array.from({ length: 10 }, (_, i) => { const r = malla(new T.CapsuleGeometry(0.09, 0.45, 6, 12), new T.MeshBasicMaterial({ color: 0xffc928 }), sol), a = (i / 10) * Math.PI * 2; r.castShadow = false; r.position.set(Math.cos(a) * 1.35, Math.sin(a) * 1.35, 0); r.rotation.z = a - Math.PI / 2; return r; });
  const agua = new T.MeshPhysicalMaterial({ color: 0x9fdcff, roughness: 0.05, metalness: 0, transparent: true, opacity: 0.62, clearcoat: 1, envMapIntensity: 1.6 }), ch = malla(new T.CylinderGeometry(1, 1.03, 0.05, 72), agua, g); ch.position.set(0.15, 0.03, 0.25); ch.castShadow = false;
  const go = Array.from({ length: 16 }, (_, i) => { const q = malla(new T.SphereGeometry(0.075 + (i % 3) * 0.02, 16, 12), agua, g); q.castShadow = false; q.scale.y = 1.4; return { q, a: -0.9 + (i * 2.4) % 2.9, y: 1.2 + ((i * 1.7) % 3), v: 0.35 + (i % 4) * 0.22 }; });
  const c1 = chapa("Tibia", "La lata", true), c2 = chapa("Mojada", "La mesa"); suena(tC, "pop", 1); suena(tM, "golpe", 0.7); suena(tM + 0.25, "pop", 0.8);
  return { cam: (t) => ({ p: V(5 - (t - ini(ln)) * 0.9, 6.8, 16), m: V(0.1, 2.9, 0), f: 36 }), bola: () => ({ p: V(-2.5, RADIO * e, 1.6), r: RADIO * e }),
    pinta: (t) => { const k = rebota((t - tC + 0.25) / 0.35); sol.scale.setScalar(Math.max(0.001, t < tC - 0.25 ? 0 : k)); sol.rotation.z = t * 0.5; const s = suave((t - tM + 0.15) / 1.1); ch.scale.set(0.001 + 2.3 * s, 1, 0.001 + 2 * s); ch.visible = s > 0.01;
      go.forEach(({ q, a, y, v }) => { const h = y - Math.max(0, t - tC) * v; q.visible = t > tC - 0.6 && h > 0.45; q.position.set(Math.sin(a) * 33.6 * e, h, Math.cos(a) * 33.6 * e); }); l.rotation.y = 0.3;
      junto(c1, V(g.position.x, 4.6, 0), -250, -60, vive(t, tC, fin(ln))); junto(c2, V(g.position.x + 1, 0, 1.5), 230, -210, vive(t, tM + 0.25, fin(ln))); } };
}

/* mano cerrada sobre el asa: dedos que la rodean, palma y antebrazo (medidas en mm del diseño) */
function mano(p, e, manga) {
  const g = new T.Group(); p.add(g); const m = plast(0xe8b58a, { roughness: 0.7, clearcoat: 0 }); for (const [z, x] of [[67, 50], [80, 56], [93, 56]]) { const d = malla(new T.TorusGeometry(11.5 * e, 6.4 * e, 14, 32, Math.PI * 1.5), m, g); d.rotation.x = Math.PI / 2; d.rotation.z = Math.PI * 0.05; d.position.set(x * e, z * e, 0); }
  const pa = malla(new T.SphereGeometry(1, 32, 24), m, g); pa.scale.set(14 * e, 24 * e, 15 * e); pa.position.set(76 * e, 78 * e, 0); const br = malla(new T.CapsuleGeometry(13 * e, 120 * e, 10, 24), m, g); br.position.set(118 * e, 38 * e, 0); br.rotation.z = 0.8; const ma = malla(new T.CapsuleGeometry(19 * e, 110 * e, 10, 24), plast(manga, { roughness: 0.8, clearcoat: 0 }), g); ma.position.set(162 * e, -4 * e, 0); ma.rotation.z = 0.8; return g;
}

/* ln: cae la lata adentro · ln+1: la mano en el asa · ln+2: brindis */
export async function uso(g, ln) {
  const pi = await piso(g, "madera", { ancho: 11, largo: 11 }), p = await elProducto(4.7, g), e = p.e, b = new T.Group(); g.add(b); b.add(p.g); const l = lata(b, e), h = mano(b, e, C.rojo), b2 = new T.Group(); g.add(b2);
  const otro = p.g.clone(); otro.children.forEach((x) => { x.material = x.material.clone(); x.material.color.set(C.blanco); }); b2.add(otro); lata(b2, e, C.azul).position.set(EJE * e, PISO * e, 0); mano(b2, e, C.verde); b2.rotation.y = Math.PI;
  const tB = dice(ln, "bolsa"), tJ = dice(ln, "justa") + 0.1, tA = dice(ln + 1, "asa"), tS = dice(ln + 1, "seca"), u = ini(ln + 2), tC = dice(ln + 2, "cargo"), tX = dice(ln + 2, "salud") + 0.15, f = fin(ln + 2), m1 = chapa("354 ml", "Lata común", true), m2 = chapa("El asa", "De acá"), m3 = chapa("Seca", "La mano", true), m4 = chapa("¡Salud!", "", true); m4.style.fontSize = "96px";
  suena(tB - 0.05, "golpe", 0.9); suena(tJ, "clic", 1.5); suena(tJ + 0.05, "marimba2", 0.9); suena(tA, "tic", 1.4); suena(tS, "marimba4", 0.9); suena(tX, "campana", 1.1); aroEn(tX, V(g.position.x, 4.6, 0), 760);
  const gotas = Array.from({ length: 18 }, (_, i) => { const q = malla(new T.SphereGeometry(0.06 + (i % 3) * 0.03, 12, 10), new T.MeshPhysicalMaterial({ color: 0xffd76a, roughness: 0.1, clearcoat: 1 }), g); return { q, vx: ((i * 7) % 11 - 5) * 0.55, vy: 5 + (i % 5) * 0.9, vz: ((i * 5) % 7 - 3) * 0.5 }; }), r = RADIO * e;
  return { cam: (t) => { const A = { p: V(-3 + (t - ini(ln)) * 1.1, 8, 16), m: V(0.1, 3.5, 0), f: 40 }, B = { p: V(5.5, 6.2, 16), m: V(0.55, 3.2, 0), f: 41 }, D = { p: V(Math.sin((t - u) * 0.3) * 2, 8.5, 28), m: V(0, 3.1, 0), f: 40 }; return t < u - 0.1 ? mezCam(A, B, suave((t - ini(ln + 1) + 0.1) / 0.6)) : mezCam(B, D, suave((t - u + 0.1) / 0.7)); },
    bola: (t) => { const s = t - tX; return { p: V(-2.4, r + (s > 0 ? Math.abs(Math.sin(s * 9)) * Math.exp(-s * 4) * 1 : 0), 3), r }; },
    pinta: (t) => { entra(p.g, t, tB); const k = lim((t - tJ + 0.34) / 0.34), a = EJE * e; l.visible = t > ini(ln) - 0.2; l.position.set(a, PISO * e + (t < tJ ? mez(5.1 + Math.sin(t * 4) * 0.1, 0, k * k) : Math.abs(Math.sin((t - tJ) * 18)) * Math.exp(-(t - tJ) * 10) * 0.18), 0);
      const mk = suave((t - tA + 0.35) / 0.4); h.visible = mk > 0.01; h.position.x = (1 - mk) * 7; const al = suave((t - tA - 0.25) / 0.6), j = suave((t - u) / 0.6), ch = t < tX ? suave((t - tC) / Math.max(0.2, tX - tC - 0.12)) * 0 - suave((t - tX + 0.4) / 0.25) * (1 - suave((t - tX + 0.13) / 0.12)) : 0, sep = 62 * e + (t > tX ? Math.exp(-(t - tX) * 5) * Math.sin((t - tX) * 24) * 0.12 + suave((t - tX) / 0.5) * 0.25 : 0);
      const lado = mez(0, sep - ch * 1.1, j), y = al * (1.15 + Math.sin(t * 2.2) * 0.06); b.position.set(lado, y, 0); b.rotation.z = -0.1 * al * (1 - j) + (ch * -0.18 + 0.05) * j; b2.visible = j > 0.01; b2.position.set(mez(-10, -lado, j), y, 0); b2.rotation.z = -b.rotation.z;
      gotas.forEach(({ q, vx, vy, vz }) => { const s = t - tX; q.visible = s > 0 && s < 1.1; q.position.set(vx * s, 5.4 + vy * s - 9 * s * s, vz * s); });
      junto(m1, V(g.position.x, 6.3, 0), 270, -40, vive(t, tJ + 0.1, ini(ln + 1))); junto(m2, V(g.position.x + 2, 4.9, 0), 120, -230, vive(t, tA + 0.05, tS - 0.05)); junto(m3, V(g.position.x + 2, 4.9, 0), 120, -230, vive(t, tS, u - 0.05)); junto(m4, V(g.position.x, 8.1, 0), 0, -60, vive(t, tX, f)); } };
}
