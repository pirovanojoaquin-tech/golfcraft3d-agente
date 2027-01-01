/* Escenas que sirven para cualquier reel: Carpi solo con su chiste y el cierre del producto. */
import * as T from "three";
import { R, V, C, $, nuevo, capa, chapa, dice, ini, fin, suena, aro, ubicar, vive, sale, rebota, suave, mez, lim, plataforma, LOGO } from "../motor.js";
import { elProducto } from "../golf.js";

/* Carpi a pantalla completa. chapas: [{x, chico, en: palabra del guion, cual, x1, y1, or}] */
export async function chiste(g, ln, o) {
  const L = (o.chapas ?? []).map((c, i) => { const e = chapa(c.x, c.chico, c.or); e.style.zIndex = 40; if (c.tam) e.style.fontSize = c.tam + "px"; const t = dice(ln, c.en, c.cual ?? 0); suena(t, c.or ? "campana" : "pop", 0.9); return { e, t, x: c.px ?? (i % 2 ? 800 : 280), y: c.py ?? 610 + (i % 2) * 60, g: i % 2 ? 5 : -5, hasta: c.hasta ? dice(ln, c.hasta) : fin(ln) }; });
  return { cam: () => ({ p: V(0, 0, 24), m: V(0, 0, 0), f: 27 }), bola: () => ({ p: V(0, 9, 0), r: 0.5 }), pinta: (t) => L.forEach((c) => ubicar(c.e, c.x, c.y, vive(t, c.t, c.hasta), c.g)) };
}
/* el producto gira y cambia de color; abajo, cómo pedirlo. titulo, baja, tam, alza, inclina.
   con: archivo.funcion que agrega lo que va adentro (una lata, pelotas), para no mostrarlo vacío.
   limpio: true = sin logo, usuario ni botón de mensaje (videos para Mercado Libre) */
export async function cierre(g, ln, o) {
  const p = await elProducto(o.tam ?? 6, g), cs = R.modelo.colores, base = plataforma(g, o.base ?? 4.6, 0, 0x2a3a45), eje = new T.Group(); g.add(eje); eje.add(p.g); eje.position.y = o.alza ?? 0.05; if (o.con) { const [a, f] = o.con.split("."); (await import(`./${a}.js`))[f](p, eje); } p.g.children.forEach((q) => { q.rotation.x = o.inclina ?? 0; });
  const t0 = ini(ln) + 0.25, paso = Math.max(0.34, (fin(ln) - 0.45 - t0) / cs.length), toque = (i) => t0 + i * paso, ti = nuevo("h titulo", capa, `<span>${o.titulo}</span><small>${o.baja}</small>`), f = nuevo("h fila", capa, `<img src="${LOGO}"><span>golfcraft3d<small>Accesorios de golf en 3D</small></span><div class="bot">Mensaje</div>`), b = f.querySelector(".bot"), tm = o.limpio ? 1e9 : dice(ln, "mensaje"); cs.forEach((_, i) => i && suena(toque(i), "marimba" + (i % 5), 0.9)); if (!o.limpio) { suena(tm, "clic", 1); aro(tm, 850, 880); } suena(ini(ln) + 0.1, "pop", 0.8);
  return { cam: (t) => ({ p: V(Math.sin(t * 0.5) * 3, 9.5, 24), m: V(0, o.mira ?? 0.3, 0), f: 38 }), bola: (t) => { const a = t * 3.2; return { p: V(Math.cos(a) * 5.4, 2.2 + Math.sin(t * 3) * 0.5, Math.sin(a) * 5.4), r: 0.5 }; },
    pinta: (t) => { let i = 0; cs.forEach((_, j) => { if (t >= toque(j)) i = j; }); p.pinta(cs[i]); const u = t - toque(i), k = i ? Math.exp(-u * 7) * Math.sin(u * 22) : 0; eje.scale.setScalar(1 + k * 0.08); eje.rotation.y = (o.giro ?? 0.5) + Math.sin((t - ini(ln)) * 1.1) * 0.7; base.rotation.y = t * 0.3; ubicar(ti, 540, 195, vive(t, ini(ln) + 0.1, fin(ln) - 0.42)); b.textContent = t < tm ? "Mensaje" : "¡Listo!"; b.className = t < tm ? "bot" : "bot am"; ubicar(f, 540, 880, o.limpio ? 0 : vive(t, ini(ln) + 0.3, fin(ln) - 0.42)); } };
}
