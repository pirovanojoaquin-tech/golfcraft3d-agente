export const POSES = {
  frente: { src: "carpi-frente.webp", w: 453, h: 485, menton: 354, cuello: [262, 352], ojos: [[197, 151, 27, 25, 0.02], [325, 153, 22, 25, 0.12]], borde: [[96, 296], [135, 322], [180, 346], [255, 384], [330, 340], [365, 306], [453, 300]],
    labios: [[184, 257, 258], [193, 264, 271], [201, 269, 283], [210, 275, 294], [219, 280, 302], [227, 282, 307], [236, 285, 312], [245, 286, 315], [254, 286, 317], [262, 285, 318], [271, 283, 318], [280, 283, 317], [288, 285, 315], [297, 285, 311], [306, 284, 303], [314, 282, 293], [325, 276, 277]] },
};
export const M = 0.07; // aire alrededor, para que la gorra y la mano no se corten al moverse
const VERTICES = `attribute vec2 a; varying vec2 p; uniform vec2 t; void main() { gl_Position = vec4(a, 0., 1.); vec2 u = vec2(a.x, -a.y) * .5 + .5; p = (u * ${(1 + 2 * M).toFixed(3)} - ${M.toFixed(3)}) * t; }`;
/* Va de la imagen que se ve a la foto: para cada punto busca de dónde sale su color. */
const COLOR = `precision highp float;
varying vec2 p; uniform vec2 t, cuello, brazo; uniform sampler2D foto; uniform vec3 labios[17]; uniform vec2 borde[7]; uniform vec4 ojos[2]; uniform vec2 incl; uniform float menton, boca, parpado, cabeza, asiente, giro, aire;
vec2 rota(vec2 q, vec2 c, float a) { q -= c; float s = sin(a), k = cos(a); return vec2(k * q.x + s * q.y, k * q.y - s * q.x) + c; }
float cuelloEn(float x) { float y = borde[0].y; for (int i = 0; i < 6; i++) { vec2 a = borde[i], b = borde[i + 1]; if (x >= a.x) y = mix(a.y, b.y, clamp((x - a.x) / (b.x - a.x), 0., 1.)); } return y; }
vec2 parpadea(vec2 q, vec4 o, float inc) {
  float dx = (q.x - o.x) / o.z; if (o.z < 1. || abs(dx) >= 1.) return q;
  float r = sqrt(1. - dx * dx) * o.w, m = o.y + inc * (q.x - o.x), arriba = m - r, abajo = m + r, piel = min(9., r), desde = arriba - piel, tapa = mix(arriba, abajo, parpado);
  if (q.y > desde && q.y < tapa) q.y = desde + (q.y - desde) * piel / (tapa - desde);
  return q;
}
vec2 habla(vec2 q) {
  vec3 a = labios[0], b = labios[16]; if (q.x <= a.x || q.x >= b.x) return q;
  float u = 0., l = 0.; for (int i = 0; i < 16; i++) { vec3 c = labios[i], d = labios[i + 1]; if (q.x >= c.x && q.x <= d.x) { float k = (q.x - c.x) / (d.x - c.x); u = mix(c.y, d.y, k); l = mix(c.z, d.z, k); } }
  float h = l - u, sale = u + h * boca, fin = menton;
  if (q.y <= u || q.y >= fin) return q;
  return vec2(q.x, q.y < sale ? u + (q.y - u) / max(boca, .001) : mix(l, fin, (q.y - sale) / (fin - sale)));
}
void main() {
  float hay = 1.; vec2 q = p; q.y = t.y - (t.y - q.y) / (1. + aire);
  if (brazo.x > 0.) { float w = smoothstep(brazo.x - 6., brazo.x + 44., q.x) * max(smoothstep(278., 300., q.y), smoothstep(brazo.x + 12., brazo.x + 30., q.x)); bool lado = q.x > brazo.x + 12.; q = rota(q, brazo, giro * w); if (lado && q.x < brazo.x + 22. && q.y < 288.) hay = 0.; } // el brazo no se lleva el hocico
  float s = q.y - cuelloEn(q.x), w = 1. - smoothstep(-64., 6., s); if (brazo.x > 0.) w *= 1. - smoothstep(brazo.x + 12., brazo.x + 34., q.x) * smoothstep(180., 210., q.y);
  q = rota(q, cuello, cabeza * w); q.y -= asiente * w;
  q = parpadea(q, ojos[0], incl.x); q = parpadea(q, ojos[1], incl.y); q = habla(q);
  vec2 v = q / t; vec4 c = texture2D(foto, v); if (v.x < 0. || v.y < 0. || v.x > 1. || v.y > 1.) c = vec4(0.); gl_FragColor = c * hay;
}`;

export function preparar(l, foto, pose) {
  const g = l.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false, preserveDrawingBuffer: true }); if (!g) return null;
  const pr = g.createProgram(); for (const [tipo, texto] of [[g.VERTEX_SHADER, VERTICES], [g.FRAGMENT_SHADER, COLOR]]) { const s = g.createShader(tipo); g.shaderSource(s, texto); g.compileShader(s); g.attachShader(pr, s); }
  g.linkProgram(pr); if (!g.getProgramParameter(pr, g.LINK_STATUS)) return null; g.useProgram(pr);
  g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), g.STATIC_DRAW); const lugar = g.getAttribLocation(pr, "a"); g.enableVertexAttribArray(lugar); g.vertexAttribPointer(lugar, 2, g.FLOAT, false, 0, 0);
  g.bindTexture(g.TEXTURE_2D, g.createTexture()); g.pixelStorei(g.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true); g.texImage2D(g.TEXTURE_2D, 0, g.RGBA, g.RGBA, g.UNSIGNED_BYTE, foto);
  for (const k of [g.TEXTURE_WRAP_S, g.TEXTURE_WRAP_T]) g.texParameteri(g.TEXTURE_2D, k, g.CLAMP_TO_EDGE); g.texParameteri(g.TEXTURE_2D, g.TEXTURE_MIN_FILTER, g.LINEAR);
  const u = (n) => g.getUniformLocation(pr, n), [a, b] = pose.ojos, brazo = pose.brazo ?? [-1, -1];
  g.uniform2f(u("t"), pose.w, pose.h); g.uniform2f(u("cuello"), ...pose.cuello); g.uniform2f(u("brazo"), brazo[0], brazo[1]); g.uniform1f(u("menton"), pose.menton); g.uniform3fv(u("labios"), pose.labios.flat()); g.uniform2fv(u("borde"), pose.borde.flat());
  g.uniform4fv(u("ojos"), [...a.slice(0, 4), ...(b?.slice(0, 4) ?? [0, 0, 0, 0])]); g.uniform2f(u("incl"), a[4], b?.[4] ?? 0);
  const k = ["boca", "parpado", "cabeza", "asiente", "giro", "aire"].map(u);
  return { pintar: (v) => { g.viewport(0, 0, l.width, l.height); g.clearColor(0, 0, 0, 0); g.clear(g.COLOR_BUFFER_BIT); k.forEach((x, i) => g.uniform1f(x, v[i])); g.drawArrays(g.TRIANGLE_STRIP, 0, 4); }, soltar: () => g.getExtension("WEBGL_lose_context")?.loseContext() };
}

