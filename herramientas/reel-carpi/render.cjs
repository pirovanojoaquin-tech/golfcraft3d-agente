// node render.cjs <guion.json> <salida> hoja|video [parte de]  → cuadros exactos, sin depender del reloj
const { chromium } = require('playwright'), { spawn } = require('child_process'), http = require('http'), fs = require('fs'), path = require('path');
const [, , guion, salida, modo, parte = '0', de = '1'] = process.argv, E = __dirname, REPO = path.resolve(E, '../..'), PRIV = process.env.PRIVADO; // carpeta fuera del repo (guiones del Club), se ve en /priv/
const T = { html: 'text/html', js: 'text/javascript', json: 'application/json', png: 'image/png', jpg: 'image/jpeg', webp: 'image/webp', woff2: 'font/woff2' };
(async () => {
  const s = http.createServer((q, a) => {
    const u = decodeURIComponent(q.url.split('?')[0]), f = u === '/guion.json' ? path.resolve(guion) : u.startsWith('/g/') ? path.join(path.dirname(path.resolve(guion)), path.basename(u)) : PRIV && u.startsWith('/priv/') ? path.join(PRIV, u.slice(6)) : u.startsWith('/repo/') ? path.join(REPO, u.slice(6)) : path.join(E, u);
    if (u !== '/guion.json' && !u.startsWith('/g/') && !f.startsWith(REPO + path.sep) && !(PRIV && f.startsWith(PRIV + path.sep)) || !fs.existsSync(f)) { a.writeHead(404); return a.end(); }
    a.writeHead(200, { 'content-type': T[f.split('.').pop()] || 'application/octet-stream' }); fs.createReadStream(f).pipe(a);
  });
  await new Promise((o) => s.listen(0, '127.0.0.1', o));
  const b = await chromium.launch({ args: ['--enable-unsafe-swiftshader', '--use-angle=swiftshader'] }), p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  p.on('pageerror', (e) => console.error('PAG', e.message)); p.on('console', (m) => m.type() === 'error' && !/favicon/.test(m.location().url) && console.error(m.text()));
  await p.goto(`http://127.0.0.1:${s.address().port}/${process.env.PAGINA || 'escena.html'}`); await Promise.race([p.waitForFunction('window.lista', null, { timeout: 60000 }), new Promise((_, no) => p.on('pageerror', () => no(new Error('la página falló al abrir'))))]);
  const D = await p.evaluate('dura');
  if (modo === 'hoja') { const N = +(process.env.CUADROS || 10); for (let i = 0; i < N; i++) { await p.evaluate((t) => cuadro(t), process.env.TIEMPOS ? +process.env.TIEMPOS.split(',')[i] : (D * (i + 0.55)) / N); await p.screenshot({ path: `${salida}-${String(i).padStart(2, '0')}.jpg`, type: 'jpeg', quality: 80 }); } }
  else {
    if (await p.evaluate('!!window.sonidos')) fs.writeFileSync(`${salida}-sonidos.json`, JSON.stringify(await p.evaluate('sonidos')));
    const n = Math.round(D * 30), k = +de, c = +parte, ini = Math.floor((n * c) / k), fin = Math.floor((n * (c + 1)) / k);
    const ff = spawn('ffmpeg', ['-v', 'error', '-y', '-f', 'image2pipe', '-framerate', '30', '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '16', '-pix_fmt', 'yuv420p', '-r', '30', `${salida}-${c}.mp4`], { stdio: ['pipe', 'inherit', 'inherit'] });
    for (let i = ini; i < fin; i++) { await p.evaluate((t) => cuadro(t), i / 30); if (!ff.stdin.write(await p.screenshot({ type: 'jpeg', quality: 95 }))) await new Promise((o) => ff.stdin.once('drain', o)); }
    ff.stdin.end(); await new Promise((o) => ff.on('close', o));
  }
  await b.close(); s.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
