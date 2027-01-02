#!/usr/bin/env node
// Probador de la tienda (26/12/2026): la abre en un navegador de verdad, toca cada botón como un cliente y dice qué falla.
// (agente/revisar_web.py revisa el HTML sin ejecutarlo; esto lo usa.) Lo corre probar.yml los lunes.
//   node pruebas/probar_tienda.cjs [URL] [--salida DIR]      (URL por defecto: la publicada; sirve http://localhost:PUERTO)
// Solo mira y toca. El contador de visitas y clics, WhatsApp y Mercado Libre quedan bloqueados: no ensucia las métricas.
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const { chromium, devices } = require("playwright");

// ---------- argumentos ----------
let base = "https://golfcraft3d.com", salida = null;
const args = process.argv.slice(2);
for (let i = 0; i < args.length; i++) {
  if (args[i] === "--salida") salida = args[++i];
  else base = args[i];
}
base = new URL(base).origin;
salida = salida ? path.resolve(salida) : fs.mkdtempSync(path.join(os.tmpdir(), "probador-"));
const repo = path.resolve(__dirname, "..");
if (salida === repo || salida.startsWith(repo + path.sep)) { console.error("--salida no puede estar dentro del repo"); process.exit(2); }
fs.mkdirSync(salida, { recursive: true });

const BLOQUEADOS = ["abacus.jasoncameron.dev", "wa.me", "api.whatsapp.com", "mercadolibre.com.ar", "mercadolibre.com", "instagram.com"];
const bloqueado = host => BLOQUEADOS.some(d => host === d || host.endsWith("." + d));
const PRECIO = /^\$\d[\d.]*$/;
const numero = t => Number(t.replace(/\D/g, ""));
const corto = e => String(e && e.message || e).split("\n")[0].slice(0, 160);

// ---------- resultados ----------
let bien = 0, capturas = 0;
const fallas = [];
const ruta = page => { try { const u = new URL(page.url()); return u.pathname + u.search; } catch (e) { return "?"; } };

function anotarBien(vista, donde, que, paso) {
  bien++;
  console.log(`BIEN · [${vista}] ${donde} · ${que} · ${paso}`);
}
async function anotarFalla(vista, donde, que, paso, page) {
  const linea = `[${vista}] ${donde} · ${que} · ${paso}`;
  fallas.push(linea);
  console.log(`FALLA · ${linea}`);
  if (page && !page.isClosed() && capturas < 30) {
    const archivo = path.join(salida, `falla-${String(++capturas).padStart(2, "0")}-${vista}.png`);
    await page.screenshot({ path: archivo, timeout: 5000 }).catch(() => {});
  }
}
const noAplica = (vista, donde, que) => console.log(`no aplica · [${vista}] ${donde} · ${que}`);

/** Una comprobación: `fn` devuelve lo que pasó (texto) si anda, o tira un error. */
async function probar(vista, page, que, fn, donde) {
  const d = donde || ruta(page);
  try {
    anotarBien(vista, d, que, (await fn()) || "responde");
    return true;
  } catch (e) {
    await anotarFalla(vista, d, que, corto(e), page);
    return false;
  }
}
const exigir = (cond, mensaje) => { if (!cond) throw new Error(mensaje); };
/** Espera una condición de la página; si no llega, el error dice qué se esperaba. */
const esperar = (page, fn, arg, mensaje, timeout = 4000) =>
  page.waitForFunction(fn, arg, { timeout }).catch(() => { throw new Error(mensaje); });

// ---------- navegador ----------
async function contexto(navegador, opciones) {
  const ctx = await navegador.newContext({ ...opciones, locale: "es-AR", timezoneId: "America/Argentina/Buenos_Aires", serviceWorkers: "block" });
  ctx.setDefaultTimeout(5000);
  ctx.setDefaultNavigationTimeout(20000);
  // segundo candado para el contador: los pedidos keepalive no siempre pasan por route
  await ctx.addInitScript(() => {
    const original = window.fetch;
    window.fetch = (u, o) => String(u && u.url || u).includes("abacus.jasoncameron.dev")
      ? Promise.resolve(new Response(null, { status: 204 })) : original(u, o);
  });
  await ctx.route(url => bloqueado(url.hostname), r => r.fulfill({ status: 200, contentType: "text/html", body: "<title>bloqueado por el probador</title>" }));

  // errores de consola, de JavaScript y del propio dominio, separados por pestaña
  ctx.errores = new Map();
  ctx.dudosas = [];
  const sumar = (page, texto) => {
    if (!page) return;
    if (!ctx.errores.has(page)) ctx.errores.set(page, new Set());
    ctx.errores.get(page).add(`${ruta(page)}: ${texto}`.slice(0, 220));
  };
  ctx.on("console", m => { if (m.type() === "error" && !/^Failed to load resource/.test(m.text())) sumar(m.page(), "consola: " + corto(m.text())); });
  ctx.on("weberror", w => sumar(w.page(), "error de JavaScript: " + corto(w.error())));
  const pagina = req => { try { return req.frame().page(); } catch (e) { return null; } };
  ctx.on("response", r => {
    const u = new URL(r.url());
    if (r.status() < 400 || u.origin !== base) return;
    const page = pagina(r.request()), texto = `respuesta ${r.status()} en ${u.pathname}`;
    if (r.status() < 500) return sumar(page, texto);
    ctx.dudosas.push(ctx.request.get(u.href).then(o => { if (!o.ok()) sumar(page, texto); }, () => sumar(page, texto)));
  });
  ctx.on("requestfailed", r => {
    const u = new URL(r.url()), motivo = r.failure()?.errorText || "";
    if (u.origin === base && !/ERR_ABORTED/.test(motivo)) sumar(pagina(r), `no cargó ${u.pathname} (${motivo})`);
  });
  return ctx;
}

async function sinErrores(vista, ctx, page, donde) {
  await Promise.all(ctx.dudosas);
  const errores = [...(ctx.errores.get(page) || [])];
  ctx.errores.delete(page);
  if (errores.length) await anotarFalla(vista, donde, "consola y pedidos", errores.slice(0, 4).join(" | "), page);
  else anotarBien(vista, donde, "consola y pedidos", "sin errores");
}

async function abrir(page, url) {
  try { return await page.goto(url, { waitUntil: "load" }); }
  catch (e) { return await page.goto(url, { waitUntil: "load" }); }  // un corte de red suelto no es una falla
}

/** Toca un link que abre WhatsApp y devuelve el texto del mensaje (el pedido a wa.me queda bloqueado). */
async function tocarWhatsapp(page, localizador) {
  const pestaña = page.waitForEvent("popup", { timeout: 5000 });  // la de esta página: corren varias a la vez
  pestaña.catch(() => {});
  await localizador.click();
  const nueva = await pestaña.catch(() => { throw new Error("al tocarlo no se abrió ninguna pestaña"); });
  await nueva.waitForURL(u => u.hostname === "wa.me", { waitUntil: "commit", timeout: 5000 })
    .catch(() => { throw new Error(`abrió ${nueva.url()} en vez de un link a wa.me`); });
  const texto = new URL(nueva.url()).searchParams.get("text") || "";
  await nueva.close();
  return texto;
}
const textoWa = href => { const u = new URL(href, base); exigir(u.hostname === "wa.me", `el link no va a wa.me: ${href}`); return u.searchParams.get("text") || ""; };
const esML = href => { const h = new URL(href, base).hostname; return h === "mercadolibre.com.ar" || h.endsWith(".mercadolibre.com.ar"); };

async function arriba(page) {
  // se repite hasta que quede: un desplazamiento suave anterior puede seguir en camino
  await esperar(page, () => { scrollTo({ top: 0, behavior: "instant" }); return scrollY === 0; }, null, "no se pudo volver arriba");
}

// ---------- inicio ----------
const nombre = page => page.locator("#h-nombre").innerText();
const total = page => page.locator("#p-total").innerText();

async function totalValido(page) {
  const t = (await total(page)).trim();
  exigir(PRECIO.test(t), `el total quedó en "${t}"`);
  return t;
}
/** Toca el botón (buscado de nuevo cada vez: el panel se redibuja) y exige que quede marcado y el total sea un precio. */
async function marcar(page, selector, atributo = "aria-checked") {
  await page.locator(selector).click();
  await esperar(page, ([s, a]) => document.querySelector(s)?.getAttribute(a) === "true", [selector, atributo], "el botón no quedó marcado");
  return "total " + await totalValido(page);
}
async function cambiaDeNombre(page, selector) {
  const antes = await nombre(page);
  await page.locator(selector).click();
  await esperar(page, a => document.querySelector("#h-nombre").textContent !== a.trim(), antes, `sigue en "${antes}": el producto no cambió`);
  return `${antes} → ${await nombre(page)}`;
}
const valores = (page, selector, atributo) =>
  page.locator(selector).evaluateAll((els, a) => els.filter(e => e.getClientRects().length).map(e => e.dataset[a]), atributo);

/** El llavero de Carpi de regalo (config.yaml > regalo_web): sumar productos cambia el total, el aviso y el mensaje de WhatsApp. */
async function regaloDeCarpi(vista, page) {
  const r = await page.evaluate(() => EXTRA.regalo);
  if (!r) return noAplica(vista, "/", "regalo de Carpi");
  const ver = async () => ({
    total: numero(await total(page)), aviso: (await page.locator("#p-regalo").innerText()).trim(),
    wa: textoWa(await page.locator("#p-wa").getAttribute("href") || ""), barra: textoWa(await page.locator("#b-wa").getAttribute("href") || ""),
  });
  const cuantos = t => r.niveles.filter(([d]) => t >= d).map(([, n]) => n).pop() || 0;
  const cumple = (v, enProductos, final, que) => {
    const n = cuantos(enProductos), dice = Number((v.wa.match(/De regalo: (\d+) llavero/) || [])[1] || 0);
    exigir(v.total === final, `${que}: el total es $${v.total} y debía ser $${final}`);
    exigir(dice === n, `${que}: el mensaje regala ${dice} y corresponden ${n} (productos $${enProductos})`);
    exigir(v.wa === v.barra, `${que}: el botón y la barra mandan mensajes distintos`);
    exigir(/Te faltan|Te llevás/.test(v.aviso) && (n > 0) === /Te llevás/.test(v.aviso), `${que}: el aviso no coincide: "${v.aviso.slice(0, 90)}"`);
  };
  // uno del precio mínimo por categoría, y uno que ya pasa cada nivel
  const elegidos = await page.evaluate(r => {
    const l = PRODUCTOS.filter(p => !p.oculto && p.slug !== r.slug && !p.promo), s = [];
    for (const c of Object.keys(r.sugeridos)) s.push(l.filter(p => p.categoria === c).sort((a, b) => a.precio_web - b.precio_web)[0]);
    for (const [d] of r.niveles) s.push(l.filter(p => p.precio_web >= d).sort((a, b) => a.precio_web - b.precio_web)[0]);
    return [...new Set(s.filter(Boolean).map(p => p.slug))];
  }, r);
  for (const slug of elegidos) await probar(vista, page, `regalo de Carpi con ${slug}`, async () => {
    await abrir(page, base + "/?p=" + slug);
    const solo = await ver(); cumple(solo, solo.total, solo.total, "solo");
    if (cuantos(solo.total)) return `ya viene con ${cuantos(solo.total)}`;
    const suelto = page.locator(`#p-regalo [data-suma="${r.slug}"]`);
    await suelto.click();
    let v = await ver(); cumple(v, solo.total, solo.total + r.suelto, "con el llavero pago");
    const otro = page.locator(`#p-regalo [data-suma]:not([data-suma="${r.slug}"])`).first(), s = await otro.getAttribute("data-suma");
    const precio = await page.evaluate(s => precioUnidad(porSlug[s], 1).unidad, s);
    await otro.click();
    v = await ver();   // al llegar al regalo, el llavero pago deja de cobrarse
    const junto = solo.total + precio;
    exigir(cuantos(junto) > 0, `sumar ${s} no alcanza para el regalo ($${junto})`);
    cumple(v, junto, junto, "con el segundo producto");
    await page.locator(`#p-regalo [data-suma="${s}"]`).click();
    await suelto.click();
    v = await ver(); cumple(v, solo.total, solo.total, "al sacarlo todo");
    return `$${solo.total} + $${precio} → 1 de regalo`;
  });
  await probar(vista, page, "el llavero de Carpi no se regala a sí mismo", async () => {
    await abrir(page, base + "/?p=" + r.slug);
    await page.locator("#p-cantidad button").last().click();
    exigir(!(await page.locator("#p-regalo").isVisible()), "muestra el aviso de regalo");
    exigir(!/regalo/i.test(textoWa(await page.locator("#p-wa").getAttribute("href"))), "el mensaje promete un regalo");
    return "pack de 10: total " + await total(page);
  });
  await abrir(page, base + "/");
  const combos = page.locator("#carpi-regalo .pack a.boton");
  for (let i = 0; i < await combos.count(); i++) await probar(vista, page, `combo con regalo ${i + 1}`, async () => {
    const texto = textoWa(await combos.nth(i).getAttribute("href")), precio = await page.evaluate(i => {
      const c = EXTRA.regalo.combos[i]; return [c.precio, c.productos.reduce((t, s) => t + precioUnidad(porSlug[s], 1).unidad, 0)]; }, i);
    exigir(precio[0] === precio[1], `el combo dice $${precio[0]} y los productos suman $${precio[1]}`);
    exigir(cuantos(precio[0]) === 1 && /De regalo: 1 llavero/.test(texto), "el combo no llega al regalo");
    exigir(!/NaN|undefined|null/.test(texto), "mensaje roto");
    return "$" + precio[0];
  });
}

async function opcionesDelProducto(vista, page, visto) {
  const quien = await nombre(page);
  const q = t => `${quien}: ${t}`;
  await probar(vista, page, q("total inicial"), () => totalValido(page));

  const colores = await valores(page, "#p-colores button", "color");
  for (const c of colores) await probar(vista, page, q(`color ${c}`), async () => {
    const r = await marcar(page, `#p-colores button[data-color="${c}"]`);
    const t = (await page.locator("#p-color-nombre").innerText()).trim();
    exigir(t.toLowerCase() === c.toLowerCase(), `el nombre del color dice "${t}"`);
    return r;
  });
  if (!colores.length) noAplica(vista, ruta(page), q("colores"));

  for (const i of await valores(page, "#p-combos button", "combo"))
    await probar(vista, page, q(`combo ${Number(i) + 1}`), () => marcar(page, `#p-combos button[data-combo="${i}"]`, "aria-pressed"));

  const partes = await page.locator("#p-partes button").evaluateAll(els => els.map(e => [e.dataset.parte, e.dataset.color]));
  for (const [p, c] of partes) {
    const s = `#p-partes button[data-parte="${p}"][data-color="${c}"]`;
    if (!(await page.locator(s).count())) continue;
    await probar(vista, page, q(`parte ${Number(p) + 1} en ${c}`), () => marcar(page, s));
  }

  const cants = await valores(page, "#p-cantidad button", "cant");
  if (cants.length > 1) {
    let anterior = 0, primero = null;
    for (const c of cants) await probar(vista, page, q(`cantidad ${c}`), async () => {
      const r = await marcar(page, `#p-cantidad button[data-cant="${c}"]`);
      const t = numero(await total(page));
      const antes = anterior; anterior = t;
      exigir(t > antes, `con más cantidad el total no subió ($${antes} → $${t})`);
      // un descuento anunciado en el botón tiene que existir (28/12/2026: los de precio mínimo decían -5% y no bajaban)
      const baja = await page.locator(`#p-cantidad button[data-cant="${c}"] small`).count();
      if (primero === null) primero = t / Number(c);
      exigir(!baja || t / Number(c) < primero, `el botón promete descuento y la unidad sale igual ($${primero})`);
      return r;
    });
  } else noAplica(vista, ruta(page), q("cantidades"));

  for (const [id, que] of [["p-wa", "botón de WhatsApp"], ["b-wa", "barra del celular"]]) {
    await probar(vista, page, q(`link de ${que}`), async () => {
      const texto = textoWa(await page.locator("#" + id).getAttribute("href") || "");
      exigir(texto.includes(quien), `el mensaje no nombra el producto: "${texto.slice(0, 80)}"`);
      exigir(!/NaN|undefined|null/.test(texto), `el mensaje tiene datos rotos: "${texto}"`);
      return "arma el mensaje con el nombre";
    });
  }

  if (await page.locator("#p-ml").isVisible()) {
    visto.ml = true;
    await probar(vista, page, q("botón de Mercado Libre"), async () => {
      const h = await page.locator("#p-ml").getAttribute("href");
      exigir(h && esML(h), `el link no es de mercadolibre.com.ar: ${h}`);
      return "va a mercadolibre.com.ar (sin visitarlo)";
    });
  }
  if (!visto.ar && await page.locator("#p-ar").isVisible()) {  // "Probalo en tu casa": solo en celulares
    visto.ar = true;
    await probar(vista, page, q("Probalo en tu casa"), async () => {
      await page.locator("#p-ar").click();
      // abre la cámara (si el teléfono puede) o explica cómo hacerlo
      await esperar(page, () => document.querySelector("#toast").classList.contains("visible")
        || !!document.querySelector("#capa model-viewer")?.canActivateAR, null, "no abre la cámara ni explica nada", 15000);
      return "abre la realidad aumentada o explica cómo";
    });
  }
  if (await page.locator("#zoom").isVisible()) {
    visto.zoom = true;
    for (const [z, que] of [["-1", "acercar"], ["1", "alejar"]]) await probar(vista, page, q(`zoom ${que}`), async () => {
      await esperar(page, () => document.querySelector("#capa model-viewer")?.loaded, null, "el modelo 3D no terminó de cargar", 15000);
      const antes = await page.evaluate(() => document.querySelector("#capa model-viewer").cameraOrbit);
      await page.locator(`#zoom button[data-z="${z}"]`).click();
      await esperar(page, a => document.querySelector("#capa model-viewer").cameraOrbit !== a, antes, "la cámara no se movió");
      return "mueve la cámara";
    });
  }
}

async function inicio(vista, ctx) {
  const page = await ctx.newPage();
  const visto = {};
  const listo = await probar(vista, page, "abrir la portada", async () => {
    const r = await abrir(page, base + "/");
    exigir(r.status() === 200, `respondió ${r.status()}`);
    await esperar(page, () => document.querySelector("#h-nombre")?.textContent && document.querySelector("#puntos button"), null,
      "no se armó el producto de la portada", 10000);
    await totalValido(page).catch(() => {});  // si está roto lo informa la comprobación de cada producto
    return "muestra " + await nombre(page);
  }, "/");
  if (!listo) { await sinErrores(vista, ctx, page, "/"); return; }

  // flechas
  await probar(vista, page, "flecha siguiente", () => cambiaDeNombre(page, "#siguiente"));
  await probar(vista, page, "flecha anterior", async () => {
    // si "siguiente" no anduvo, igual tiene que cambiar (va al último)
    return cambiaDeNombre(page, "#anterior");
  });

  // puntos: cada producto de la portada, con todas sus opciones
  const puntos = await page.locator("#puntos button").count();
  for (let i = 0; i < puntos; i++) {
    const punto = page.locator("#puntos button").nth(i);
    const quiere = await punto.getAttribute("aria-label");
    const ok = await probar(vista, page, `punto ${i + 1} (${quiere})`, async () => {
      await punto.click();
      await esperar(page, n => document.querySelector("#h-nombre").textContent === n, quiere, `no se mostró "${quiere}"`);
      return "cambia el producto";
    });
    if (!ok) continue;
    for (const slug of await valores(page, "#p-tamano button", "slug")) await probar(vista, page, `${quiere}: tamaño ${slug}`, async () => {
      const r = await marcar(page, `#p-tamano button[data-slug="${slug}"]`);
      // el cambio de tamaño redibuja con transición: esperar a que termine
      await esperar(page, () => !document.querySelector("#escenario").classList.contains("saliendo"), null, "la transición no terminó");
      return r;
    });
    await opcionesDelProducto(vista, page, visto);
  }
  if (!visto.ml) noAplica(vista, "/", "botón de Mercado Libre (ningún producto de la portada lo tiene)");
  if (!visto.zoom) noAplica(vista, "/", "zoom 3D");
  if (!visto.ar) noAplica(vista, "/", "Probalo en tu casa");

  // menú y links internos (#...)
  const anclas = await page.locator('a[href^="#"]').evaluateAll(els => [...new Set(els.map(e => e.getAttribute("href")))]);
  for (const h of anclas) await probar(vista, page, `link ${h}`, async () => {
    exigir(await page.evaluate(x => x === "#" || !!document.getElementById(x.slice(1)), h), "no lleva a nada que exista");  // "#" sube al principio
    const visible = page.locator(`header a[href="${h}"]`).first();
    if (!(await visible.count()) || !(await visible.isVisible())) return "la sección existe";
    await arriba(page);
    await visible.click();
    await esperar(page, x => x === "#" ? location.href.endsWith("#") : location.hash === x, h, "al tocarlo no fue a la sección");
    return "tocado en el menú: lleva a la sección";
  });
  if (!(await page.locator('header a[href^="#"]:visible').count())) noAplica(vista, "/", "menú de arriba");

  // preguntas frecuentes y demás desplegables
  const desplegables = page.locator("summary:visible");
  for (let i = 0, n = await desplegables.count(); i < n; i++) {
    const s = desplegables.nth(i), texto = (await s.innerText()).trim();
    await probar(vista, page, `desplegable "${texto}"`, async () => {
      await s.click();
      exigir(await s.evaluate(e => e.parentElement.open), "no se abrió");
      return "se abre";
    });
  }

  // filtros del catálogo
  const filtros = await page.locator("#filtros button").evaluateAll(els => els.map(e => e.dataset.c));
  for (const c of filtros) await probar(vista, page, `filtro ${c}`, async () => {
    await page.locator(`#filtros button[data-c="${c}"]`).click();
    const n = await page.locator("#menu .carta:visible").count();
    exigir(n > 0, "no queda ningún producto a la vista");
    return `${n} productos a la vista`;
  });
  if (!filtros.length) await anotarFalla(vista, "/", "filtros", "no hay ningún filtro", page);
  else await page.locator("#filtros button").first().click().catch(() => {});

  // tarjetas: la primera, una del medio y la última (las que no están arriba se agregan al carrusel)
  const slugs = await page.locator("#menu .carta").evaluateAll(els => els.map(e => e.dataset.slug));
  for (const slug of new Set([slugs[0], slugs[Math.floor(slugs.length / 2)], slugs.at(-1)].filter(Boolean))) {
    await probar(vista, page, `tarjeta ${slug}`, async () => {
      const carta = page.locator(`#menu .carta[data-slug="${slug}"]`), quiere = (await carta.locator("h3").innerText()).trim();
      await carta.click();
      await esperar(page, n => document.querySelector("#h-nombre").textContent === n, quiere, `no se mostró "${quiere}" arriba`);
      exigir(new URL(page.url()).pathname === "/", "salió de la portada");
      return "se muestra arriba para elegirlo";
    });
  }
  if (!slugs.length) await anotarFalla(vista, "/", "catálogo", "no hay tarjetas", page);

  // los demás botones de contacto
  for (const [sel, que] of [["#flotante", "botón flotante"], ["#combo a.boton", "combo de la promo"], ["#personalizados a.boton", "pedido personalizado"]]) {
    const b = page.locator(sel);
    if (!(await b.count())) { noAplica(vista, "/", que); continue; }
    // el flotante se esconde sobre el producto y con la barra del celular: aparece más abajo
    await (sel === "#flotante" ? page.locator("#comprar") : b).evaluate(e => e.scrollIntoView({ block: "start", behavior: "instant" })).catch(() => {});
    if (!(await b.isVisible())) { noAplica(vista, "/", que); continue; }
    await probar(vista, page, que, async () => {
      if (sel === "#flotante") await esperar(page, () => getComputedStyle(document.querySelector("#flotante")).opacity === "1", null, "el botón no aparece al bajar");
      const texto = await tocarWhatsapp(page, b);
      exigir(!/NaN|undefined|null/.test(texto), `el mensaje tiene datos rotos: "${texto}"`);
      return "abre WhatsApp (bloqueado)";
    });
  }

  await regaloDeCarpi(vista, page);
  await internos(vista, ctx, page);
  await sinErrores(vista, ctx, page, "/");

  // pedir de verdad (al final de cada uno: la pestaña pasa a gracias.html). En PC el botón grande, en celular también la barra
  for (const [sel, que] of [["#p-wa", "Pedir por WhatsApp"], ["#b-wa", "Pedir de la barra"]]) {
    const p = await ctx.newPage();
    try {
      await abrir(p, base + "/");
      await p.waitForSelector("#puntos button");
      if (sel === "#b-wa" && await p.locator("#barra-movil").evaluate(e => getComputedStyle(e).display === "none")) {
        noAplica(vista, "/", que); continue;
      }
      await probar(vista, p, `tocar ${que}`, async () => {
        await p.locator("#siguiente").click();
        const quiere = await p.locator("#puntos button").nth(1).getAttribute("aria-label");
        await esperar(p, n => document.querySelector("#h-nombre").textContent === n, quiere, "no se pudo elegir el segundo producto");
        if (sel === "#b-wa") {  // la barra está mientras se ve el producto: volver arriba, como haría el cliente
          await arriba(p);
          await p.locator(sel).waitFor({ state: "visible" }).catch(() => { throw new Error("la barra de pedir no aparece"); });
        }
        const texto = await tocarWhatsapp(p, p.locator(sel));
        exigir(texto.includes(quiere), `el mensaje no nombra "${quiere}": "${texto.slice(0, 80)}"`);
        await p.waitForURL("**/gracias*", { timeout: 5000 }).catch(() => { throw new Error("no pasó a la página de gracias"); });
        await esperar(p, () => document.querySelector("#reabrir")?.href.startsWith("https://wa.me/"), null, "en gracias no se puede reabrir el pedido");
        return `abre WhatsApp con "${quiere}" y pasa a gracias`;
      }, "/");
    } catch (e) {
      await anotarFalla(vista, "/", `tocar ${que}`, corto(e), p);
    } finally {
      await sinErrores(vista, ctx, p, `/ (${que})`);
      await p.close();
    }
  }
  await page.close();
}

/** Links internos que no están en el mapa del sitio: que respondan 200. */
const delSitemap = new Set(), revisados = new Map();
async function internos(vista, ctx, page) {
  const links = await page.locator("a[href]").evaluateAll(els => els.map(e => e.href));
  const rotos = [];
  let n = 0;
  for (const h of new Set(links)) {
    const u = new URL(h);
    if (u.origin !== base || delSitemap.has(u.pathname)) continue;
    n++;
    if (!revisados.has(u.pathname)) revisados.set(u.pathname, ctx.request.get(base + u.pathname).then(r => r.status(), () => 0));
    const estado = await revisados.get(u.pathname);
    if (estado !== 200) rotos.push(`${u.pathname} (${estado})`);
  }
  if (rotos.length) await anotarFalla(vista, ruta(page), "links internos", "no responden 200: " + rotos.join(", "), page);
  else if (n) anotarBien(vista, ruta(page), "links internos", `${n} fuera del mapa del sitio responden 200`);
}

// ---------- páginas del mapa del sitio ----------
async function revisarPagina(vista, ctx, camino, tocar) {
  const page = await ctx.newPage();
  try {
    const r = await abrir(page, base + camino);
    const problemas = [];
    if (r.status() !== 200) problemas.push(`respondió ${r.status()}`);
    if (!(await page.locator("h1:visible").count())) problemas.push("sin h1");
    const rotas = await page.evaluate(async () => {
      const cuadro = () => new Promise(ok => requestAnimationFrame(() => ok()));
      for (const i of document.images) { i.scrollIntoView({ block: "center", inline: "center", behavior: "instant" }); await cuadro(); }
      const pendientes = [...document.images].filter(i => !i.complete && i.getClientRects().length);
      await Promise.race([new Promise(ok => setTimeout(ok, 8000)),
        Promise.all(pendientes.map(i => new Promise(ok => { i.addEventListener("load", ok); i.addEventListener("error", ok); if (i.complete) ok(); })))]);
      scrollTo({ top: 0, behavior: "instant" });
      return [...document.images].filter(i => i.getAttribute("src") && i.getClientRects().length && !(i.complete && i.naturalWidth > 0))
        .map(i => i.getAttribute("src"));
    });
    if (rotas.length) problemas.push(`${rotas.length} imágenes sin cargar: ${rotas.slice(0, 3).join(", ")}`);
    const [ancho, visible] = await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.clientWidth]);
    if (ancho > visible + 1) problemas.push(`se desborda para el costado (${ancho}px en ${visible}px)`);

    const esProducto = camino.startsWith("/p/");
    if (esProducto) {
      const precio = (await page.locator(".hoy .precio b").first().innerText().catch(() => "")).trim();
      if (!PRECIO.test(precio)) problemas.push(`precio "${precio}"`);
      if (!(await page.locator("#pedir:visible").count())) problemas.push("sin botón de pedir");
      const titulo = (await page.locator("h1").first().textContent().catch(() => "") || "").trim();
      const consulta = await page.locator(".botones a.segundo").first().getAttribute("href").catch(() => null);
      if (!consulta) problemas.push("sin botón de preguntar");
      else if (/wa\.me/.test(consulta) && !textoWa(consulta).includes(titulo)) problemas.push("el WhatsApp no nombra el producto");
      for (const h of await page.locator("a.boton.ml").evaluateAll(els => els.map(e => e.href)))
        if (!esML(h)) problemas.push(`el botón de Mercado Libre va a ${h}`);
    }
    if (camino.startsWith("/c/")) {
      const precios = await page.locator(".grilla .precio b").allInnerTexts();
      if (!precios.length || precios.some(t => !PRECIO.test(t.trim()))) problemas.push(`precios de las tarjetas: ${precios.slice(0, 3).join(", ") || "ninguno"}`);
    }
    if (problemas.length) await anotarFalla(vista, camino, "página", problemas.join("; "), page);
    else anotarBien(vista, camino, "página", "200, título, imágenes y ancho bien" + (esProducto ? ", precio y botones de pedir" : ""));
    await internos(vista, ctx, page);

    const desplegables = page.locator("summary:visible");
    for (let i = 0, n = await desplegables.count(); i < n; i++) await probar(vista, page, `desplegable ${i + 1}`, async () => {
      await desplegables.nth(i).click();
      exigir(await desplegables.nth(i).evaluate(e => e.parentElement.open), "no se abrió");
      return "se abre";
    });

    if (tocar && esProducto) {
      const titulo = (await page.locator("h1").first().textContent()).trim();
      await probar(vista, page, "tocar Preguntar por WhatsApp", async () => {
        const texto = await tocarWhatsapp(page, page.locator(".botones a.segundo"));
        exigir(texto.includes(titulo), `el mensaje no nombra "${titulo}"`);
        return "abre WhatsApp con el nombre";
      }, camino);
      await probar(vista, page, "tocar Elegir color y pedir", async () => {
        await page.locator("#pedir").click();
        await esperar(page, () => location.pathname === "/" && document.querySelector("#p-wa")?.href, null, "no llegó a la portada", 10000);
        const texto = textoWa(await page.locator("#p-wa").getAttribute("href"));
        exigir(texto.includes(await nombre(page)), "el pedido no nombra el producto que se ve");
        exigir((await nombre(page)).trim() === titulo, `abrió "${await nombre(page)}" en vez de "${titulo}"`);
        return "abre ese producto en la portada";
      }, camino);
    }
    await sinErrores(vista, ctx, page, camino);
  } catch (e) {
    await anotarFalla(vista, camino, "página", corto(e), page);
  } finally {
    await page.close();
  }
}

async function enTandas(lista, cuantas, fn) {
  const cola = [...lista];
  await Promise.all(Array.from({ length: cuantas }, async () => { while (cola.length) await fn(cola.shift()); }));
}

/** El aviso de descanso (config.yaml > vacaciones): con la fecha simulada se prende y se apaga solo, y entra en 390 px. */
async function descanso(navegador) {
  const vista = "descanso", donde = "/";
  const ctx = await contexto(navegador, { viewport: { width: 390, height: 844 } });
  const page = await ctx.newPage();
  try {
    await abrir(page, base + "/");
    const d = await page.evaluate(() => EXTRA.descanso);
    if (!d) return noAplica(vista, donde, "aviso de descanso");
    const dia = (iso, mas) => new Date(Date.parse(iso + "T15:00:00Z") + mas * 86400000);
    const ficha = await page.locator("#menu .carta").first().getAttribute("href");
    for (const [cuando, se_ve, durante] of [[dia(d.avisar_desde, -1), false, false], [dia(d.avisar_desde, 0), true, false],
                                            [dia(d.desde, 2), true, true], [dia(d.hasta, 1), false, false]]) {
      await page.clock.setFixedTime(cuando);
      for (const camino of ["/", new URL(ficha, base + "/").pathname])
        await probar(vista, page, `el ${cuando.toISOString().slice(0, 10)}`, async () => {
          await abrir(page, base + camino);
          exigir(await page.locator("#descanso").isVisible() === se_ve, se_ve ? "no se ve el aviso" : "el aviso sigue a la vista");
          const texto = await page.locator("body").innerText();
          exigir(texto.includes("sale desde el " + d.vuelve) === se_ve, "los plazos no dicen desde cuándo salen");
          if (durante && camino !== "/") exigir(!texto.includes("menos de una hora"), "promete contestar en menos de una hora");
          exigir(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "se sale del ancho del celular");
          return se_ve ? "avisa" : "no avisa";
        }, camino);
    }
  } catch (e) {
    await anotarFalla(vista, donde, "aviso de descanso", corto(e), page);
  } finally {
    await ctx.close();
  }
}

async function pagina404(vista, ctx) {
  const page = await ctx.newPage(), camino = "/no-existe-probador/";
  await probar(vista, page, "página 404", async () => {
    const r = await abrir(page, base + camino);
    exigir(r.status() === 404, `respondió ${r.status()} en vez de 404`);
    exigir(await page.locator("h1:visible").count(), "sin h1");
    const volver = page.locator('a.boton[href="/"]');
    exigir(await volver.count(), "no es la 404 propia: no tiene el botón al inicio");
    await volver.first().click();
    await page.waitForURL(base + "/", { timeout: 10000 });
    return "404 propia y el botón vuelve al inicio";
  }, camino);
  await page.close();
}

async function vistaCompleta(navegador, vista, opciones, paginas) {
  const ctx = await contexto(navegador, opciones);
  const conTocar = paginas.filter(p => p.startsWith("/p/")).slice(0, 2);
  const reloj = Date.now(), tardo = q => () => console.log(`tiempo · [${vista}] ${q}: ${Math.round((Date.now() - reloj) / 1000)} s`);
  const tareas = [
    () => inicio(vista, ctx).finally(tardo("portada")),
    () => pagina404(vista, ctx),
    () => enTandas(paginas, 4, p => revisarPagina(vista, ctx, p, conTocar.includes(p))).finally(tardo("páginas")),
  ];
  await Promise.all(tareas.map(t => t().catch(e => anotarFalla(vista, "-", "el probador se cortó", corto(e)))));
  await ctx.close();
}

async function main() {
  const inicioReloj = Date.now();
  const proxy = process.env.HTTPS_PROXY && !["localhost", "127.0.0.1"].includes(new URL(base).hostname)
    ? { server: process.env.HTTPS_PROXY } : undefined;
  const navegador = await chromium.launch({ proxy, args: ["--enable-unsafe-swiftshader"] });
  try {
    const ctx = await navegador.newContext();
    const r = await ctx.request.get(base + "/sitemap.xml", { timeout: 20000 });
    const paginas = r.ok() ? [...(await r.text()).matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => new URL(m[1].trim()).pathname) : [];
    await ctx.close();
    if (!paginas.length) await anotarFalla("PC", "/sitemap.xml", "mapa del sitio", `respondió ${r.status()} sin direcciones`);
    paginas.forEach(p => delSitemap.add(p));

    const productos = paginas.filter(p => p.startsWith("/p/"));
    const muestra = Array.from({ length: Math.min(8, productos.length) }, (_, i) => productos[Math.floor(i * productos.length / Math.min(8, productos.length))]);
    const otras = paginas.filter(p => p !== "/");  // la portada se prueba aparte
    await Promise.all([
      descanso(navegador),
      vistaCompleta(navegador, "PC", { viewport: { width: 1280, height: 800 } }, otras),
      vistaCompleta(navegador, "celular", devices["Pixel 7"], [...paginas.filter(p => p.startsWith("/c/")), ...muestra]),
    ]);
  } finally {
    await navegador.close();
  }
  return Math.round((Date.now() - inicioReloj) / 1000);
}

function resumir(segundos) {
  console.log(`\n${bien} bien, ${fallas.length} fallas (${segundos} s)`);
  if (!fallas.length) return;
  console.log(`Capturas en ${salida}`);
  // resumen corto para la novedad de Telegram (sin < > &: se manda como HTML)
  const texto = `El probador de la tienda encontró ${fallas.length} falla(s): ` +
    fallas.slice(0, 4).map(f => f.slice(0, 160)).join(" / ") + (fallas.length > 4 ? ` / y ${fallas.length - 4} más` : "");
  fs.writeFileSync(path.join(salida, "resumen.txt"), texto.replace(/[<>&]/g, " ") + "\n");
}

main().then(segundos => { resumir(segundos); process.exit(fallas.length ? 1 : 0); })
  .catch(async e => { await anotarFalla("PC", base, "el probador no pudo correr", corto(e)); resumir(0); process.exit(1); });
