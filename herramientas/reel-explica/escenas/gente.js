/* Persona simple hecha con cápsulas: mira hacia +x. cad = de la cintura para arriba (rotation.z negativo = se agacha); br = los dos brazos (rotation.z: 0 cuelgan, 1.5 adelante, 2.8 arriba) */
import * as T from "three";
import { C, malla, plast } from "../motor.js";

export function persona(g, { remera = C.azul, gorra = C.rojo } = {}) {
  const m = new T.Group(); g.add(m); const piel = 0xe8b58a, mate = { roughness: 0.7, clearcoat: 0 };
  const cap = (p, l, q, c, x, y, z) => { const o = malla(new T.CapsuleGeometry(q, l, 10, 24), plast(c, mate), p); o.position.set(x, y, z); return o; };
  for (const s of [-1, 1]) { cap(m, 2, 0.27, C.blanco, 0, 1.35, s * 0.42); cap(m, 0.35, 0.2, C.negro, 0.16, 0.2, s * 0.42).rotation.z = Math.PI / 2; }
  const cad = new T.Group(); m.add(cad); cad.position.y = 2.6; cap(cad, 0.5, 0.42, C.negro, 0, 0, 0).rotation.x = Math.PI / 2; cap(cad, 1.25, 0.56, remera, 0, 1.05, 0).scale.z = 1.15;
  const esfera = (q, c, y, ...a) => { const o = malla(new T.SphereGeometry(q, 40, 28, ...a), plast(c, c === piel ? mate : {}), cad); o.position.set(0.1, y, 0); return o; };
  esfera(0.52, piel, 2.75); esfera(0.56, gorra, 2.83, 0, 7, 0, 1.5); const vi = malla(new T.CylinderGeometry(0.5, 0.5, 0.07, 32), plast(gorra), cad); vi.position.set(0.55, 2.86, 0);
  const br = [-1, 1].map((s) => { const h = new T.Group(); cad.add(h); h.position.set(0, 1.75, s * 0.78); cap(h, 1.5, 0.2, piel, 0, -0.85, 0); cap(h, 0.3, 0.27, remera, 0, -0.12, 0); return h; });
  return { m, cad, br };
}
