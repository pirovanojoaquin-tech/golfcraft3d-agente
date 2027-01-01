/* Motor de los reels de GolfCraft3D: Carpi presenta abajo y una animación 3D ilustra cada frase (formato fijo del dueño, 27/12/2026).
   Un solo mundo con estaciones en fila: la cámara viaja de una a otra y la pelota une todo. Cada cuadro se dibuja con `cuadro(t)`.
   Los tiempos salen de las palabras del guion (guion.json, lo arma agente/reel_explica.py): con la voz puesta, todo se acomoda solo. */
import * as T from "three";
import { STLLoader } from "/repo/assets/vendor/three/STLLoader.js";
import { toCreasedNormals } from "/repo/assets/vendor/three/BufferGeometryUtils.js";
import { RoomEnvironment } from "/repo/assets/vendor/three/RoomEnvironment.js";

export const R = await (await fetch("/guion.json")).json(), W = 1080, H = 1920;
export const $ = (id) => document.getElementById(id), nuevo = (c, p, html = "", t = "div") => { const e = document.createElement(t); e.className = c; e.innerHTML = html; p.append(e); return e; };
export const lim = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), mez = (a, b, k) => a + (b - a) * k, suave = (x) => { x = lim(x); return x * x * x * (x * (x * 6 - 15) + 10); }, sale = (x) => 1 - Math.pow(1 - lim(x), 3);
export const rebota = (x) => { x = lim(x); return 1 + 2.4 * Math.pow(x - 1, 3) + 1.4 * Math.pow(x - 1, 2); }, V = (x, y, z) => new T.Vector3(x, y, z), azar = (n) => { const s = Math.sin(n * 127.1) * 43758.5453; return s - Math.floor(s); };
export const limpia = (p) => p.toLowerCase().normalize("NFD").replace(/[^a-z0-9]/g, "");
/* momento en que Carpi dice una palabra de la línea n */
export const dice = (n, palabra, cual = 0) => { const q = R.palabras.filter((p) => p.n === n && limpia(p.p).startsWith(limpia(palabra))); if (!q[cual]) throw new Error(`No está "${palabra}" en la línea ${n}`); return q[cual].t; };
export const E = R.escenas, ini = (n) => E[n].a, fin = (n) => E[n].b;
export const sonidos = [], suena = (t, que, vol = 1) => sonidos.push({ t: +t.toFixed(3), que, vol });
window.sonidos = sonidos;

// ---------- mundo 3D
export const rend = new T.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true }); rend.setPixelRatio(1); rend.setSize(W, H); rend.localClippingEnabled = true; rend.shadowMap.enabled = true; rend.shadowMap.type = T.PCFSoftShadowMap; rend.toneMapping = T.NeutralToneMapping; rend.toneMappingExposure = 0.92; export const copia = document.createElement("canvas"); copia.width = W; copia.height = H; $("mundo").append(copia); /* Chromium a veces no compone el lienzo 3D (hueco verde en el cierre, 27/12/2026): se muestra siempre esta copia */;
export const esc = new T.Scene(), cam = new T.PerspectiveCamera(30, W / H, 0.1, 400); 
/* ambiente de fondo: cambia de un reel a otro (tema en el guion) */
const TEMAS = { verde: ["#0d6d4d", "#05432f", "#011f16", 0x7dffc9], noche: ["#1d4f8f", "#0c2a57", "#04102a", 0x7db8ff], terracota: ["#b4512c", "#6e2814", "#2b0c06", 0xffb27d], vino: ["#8d2447", "#4f1029", "#1e0410", 0xff8db1], petroleo: ["#137a86", "#094652", "#021d24", 0x7df2ff], grafito: ["#56606a", "#2a3138", "#0e1216", 0xcfe4ff] };
const [f1, f2, f3, fContra] = TEMAS[R.tema ?? "verde"];
export const FONDO = [f1, f2, f3]; esc.fog = new T.Fog(f2, 34, 74);
const pm = new T.PMREMGenerator(rend); esc.environment = pm.fromScene(new RoomEnvironment(), 0.04).texture; esc.environmentIntensity = 0.42;
export const sol = new T.DirectionalLight(0xfff1d6, 2.1), contra = new T.DirectionalLight(fContra, 0.9); sol.castShadow = true; sol.shadow.mapSize.set(1536, 1536); sol.shadow.radius = 5; sol.shadow.bias = -0.0006; sol.shadow.normalBias = 0.03; Object.assign(sol.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 60 }); esc.add(sol, sol.target, contra, contra.target);
export const PASO = 60;
export const plast = (c, o = {}) => new T.MeshPhysicalMaterial({ color: c, roughness: 0.46, clearcoat: 0.25, clearcoatRoughness: 0.5, envMapIntensity: 0.9, ...o });
export const C = { amarillo: 0xf8c400, rojo: 0xc9211e, azul: 0x1450b8, negro: 0x1b1d1f, blanco: 0xf1eee6, verde: 0x0b7a4b, cian: 0x14aad2, gris: 0x9aa1a8 };
export const malla = (g, m, p) => { const x = new T.Mesh(g, m); x.castShadow = x.receiveShadow = true; p?.add(x); return x; };
export const cargador = new STLLoader(), guarda = new Map();
/* pieza real del catálogo: apoyada en y=0, centrada, con su lado más largo = tam */
export async function pieza(slug, archivos, tam, giro = 0) {
  const gs = []; for (const a of archivos) { const k = `${slug}/${a}`; if (!guarda.has(k)) guarda.set(k, cargador.loadAsync(`/repo/disenos/${slug}/modelo-privado/${a}.stl`).then((g) => toCreasedNormals(g, 0.6))); gs.push((await guarda.get(k)).clone()); }
  const caja = new T.Box3(); for (const g of gs) { g.rotateX(-Math.PI / 2); if (giro) g.rotateY((giro * Math.PI) / 180); g.computeBoundingBox(); caja.union(g.boundingBox); } const s = caja.getSize(V()), c = caja.getCenter(V()), e = tam / Math.max(s.x, s.y, s.z);
  for (const g of gs) { g.translate(-c.x, -caja.min.y, -c.z); g.scale(e, e, e); } return { gs, alto: s.y * e, ancho: s.x * e, largo: s.z * e, e };
}
export const poner = (pz, colores, p, o) => { const g = new T.Group(); pz.gs.forEach((x, i) => malla(x, plast(colores[i % colores.length], o), g)); p.add(g); return g; };
// pelota con sus hoyuelos
export function geoPelota(r, n = 200) { const N = 332, d = []; for (let i = 0; i < N; i++) { const y = 1 - (2 * (i + 0.5)) / N, a = i * 2.399963, q = Math.sqrt(1 - y * y); d.push(V(Math.cos(a) * q, y, Math.sin(a) * q)); }
  const g = new T.SphereGeometry(1, n, Math.round(n * 0.7)), p = g.attributes.position, v = V(), ab = 0.082; for (let i = 0; i < p.count; i++) { v.fromBufferAttribute(p, i).normalize(); const c = Math.round(((1 - v.y) * N) / 2); let m = 9; for (let j = Math.max(0, c - 40); j < Math.min(N, c + 40); j++) m = Math.min(m, v.distanceToSquared(d[j])); m = Math.sqrt(m); v.multiplyScalar(r * (1 - (m < ab ? 0.022 * (1 - (m / ab) ** 2) : 0))); p.setXYZ(i, v.x, v.y, v.z); } g.computeVertexNormals(); return g; }
export const matPelota = () => new T.MeshPhysicalMaterial({ color: 0xf6f5f0, roughness: 0.32, clearcoat: 0.7, clearcoatRoughness: 0.2 });
export const gPelota = geoPelota(1), pelota = malla(gPelota, matPelota(), esc);
export const brillo = (() => { const c = document.createElement("canvas"); c.width = c.height = 128; const x = c.getContext("2d"), g = x.createRadialGradient(64, 64, 0, 64, 64, 64); g.addColorStop(0, "rgba(255,226,120,1)"); g.addColorStop(0.35, "rgba(255,200,40,.35)"); g.addColorStop(1, "rgba(255,190,20,0)"); x.fillStyle = g; x.fillRect(0, 0, 128, 128); return new T.CanvasTexture(c); })();
export const LUZ = { depthWrite: false, transparent: true, fog: false, toneMapped: false };
export const luz = (p, tam, op = 1) => { const s = new T.Sprite(new T.SpriteMaterial({ map: brillo, ...LUZ, opacity: op })); s.scale.setScalar(tam); p.add(s); return s; };
export const halo = luz(esc, 5, 0.4);
export const estela = (() => { const n = 34, g = new T.BufferGeometry(), pos = new Float32Array(n * 6), col = new Float32Array(n * 8), ix = []; for (let i = 0; i < n - 1; i++) ix.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 1, 2 * i + 3, 2 * i + 2); g.setAttribute("position", new T.BufferAttribute(pos, 3)); g.setAttribute("color", new T.BufferAttribute(col, 4)); g.setIndex(ix); const m = new T.Mesh(g, new T.MeshBasicMaterial({ vertexColors: true, ...LUZ, side: T.DoubleSide })); m.frustumCulled = false; esc.add(m); return { n, g, pos, col, m }; })();
// plataforma: disco impreso, con las líneas de capa a la vista
export const lineas = (() => { const c = document.createElement("canvas"); c.width = 8; c.height = 256; const x = c.getContext("2d"); for (let i = 0; i < 256; i++) { const v = 128 + Math.sin((i / 256) * Math.PI * 2 * 16) * 60; x.fillStyle = `rgb(${v},${v},${v})`; x.fillRect(0, i, 8, 1); } const t = new T.CanvasTexture(c); t.wrapS = t.wrapT = T.RepeatWrapping; return t; })();
export const rayas = lineas.clone(); rayas.repeat.set(1, 0.6); rayas.needsUpdate = true;
export function plataforma(p, r, y = 0, col = 0x05402c) { const g = new T.Group(); g.position.y = y; p.add(g); const m = plast(col, { roughness: 0.6, bumpMap: lineas, bumpScale: 1.2 }); const a = malla(new T.CylinderGeometry(r, r, 0.6, 96, 1), m, g); a.position.y = -0.3; const b = malla(new T.TorusGeometry(r, 0.06, 12, 128), new T.MeshBasicMaterial({ color: 0xffd21a }), g); b.rotation.x = Math.PI / 2; b.castShadow = false; return g; }

// ---------- capa HTML que sigue a los objetos
export const capa = $("capa"), panel = $("panel"), chapa = (x, chico, or) => nuevo("h chapa" + (or ? " or" : ""), capa, (chico ? `<small>${chico}</small>` : "") + x);
export const enPantalla = (v) => { const p = v.clone().project(cam); return [(p.x * 0.5 + 0.5) * W, (-p.y * 0.5 + 0.5) * H, p.z]; };
export const medidas = new Map(), medir = (e) => { if (!medidas.has(e)) medidas.set(e, [e.offsetWidth, e.offsetHeight]); return medidas.get(e); };
export function ubicar(e, x, y, k = 1, g = 0, op = lim(k * 3)) { if (op <= 0.001) { e.style.visibility = "hidden"; return; } const [w, h] = medir(e); e.style.visibility = ""; e.style.opacity = op; e.style.transform = `translate(${x - w / 2}px,${y - h / 2}px) rotate(${g}deg) scale(${Math.max(0.001, k)})`; }
/* aparece en a y se va en b */
export const vive = (t, a, b, d = 0.32) => (t < a || t > b ? 0 : t > b - 0.18 ? sale((b - t) / 0.18) : rebota((t - a) / d));
export const aros = [], aro = (t, x, y, tam = 620, col = "#ffd21a") => { const e = nuevo("aro", capa); e.style.borderColor = col; aros.push({ e, t, x, y, tam }); };
/* igual, pero en un punto del mundo 3D */
export const aroEn = (t, v, tam, col) => { aro(t, 0, 0, tam, col); aros.at(-1).v = v; };

export const LOGO = "/repo/assets/logo.png", imagen = async (s) => { const i = new Image(); i.src = s; await i.decode(); return i; };
await imagen(LOGO); await Promise.all(["900 76px M", "800 40px M", "600 22px M", "700 44px M"].map((f) => document.fonts.load(f, "áé¿"))); await document.fonts.ready;
export const cartel = (w, h, dibuja) => { const c = document.createElement("canvas"); c.width = w; c.height = h; dibuja(c.getContext("2d"), w, h); const t = new T.CanvasTexture(c); t.colorSpace = T.SRGBColorSpace; t.anisotropy = 8; return t; };
/* cámara entre dos: {p: posición, m: a dónde mira, f: ángulo} */
export function mezCam(a, b, k) { return { p: a.p.clone().lerp(b.p, k), m: a.m.clone().lerp(b.m, k), f: mez(a.f, b.f, k) }; }
