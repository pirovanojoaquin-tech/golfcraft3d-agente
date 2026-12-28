// Prueba la pestaña "Plata de ML" del Panel con una base y un Drive falsos (números inventados): node herramientas/panel/prueba-plata.js [carpeta para capturas]
const { chromium } = require('playwright');
const fs = require('fs');
const DIR = process.argv[2] ? process.argv[2].replace(/\/?$/, '/') : fs.mkdtempSync('/tmp/panel-') + '/';
const html = '<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head><body>' + fs.readFileSync(__dirname + '/panel.html', 'utf8') + '</body></html>';
const XSS = '<img src=x onerror="window.__xss=1">';
const dia = n => { const d = new Date(); d.setDate(d.getDate() - n); return d.getFullYear() + '-' + String(d.getMonth()+1).padStart(2,'0') + '-' + String(d.getDate()).padStart(2,'0'); };
const per = {'7d': [dia(6), dia(0)], mes: [dia(20), dia(0)], pasado: [dia(50), dia(21)], todo: [dia(364), dia(0)]};
const v = (n, x) => ({fecha: dia(n), producto: 'Producto ' + n, unidades: 1, libera: dia(-20), liberado: false, cobrado: 0, comision: 0, envio: 0, impuestos: 0, otros: 0, devuelto: 0, neto: 0, material: 0, ...x});
const m = (gasto, clics, vistas, ventas, vendido) => ({gasto, clics, vistas, ventas, vendido});
const DOC = {actualizado: dia(0) + ' 07:31', hoy: dia(0), periodos: per, avisos_error: [],
  ventas: [v(2, {cobrado: 50000, comision: 8000, envio: 6000, impuestos: 1000, neto: 35000, material: 4000, producto: 'Portalatas ' + XSS}),
           v(10, {cobrado: 20000, comision: 6000, neto: 14000, material: 2000, material_falta: true, unidades: 5}),
           v(12, {devuelto: 9000}), v(30, {cobrado: 15000, comision: 5000, neto: 10000, material: 1000, liberado: true, libera: dia(5)})],
  publicidad: {desde: dia(89), campanias: {1: {nombre: 'Campaña ' + XSS, activa: true, por_dia: 900, roas: 5}, 2: {nombre: 'campaña 2', activa: true, por_dia: 4463}, 3: {nombre: 'vieja', activa: false, por_dia: 1000}},
    periodos: Object.fromEntries(['7d','mes','pasado','todo'].map(k => [k, {campanias: {1: m(3000, 20, 900, 1, 50000), 2: m(0, 0, 80, 0, 0)}, avisos: [{titulo: 'Aviso ' + XSS, campania: '1', ...m(3000, 20, 900, 1, 50000)}]}]))},
  publicidad_dias: [{fecha: dia(3), ...m(3000, 20, 900, 1, 50000)}, {fecha: dia(40), ...m(2000.4, 9, 300, 0, 0)}],
  facturas: [{desde: dia(20), hasta: dia(-10), abierto: true, total: 20000, deuda: 0, conceptos: {}}]};
function falso({guardado, drive, modo}) {
  const base = {clientes: {}, panel: {meta: {actualizado: 'hoy'}}, plata: guardado ? {numeros: guardado} : {}, disenos: {}, pedidos: {}};
  const subs = {}; window.__base = base; window.__llamadas = [];
  const snap = c => ({docs: Object.entries(base[c] || {}).map(([id, d]) => ({id, data: () => structuredClone(d)}))});
  const db = {collection: c => ({onSnapshot: fn => { (subs[c] = subs[c] || []).push(fn); setTimeout(() => fn(snap(c))); }}),
    doc: p => ({set: d => { if (window.__falla) return Promise.reject(new Error('x')); const [c, id] = p.split('/'); base[c][id] = structuredClone(d); (subs[c] || []).forEach(fn => fn(snap(c))); return Promise.resolve(); }})};
  const b64 = t => btoa(String.fromCharCode(...new TextEncoder().encode(t)));
  const mcp = {callTool: async (s, t, i) => { window.__llamadas.push([s, t, i]);
    if (modo === 'negado') throw {code: 'user_denied', message: 'no'};
    if (modo === 'roto') throw {code: 'tool_error', message: 'x'};
    let r; if (t === 'search_files' && modo === 'paginas' && !i.pageToken) r = {nextPageToken: 'SIGUE'}; else if (t === 'search_files') r = i.query.includes('folder') ? {files: modo === 'vacio' ? [] : [{id: 'CARP', title: 'Plata de Mercado Libre (la lee el Panel)'}]} : {files: [{id: 'VIEJO', title: 'ficha.txt', createdTime: '2026-01-01T00:00:00Z'}, {id: 'ARCH', title: 'ficha.txt', createdTime: '2026-12-28T00:00:00Z'}]};
    else r = {id: i.fileId, mimeType: 'text/plain', content: i.fileId === 'ARCH' ? b64(JSON.stringify(drive)) : b64('viejo')};
    return modo === 'bloques' ? {content: [{type: 'text', text: JSON.stringify(r)}]} : {payload: r, content: [{type: 'text', text: JSON.stringify(r)}]}; }};
  window.claude = {use: async n => n === 'db' ? db : n === 'mcp' ? (modo === 'sinmcp' ? null : mcp) : null};
}
let fallas = 0;
const ok = (n, c, x) => { if (!c) fallas++; console.log((c ? 'ok   ' : 'MAL  ') + n + (x !== undefined ? '  ' + JSON.stringify(x) : '')); };
(async () => {
  const b = await chromium.launch(), errores = [];
  async function abrir(ancho, tema, o = {}) {
    const ctx = await b.newContext({viewport: {width: ancho, height: 800}, colorScheme: tema});
    await ctx.route('**/*', r => r.request().url().startsWith('http://panel.test/') ? r.fulfill({contentType: 'text/html', body: html}) : r.abort());
    await ctx.addInitScript(falso, {guardado: null, drive: DOC, modo: '', ...o});
    const p = await ctx.newPage();
    p.on('pageerror', e => errores.push(e.message));
    await p.goto('http://panel.test/#plata'); await p.waitForTimeout(350);
    return p;
  }
  let p = await abrir(1280, 'light');
  const t = s => p.locator(s).innerText(), pausa = () => p.waitForTimeout(120);
  // mes: 70.000 vendidos - 14.000 comisión - 6.000 envío - 1.000 impuestos - 3.000 publicidad = 46.000; menos 6.000 de filamento = 40.000
  ok('limpio del mes', (await t('.pl-gran')) === '$46.000', await t('.pl-gran'));
  const cuenta = await t('#pl-cuenta');
  ok('cuenta completa', ['$70.000','2 ventas','− $14.000','− $6.000','− $1.000','− $3.000','$46.000','$40.000','$9.000','pedidos a medida'].every(x => cuenta.includes(x)), cuenta);
  ok('para pasar', (await t('#pl-pasar .n')) === '$5.000' && (await t('#pl-pasar')).includes('$5.363') && (await t('#pl-pasar')).includes('$37.541'), await t('#pl-pasar'));
  ok('por cobrar', (await t('#pl-cobrar .n')) === '$49.000', await t('#pl-cobrar'));
  ok('roas', (await t('#pl-camp tbody')).includes('16,7'));
  ok('leyó el archivo nuevo de Drive y lo guardó', await p.evaluate(() => window.__llamadas.some(x => x[2].fileId === 'ARCH') && !!window.__base.plata.numeros));
  await p.locator('[data-per=pasado]').click(); ok('mes pasado', (await t('.pl-gran')) === '$8.000', await t('.pl-gran'));
  await p.locator('[data-per=todo]').click(); ok('todo', (await t('.pl-gran')) === '$54.000', await t('.pl-gran'));
  await p.locator('[data-per="7d"]').click(); ok('7 días', (await t('.pl-gran')) === '$32.000', await t('.pl-gran'));
  for (const [malo] of [['hola'], ['-5'], ['0'], ['1.5']]) { await p.fill('#pl-monto', malo); await p.click('#pl-btn'); await pausa(); ok('rechaza ' + malo, (await t('#pl-msg')).includes('Escribí un monto')); }
  await p.fill('#pl-monto', '$2.000,00'); await p.click('#pl-btn'); await pausa();
  ok('anota un pase', (await t('#pl-pasar .n')) === '$3.000' && (await t('#pl-msg')) === 'Anotado.' && (await t('#pl-notas')).includes('$2.000'), await t('#pl-pasar .n'));
  await p.selectOption('#pl-tipo', 'instagram'); await p.fill('#pl-monto', '7000'); await p.click('#pl-btn'); await pausa();
  ok('anota Instagram aparte', (await t('#pl-cuenta')).includes('$7.000') && (await t('.pl-gran')) === '$32.000' && (await t('#pl-pasar .n')) === '$3.000');
  await p.selectOption('#pl-tipo', 'pase'); await p.fill('#pl-monto', '10000'); await p.click('#pl-btn'); await pausa();
  ok('a favor', (await t('#pl-pasar')).includes('a favor') && (await t('#pl-pasar .n')) === '$7.000');
  const n = await p.locator('#pl-notas li').count();
  await p.locator('[data-borrar]').first().click(); await pausa(); ok('borrar pide confirmar', await p.locator('#pl-notas li').count() === n && (await t('#pl-notas')).includes('¿Seguro?'));
  await p.locator('[data-borrar]').first().click(); await pausa(); ok('borra', await p.locator('#pl-notas li').count() === n - 1);
  await p.evaluate(() => window.__falla = true); await p.fill('#pl-monto', '500'); await p.click('#pl-btn'); await pausa();
  ok('avisa si no guarda', (await t('#pl-msg')).includes('No se pudo') && await p.inputValue('#pl-monto') === '500');
  ok('nada se ejecuta', !(await p.evaluate(() => window.__xss)));
  await p.context().close();
  const viejo = {...DOC, actualizado: dia(4) + ' 07:31', hoy: dia(4), publicidad_dias: [{fecha: dia(200), ...m(1000, 1, 1, 0, 0)}, {fecha: dia(3), ...m(1, 0, 0, 0, 0)}]};
  p = await abrir(390, 'light', {guardado: viejo}); ok('conserva la publicidad de hace más de 90 días', (await t('#pl-pasar .n')) === '$6.000', await t('#pl-pasar .n')); await p.context().close();
  for (const [modo, texto] of [['negado','permitile'], ['roto','Probá recargar'], ['vacio','No encontré'], ['sinmcp','tienen 4 días']]) {
    p = await abrir(390, 'light', {guardado: viejo, modo}); ok('falla de Drive: ' + modo, (await t('#pl-aviso')).includes(texto) && (await t('.pl-gran')).startsWith('$'), await t('#pl-aviso')); await p.context().close();
  }
  p = await abrir(390, 'light', {modo: 'bloques'}); ok('respuesta en bloques', (await t('.pl-gran')) === '$46.000'); await p.context().close();
  p = await abrir(390, 'light', {modo: 'paginas'}); ok('primera página de Drive vacía', (await t('.pl-gran')) === '$46.000'); await p.context().close();
  p = await abrir(390, 'light', {modo: 'sinmcp'}); ok('sin nada', (await t('#pl-limpio')).includes('Todavía no llegaron')); await p.context().close();
  p = await abrir(390, 'light', {drive: {...DOC, publicidad: null, publicidad_dias: [], avisos_error: ['publicidad']}}); ok('sin publicidad no muestra $0', (await t('#pl-aviso')).includes('no está sumado') && (await t('#pl-pasar .n')) === 'Sin datos'); await p.context().close();
  p = await abrir(390, 'light', {drive: {...DOC, ventas: []}}); ok('pérdida en rojo', (await t('.pl-gran')) === '−$3.000' && await p.locator('.pl-gran.neg').count() === 1); await p.context().close();
  for (const ancho of [360, 390, 1280]) for (const tema of ['light', 'dark']) {
    p = await abrir(ancho, tema);
    ok(`sin desborde ${ancho} ${tema}`, await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth && ![...document.querySelectorAll('#plata .card *')].some(e => { const r = e.getBoundingClientRect(); return r.width && r.right > innerWidth + .5; })));
    const chicos = await p.$$eval('#plata button, #plata select, #plata input', x => x.filter(e => e.offsetParent && e.getBoundingClientRect().height < 43.5).map(e => e.outerHTML.slice(0, 60)));
    ok(`objetivos 44px ${ancho} ${tema}`, chicos.length === 0, chicos);
    if (ancho !== 360) await p.screenshot({path: DIR + `plata-${ancho}-${tema}.png`, fullPage: true});
    await p.context().close();
  }
  ok('sin errores', errores.length === 0, errores.slice(0, 5));
  console.log(fallas + ' fallas'); await b.close();
})();
