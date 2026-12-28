/* Lo que hace falta para mostrar el uso: piso, putter, pelota a escala que rueda apoyada en el modelo real, y cosas de la casa.
   Convención: la pelota viene de +z (cerca de la cámara) y va hacia -z. Las medidas en mm se pasan con la escala `e` de la pieza. */
import * as T from "three";
import { R, V, C, mez, lim, suave, sale, rebota, azar, malla, plast, pieza, poner, matPelota, gPelota, enPantalla, ubicar, medir, imagen, W } from "./motor.js";

/* el producto del reel, según `producto` y `modelo` del guion */
export const elProducto = async (tam, p, colores) => { const m = R.modelo, pz = await pieza(R.producto, m.piezas, tam, m.giro ?? 0), g = poner(pz, (colores ?? m.colores[0]).map((c) => C[c] ?? c), p, m.mate ? { clearcoat: 0, roughness: 0.62, envMapIntensity: 0.55 } : {}); return { g, pz, e: pz.e, pinta: (cs) => g.children.forEach((x, i) => x.material.color.set(C[cs[i % cs.length]] ?? cs[i % cs.length])) }; };
export const RADIO = 21.35; // mm, pelota de verdad

/* mapa de alturas de una pieza: para que la pelota ruede apoyada y caiga sola en la copa */
export function campo(gs, { tope = 1e9, paso = 0.02 } = {}) {
  const b = new T.Box3(); gs.forEach((g) => { g.computeBoundingBox(); b.union(g.boundingBox); }); const nx = Math.ceil((b.max.x - b.min.x) / paso) + 1, nz = Math.ceil((b.max.z - b.min.z) / paso) + 1, h = new Float32Array(nx * nz);
  for (const g of gs) { const p = g.attributes.position, ix = g.index, n = ix ? ix.count : p.count, q = (i) => (ix ? ix.getX(i) : i); for (let i = 0; i < n; i += 3) { const [a, c, d] = [q(i), q(i + 1), q(i + 2)], x = [p.getX(a), p.getX(c), p.getX(d)], y = [p.getY(a), p.getY(c), p.getY(d)], z = [p.getZ(a), p.getZ(c), p.getZ(d)]; if (Math.max(...y) > tope) continue; const D = (z[1] - z[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (z[0] - z[2]); if (Math.abs(D) < 1e-9) continue;
    const i0 = Math.max(0, Math.floor((Math.min(...x) - b.min.x) / paso)), i1 = Math.min(nx - 1, Math.ceil((Math.max(...x) - b.min.x) / paso)), j0 = Math.max(0, Math.floor((Math.min(...z) - b.min.z) / paso)), j1 = Math.min(nz - 1, Math.ceil((Math.max(...z) - b.min.z) / paso));
    for (let j = j0; j <= j1; j++) for (let k = i0; k <= i1; k++) { const X = b.min.x + k * paso, Z = b.min.z + j * paso, u = ((z[1] - z[2]) * (X - x[2]) + (x[2] - x[1]) * (Z - z[2])) / D, v = ((z[2] - z[0]) * (X - x[2]) + (x[0] - x[2]) * (Z - z[2])) / D; if (u < -0.01 || v < -0.01 || u + v > 1.01) continue; const Y = u * y[0] + v * y[1] + (1 - u - v) * y[2]; if (Y > h[j * nx + k]) h[j * nx + k] = Y; } } }
  return (x, z) => { const i = Math.round((x - b.min.x) / paso), j = Math.round((z - b.min.z) / paso); return i < 0 || j < 0 || i >= nx || j >= nz ? 0 : h[j * nx + i]; };
}
/* altura del centro de una pelota de radio r apoyada en (x, z) */
export function apoyo(alto, r, dx = 0, dz = 0) { const d = [[0, 0, r]]; for (let k = 1; k <= 6; k++) { const q = (k / 6) * r * 0.98; for (let a = 0; a < 6 * k; a++) { const w = (a / (6 * k)) * Math.PI * 2; d.push([Math.cos(w) * q, Math.sin(w) * q, Math.sqrt(r * r - q * q)]); } } return (x, z) => { let m = r; for (const [a, b, c] of d) { const y = alto(x - dx + a, z - dz + b) + c; if (y > m) m = y; } return m; }; }

/* dónde se queda quieta la pelota entre z0 y z1 (el punto más bajo que encuentra, después de haber subido) */
export const fondoDe = (alt, z0, z1, x = 0) => { let m = 1e9, q = z0; for (let i = 0; i <= 120; i++) { const z = mez(z0, z1, i / 120), y = alt(x, z); if (y < m - 1e-5) { m = y; q = z; } } return q; };
/* rodada: claves [t, x, z, modo] (modo del tramo que llega ahí: sale = frena, lin, entra = acelera); alt(x,z) da la altura */
const MODOS = { sale: (k) => 1 - Math.pow(1 - k, 2.2), lin: (k) => k, entra: (k) => k * k, suave };
export function rodada(claves, alt, r) { const L = [0]; for (let i = 1; i < claves.length; i++) L.push(L[i - 1] + Math.hypot(claves[i][1] - claves[i - 1][1], claves[i][2] - claves[i - 1][2]));
  return (t) => { let i = claves.findIndex((c) => c[0] > t); if (i === 0) i = 1; if (i < 0) i = claves.length; const a = claves[i - 1], b = claves[Math.min(i, claves.length - 1)], k = a === b ? 1 : MODOS[b[3] ?? "lin"](lim((t - a[0]) / (b[0] - a[0]))), x = mez(a[1], b[1], k), z = mez(a[2], b[2], k), d = V(b[2] - a[2], 0, a[1] - b[1]); return { p: V(x, alt(x, z), z), r, eje: d.lengthSq() > 1e-6 ? d.normalize() : V(1, 0, 0), gira: (L[i - 1] + (L[Math.min(i, L.length - 1)] - L[i - 1]) * k) / r }; }; }

/* pelota extra, igual a la principal */
export const otraPelota = (p, r) => { const m = malla(gPelota, matPelota(), p); m.scale.setScalar(r); m.poner = (o) => { m.visible = !!o; if (!o) return; m.position.copy(o.p); if (o.eje) m.setRotationFromAxisAngle(o.eje, o.gira); }; return m; };

/* putter: cabeza de 105 mm, varilla inclinada hacia el que juega; golpea en t0 en dirección `dir` (radianes, 0 = hacia -z) */
export function putter(p, e, { lado = 1, dir = 0 } = {}) { const g = new T.Group(), c = new T.Group(); p.add(g); g.add(c); const ac = new T.MeshPhysicalMaterial({ color: 0xb8bfc4, metalness: 0.9, roughness: 0.26 }), ne = plast(0x15181a, { roughness: 0.6 });
  const s = new T.Shape(), w = 52, h = 13; s.moveTo(-w + 5, -h); s.lineTo(w - 5, -h); s.quadraticCurveTo(w, -h, w, -h + 5); s.lineTo(w, h - 5); s.quadraticCurveTo(w, h, w - 5, h); s.lineTo(-w + 5, h); s.quadraticCurveTo(-w, h, -w, h - 5); s.lineTo(-w, -h + 5); s.quadraticCurveTo(-w, -h, -w + 5, -h); const cab = new T.ExtrudeGeometry(s, { depth: 22, bevelEnabled: true, bevelSize: 1.5, bevelThickness: 1.5, bevelSegments: 3 }); cab.translate(0, 0, 0); malla(cab, ac, c).position.set(0, 16, 4); const ln = malla(new T.BoxGeometry(2.4, 1, 20), new T.MeshBasicMaterial({ color: 0xffd21a }), c); ln.position.set(0, 30, 15);
  const v = malla(new T.CylinderGeometry(4.6, 4.6, 700, 20), ac, c), q = 0.36 * lado; v.position.set(lado * 40 + Math.sin(q) * 350, 28 + Math.cos(q) * 350, 14); v.rotation.z = -q; const gr = malla(new T.CylinderGeometry(12, 9, 260, 20), ne, c); gr.position.set(lado * 40 + Math.sin(q) * 800, 28 + Math.cos(q) * 800, 14); gr.rotation.z = -q; c.scale.setScalar(e); g.rotation.y = dir;
  /* k: -1 atrás, 0 en la pelota, 1 terminado; aire: cuánto está levantado (0 a 1) */
  g.pose = (k, x, z, amp = 190, aire = 0) => { const s = k * amp; g.visible = aire < 1; g.position.set(x, 0, z); c.position.set(0, ((s * s) / 1700 + aire * 600) * e, (RADIO + 1 - s) * e); c.rotation.x = -(s / 850); };
  /* golpe en t0 a la pelota que está en (x, z); se ve desde t0-antes hasta t0+dura */
  g.pinta = (t, t0, x, z, { amp = 190, dura = 0.9, antes = 1.05 } = {}) => { const u = t - t0; if (u <= -antes || u >= dura) { g.visible = false; return; } const k = u < -0.24 ? -suave((u + antes - 0.2) / (antes - 0.44)) : u < 0 ? -Math.pow(-u / 0.24, 1.5) : 0.75 * sale(u / 0.4); g.pose(k, x, z, amp, Math.max(1 - suave((u + antes) / 0.28), suave((u - dura + 0.28) / 0.28))); };
  /* varios golpes seguidos: [[t0, x, z], …] */
  g.pintaVarios = (t, L, o) => { const h = L.find(([a]) => t < a + (o?.dura ?? 0.9)); if (h) g.pinta(t, ...h, o); else g.visible = false; }; return g; }

/* sin(x, z): dónde no crece el pasto (debajo del producto) */
/* tablero con esquinas redondas y textura de foto; `y` es la cara de arriba. mm = cuánto mide la foto de ancho */
const FOTOS = new Map(); export async function textura(ruta, tam, girar) { const k = ruta + tam + girar; if (!FOTOS.has(k)) FOTOS.set(k, imagen("/repo/" + ruta).then((i) => { const t = new T.Texture(i); t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = T.MirroredRepeatWrapping; t.repeat.set(1 / tam, i.width / i.height / tam); t.anisotropy = 8; t.rotation = girar ?? 0; t.needsUpdate = true; return t; })); return FOTOS.get(k); }
const lienzo = (n, f, tam) => { const c = document.createElement("canvas"); c.width = c.height = n; f(c.getContext("2d"), n); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.wrapS = t.wrapT = T.RepeatWrapping; t.repeat.set(1 / tam, 1 / tam); t.anisotropy = 8; return t; };
const TIPOS = {
  pasto: async () => ({ map: await textura("fondos/pasto-sintetico-cenital.jpg", 7), color: 0xd9ffd0, canto: 0x14532b }),
  madera: async () => ({ map: await textura("fondos/madera-clara.jpg", 9), canto: 0x8a6238 }),
  oscura: async () => ({ map: await textura("fondos/madera-oscura.jpg", 11), canto: 0x3a2415 }),
  patio: async () => ({ map: lienzo(512, (x, n) => { x.fillStyle = "#8f8a82"; x.fillRect(0, 0, n, n); for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) { const v = 196 + azar(i * 3 + j) * 26; x.fillStyle = `rgb(${v},${v - 8},${v - 22})`; x.fillRect(i * 256 + 5, j * 256 + 5, 246, 246); } for (let i = 0; i < 2600; i++) { x.fillStyle = `rgba(${azar(i) > 0.5 ? "90,80,70" : "255,250,240"},${0.1 + azar(i + 5) * 0.16})`; x.fillRect(azar(i + 1) * n, azar(i + 2) * n, 3, 3); } }, 4.4), canto: 0x8f8a82 }),
  alfombra: async (o) => { const [a, b] = o.tonos ?? ["#b8432f", "#f1e3c4"]; return { map: lienzo(256, (x, n) => { x.fillStyle = a; x.fillRect(0, 0, n, n); for (let j = 0; j < 32; j++) for (let i = 0; i < 32; i++) { x.fillStyle = `rgba(${(i + j) % 2 ? "255,255,255" : "0,0,0"},${0.05 + azar(i * 33 + j) * 0.07})`; x.beginPath(); x.ellipse(i * 8 + 4, j * 8 + 4, 4, 2.6, (i + j) % 2 ? 0.7 : -0.7, 0, 7); x.fill(); } }, 1.3), canto: a, guarda: b }; },
};
const redondo = (a, l, q) => { const s = new T.Shape(), x = a / 2, y = l / 2; s.moveTo(-x + q, -y); s.lineTo(x - q, -y); s.quadraticCurveTo(x, -y, x, -y + q); s.lineTo(x, y - q); s.quadraticCurveTo(x, y, x - q, y); s.lineTo(-x + q, y); s.quadraticCurveTo(-x, y, -x, y - q); s.lineTo(-x, -y + q); s.quadraticCurveTo(-x, -y, -x + q, -y); return s; };
export async function piso(p, tipo, { ancho = 9, largo = 16, alto = 0.45, q = 0.7, sin = () => false, ...o } = {}) { const d = await TIPOS[tipo](o), g = new T.Group(); p.add(g); const s = redondo(ancho, largo, q), c = malla(new T.ExtrudeGeometry(s, { depth: alto, bevelEnabled: false, curveSegments: 12 }), plast(d.canto, { roughness: 0.85, clearcoat: 0 }), g); c.rotation.x = -Math.PI / 2; c.position.y = -alto - 0.004;
  const a = malla(new T.ShapeGeometry(s, 12), new T.MeshStandardMaterial({ map: d.map, color: d.color ?? 0xffffff, roughness: 0.95, envMapIntensity: 0.5 }), g); a.rotation.x = -Math.PI / 2; a.castShadow = false;
  if (d.guarda) for (const [m, w] of [[0.35, 0.16], [0.75, 0.06]]) { const f = redondo(ancho - m * 2, largo - m * 2, q * 0.8); f.holes.push(redondo(ancho - m * 2 - w * 2, largo - m * 2 - w * 2, q * 0.7)); const z = malla(new T.ShapeGeometry(f, 10), new T.MeshStandardMaterial({ color: d.guarda, roughness: 0.95 }), g); z.rotation.x = -Math.PI / 2; z.position.y = 0.006; z.castShadow = false; }
  if (tipo === "pasto") { const n = Math.round(ancho * largo * 95), h = new T.ConeGeometry(0.022, 0.15, 3, 1, true); h.translate(0, 0.075, 0); const m = new T.InstancedMesh(h, new T.MeshStandardMaterial({ roughness: 0.9, side: T.DoubleSide }), n), M = new T.Matrix4(), Q = new T.Quaternion(), col = new T.Color(); let k = 0; for (let i = 0; i < n; i++) { const x = (azar(i + 0.3) - 0.5) * (ancho - 0.1), z = (azar(i * 1.7 + 0.9) - 0.5) * (largo - 0.1); if (Math.abs(x) > ancho / 2 - q && Math.abs(z) > largo / 2 - q || sin(x, z)) continue; Q.setFromEuler(new T.Euler((azar(i + 5) - 0.5) * 0.9, azar(i + 7) * 6, (azar(i + 9) - 0.5) * 0.9)); M.compose(V(x, 0, z), Q, V(1, 0.7 + azar(i + 11) * 0.7, 1)); m.setMatrixAt(k, M); m.setColorAt(k++, col.setHSL(0.3 + azar(i + 3) * 0.05, 0.62, 0.2 + azar(i + 13) * 0.13)); } m.count = k; m.receiveShadow = true; g.add(m); }
  return g; }

/* cae desde arriba y rebota en t0: devuelve la altura que hay que sumar */
export const cae = (t, t0, h = 11) => { const u = t - t0; return u < -0.32 ? h : u < 0 ? h * (1 - Math.pow((u + 0.32) / 0.32, 2)) : Math.abs(Math.sin(u * 13)) * Math.exp(-u * 8) * 0.7; };
export const entra = (o, t, t0, y = 0, h) => { o.visible = t > t0 - 0.32; o.position.y = y + cae(t, t0, h); const u = t - t0, a = u > 0 ? Math.exp(-u * 12) * Math.cos(u * 26) * 0.12 : 0; o.scale.set(1 + a, 1 - a, 1 + a); };

/* chapa pegada a un punto del mundo, sin salirse de la pantalla */
export const junto = (e, v, dx, dy, k, rot = 0) => { const [x, y] = enPantalla(v), w = medir(e)[0] / 2 + 36; ubicar(e, Math.min(W - w, Math.max(w, x + dx)), y + dy, k, rot); };

// ---------- cosas de la casa, hechas con formas simples
const caja = (a, b, c, col, p, x = 0, y = 0, z = 0, o) => { const m = malla(new T.BoxGeometry(a, b, c), plast(col, o), p); m.position.set(x, y, z); return m; };
const vuelta = (ps, col, p, o) => malla(new T.LatheGeometry(ps.map((q) => new T.Vector2(...q)), 48), plast(col, { side: T.DoubleSide, ...o }), p);
const grupo = (p, f) => { const g = new T.Group(); p.add(g); f(g); return g; };
export const COSAS = {
  taza: (p, c = 0x1450b8) => grupo(p, (g) => { vuelta([[0, 0], [0.55, 0], [0.62, 0.1], [0.62, 1.3], [0.54, 1.3], [0.54, 0.15], [0, 0.12]], c, g); const a = malla(new T.TorusGeometry(0.36, 0.09, 14, 32, Math.PI), plast(c), g); a.rotation.z = -Math.PI / 2; a.position.set(0.6, 0.68, 0); const k = malla(new T.CylinderGeometry(0.53, 0.53, 0.02, 32), plast(0x3a1d0e), g); k.position.y = 1.12; }),
  libros: (p) => grupo(p, (g) => { [[2.1, 0.32, 1.5, 0xc9211e, 0.1], [1.9, 0.26, 1.4, 0xf1eee6, -0.2], [1.7, 0.3, 1.25, 0x1450b8, 0.25]].reduce((y, [a, h, l, c, r]) => { const q = caja(a, h, l, c, g, 0, y + h / 2, 0); q.rotation.y = r; const f = caja(a * 0.97, h * 0.7, l * 0.98, 0xf7f0dc, q, 0.06, 0, 0.03); f.castShadow = false; return y + h; }, 0); }),
  control: (p) => grupo(p, (g) => { caja(0.62, 0.22, 2, 0x1b1d1f, g, 0, 0.11, 0); for (let i = 0; i < 9; i++) { const b = malla(new T.CylinderGeometry(0.065, 0.065, 0.06, 16), plast(i ? 0xdedbd2 : 0xc9211e), g); b.position.set(((i % 3) - 1) * 0.18, 0.24, -0.7 + Math.floor(i / 3) * 0.26 + (i ? 0.1 : 0)); } }),
  bloque: (p, c = 0xf8c400) => grupo(p, (g) => { caja(1.6, 0.6, 0.8, c, g, 0, 0.3, 0); for (let i = 0; i < 8; i++) { const b = malla(new T.CylinderGeometry(0.13, 0.13, 0.14, 20), plast(c), g); b.position.set(-0.6 + (i % 4) * 0.4, 0.66, i < 4 ? -0.2 : 0.2); } }),
  hueso: (p) => grupo(p, (g) => { const m = plast(0xfbf6e9), t = malla(new T.CylinderGeometry(0.17, 0.17, 1.2, 24), m, g); t.rotation.z = Math.PI / 2; t.position.y = 0.26; for (const [x, z] of [[-0.62, 0.17], [-0.62, -0.17], [0.62, 0.17], [0.62, -0.17]]) { const b = malla(new T.SphereGeometry(0.26, 24, 16), m, g); b.position.set(x, 0.26, z); } }),
  sillon: (p, c = 0xc9211e) => grupo(p, (g) => { const m = (a, b, d, x, y, z) => { const q = malla(new T.CapsuleGeometry(Math.min(b, d) / 2, a - Math.min(b, d), 10, 24), plast(c, { roughness: 0.8, clearcoat: 0 }), g); q.rotation.z = Math.PI / 2; q.scale.set(b / Math.min(b, d), 1, d / Math.min(b, d)); q.position.set(x, y, z); return q; }; m(4.4, 1, 1.9, 0, 0.75, 0.1); m(4.4, 1.9, 0.9, 0, 1.7, -0.75); for (const s of [-1, 1]) { const b = malla(new T.CapsuleGeometry(0.4, 1.3, 10, 24), plast(c, { roughness: 0.8, clearcoat: 0 }), g); b.rotation.x = Math.PI / 2; b.position.set(s * 2.1, 1.15, 0.1); for (const z of [-0.7, 0.8]) { const w = malla(new T.CylinderGeometry(0.09, 0.06, 0.4, 12), plast(0x3a2415), g); w.position.set(s * 1.8, 0.18, z); } } }),
  lampara: (p) => grupo(p, (g) => { const b = malla(new T.CylinderGeometry(0.55, 0.6, 0.12, 32), plast(0x1b1d1f), g); b.position.y = 0.06; const v = malla(new T.CylinderGeometry(0.05, 0.05, 4.2, 12), plast(0x1b1d1f), g); v.position.y = 2.1; const s = malla(new T.CylinderGeometry(0.55, 0.95, 1.1, 40, 1, true), new T.MeshStandardMaterial({ color: 0xffe3a0, emissive: 0xffb84a, emissiveIntensity: 0.9, side: T.DoubleSide }), g); s.position.y = 4.4; s.castShadow = false; }),
  /* hoyo de cancha con bandera; n = lo que dice la bandera */
  bandera: (p, n = "", c = 0xc9211e) => grupo(p, (g) => { const h = malla(new T.CylinderGeometry(0.62, 0.62, 0.02, 48), new T.MeshBasicMaterial({ color: 0x07140d }), g); h.position.y = 0.012; h.castShadow = false; const o = malla(new T.TorusGeometry(0.63, 0.04, 10, 64), plast(0xfbf6e9), g); o.rotation.x = Math.PI / 2; o.position.y = 0.03; const v = malla(new T.CylinderGeometry(0.05, 0.05, 5.2, 12), plast(0xfbf6e9), g); v.position.y = 2.6; const geo = new T.PlaneGeometry(1.9, 1.15, 16, 1), t = lienzoBandera(n, c), f = malla(geo, new T.MeshStandardMaterial({ map: t, side: T.DoubleSide, roughness: 0.8 }), g); f.position.set(0.98, 4.55, 0); g.flamea = (x) => { const q = geo.attributes.position; for (let i = 0; i < q.count; i++) { const u = (q.getX(i) + 0.95) / 1.9; q.setZ(i, Math.sin(u * 5 - x * 6) * 0.14 * u); } q.needsUpdate = true; geo.computeVertexNormals(); }; }),
};
function lienzoBandera(n, c) { const q = document.createElement("canvas"); q.width = 380; q.height = 230; const x = q.getContext("2d"); x.fillStyle = new T.Color(c).getStyle(); x.fillRect(0, 0, 380, 230); x.fillStyle = "#fff"; x.font = "900 190px M"; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText(n, 190, 126); const t = new T.CanvasTexture(q); t.colorSpace = T.SRGBColorSpace; return t; }

/* tee de madera de 54 mm: el eje es +y y la punta está en 0 (la cabeza, de 12 mm, arriba) */
export const teeMadera = (p, e, c = 0xe2c9a0) => { const g = new T.Group(); p.add(g); const m = malla(new T.LatheGeometry([[0, 0], [2.2, 5], [2.2, 42], [6, 53], [6, 54], [4.5, 54], [0, 52.5]].map(([x, y]) => new T.Vector2(x * e, y * e)), 28), plast(c, { roughness: 0.7, clearcoat: 0 }), g); m.castShadow = true; return g; };

/* salto corto de un punto a otro (para volver a poner la pelota) */
export const salto = (a, b, k, alto = 2.4) => a.clone().lerp(b, suave(k)).add(V(0, Math.sin(lim(k) * Math.PI) * alto, 0));
