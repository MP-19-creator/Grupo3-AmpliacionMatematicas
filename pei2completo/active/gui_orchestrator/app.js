/* PEI2 — Simulador GMAT (MCP-GMAT). Interfaz de usuario.
 *
 * Pantalla 1: menú principal con las misiones (Júpiter y Customize).
 * Pantalla 2: barra superior (reproducción, vistas, cámara, día/noche, propagador y misión),
 *             escena 3D (three.js) y panel de resultados (porkchop, distancias, contactos, traza...).
 *
 * Los datos vienen de web_app.py: /api/estado, /api/porkchop, /api/resultado, /api/vista_previa
 * y /api/trabajo (ejecuciones en GMAT en segundo plano).
 */
import * as THREE from './vendor/three.bundle.min.js';

const { OrbitControls, Line2, LineMaterial, LineGeometry, CSS2DRenderer, CSS2DObject } = THREE;

// ============================================================================ Constantes
const RT = 6378.1363, RJ = 71492, R_EUR = 1560.8, A_EUR = 671100, UA = 149597870.691;
const MU_T = 398600.4415;
const P_EUR_D = 3.551181;
const OBL = 23.4392911 * Math.PI / 180;
const POLO_JUPITER = [268.056595, 64.495303];
const DURACION_BASE_S = 40;          // a ×1 cada fase se reproduce en unos 40 s
const LUNAS = [['Ío', 421700], ['Ganímedes', 1070400], ['Calisto', 1882700]];

// ============================================================================ Utilidades DOM y formato
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

function el(tag, props = {}, ...hijos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v == null || v === false) continue;
    if (k === 'class') n.className = v;
    else if (k === 'text') n.textContent = v;
    else if (k === 'vars') for (const [nv, vv] of Object.entries(v)) n.style.setProperty(nv, vv);
    else if (k.startsWith('on')) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? '' : v);
  }
  for (const h of hijos.flat()) {
    if (h == null || h === false) continue;
    n.append(h instanceof Node ? h : document.createTextNode(String(h)));
  }
  return n;
}

const _nf = new Map();
function fmt(x, d = 2) {
  if (x == null || !Number.isFinite(x)) return '—';
  if (!_nf.has(d)) _nf.set(d, new Intl.NumberFormat('es-ES', { minimumFractionDigits: d, maximumFractionDigits: d }));
  return _nf.get(d).format(x);
}
const _fFecha = new Intl.DateTimeFormat('es-ES', { timeZone: 'UTC', day: '2-digit', month: 'short', year: 'numeric' });
const _fHora = new Intl.DateTimeFormat('es-ES', { timeZone: 'UTC', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
const _fMes = new Intl.DateTimeFormat('es-ES', { timeZone: 'UTC', month: 'short' });

const mjdAFecha = (mjd) => new Date((mjd + 2430000 - 2440587.5) * 86400000);
const fechaAMjd = (d) => d.getTime() / 86400000 + 2440587.5 - 2430000;
function fmtFecha(mjd, hora = true) {
  if (mjd == null || !Number.isFinite(mjd)) return '—';
  const d = mjdAFecha(mjd);
  return hora ? `${_fFecha.format(d)}, ${_fHora.format(d)} UTC` : _fFecha.format(d);
}
function fmtFechaCorta(mjd) {
  const d = mjdAFecha(mjd);
  const p = (x) => String(x).padStart(2, '0');
  return `${p(d.getUTCDate())}/${p(d.getUTCMonth() + 1)}/${p(d.getUTCFullYear() % 100)}`;
}
function fmtMes(mjd) {
  const d = mjdAFecha(mjd);
  return `${_fMes.format(d).replace('.', '')} ${String(d.getUTCFullYear() % 100).padStart(2, '0')}`;
}
function fmtDur(s) {
  if (s == null || !Number.isFinite(s)) return '—';
  const neg = s < 0;
  s = Math.abs(s);
  const d = Math.floor(s / 86400), h = Math.floor((s % 86400) / 3600), m = Math.floor((s % 3600) / 60), x = Math.floor(s % 60);
  const p = (v) => String(v).padStart(2, '0');
  const t = d >= 1 ? `${d} d ${p(h)} h` : h >= 1 ? `${h} h ${p(m)} min` : `${m} min ${p(x)} s`;
  return (neg ? '−' : '') + t;
}
const cssVar = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const tema = () => document.documentElement.dataset.tema === 'dia' ? 'dia' : 'noche';
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const reducirMovimiento = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

async function api(ruta, opciones) {
  let r;
  try {
    r = await fetch(ruta, opciones);
  } catch (e) {
    return { ok: false, error: `No hay conexión con web_app.py (${e.message}). ¿Sigue arrancado el servidor?`, _status: 0 };
  }
  let datos;
  try { datos = await r.json(); } catch { datos = { ok: false, error: `Respuesta no válida del servidor (${r.status})` }; }
  if (!r.ok && datos.ok !== false) datos.ok = false;
  datos._status = r.status;
  return datos;
}

function descargar(nombre, texto, tipo = 'text/csv') {
  const url = URL.createObjectURL(new Blob([texto], { type: `${tipo};charset=utf-8` }));
  const a = el('a', { href: url, download: nombre });
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

// ============================================================================ Matemáticas
function indice(ts, t) {
  const n = ts.length;
  if (n < 2 || t <= ts[0]) return 0;
  if (t >= ts[n - 1]) return n - 2;
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) {
    const m = (lo + hi) >> 1;
    if (ts[m] <= t) lo = m; else hi = m;
  }
  return lo;
}
/** Interpolación lineal de un vector en un array plano [x0,y0,z0,x1,...]. */
function interp3(ts, arr, t, out) {
  const i = indice(ts, t);
  const t0 = ts[i], t1 = ts[Math.min(i + 1, ts.length - 1)];
  const f = t1 > t0 ? Math.min(1, Math.max(0, (t - t0) / (t1 - t0))) : 0;
  const a = 3 * i, b = 3 * Math.min(i + 1, ts.length - 1);
  out[0] = arr[a] + f * (arr[b] - arr[a]);
  out[1] = arr[a + 1] + f * (arr[b + 1] - arr[a + 1]);
  out[2] = arr[a + 2] + f * (arr[b + 2] - arr[a + 2]);
  return i + f;
}
function interp1(ts, ys, t) {
  const i = indice(ts, t);
  const t0 = ts[i], t1 = ts[Math.min(i + 1, ts.length - 1)];
  const f = t1 > t0 ? Math.min(1, Math.max(0, (t - t0) / (t1 - t0))) : 0;
  return ys[i] + f * (ys[Math.min(i + 1, ys.length - 1)] - ys[i]);
}
function hermite(r, v, i, h, s, out, k = 1) {
  const s2 = s * s, s3 = s2 * s;
  const h00 = 2 * s3 - 3 * s2 + 1, h10 = s3 - 2 * s2 + s, h01 = -2 * s3 + 3 * s2, h11 = s3 - s2;
  const a = 3 * i, b = 3 * (i + 1);
  for (let c = 0; c < 3; c++) out[c] = k * (h00 * r[a + c] + h10 * h * v[a + c] + h01 * r[b + c] + h11 * h * v[b + c]);
}
const norma = (x, y, z) => Math.sqrt(x * x + y * y + z * z);
/** ¿Queda el punto p detrás de la esfera de radio R centrada en el origen, vista desde la cámara c? */
function ocultoPorEsfera(c, p, R) {
  const dx = p[0] - c.x, dy = p[1] - c.y, dz = p[2] - c.z;
  const a = dx * dx + dy * dy + dz * dz, b = 2 * (c.x * dx + c.y * dy + c.z * dz), k = c.x * c.x + c.y * c.y + c.z * c.z - R * R;
  const disc = b * b - 4 * a * k;
  if (disc <= 0) return false;
  const t = (-b - Math.sqrt(disc)) / (2 * a);
  return t > 0 && t < 1;
}

function coeARV(a, e, inc, raan, w, nu, mu) {
  const p = a * (1 - e * e);
  const rpf = [p * Math.cos(nu) / (1 + e * Math.cos(nu)), p * Math.sin(nu) / (1 + e * Math.cos(nu)), 0];
  const vpf = [-Math.sqrt(mu / p) * Math.sin(nu), Math.sqrt(mu / p) * (e + Math.cos(nu)), 0];
  const co = Math.cos(raan), so = Math.sin(raan), ci = Math.cos(inc), si = Math.sin(inc), cw = Math.cos(w), sw = Math.sin(w);
  const q = [[co * cw - so * sw * ci, -co * sw - so * cw * ci, so * si],
    [so * cw + co * sw * ci, -so * sw + co * cw * ci, -co * si],
    [sw * si, cw * si, ci]];
  const mv = (m, v) => [0, 1, 2].map((r) => m[r][0] * v[0] + m[r][1] * v[1] + m[r][2] * v[2]);
  return [mv(q, rpf), mv(q, vpf)];
}
/** Elipse kepleriana (km) a partir de los elementos de la barra superior. */
function elipseKepler(p, n = 360) {
  const rad = Math.PI / 180, pts = [];
  for (let k = 0; k <= n; k++) {
    const [r] = coeARV(p.sma, p.ecc, p.inc * rad, p.raan * rad, p.aop * rad, (2 * Math.PI * k) / n, MU_T);
    pts.push(...r);
  }
  return pts;
}
function posKepler(p, t) {
  const rad = Math.PI / 180, n = Math.sqrt(MU_T / p.sma ** 3), e = p.ecc;
  const nu0 = p.ta * rad;
  const E0 = 2 * Math.atan2(Math.sqrt(1 - e) * Math.sin(nu0 / 2), Math.sqrt(1 + e) * Math.cos(nu0 / 2));
  const M = E0 - e * Math.sin(E0) + n * t;
  let E = M;
  for (let i = 0; i < 30; i++) E -= (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E));
  const nu = 2 * Math.atan2(Math.sqrt(1 + e) * Math.sin(E / 2), Math.sqrt(1 - e) * Math.cos(E / 2));
  return coeARV(p.sma, e, p.inc * rad, p.raan * rad, p.aop * rad, nu, MU_T);
}
const gmst = (mjd) => ((((280.46061837 + 360.98564736629 * (mjd + 2430000 - 2451545.0)) % 360) + 360) % 360) * Math.PI / 180;
function dirSol(mjd) {           // dirección del Sol en ejes ecuatoriales J2000 (fórmula de baja precisión)
  const n = mjd + 2430000 - 2451545.0, rad = Math.PI / 180;
  const L = 280.460 + 0.9856474 * n, g = (357.528 + 0.9856003 * n) * rad;
  const lam = (L + 1.915 * Math.sin(g) + 0.020 * Math.sin(2 * g)) * rad, eps = (23.439 - 4e-7 * n) * rad;
  return [Math.cos(lam), Math.cos(eps) * Math.sin(lam), Math.sin(eps) * Math.sin(lam)];
}
function ejesJupiter() {          // filas: ejes del ecuador de Júpiter expresados en MJ2000Eq
  const ra = POLO_JUPITER[0] * Math.PI / 180, dec = POLO_JUPITER[1] * Math.PI / 180;
  const z = [Math.cos(dec) * Math.cos(ra), Math.cos(dec) * Math.sin(ra), Math.sin(dec)];
  let x = [-z[1], z[0], 0];
  const nx = norma(...x);
  x = x.map((c) => c / nx);
  const y = [z[1] * x[2] - z[2] * x[1], z[2] * x[0] - z[0] * x[2], z[0] * x[1] - z[1] * x[0]];
  return [x, y, z];
}
// Orientación del cielo (mapa RA/Dec en una esfera de three.js) para cada sistema de referencia del mundo.
function matrizCielo(marco) {
  const local = [[-1, 0, 0], [0, 0, 1], [0, 1, 0]];        // esfera de three.js -> MJ2000Eq
  const c = Math.cos(OBL), s = Math.sin(OBL);
  const aMundo = marco === 'eclip' ? [[1, 0, 0], [0, c, s], [0, -s, c]] : marco === 'jupiter' ? ejesJupiter() : [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
  const m = [0, 1, 2].map((i) => [0, 1, 2].map((j) => aMundo[i][0] * local[0][j] + aMundo[i][1] * local[1][j] + aMundo[i][2] * local[2][j]));
  return new THREE.Matrix4().set(m[0][0], m[0][1], m[0][2], 0, m[1][0], m[1][1], m[1][2], 0, m[2][0], m[2][1], m[2][2], 0, 0, 0, 0, 1);
}

// ============================================================================ Texturas
const cargadorTex = new THREE.TextureLoader();
const _tex = {};
function texImagen(nombre, ruta) {
  if (!_tex[nombre]) {
    _tex[nombre] = cargadorTex.load(ruta);
    _tex[nombre].colorSpace = THREE.SRGBColorSpace;
    _tex[nombre].anisotropy = 8;
  }
  return _tex[nombre];
}
const texTierra = () => texImagen('tierra', 'assets/tierra_ne2.jpg');
const texCielo = () => texImagen('cielo', 'assets/cielo_estrellas.jpg');

function prng(semilla) {
  return () => {
    semilla |= 0; semilla = (semilla + 0x6d2b79f5) | 0;
    let t = Math.imul(semilla ^ (semilla >>> 15), 1 | semilla);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
function ruido(semilla) {
  const r = prng(semilla), N = 256, tabla = new Float32Array(N * N);
  for (let i = 0; i < tabla.length; i++) tabla[i] = r();
  return (x, y, px) => {
    const xi = Math.floor(x), yi = Math.floor(y);
    let fx = x - xi, fy = y - yi;
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
    const w0 = ((xi % px) + px) % px % N, w1 = (((xi + 1) % px) + px) % px % N;
    const y0 = (yi & 255) * N, y1 = ((yi + 1) & 255) * N;
    const a = tabla[y0 + w0], b = tabla[y0 + w1], c = tabla[y1 + w0], d = tabla[y1 + w1];
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy;
  };
}
function fbm(n, x, y, px, oct = 4) {
  let s = 0, amp = 0.5, f = 1, norm = 0;
  for (let o = 0; o < oct; o++) { s += amp * n(x * f, y * f, px * f); norm += amp; f *= 2; amp *= 0.5; }
  return s / norm;
}
function lienzo(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }

function texturaJupiter() {
  if (_tex.jupiter) return _tex.jupiter;
  const W = 1024, H = 512, c = lienzo(W, H), g = c.getContext('2d');
  const img = g.createImageData(W, H), d = img.data;
  const n1 = ruido(11), n2 = ruido(23);
  const B = [[90, 118, 116, 122], [66, 134, 128, 126], [55, 168, 152, 128], [47, 204, 186, 158], [41, 176, 146, 114],
    [35, 222, 206, 180], [29, 194, 160, 124], [23, 234, 222, 200], [18, 178, 126, 88], [11, 158, 102, 70],
    [7, 212, 182, 148], [0, 236, 224, 204], [-5, 226, 200, 166], [-9, 166, 110, 74], [-17, 156, 102, 70],
    [-21, 220, 196, 166], [-27, 234, 222, 202], [-32, 192, 160, 126], [-38, 222, 206, 182], [-46, 182, 158, 130],
    [-56, 158, 144, 128], [-68, 134, 128, 126], [-90, 118, 116, 120]];
  const banda = (lat) => {
    lat = Math.max(-90, Math.min(90, lat));
    let i = 0;
    while (i < B.length - 2 && B[i + 1][0] > lat) i++;
    const [la, ra, ga, ba] = B[i], [lb, rb, gb, bb] = B[i + 1];
    const f = (la - lat) / (la - lb);
    return [ra + f * (rb - ra), ga + f * (gb - ga), ba + f * (bb - ba)];
  };
  for (let y = 0; y < H; y++) {
    const lat0 = 90 - ((y + 0.5) * 180) / H;
    const amp = 1 + 1.4 * Math.exp(-((Math.abs(lat0) - 16) ** 2) / 160);
    for (let x = 0; x < W; x++) {
      const u = x / W;
      const t1 = fbm(n1, u * 8, (y / H) * 6, 8) - 0.5;
      const t2 = fbm(n2, u * 32, (y / H) * 48, 32, 3) - 0.5;
      const [r, gg, b] = banda(lat0 + t1 * 5 * amp + t2 * 1.6);
      const k = 1 + t2 * 0.16, i = 4 * (y * W + x);
      d[i] = Math.min(255, r * k); d[i + 1] = Math.min(255, gg * k); d[i + 2] = Math.min(255, b * k); d[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  const ovalo = (cx, cy, rx, ry, paradas) => {
    g.save(); g.translate(cx, cy); g.scale(1, ry / rx);
    const gr = g.createRadialGradient(0, 0, 0, 0, 0, rx);
    paradas.forEach(([p, col]) => gr.addColorStop(p, col));
    g.fillStyle = gr; g.beginPath(); g.arc(0, 0, rx, 0, Math.PI * 2); g.fill(); g.restore();
  };
  ovalo(W * 0.64, (H * (90 + 22)) / 180, W * 0.034, H * 0.036,
    [[0, 'rgba(178,84,52,0.95)'], [0.55, 'rgba(192,104,64,0.8)'], [0.8, 'rgba(236,210,176,0.6)'], [1, 'rgba(236,210,176,0)']]);
  for (const [fx, lat] of [[0.21, -33], [0.29, -34], [0.37, -33.5], [0.82, -40]]) {
    ovalo(W * fx, (H * (90 - lat)) / 180, W * 0.009, H * 0.008, [[0, 'rgba(250,246,236,0.95)'], [1, 'rgba(250,246,236,0)']]);
  }
  _tex.jupiter = new THREE.CanvasTexture(c);
  _tex.jupiter.colorSpace = THREE.SRGBColorSpace;
  _tex.jupiter.anisotropy = 8;
  return _tex.jupiter;
}

function texturaEuropa() {
  if (_tex.europa) return _tex.europa;
  const W = 512, H = 256, c = lienzo(W, H), g = c.getContext('2d');
  const img = g.createImageData(W, H), d = img.data, n1 = ruido(5), n2 = ruido(9);
  for (let y = 0; y < H; y++) {
    const lat = 90 - ((y + 0.5) * 180) / H;
    for (let x = 0; x < W; x++) {
      const u = x / W, m = fbm(n1, u * 10, (y / H) * 5, 10), q = fbm(n2, u * 6, (y / H) * 3, 6);
      const polo = Math.min(1, Math.abs(lat) / 90) ** 3 * 18;
      let r = 196 + (m - 0.5) * 50 + polo, gg = 184 + (m - 0.5) * 46 + polo, b = 166 + (m - 0.5) * 40 + polo;
      if (q > 0.6) { const k = Math.min(1, (q - 0.6) * 5); r += (150 - r) * k * 0.6; gg += (104 - gg) * k * 0.6; b += (78 - b) * k * 0.6; }
      const i = 4 * (y * W + x);
      d[i] = r; d[i + 1] = gg; d[i + 2] = b; d[i + 3] = 255;
    }
  }
  g.putImageData(img, 0, 0);
  const r = prng(3);
  for (let k = 0; k < 46; k++) {
    const amp = 8 + r() * 55, fase = r() * Math.PI * 2, centro = (r() - 0.5) * 50, ciclos = 1 + Math.floor(r() * 2);
    g.strokeStyle = `rgba(${130 + r() * 30},${76 + r() * 20},${52 + r() * 16},${0.35 + r() * 0.3})`;
    g.lineWidth = 0.8 + r() * 1.4;
    g.beginPath();
    for (let x = 0; x <= W; x += 4) {
      const lat = centro + amp * Math.sin((x / W) * Math.PI * 2 * ciclos + fase);
      const y = ((90 - lat) / 180) * H;
      if (x === 0) g.moveTo(x, y); else g.lineTo(x, y);
    }
    g.stroke();
  }
  _tex.europa = new THREE.CanvasTexture(c);
  _tex.europa.colorSpace = THREE.SRGBColorSpace;
  return _tex.europa;
}

function texturaBrillo() {
  if (_tex.brillo) return _tex.brillo;
  const c = lienzo(128, 128), g = c.getContext('2d');
  const gr = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  gr.addColorStop(0, 'rgba(255,255,255,1)');
  gr.addColorStop(0.18, 'rgba(255,255,255,0.95)');
  gr.addColorStop(0.36, 'rgba(255,255,255,0.35)');
  gr.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 128, 128);
  _tex.brillo = new THREE.CanvasTexture(c);
  return _tex.brillo;
}
function texturaHalo() {
  if (_tex.halo) return _tex.halo;
  const c = lienzo(256, 256), g = c.getContext('2d');
  const gr = g.createRadialGradient(128, 128, 0, 128, 128, 128);
  gr.addColorStop(0, 'rgba(255,240,205,1)');
  gr.addColorStop(0.12, 'rgba(255,214,140,0.85)');
  gr.addColorStop(0.35, 'rgba(255,170,70,0.25)');
  gr.addColorStop(1, 'rgba(255,150,50,0)');
  g.fillStyle = gr; g.fillRect(0, 0, 256, 256);
  _tex.halo = new THREE.CanvasTexture(c);
  _tex.halo.colorSpace = THREE.SRGBColorSpace;
  return _tex.halo;
}

/** Atmósfera con efecto Fresnel (compatible con el depth buffer logarítmico). */
function materialAtmosfera(color, intensidad = 1.2, luz = null) {
  // Brillo en el limbo, más intenso en el lado iluminado (luz: dirección hacia el Sol en ejes del mundo)
  return new THREE.ShaderMaterial({
    uniforms: { color: { value: new THREE.Color(color) }, intensidad: { value: intensidad }, luz: { value: luz ?? new THREE.Vector3(0, 0, 0) } },
    vertexShader: `#include <common>
      #include <logdepthbuf_pars_vertex>
      varying vec3 vN; varying vec3 vV;
      void main() {
        vec4 w = modelMatrix * vec4(position, 1.0);
        vN = normalize(mat3(modelMatrix) * normal); vV = normalize(cameraPosition - w.xyz);
        gl_Position = projectionMatrix * viewMatrix * w;
        #include <logdepthbuf_vertex>
      }`,
    fragmentShader: `#include <common>
      #include <logdepthbuf_pars_fragment>
      uniform vec3 color; uniform float intensidad; uniform vec3 luz; varying vec3 vN; varying vec3 vV;
      void main() {
        #include <logdepthbuf_fragment>
        vec3 n = normalize(vN);
        float f = pow(1.0 - max(dot(n, normalize(vV)), 0.0), 2.6);
        float dia = length(luz) > 0.0 ? 0.12 + 0.88 * smoothstep(-0.25, 0.55, dot(n, normalize(luz))) : 1.0;
        gl_FragColor = vec4(color, f * intensidad * dia);
      }`,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
  });
}

// ============================================================================ Visor 3D
class Visor {
  constructor(contenedor) {
    this.cont = contenedor;
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, logarithmicDepthBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    contenedor.prepend(this.renderer.domElement);
    this.capaEtiquetas = new CSS2DRenderer();
    this.capaEtiquetas.domElement.className = 'capa-etiquetas';
    this.renderer.domElement.after(this.capaEtiquetas.domElement);

    this.camara = new THREE.PerspectiveCamera(40, 1, 0.01, 1e6);
    this.camara.up.set(0, 0, 1);
    this.controles = new OrbitControls(this.camara, this.renderer.domElement);
    this.controles.enableDamping = true;
    this.controles.dampingFactor = 0.08;
    this.controles.autoRotateSpeed = 0.8;
    this.controles.zoomSpeed = 1.1;
    this.controles.addEventListener('start', () => { this.anim = null; });

    this.escena = new THREE.Scene();
    this.cielo = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 32),
      new THREE.MeshBasicMaterial({ map: texCielo(), side: THREE.BackSide, depthWrite: false, depthTest: false, color: 0x5c6272 }));
    this.cielo.renderOrder = -10;
    this.cielo.frustumCulled = false;
    this.escena.add(this.cielo);
    this.ambiente = new THREE.AmbientLight(0xffffff, 0.2);
    this.escena.add(this.ambiente);
    this.contenido = new THREE.Group();
    this.escena.add(this.contenido);

    this.materialesLinea = new Set();
    this.radio = 10;
    this.preset = 'iso';
    this.anim = null;
    this.ancho = 1; this.alto = 1;
    new ResizeObserver(() => this.redimensionar()).observe(contenedor);
    this.redimensionar();
    this.aplicarTema();
  }

  redimensionar() {
    const w = Math.max(1, this.cont.clientWidth), h = Math.max(1, this.cont.clientHeight);
    this.ancho = w; this.alto = h;
    this.renderer.setSize(w, h, false);
    this.capaEtiquetas.setSize(w, h);
    this.camara.aspect = w / h;
    this.camara.updateProjectionMatrix();
    for (const m of this.materialesLinea) m.resolution.set(w, h);
  }

  aplicarTema() {
    const noche = tema() === 'noche';
    this.cielo.visible = noche;
    this.renderer.setClearColor(noche ? 0x02040a : 0x000000, noche ? 1 : 0);
    this.ambiente.intensity = noche ? 0.16 : 0.85;
  }

  orientarCielo(marco) { this.cielo.quaternion.setFromRotationMatrix(matrizCielo(marco)); }

  linea(puntos, { color = '--ink-2', ancho = 2, opacidad = 1, discontinua = false, guion = 1, hueco = 0.6 } = {}) {
    const geo = new LineGeometry();
    geo.setPositions(puntos);
    const mat = new LineMaterial({
      color: new THREE.Color(cssVar(color)), linewidth: ancho, transparent: opacidad < 1, opacity: opacidad,
      dashed: discontinua, dashSize: guion, gapSize: hueco, worldUnits: false,
    });
    mat.userData.varColor = color;
    mat.resolution.set(this.ancho, this.alto);
    this.materialesLinea.add(mat);
    const l = new Line2(geo, mat);
    if (discontinua) l.computeLineDistances();
    return l;
  }

  limpiar() {
    const borrar = (o) => {
      o.children.slice().forEach(borrar);
      if (o.isCSS2DObject) o.element.remove();
      if (o.geometry) o.geometry.dispose();
      if (o.material) {
        (Array.isArray(o.material) ? o.material : [o.material]).forEach((m) => {
          this.materialesLinea.delete(m);
          m.dispose();
        });
      }
    };
    this.contenido.children.slice().forEach((h) => { borrar(h); this.contenido.remove(h); });
    this.contenido.clear();
  }

  distanciaEncuadre(radio) {
    const vfov = THREE.MathUtils.degToRad(this.camara.fov);
    const hfov = 2 * Math.atan(Math.tan(vfov / 2) * this.camara.aspect);
    return (radio / Math.sin(Math.min(vfov, hfov) / 2)) * 1.02;
  }

  encuadrar(radio = this.radio, animar = true, centro = this.centro) {
    this.radio = radio;
    this.centro = centro ?? new THREE.Vector3();
    this.camara.near = radio * 2e-4;
    this.camara.far = radio * 400;
    this.camara.updateProjectionMatrix();
    this.controles.minDistance = radio * 0.02;
    this.controles.maxDistance = radio * 30;
    this.controles.target.copy(this.centro);
    this.vista(this.preset, animar);
  }

  vista(preset, animar = true) {
    this.preset = preset;
    const dirs = { planta: [0, -0.0008, 1], lateral: [0, -1, 0.0008], iso: [1, -1, 0.82] };
    const d = new THREE.Vector3(...dirs[preset]).normalize();
    const dist = this.distanciaEncuadre(this.radio);
    this.moverCamara(this.controles.target.clone().addScaledVector(d, dist), animar);
  }

  zoom(f) {
    const t = this.controles.target;
    const off = this.camara.position.clone().sub(t).multiplyScalar(f);
    const len = THREE.MathUtils.clamp(off.length(), this.controles.minDistance, this.controles.maxDistance);
    off.setLength(len);
    this.moverCamara(t.clone().add(off), true);
  }

  moverCamara(destino, animar) {
    if (!animar || reducirMovimiento) {
      this.camara.position.copy(destino);
      this.anim = null;
      this.controles.update();
      return;
    }
    this.anim = { desde: this.camara.position.clone(), hasta: destino, t: 0 };
  }

  render(dt) {
    if (this.anim) {
      this.anim.t = Math.min(1, this.anim.t + dt / 0.65);
      const k = this.anim.t < 0.5 ? 4 * this.anim.t ** 3 : 1 - (-2 * this.anim.t + 2) ** 3 / 2;
      this.camara.position.lerpVectors(this.anim.desde, this.anim.hasta, k);
      if (this.anim.t >= 1) this.anim = null;
    }
    this.controles.update();
    this.cielo.position.copy(this.camara.position);
    this.cielo.scale.setScalar(this.camara.far * 0.5);
    this.renderer.render(this.escena, this.camara);
    this.capaEtiquetas.render(this.escena, this.camara);
  }
}

// ============================================================================ Escenas por misión
class Escena {
  constructor(visor) {
    this.v = visor;
    this.grupo = new THREE.Group();
    visor.contenido.add(this.grupo);
    this.temables = [];   // [material, variable CSS]
    this.vacio = false;
    this._p = [0, 0, 0];
  }
  etiqueta(texto, varColor, clase = '', lado = 'der') {
    const div = el('div', { class: `etiqueta ${clase} ${lado}`, text: texto });
    if (varColor) div.style.setProperty('--c', `var(${varColor})`);
    const o = new CSS2DObject(div);
    o.center.set(...({ der: [0, 0.5], izq: [1, 0.5], arriba: [0, 1.15], abajo: [0, -0.15] }[lado]));
    return o;
  }
  tematizar(material, varColor) { this.temables.push([material, varColor]); material.color.set(cssVar(varColor)); return material; }
  aplicarTema() { for (const [m, c] of this.temables) m.color.set(cssVar(c)); }
  marcador(varColor, escala = 0.032) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: texturaBrillo(), sizeAttenuation: false, depthWrite: false, transparent: true }));
    this.tematizar(s.material, varColor);
    s.scale.setScalar(escala);
    s.renderOrder = 5;
    return s;
  }
  anillo(radio, varColor, opacidad, ancho = 1, n = 256) {
    const p = [];
    for (let k = 0; k <= n; k++) { const a = (2 * Math.PI * k) / n; p.push(radio * Math.cos(a), radio * Math.sin(a), 0); }
    return this.v.linea(p, { color: varColor, ancho, opacidad });
  }
  /** Trayectoria completa tenue + tramo recorrido resaltado. */
  ruta(puntos, varColor) {
    const fondo = this.v.linea(puntos, { color: varColor, ancho: 1.4, opacidad: 0.32 });
    const hecho = this.v.linea(puntos, { color: varColor, ancho: 2.6 });
    hecho.geometry.instanceCount = 0;
    this.grupo.add(fondo, hecho);
    return { fondo, hecho, n: puntos.length / 3 - 1 };
  }
  leyenda() { return []; }
  hud() { return {}; }
}

// ---------------------------------------------------------------- Customize: órbita terrestre
class EscenaCustom extends Escena {
  constructor(visor, vista, params) {
    super(visor);
    this.s = 1e-3;                                       // 1 unidad = 1000 km
    this.vistaGmat = vista;
    this.params = params;
    visor.orientarCielo('eq');
    const s = this.s;

    const geo = new THREE.SphereGeometry(RT * s, 96, 64);
    geo.rotateX(Math.PI / 2);                            // la geometría pasa a ejes ECEF (z = polo)
    this.tierra = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: texTierra(), roughness: 0.92, metalness: 0 }));
    this.grupo.add(this.tierra);
    this.atm = new THREE.Mesh(new THREE.SphereGeometry(RT * s * 1.03, 64, 48), materialAtmosfera('#7fb6ff', 0.9, new THREE.Vector3(1, 0, 0)));
    this.grupo.add(this.atm);
    this.luz = new THREE.DirectionalLight(0xffffff, 2.4);
    this.grupo.add(this.luz);

    // Trayectoria GMAT (densificada con Hermite usando r y v) y/o previsión kepleriana
    let rmax = params.sma * (1 + params.ecc);
    if (vista) {
      const n = vista.t.length, m = 6, pts = [], ts = [];
      this.r = Float64Array.from(vista.r); this.vv = Float64Array.from(vista.v); this.t = Float64Array.from(vista.t);
      const tmp = [0, 0, 0];
      for (let i = 0; i < n - 1; i++) {
        const h = this.t[i + 1] - this.t[i];
        for (let k = 0; k < m; k++) {
          hermite(this.r, this.vv, i, h, k / m, tmp, s);
          pts.push(...tmp);
          ts.push(this.t[i] + (h * k) / m);
        }
      }
      pts.push(this.r[3 * (n - 1)] * s, this.r[3 * (n - 1) + 1] * s, this.r[3 * (n - 1) + 2] * s);
      ts.push(this.t[n - 1]);
      this.tDenso = Float64Array.from(ts);
      this.camino = this.ruta(pts, '--sonda');
      for (let i = 0; i < n; i++) rmax = Math.max(rmax, norma(this.r[3 * i], this.r[3 * i + 1], this.r[3 * i + 2]));
    }
    const distinto = !vista || ['sma', 'ecc', 'inc', 'raan', 'aop', 'ta'].some((k) => Math.abs((vista.elementos?.[k] ?? NaN) - params[k]) > 1e-9);
    if (distinto && params.sma * (1 - params.ecc) > RT) {
      this.previa = visor.linea(elipseKepler(params).map((x) => x * s), { color: '--ink-2', ancho: 1.4, opacidad: 0.85, discontinua: true, guion: 0.5, hueco: 0.35 });
      this.grupo.add(this.previa);
    }
    this.soloPrevia = !vista;

    // Referencias: ecuador y ejes J2000
    const L = Math.max(rmax * s * 1.12, RT * s * 1.6);
    this.grupo.add(this.anillo(L, '--ink-3', 0.35));
    const ejes = [['X', [L, 0, 0]], ['Y', [0, L, 0]], ['Z', [0, 0, L * 0.8]]];
    for (const [nom, p] of ejes) {
      this.grupo.add(visor.linea([0, 0, 0, ...p], { color: '--ink-3', ancho: 1, opacidad: 0.6 }));
      const e = this.etiqueta(nom === 'X' ? 'X (γ)' : nom, null, 'suave');
      e.position.set(...p);
      this.grupo.add(e);
    }

    this.sat = this.marcador('--sonda', 0.034);
    this.etiquetaSat = this.etiqueta('Satélite', '--sonda');
    this.sat.add(this.etiquetaSat);
    this.grupo.add(this.sat);

    this.mjd0 = vista ? vista.mjd0 : epocaAMjd(params.epoch);
    this.duracion = vista ? vista.t[vista.t.length - 1] : params.duration_sec;
    this.periodo = 2 * Math.PI * Math.sqrt(params.sma ** 3 / MU_T);
    if (vista?.kpi?.periodo_s) this.periodo = vista.kpi.periodo_s;
    this.radioEscena = Math.max(rmax * s * 1.12, RT * s * 2.2);
    this.eventos = [];
  }
  update(t) {
    const mjd = this.mjd0 + t / 86400;
    this.tierra.rotation.z = gmst(mjd);
    const d = dirSol(mjd);
    this.luz.position.set(d[0] * 100, d[1] * 100, d[2] * 100);
    this.atm.material.uniforms.luz.value.set(d[0], d[1], d[2]);
    const p = this._p;
    if (this.camino) {
      const i = indice(this.t, t), h = this.t[i + 1] - this.t[i];
      hermite(this.r, this.vv, i, h, h > 0 ? Math.min(1, Math.max(0, (t - this.t[i]) / h)) : 0, p, this.s);
      this.camino.hecho.geometry.instanceCount = Math.min(this.camino.n, indice(this.tDenso, t) + 1);
      this.vel = norma(...[0, 1, 2].map((c) => this.vv[3 * i + c]));
    } else {
      const [r, v] = posKepler(this.params, t);
      p[0] = r[0] * this.s; p[1] = r[1] * this.s; p[2] = r[2] * this.s;
      this.vel = norma(...v);
    }
    this.sat.position.set(p[0], p[1], p[2]);
    this.alt = norma(p[0], p[1], p[2]) / this.s - RT;
    this.etiquetaSat.visible = !ocultoPorEsfera(this.v.camara.position, p, RT * this.s);
  }
  hud(t) {
    return {
      fecha: fmtFecha(this.mjd0 + t / 86400),
      met: `T+ ${fmtDur(t)}`,
      fase: this.periodo ? `Vuelta ${fmt(t / this.periodo + 1e-9, 2)} de ${fmt(this.duracion / this.periodo, 2)}` : '',
      datos: [['Altitud', `${fmt(this.alt, 0)} km`], ['Velocidad', `${fmt(this.vel, 3)} km/s`]],
    };
  }
  leyenda() {
    const l = [];
    if (this.camino) l.push({ c: '--sonda', t: 'Órbita propagada en GMAT' });
    if (this.previa) l.push({ c: '--ink-2', t: 'Previsión kepleriana (sin ejecutar)', punteada: true });
    l.push({ c: '--ink-3', t: 'Ecuador y ejes MJ2000Eq' });
    return l;
  }
}

function epocaAMjd(texto) {
  const meses = { Jan: 0, Feb: 1, Mar: 2, Apr: 3, May: 4, Jun: 5, Jul: 6, Aug: 7, Sep: 8, Oct: 9, Nov: 10, Dec: 11 };
  const m = /^(\d{1,2}) (\w{3}) (\d{4}) (\d{1,2}):(\d{2}):(\d{2}(?:\.\d+)?)/.exec(texto || '');
  if (!m) return 31041.999;
  const ms = Date.UTC(+m[3], meses[m[2]] ?? 0, +m[1], +m[4], +m[5], 0) + parseFloat(m[6]) * 1000;
  return fechaAMjd(new Date(ms));
}

// ---------------------------------------------------------------- Júpiter: transferencia heliocéntrica
class EscenaTransferencia extends Escena {
  constructor(visor, tr, conSonda) {
    super(visor);
    const s = (this.s = 1e-6);                          // 1 unidad = 10^6 km
    visor.orientarCielo('eclip');
    this.t = Float64Array.from(tr.t);
    this.tierraP = Float64Array.from(tr.tierra);
    this.jupP = Float64Array.from(tr.jupiter);
    this.scP = conSonda && tr.sc ? Float64Array.from(tr.sc) : null;
    this.mjd0 = tr.t_salida ?? this.t[0];
    this.mjd1 = tr.t_llegada ?? this.t[this.t.length - 1];
    this.duracion = (this.mjd1 - this.mjd0) * 86400;

    // Sol
    const sol = new THREE.Mesh(new THREE.SphereGeometry(9, 48, 32), new THREE.MeshBasicMaterial());
    this.tematizar(sol.material, '--sol');
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ map: texturaHalo(), blending: THREE.AdditiveBlending, depthWrite: false, transparent: true }));
    halo.scale.setScalar(150);
    this.halo = halo;
    this.grupo.add(sol, halo, new THREE.PointLight(0xffffff, 3.2, 0, 0));
    const eSol = this.etiqueta('Sol', '--sol', '', 'izq');
    eSol.position.set(-9, 0, 0);
    this.grupo.add(eSol);
    this.eSol = eSol;

    // Anillos de 1 a 6 UA en la eclíptica
    for (let k = 1; k <= 6; k++) {
      this.grupo.add(this.anillo(k * UA * s, '--ink-3', k % 5 === 0 || k === 1 ? 0.28 : 0.14));
      if (k === 1 || k === 5) {
        const e = this.etiqueta(`${k} UA`, null, 'suave');
        e.position.set(-k * UA * s * Math.cos(0.6), -k * UA * s * Math.sin(0.6), 0);
        this.grupo.add(e);
      }
    }
    const esc = (arr) => Array.from(arr, (x) => x * s);
    if (tr.orbita_tierra?.length) this.grupo.add(visor.linea(esc(tr.orbita_tierra), { color: '--tierra', ancho: 1.6, opacidad: 0.8 }));
    if (tr.orbita_jupiter?.length) this.grupo.add(visor.linea(esc(tr.orbita_jupiter), { color: '--jupiter', ancho: 1.6, opacidad: 0.8 }));
    if (this.scP && tr.orbita_transferencia?.length) {
      this.grupo.add(visor.linea(esc(tr.orbita_transferencia), { color: '--sonda', ancho: 1.2, opacidad: 0.5, discontinua: true, guion: 14, hueco: 10 }));
    }

    // Planetas (tamaños exagerados para que se vean)
    const geoT = new THREE.SphereGeometry(4.5, 48, 32); geoT.rotateX(Math.PI / 2);
    this.tierra = new THREE.Mesh(geoT, new THREE.MeshStandardMaterial({ map: texTierra(), roughness: 0.95 }));
    const geoJ = new THREE.SphereGeometry(10, 64, 40); geoJ.rotateX(Math.PI / 2);
    this.jup = new THREE.Mesh(geoJ, new THREE.MeshStandardMaterial({ map: texturaJupiter(), roughness: 1 }));
    this.tierra.add(this.etiqueta('Tierra', '--tierra', '', 'abajo'));
    this.jup.add(this.etiqueta('Júpiter', '--jupiter', '', 'abajo'));
    this.grupo.add(this.tierra, this.jup);

    if (this.scP) {
      this.camino = this.ruta(esc(this.scP), '--sonda');
      this.sonda = this.marcador('--sonda', 0.034);
      this.sonda.add(this.etiqueta('Sonda', '--sonda', '', 'arriba'));
      this.grupo.add(this.sonda);
      const p0 = [this.scP[0] * s, this.scP[1] * s, this.scP[2] * s], n = this.t.length - 1;
      const p1 = [this.jupP[3 * n] * s, this.jupP[3 * n + 1] * s, this.jupP[3 * n + 2] * s];
      for (const [pos, txt] of [[p0, `TJI, ${fmtFecha(this.mjd0, false)}`], [p1, `JOI, ${fmtFecha(this.mjd1, false)}`]]) {
        const m = this.marcador('--ink', 0.018);
        m.position.set(...pos);
        m.add(this.etiqueta(txt, null, 'suave'));
        this.grupo.add(m);
      }
    }
    let rmax = 5.5 * UA * s;
    if (tr.orbita_jupiter?.length) for (let i = 0; i < tr.orbita_jupiter.length; i += 3) rmax = Math.max(rmax, norma(tr.orbita_jupiter[i], tr.orbita_jupiter[i + 1], tr.orbita_jupiter[i + 2]) * s);
    this.radioEscena = rmax * 1.04;
    this.eventos = [{ t: 0, nombre: 'TJI: salida de la Tierra', tipo: 'propulsiva' }, { t: this.duracion, nombre: 'JOI: llegada a Júpiter', tipo: 'propulsiva' }];
  }
  update(t) {
    const mjd = this.mjd0 + t / 86400, s = this.s, p = this._p;
    interp3(this.t, this.tierraP, mjd, p); this.tierra.position.set(p[0] * s, p[1] * s, p[2] * s);
    this.rT = [...p];
    interp3(this.t, this.jupP, mjd, p); this.jup.position.set(p[0] * s, p[1] * s, p[2] * s);
    this.rJ = [...p];
    this.tierra.rotation.z = gmst(mjd) + 0.3;
    this.jup.rotation.z = t * 2e-6;
    this.halo.material.rotation = t * 2e-8;
    if (this.scP) {
      const f = interp3(this.t, this.scP, mjd, p);
      this.sonda.position.set(p[0] * s, p[1] * s, p[2] * s);
      this.rS = [...p];
      this.camino.hecho.geometry.instanceCount = Math.min(this.camino.n, Math.floor(f) + 1);
      // La etiqueta del Sol se oculta cuando la sonda pasa por delante de ella en pantalla
      this.eSol.visible = this.sonda.position.length() > (this.v.camara.position.length() || 1) * 0.12;
    }
  }
  hud(t) {
    const datos = [];
    if (this.rS) {
      datos.push(['Distancia al Sol', `${fmt(norma(...this.rS) / UA, 2)} UA`]);
      datos.push(['Distancia a Júpiter', `${fmt(norma(this.rS[0] - this.rJ[0], this.rS[1] - this.rJ[1], this.rS[2] - this.rJ[2]) / UA, 2)} UA`]);
      datos.push(['Distancia a la Tierra', `${fmt(norma(this.rS[0] - this.rT[0], this.rS[1] - this.rT[1], this.rS[2] - this.rT[2]) / UA, 2)} UA`]);
    }
    return { fecha: fmtFecha(this.mjd0 + t / 86400), met: `T+ ${fmtDur(t)} desde la TJI`, fase: 'Crucero heliocéntrico', datos };
  }
  leyenda() {
    const l = [];
    if (this.scP) l.push({ c: '--sonda', t: 'Sonda (GMAT)' }, { c: '--sonda', t: 'Elipse de transferencia', punteada: true });
    l.push({ c: '--tierra', t: 'Tierra' }, { c: '--jupiter', t: 'Júpiter' });
    return l;
  }
}

// ---------------------------------------------------------------- Júpiter: fase joviana y Europa
class EscenaJoviana extends Escena {
  constructor(visor, jv, previa) {
    super(visor);
    const s = (this.s = 1 / RJ);                        // 1 unidad = 1 radio de Júpiter
    visor.orientarCielo('jupiter');
    this.datos = jv;
    if (jv) {
      this.t = Float64Array.from(jv.t);
      this.scP = Float64Array.from(jv.sc);
      this.euP = Float64Array.from(jv.europa);
      this.mjd0 = jv.t_inicio; this.mjdJOI = jv.t_joi; this.mjdFin = jv.t_fin;
    } else {
      this.mjd0 = previa.t_inicio; this.mjdJOI = previa.t_joi; this.mjdFin = previa.t_fin;
    }
    this.duracion = (this.mjdFin - this.mjd0) * 86400;

    const geoJ = new THREE.SphereGeometry(1, 96, 64); geoJ.rotateX(Math.PI / 2);
    this.jup = new THREE.Mesh(geoJ, new THREE.MeshStandardMaterial({ map: texturaJupiter(), roughness: 1 }));
    this.jup.scale.set(1, 1, 0.935);                   // achatamiento de Júpiter
    const brillo = this.marcador('--jupiter', 0.02);
    brillo.renderOrder = -1;
    this.jup.add(this.etiqueta('Júpiter', '--jupiter', '', 'izq'));
    const sol = jv?.sol_dir ?? [1, 0, 0];
    this.grupo.add(this.jup, brillo, new THREE.Mesh(new THREE.SphereGeometry(1.03, 64, 48), materialAtmosfera('#ffd9a0', 0.5, new THREE.Vector3(...sol))));
    this.luz = new THREE.DirectionalLight(0xffffff, 2.6);
    this.luz.position.set(sol[0] * 100, sol[1] * 100, sol[2] * 100);
    this.grupo.add(this.luz);

    // Órbitas de referencia: Europa (de GMAT si existe) y las otras galileanas
    if (jv?.orbita_europa?.length) this.grupo.add(visor.linea(Array.from(jv.orbita_europa, (x) => x * s), { color: '--europa', ancho: 1.6, opacidad: 0.75 }));
    else this.grupo.add(this.anillo(A_EUR * s, '--europa', 0.75, 1.6));
    this.etiquetasLunas = [];
    for (const [nombre, r] of LUNAS) {
      this.grupo.add(this.anillo(r * s, '--ink-3', 0.28));
      const e = this.etiqueta(nombre, null, 'suave');
      e.position.set(r * s * Math.cos(-2.2), r * s * Math.sin(-2.2), 0);
      this.etiquetasLunas.push(e);
      this.grupo.add(e);
    }

    const geoE = new THREE.SphereGeometry(0.16, 48, 32); geoE.rotateX(Math.PI / 2);
    this.europa = new THREE.Mesh(geoE, new THREE.MeshStandardMaterial({ map: texturaEuropa(), roughness: 1 }));
    const brilloE = this.marcador('--europa', 0.018);
    this.europa.add(brilloE, this.etiqueta('Europa', '--europa', '', 'abajo'));
    this.grupo.add(this.europa);

    let rmax = 30;
    if (jv) {
      this.camino = this.ruta(Array.from(this.scP, (x) => x * s), '--sonda');
      this.sonda = this.marcador('--sonda', 0.034);
      this.sonda.add(this.etiqueta('Sonda', '--sonda', '', 'arriba'));
      this.grupo.add(this.sonda);
      const radios = [];
      for (let i = 0; i < this.scP.length; i += 3) radios.push(norma(this.scP[i], this.scP[i + 1], this.scP[i + 2]) * s);
      radios.sort((a, b) => a - b);
      rmax = Math.max(rmax, radios[Math.floor(radios.length * 0.93)] ?? 30);
      // Marcas de contacto (aparecen al alcanzarlas)
      this.contactos = (jv.contactos || []).map((c) => {
        const p = [0, 0, 0];
        interp3(this.t, this.scP, c.mjd, p);
        const m = this.marcador(c.tipo === 'real' ? '--sonda' : '--europa', 0.022);
        m.position.set(p[0] * s, p[1] * s, p[2] * s);
        const e = this.etiqueta(`Contacto ${c.k}`, null, 'contacto', 'arriba');
        m.add(e);
        m.visible = false;
        this.grupo.add(m);
        return { ...c, marca: m, etiqueta: e };
      });
    } else {
      this.contactos = [];
    }
    this.grupo.add(this.anillo(rmax * 0.5, '--ink-3', 0.1), this.anillo(rmax, '--ink-3', 0.1));
    this.radioEscena = rmax * 1.05;
    if (jv) {   // encuadre centrado en la caja que ocupa la campaña (las apojoves no son simétricas)
      const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
      for (let i = 0; i < this.scP.length; i += 3) {
        const r = norma(this.scP[i], this.scP[i + 1], this.scP[i + 2]) * s;
        if (r > rmax * 1.25) continue;
        for (let c = 0; c < 3; c++) { min[c] = Math.min(min[c], this.scP[i + c] * s); max[c] = Math.max(max[c], this.scP[i + c] * s); }
      }
      for (let c = 0; c < 2; c++) { min[c] = Math.min(min[c], -A_EUR * s); max[c] = Math.max(max[c], A_EUR * s); }
      this.centroEscena = new THREE.Vector3((min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2);
      this.radioEscena = 0.5 * norma(max[0] - min[0], max[1] - min[1], max[2] - min[2]) * 0.92;
    }
    const man = jv?.maniobras ?? [];
    this.eventos = [
      ...man.filter((m) => m.tipo === 'propulsiva').map((m) => ({ t: (m.mjd - this.mjd0) * 86400, nombre: m.nombre, tipo: 'propulsiva' })),
      ...(jv?.contactos ?? previa?.contactos ?? []).map((c) => ({ t: (c.mjd - this.mjd0) * 86400, nombre: `Contacto ${c.k} con Europa`, tipo: 'contacto' })),
    ];
  }
  update(t) {
    const mjd = this.mjd0 + t / 86400, s = this.s, p = this._p;
    this.mjd = mjd;
    this.jup.rotation.z = (t / 86400 / 0.41354) * Math.PI * 2 * 0.01;
    if (this.datos) {
      interp3(this.t, this.euP, mjd, p); this.europa.position.set(p[0] * s, p[1] * s, p[2] * s);
      const e = [...p];
      const f = interp3(this.t, this.scP, mjd, p);
      this.sonda.position.set(p[0] * s, p[1] * s, p[2] * s);
      this.camino.hecho.geometry.instanceCount = Math.min(this.camino.n, Math.floor(f) + 1);
      this.rJ = norma(...p);
      this.rE = norma(p[0] - e[0], p[1] - e[1], p[2] - e[2]);
      this.alcanzados = 0;
      for (const c of this.contactos) { c.marca.visible = c.mjd <= mjd + 1e-6; if (c.marca.visible) this.alcanzados++; }
      this.contactos.forEach((c, i) => { c.etiqueta.visible = i === this.alcanzados - 1; });
    } else {
      const ang = 2 * Math.PI * (mjd - this.mjd0) / P_EUR_D;
      this.europa.position.set(A_EUR * s * Math.cos(ang), A_EUR * s * Math.sin(ang), 0);
    }
    this.europa.rotation.z = (2 * Math.PI * (mjd - this.mjd0)) / P_EUR_D;
    const cerca = this.v.camara.position.distanceTo(this.v.controles.target) < 140;
    this.etiquetasLunas.forEach((e) => { e.visible = cerca; });
  }
  hud(t) {
    const mjd = this.mjd0 + t / 86400;
    const antesJOI = mjd < this.mjdJOI;
    const n = this.contactos.length;
    const datos = [];
    if (this.datos) {
      datos.push(['Distancia a Júpiter', `${fmt(this.rJ / RJ, 2)} RJ`]);
      datos.push(['Distancia a Europa', this.rE < 1e5 ? `${fmt(this.rE, 0)} km` : `${fmt(this.rE / RJ, 1)} RJ`]);
    }
    return {
      fecha: fmtFecha(mjd),
      met: `JOI ${antesJOI ? '−' : '+'} ${fmtDur(Math.abs(mjd - this.mjdJOI) * 86400)}`,
      fase: antesJOI ? 'Llegada y sobrevuelo real de Europa' : n ? `Campaña joviana: ${this.alcanzados ?? 0} de ${n} contactos` : 'Campaña joviana',
      datos,
    };
  }
  leyenda() {
    const l = [];
    if (this.datos) l.push({ c: '--sonda', t: 'Sonda (GMAT)' }, { c: '--europa', t: 'Contacto con Europa', punto: true });
    l.push({ c: '--europa', t: 'Órbita de Europa' }, { c: '--ink-3', t: 'Ío, Ganímedes y Calisto' });
    return l;
  }
}

// ============================================================================ Gráficas (canvas 2D)
function prepararLienzo(canvas, alto) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = Math.max(10, canvas.parentElement.clientWidth);
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(alto * dpr);
  canvas.style.height = `${alto}px`;
  const g = canvas.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  g.font = `11px ${cssVar('--fuente')}`;
  return { g, w, h: alto };
}
function hexARgb(hex) {
  const h = hex.replace('#', '');
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}
function rampa(paradas, f) {
  f = Math.min(1, Math.max(0, f));
  const x = f * (paradas.length - 1), i = Math.min(paradas.length - 2, Math.floor(x)), k = x - i;
  const a = hexARgb(paradas[i]), b = hexARgb(paradas[i + 1]);
  return [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k];
}
// Rampa secuencial de un solo tono (ocre de Júpiter). El mínimo de Δv es lo más intenso en ambos temas.
const RAMPA_PORKCHOP = {
  noche: ['#ffe2a4', '#f6c160', '#e39a3c', '#c27b2c', '#985e25', '#6e451e', '#4a3119', '#2c2116'],
  dia: ['#5b2c0a', '#7e3f10', '#a15719', '#c0752a', '#d6954b', '#e6b47a', '#f2d3aa', '#faeedd'],
};

function tooltip(cont) {
  const t = el('div', { class: 'tip', hidden: true });
  cont.append(t);
  return {
    mostrar(x, y, filas) {
      t.replaceChildren(...filas);
      t.hidden = false;
      const w = cont.clientWidth, tw = t.offsetWidth, th = t.offsetHeight;
      t.style.left = `${Math.min(Math.max(4, x + 14), w - tw - 4)}px`;
      t.style.top = `${Math.max(4, y - th - 10)}px`;
    },
    ocultar() { t.hidden = true; },
  };
}

class GraficaPorkchop {
  constructor(cont, datos) {
    this.cont = cont; this.d = datos;
    this.base = el('canvas', { role: 'img', 'aria-label': 'Porkchop de v infinito de salida más JOI' });
    this.capa = el('canvas', { style: 'position:absolute;left:0;top:0;pointer-events:none' });
    this.envoltura = el('div', { class: 'grafica' }, this.base, this.capa);
    this.escalaEl = el('div', { class: 'escala' });
    this.leyendaEl = el('div', { class: 'leyenda-grafica' });
    cont.append(this.envoltura, this.escalaEl, this.leyendaEl);
    this.tip = tooltip(this.envoltura);
    this.m = { l: 72, r: 36, t: 10, b: 36 };
    this.base.addEventListener('pointermove', (e) => this.hover(e));
    this.base.addEventListener('pointerleave', () => { this.tip.ocultar(); this.dibujarCapa(null); });
    const t0 = datos.t0, tA = datos.tA;
    let vmin = Infinity, vmaxDatos = -Infinity;
    for (const fila of datos.total) for (const v of fila) if (v != null) { vmin = Math.min(vmin, v); vmaxDatos = Math.max(vmaxDatos, v); }
    this.vmin = Math.floor(vmin * 10) / 10;
    this.vmax = Math.min(this.vmin + 3.5, vmaxDatos);
    this.paso = 0.25;
    this.x0 = t0[0]; this.x1 = t0[t0.length - 1]; this.y0 = tA[0]; this.y1 = tA[tA.length - 1];
    this.dibujar();
  }
  px(t) { return this.m.l + ((t - this.x0) / (this.x1 - this.x0)) * this.pw; }
  py(t) { return this.m.t + (1 - (t - this.y0) / (this.y1 - this.y0)) * this.ph; }
  valor(fi, fj) {
    const T = this.d.total, n0 = T.length, nA = T[0].length;
    const i = Math.min(n0 - 2, Math.max(0, Math.floor(fi))), j = Math.min(nA - 2, Math.max(0, Math.floor(fj)));
    const a = T[i][j], b = T[i + 1][j], c = T[i][j + 1], d = T[i + 1][j + 1];
    if (a == null || b == null || c == null || d == null) return null;
    const u = fi - i, v = fj - j;
    return a * (1 - u) * (1 - v) + b * u * (1 - v) + c * (1 - u) * v + d * u * v;
  }
  dibujar() {
    const { g, w, h } = prepararLienzo(this.base, 320);
    prepararLienzo(this.capa, 320);
    this.w = w; this.h = h;
    this.pw = w - this.m.l - this.m.r; this.ph = h - this.m.t - this.m.b;
    const paradas = RAMPA_PORKCHOP[tema()];
    const T = this.d.total, n0 = T.length, nA = T[0].length;
    // Relleno por bandas de 0,25 km/s (contornos rellenos)
    const W = Math.max(2, Math.round(this.pw)), H = Math.max(2, Math.round(this.ph));
    const off = lienzo(W, H), og = off.getContext('2d'), img = og.createImageData(W, H);
    const nb = Math.ceil((this.vmax - this.vmin) / this.paso);
    const colores = Array.from({ length: nb }, (_, b) => rampa(paradas, (b + 0.5) / nb));
    for (let y = 0; y < H; y++) {
      const fj = (1 - (y + 0.5) / H) * (nA - 1);
      for (let x = 0; x < W; x++) {
        const v = this.valor(((x + 0.5) / W) * (n0 - 1), fj);
        if (v == null || v > this.vmax) continue;
        const b = Math.min(nb - 1, Math.floor((v - this.vmin) / this.paso));
        const [r, gg, bb] = colores[b];
        const k = 4 * (y * W + x);
        img.data[k] = r; img.data[k + 1] = gg; img.data[k + 2] = bb; img.data[k + 3] = 255;
      }
    }
    og.putImageData(img, 0, 0);
    g.clearRect(0, 0, w, h);
    g.fillStyle = cssVar('--surface-2');
    g.fillRect(this.m.l, this.m.t, this.pw, this.ph);
    g.drawImage(off, this.m.l, this.m.t, this.pw, this.ph);
    // Isolíneas (marching squares) y etiquetas de algunos niveles
    const segs = this.isolineas();
    g.lineWidth = 1;
    for (const [nivel, lista] of segs) {
      const entero = Math.abs(nivel - Math.round(nivel)) < 1e-6;
      g.strokeStyle = tema() === 'noche' ? `rgba(255,255,255,${entero ? 0.5 : 0.18})` : `rgba(20,24,32,${entero ? 0.55 : 0.2})`;
      g.beginPath();
      for (const [a, b] of lista) { g.moveTo(...a); g.lineTo(...b); }
      g.stroke();
    }
    this.etiquetarNiveles(g, segs);
    // Líneas de TOF constante (referencias)
    const ink2 = cssVar('--ink-2'), ink3 = cssVar('--ink-3');
    g.save();
    g.beginPath(); g.rect(this.m.l, this.m.t, this.pw, this.ph); g.clip();
    g.setLineDash([6, 4]); g.lineWidth = 1.2; g.strokeStyle = ink3;
    for (const tof of this.d.tof_lineas || []) {
      g.beginPath(); g.moveTo(this.px(this.x0), this.py(this.x0 + tof)); g.lineTo(this.px(this.x1), this.py(this.x1 + tof)); g.stroke();
    }
    g.restore();
    g.fillStyle = ink2; g.textAlign = 'left'; g.textBaseline = 'middle';
    for (const tof of this.d.tof_lineas || []) {
      const y = this.py(this.x1 + tof);
      if (y > this.m.t + 4 && y < this.m.t + this.ph - 4) g.fillText(`${tof} d`, this.m.l + this.pw + 4, y);
    }
    // Ejes
    g.strokeStyle = cssVar('--line-strong'); g.lineWidth = 1; g.setLineDash([]);
    g.strokeRect(this.m.l + 0.5, this.m.t + 0.5, this.pw - 1, this.ph - 1);
    g.fillStyle = ink2; g.textAlign = 'center'; g.textBaseline = 'top';
    for (let t = Math.ceil(this.x0); t <= this.x1; t += 14) g.fillText(fmtFechaCorta(t), this.px(t), this.m.t + this.ph + 6);
    g.textAlign = 'right'; g.textBaseline = 'middle';
    const fy0 = mjdAFecha(this.y0);
    for (let mes = 0; mes <= 14; mes += 2) {
      const mjd = fechaAMjd(new Date(Date.UTC(fy0.getUTCFullYear(), fy0.getUTCMonth() + mes, 1)));
      if (mjd < this.y0 - 0.01 || mjd > this.y1 + 0.01) continue;
      g.fillText(fmtFechaCorta(mjd), this.m.l - 6, this.py(mjd));
    }
    g.save(); g.translate(2, this.m.t + this.ph / 2); g.rotate(-Math.PI / 2); g.textAlign = 'center'; g.textBaseline = 'top';
    g.fillText('Llegada a Júpiter', 0, 0); g.restore();
    g.textAlign = 'center'; g.textBaseline = 'bottom';
    g.fillText('Salida de la Tierra', this.m.l + this.pw / 2, h - 0);
    // Marcadores
    const mn = this.d.minimo;
    this.marca(g, this.px(mn.t0), this.py(mn.tA));
    // Escala y leyenda
    const grad = paradas.map((c, i) => `${c} ${((i / (paradas.length - 1)) * 100).toFixed(0)}%`).join(',');
    this.escalaEl.replaceChildren(
      el('span', { text: `${fmt(this.vmin, 1)} km/s` }),
      el('span', { class: 'rampa', style: `background:linear-gradient(90deg,${grad})` }),
      el('span', { text: `${fmt(this.vmax, 1)} km/s` }),
    );
    this.leyendaEl.replaceChildren(
      el('span', {}, el('i', { class: 'sim-marca rombo' }), `Mínimo: ${fmt(mn.total, 3)} km/s`),
      el('span', {}, el('i', { class: 'sim-marca raya' }), 'TOF constante'),
    );
  }
  marca(g, x, y) {
    g.save();
    g.lineWidth = 2;
    g.translate(x, y); g.rotate(Math.PI / 4);
    g.fillStyle = cssVar('--ink'); g.strokeStyle = cssVar('--surface');
    g.fillRect(-5.5, -5.5, 11, 11); g.strokeRect(-5.5, -5.5, 11, 11);
    g.restore();
  }
  isolineas() {
    const T = this.d.total, n0 = T.length, nA = T[0].length, res = [];
    const X = (fi) => this.m.l + (fi / (n0 - 1)) * this.pw, Y = (fj) => this.m.t + (1 - fj / (nA - 1)) * this.ph;
    for (let nivel = this.vmin + this.paso; nivel < this.vmax - 1e-9; nivel += this.paso) {
      const lista = [];
      for (let i = 0; i < n0 - 1; i++) {
        for (let j = 0; j < nA - 1; j++) {
          const v = [T[i][j], T[i + 1][j], T[i + 1][j + 1], T[i][j + 1]];
          if (v.some((x) => x == null) || Math.max(...v) > this.vmax + 1.5) continue;
          const c = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]];
          const pts = [];
          for (let k = 0; k < 4; k++) {
            const a = v[k], b = v[(k + 1) % 4];
            if ((a < nivel) !== (b < nivel)) {
              const f = (nivel - a) / (b - a), ca = c[k], cb = c[(k + 1) % 4];
              pts.push([X(ca[0] + f * (cb[0] - ca[0])), Y(ca[1] + f * (cb[1] - ca[1]))]);
            }
          }
          if (pts.length === 2) lista.push([pts[0], pts[1]]);
          else if (pts.length === 4) lista.push([pts[0], pts[1]], [pts[2], pts[3]]);
        }
      }
      res.push([nivel, lista]);
    }
    return res;
  }
  etiquetarNiveles(g, segs) {
    const mn = this.d.minimo, ox = this.px(mn.t0), oy = this.py(mn.tA);
    const dirs = [[-0.42, 0.91], [0.42, -0.91], [-0.91, -0.42]];   // a lo largo del valle y, si no cabe, en perpendicular
    const margen = 14, puestos = [];
    const dentro = (x, y) => x > this.m.l + margen && x < this.m.l + this.pw - margen && y > this.m.t + margen && y < this.m.t + this.ph - margen;
    g.font = `10px ${cssVar('--fuente')}`;
    for (const [nivel, lista] of segs) {
      if (Math.abs(nivel * 2 - Math.round(nivel * 2)) > 1e-6 || nivel > this.vmin + 2.6) continue;   // cada 0,5 km/s
      let mejor = null;
      for (const dir of dirs) {
        let dmin = 24;
        for (const [a, b] of lista) {
          const cx = (a[0] + b[0]) / 2, cy = (a[1] + b[1]) / 2;
          if (!dentro(cx, cy) || puestos.some(([px, py]) => Math.hypot(px - cx, py - cy) < 30)) continue;
          const mx = cx - ox, my = cy - oy, proy = mx * dir[0] + my * dir[1];
          if (proy <= 0) continue;
          const perp = Math.abs(mx * dir[1] - my * dir[0]);
          if (perp < dmin) { dmin = perp; mejor = [a, b]; }
        }
        if (mejor) break;
      }
      if (!mejor) continue;
      const [a, b] = mejor;
      let ang = Math.atan2(b[1] - a[1], b[0] - a[0]);
      if (ang > Math.PI / 2) ang -= Math.PI;
      if (ang < -Math.PI / 2) ang += Math.PI;
      const txt = fmt(nivel, 1), cx = (a[0] + b[0]) / 2, cy = (a[1] + b[1]) / 2;
      puestos.push([cx, cy]);
      g.save(); g.translate(cx, cy); g.rotate(ang);
      const tw = g.measureText(txt).width;
      g.fillStyle = cssVar('--surface'); g.globalAlpha = 0.85; g.fillRect(-tw / 2 - 3, -7, tw + 6, 14);
      g.globalAlpha = 1; g.fillStyle = cssVar('--ink'); g.textAlign = 'center'; g.textBaseline = 'middle';
      g.fillText(txt, 0, 0.5); g.restore();
    }
  }
  hover(e) {
    const r = this.base.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    const T = this.d.total, n0 = T.length, nA = T[0].length;
    const fi = ((x - this.m.l) / this.pw) * (n0 - 1), fj = (1 - (y - this.m.t) / this.ph) * (nA - 1);
    const i = Math.round(fi), j = Math.round(fj);
    if (i < 0 || j < 0 || i >= n0 || j >= nA || T[i][j] == null) { this.tip.ocultar(); this.dibujarCapa(null); return; }
    const d = this.d, t0 = d.t0[i], tA = d.tA[j];
    this.tip.mostrar(x, y, [
      el('b', { text: `${fmt(T[i][j], 3)} km/s` }), el('span', { class: 'tl', text: 'v∞ salida + JOI' }),
      el('span', { text: `Salida ${fmtFecha(t0, false)}` }), el('span', { text: `Llegada ${fmtFecha(tA, false)}` }),
      el('span', { text: `TOF ${fmt(tA - t0, 0)} d` }),
      el('span', { text: `v∞ salida ${fmt(d.vinf_s[i][j], 3)} km/s` }), el('span', { text: `JOI ${fmt(d.joi[i][j], 3)} km/s` }),
    ]);
    this.dibujarCapa([this.px(t0), this.py(tA)]);
  }
  dibujarCapa(p) {
    const g = this.capa.getContext('2d');
    g.clearRect(0, 0, this.w, this.h);
    if (!p) return;
    g.strokeStyle = cssVar('--ink'); g.lineWidth = 1.5;
    g.strokeRect(p[0] - 5, p[1] - 5, 10, 10);
  }
}

class GraficaDistancias {
  constructor(cont, jv) {
    this.cont = cont; this.jv = jv;
    this.base = el('canvas', { role: 'img', 'aria-label': 'Distancia de la sonda a Júpiter frente al tiempo' });
    this.capa = el('canvas', { style: 'position:absolute;left:0;top:0;pointer-events:none' });
    this.envoltura = el('div', { class: 'grafica' }, this.base, this.capa);
    this.leyendaEl = el('div', { class: 'leyenda-grafica' });
    cont.append(this.envoltura, this.leyendaEl);
    this.tip = tooltip(this.envoltura);
    this.m = { l: 54, r: 12, t: 12, b: 26 };
    this.base.addEventListener('pointermove', (e) => this.hover(e));
    this.base.addEventListener('pointerleave', () => { this.tip.ocultar(); this.hoverX = null; this.dibujarCapa(); });
    this.cursorMjd = null;
    this.dibujar();
  }
  serie() {
    const s = this.jv.serie_rj;
    return { t: s.t, y: s.r_km.map((x) => x / RJ) };
  }
  ty(v) { return this.m.t + (1 - v / this.ymax) * this.ph; }
  tx(t) { return this.m.l + ((t - this.x0) / (this.x1 - this.x0)) * this.pw; }
  dibujar() {
    const { g, w, h } = prepararLienzo(this.base, 230);
    prepararLienzo(this.capa, 230);
    this.w = w; this.h = h; this.pw = w - this.m.l - this.m.r; this.ph = h - this.m.t - this.m.b;
    const { t, y } = this.serie();
    this.x0 = this.jv.t_inicio; this.x1 = this.jv.t_fin;
    const ink2 = cssVar('--ink-2'), linea = cssVar('--line'), sonda = cssVar('--sonda');
    g.clearRect(0, 0, w, h);
    g.font = `11px ${cssVar('--fuente')}`;
    const ticks = [];
    const max = Math.max(...y), pasoY = max > 120 ? 50 : max > 50 ? 20 : 10;
    this.ymax = Math.ceil((max * 1.04) / pasoY) * pasoY;
    for (let v = 0; v <= this.ymax + 1e-9; v += pasoY) ticks.push([v, `${v}`]);
    g.textAlign = 'right'; g.textBaseline = 'middle'; g.lineWidth = 1;
    for (const [v, txt] of ticks) {
      const yy = Math.round(this.ty(v)) + 0.5;
      g.strokeStyle = linea; g.beginPath(); g.moveTo(this.m.l, yy); g.lineTo(this.m.l + this.pw, yy); g.stroke();
      g.fillStyle = ink2; g.fillText(txt, this.m.l - 6, yy);
    }
    g.save(); g.translate(2, this.m.t + this.ph / 2); g.rotate(-Math.PI / 2); g.textAlign = 'center'; g.textBaseline = 'top';
    g.fillText('RMAG [RJ]', 0, 0); g.restore();
    // Eje temporal: meses
    g.textAlign = 'center'; g.textBaseline = 'top';
    const f0 = mjdAFecha(this.x0);
    const paso = (this.x1 - this.x0) > 200 ? 2 : 1;
    for (let k = 1; k < 30; k += paso) {
      const mjd = fechaAMjd(new Date(Date.UTC(f0.getUTCFullYear(), f0.getUTCMonth() + k, 1)));
      if (mjd > this.x1) break;
      const xx = Math.round(this.tx(mjd)) + 0.5;
      g.strokeStyle = linea; g.beginPath(); g.moveTo(xx, this.m.t); g.lineTo(xx, this.m.t + this.ph); g.stroke();
      g.fillStyle = ink2; g.fillText(fmtMes(mjd), xx, this.m.t + this.ph + 6);
    }
    g.strokeStyle = cssVar('--line-strong');
    g.beginPath(); g.moveTo(this.m.l, this.m.t + this.ph + 0.5); g.lineTo(this.m.l + this.pw, this.m.t + this.ph + 0.5); g.stroke();
    // Línea de referencia
    const ref = [A_EUR / RJ, `Órbita de Europa, ${fmt(A_EUR / RJ, 1)} RJ`];
    const yr = this.ty(ref[0]);
    g.save(); g.setLineDash([6, 4]); g.strokeStyle = ink2; g.lineWidth = 1.5;
    g.beginPath(); g.moveTo(this.m.l, yr); g.lineTo(this.m.l + this.pw, yr); g.stroke(); g.restore();
    this.ref = { y: yr, texto: ref[1] };
    // Serie
    g.save(); g.beginPath(); g.rect(this.m.l, this.m.t - 2, this.pw, this.ph + 4); g.clip();
    g.strokeStyle = sonda; g.lineWidth = 2; g.lineJoin = 'round'; g.lineCap = 'round';
    g.beginPath();
    for (let i = 0; i < t.length; i++) { const xx = this.tx(t[i]), yy = this.ty(y[i]); if (i) g.lineTo(xx, yy); else g.moveTo(xx, yy); }
    g.stroke(); g.restore();
    g.font = `11px ${cssVar('--fuente')}`;
    const tw = g.measureText(this.ref.texto).width;
    g.fillStyle = cssVar('--surface'); g.globalAlpha = 0.85;
    g.fillRect(this.m.l + this.pw - tw - 8, this.ref.y - 17, tw + 6, 14);
    g.globalAlpha = 1; g.fillStyle = ink2; g.textAlign = 'right'; g.textBaseline = 'bottom';
    g.fillText(this.ref.texto, this.m.l + this.pw - 4, this.ref.y - 4);
    // Contactos
    this.puntos = (this.jv.contactos || []).map((c) => {
      const v = interp1(t, y, c.mjd);
      return { c, x: this.tx(c.mjd), y: this.ty(v), v };
    });
    for (const p of this.puntos) {
      g.fillStyle = cssVar(p.c.tipo === 'real' ? '--sonda' : '--europa');
      g.strokeStyle = cssVar('--surface'); g.lineWidth = 2;
      g.beginPath(); g.arc(p.x, p.y, 4.5, 0, 2 * Math.PI); g.fill(); g.stroke();
    }
    this.leyendaEl.replaceChildren(
      el('span', {}, el('i', { class: 'sim-marca', style: 'background:var(--sonda);height:2px;width:16px' }), 'Distancia de la sonda a Júpiter'),
      el('span', {}, el('i', { class: 'sim-marca punto' }), 'Contacto con Europa'),
      el('span', {}, el('i', { class: 'sim-marca raya' }), 'Radio orbital de Europa'),
    );
    this.dibujarCapa();
  }
  cursor(mjd) { this.cursorMjd = mjd; this.dibujarCapa(); }
  dibujarCapa() {
    const g = this.capa.getContext('2d');
    g.clearRect(0, 0, this.w, this.h);
    if (this.cursorMjd != null) {
      const x = this.tx(this.cursorMjd);
      if (x >= this.m.l && x <= this.m.l + this.pw) {
        g.strokeStyle = cssVar('--ink'); g.globalAlpha = 0.55; g.lineWidth = 1;
        g.beginPath(); g.moveTo(x + 0.5, this.m.t); g.lineTo(x + 0.5, this.m.t + this.ph); g.stroke();
        g.globalAlpha = 1;
      }
    }
    if (this.hoverX != null) {
      g.strokeStyle = cssVar('--ink-2'); g.lineWidth = 1;
      g.beginPath(); g.moveTo(this.hoverX + 0.5, this.m.t); g.lineTo(this.hoverX + 0.5, this.m.t + this.ph); g.stroke();
      if (this.hoverY != null) {
        g.fillStyle = cssVar('--sonda'); g.strokeStyle = cssVar('--surface'); g.lineWidth = 2;
        g.beginPath(); g.arc(this.hoverX, this.hoverY, 4, 0, 2 * Math.PI); g.fill(); g.stroke();
      }
    }
  }
  hover(e) {
    const r = this.base.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    if (x < this.m.l || x > this.m.l + this.pw) { this.tip.ocultar(); this.hoverX = null; this.dibujarCapa(); return; }
    const near = (this.puntos || []).find((p) => Math.hypot(p.x - x, p.y - y) < 12);
    const { t, y: ys } = this.serie();
    const mjd = this.x0 + ((x - this.m.l) / this.pw) * (this.x1 - this.x0);
    const i0 = indice(t, mjd), i = (i0 + 1 < t.length && Math.abs(t[i0 + 1] - mjd) < Math.abs(mjd - t[i0])) ? i0 + 1 : i0;
    const valor = near ? near.v : ys[i], tm = near ? near.c.mjd : t[i];
    this.hoverX = this.tx(tm); this.hoverY = this.ty(valor);
    const filas = [el('b', { text: `${fmt(valor, 2)} RJ` }), el('span', { class: 'tl', text: 'Distancia a Júpiter' }), el('span', { text: fmtFecha(tm) })];
    if (near) filas.push(el('span', { text: `Contacto ${near.c.k} (${near.c.tipo === 'real' ? 'sobrevuelo real' : 'sobrevuelo simulado'})` }));
    this.tip.mostrar(x, y, filas);
    this.dibujarCapa();
  }
}

let _imgMapa = null;
function imagenMapa(cb) {
  if (_imgMapa?.complete) return _imgMapa;
  if (!_imgMapa) { _imgMapa = new Image(); _imgMapa.src = 'assets/tierra_ne2.jpg'; }
  _imgMapa.addEventListener('load', cb, { once: true });
  return null;
}

class GraficaTraza {
  constructor(cont, vista) {
    this.cont = cont; this.v = vista;
    this.base = el('canvas', { role: 'img', 'aria-label': 'Traza de la órbita sobre la Tierra' });
    this.capa = el('canvas', { style: 'position:absolute;left:0;top:0;pointer-events:none' });
    this.envoltura = el('div', { class: 'grafica' }, this.base, this.capa);
    this.leyendaEl = el('div', { class: 'leyenda-grafica' },
      el('span', {}, el('i', { class: 'sim-marca', style: 'background:var(--sonda);height:2px;width:16px' }), 'Traza recorrida'),
      el('span', {}, el('i', { class: 'sim-marca', style: 'background:rgba(0,0,0,.45);border-radius:2px' }), 'Noche en el instante actual'));
    cont.append(this.envoltura, this.leyendaEl);
    this.tip = tooltip(this.envoltura);
    // Latitud y longitud: de GMAT; si faltan, a partir de la posición inercial y el GMST
    const n = vista.t.length;
    this.t = vista.t;
    if (vista.lat && vista.lon) { this.lat = vista.lat; this.lon = vista.lon; }
    else {
      this.lat = []; this.lon = [];
      for (let i = 0; i < n; i++) {
        const x = vista.r[3 * i], y = vista.r[3 * i + 1], z = vista.r[3 * i + 2], r = norma(x, y, z);
        this.lat.push(Math.asin(z / r) * 180 / Math.PI);
        this.lon.push(((((Math.atan2(y, x) - gmst(vista.mjd0 + vista.t[i] / 86400)) * 180) / Math.PI + 540) % 360) - 180);
      }
    }
    this.base.addEventListener('pointermove', (e) => this.hover(e));
    this.base.addEventListener('pointerleave', () => this.tip.ocultar());
    this.tCursor = 0;
    this.dibujar();
  }
  xy(lat, lon) { return [this.ox + ((lon + 180) / 360) * this.mw, this.oy + ((90 - lat) / 180) * this.mh]; }
  dibujar() {
    const ancho = Math.max(10, this.envoltura.clientWidth || this.cont.clientWidth);
    const alto = Math.round(ancho / 2);
    const { g, w, h } = prepararLienzo(this.base, alto);
    prepararLienzo(this.capa, alto);
    this.w = w; this.h = h; this.ox = 0; this.oy = 0; this.mw = w; this.mh = h;
    const img = imagenMapa(() => this.dibujar());
    g.clearRect(0, 0, w, h);
    if (img) {
      g.drawImage(img, 0, 0, w, h);
      g.fillStyle = tema() === 'noche' ? 'rgba(4,8,18,0.28)' : 'rgba(255,255,255,0.12)';
      g.fillRect(0, 0, w, h);
    } else { g.fillStyle = cssVar('--surface-2'); g.fillRect(0, 0, w, h); }
    g.strokeStyle = 'rgba(255,255,255,0.22)'; g.lineWidth = 1;
    for (let lon = -150; lon <= 150; lon += 30) { const [x] = this.xy(0, lon); g.beginPath(); g.moveTo(Math.round(x) + 0.5, 0); g.lineTo(Math.round(x) + 0.5, h); g.stroke(); }
    for (let lat = -60; lat <= 60; lat += 30) { const [, y] = this.xy(lat, 0); g.beginPath(); g.moveTo(0, Math.round(y) + 0.5); g.lineTo(w, Math.round(y) + 0.5); g.stroke(); }
    g.fillStyle = 'rgba(255,255,255,0.8)'; g.font = `10px ${cssVar('--fuente')}`; g.textBaseline = 'bottom';
    for (const lat of [-60, -30, 0, 30, 60]) { const [, y] = this.xy(lat, 0); g.fillText(`${lat}°`, 3, y - 2); }
    this.trazo(g, this.lat.length - 1, 1.4, 0.45);
    this.dibujarCapa();
  }
  trazo(g, hasta, ancho, alfa) {
    g.save(); g.strokeStyle = cssVar('--sonda'); g.globalAlpha = alfa; g.lineWidth = ancho; g.lineJoin = 'round';
    g.beginPath();
    for (let i = 0; i <= hasta; i++) {
      const [x, y] = this.xy(this.lat[i], this.lon[i]);
      if (i === 0 || Math.abs(this.lon[i] - this.lon[i - 1]) > 180) g.moveTo(x, y); else g.lineTo(x, y);
    }
    g.stroke(); g.restore();
  }
  cursor(t) { this.tCursor = t; this.dibujarCapa(); }
  dibujarCapa() {
    const g = this.capa.getContext('2d');
    g.clearRect(0, 0, this.w, this.h);
    const mjd = this.v.mjd0 + this.tCursor / 86400;
    // Sombra nocturna (terminador) en el instante actual
    const sol = dirSol(mjd), dec = Math.asin(sol[2]), ra = Math.atan2(sol[1], sol[0]);
    const lonSub = ((((ra - gmst(mjd)) * 180) / Math.PI + 540) % 360) - 180;
    const NW = 180, NH = 90;
    if (!this._noche) this._noche = lienzo(NW, NH);
    const ng = this._noche.getContext('2d'), id = ng.createImageData(NW, NH);
    for (let j = 0; j < NH; j++) {
      const lat = (90 - ((j + 0.5) * 180) / NH) * Math.PI / 180;
      for (let i = 0; i < NW; i++) {
        const lon = (-180 + ((i + 0.5) * 360) / NW - lonSub) * Math.PI / 180;
        const cz = Math.sin(lat) * Math.sin(dec) + Math.cos(lat) * Math.cos(dec) * Math.cos(lon);
        const a = Math.min(1, Math.max(0, (0.06 - cz) / 0.16));
        id.data[4 * (j * NW + i) + 3] = a * 120;
      }
    }
    ng.putImageData(id, 0, 0);
    g.imageSmoothingEnabled = true;
    g.drawImage(this._noche, 0, 0, this.w, this.h);
    const i = Math.min(this.t.length - 1, indice(this.t, this.tCursor) + 1);
    this.trazo(g, i, 2.2, 1);
    const lat = interp1(this.t, this.lat, this.tCursor);
    let lon = this.lon[Math.max(0, i - 1)];
    const l1 = this.lon[i];
    if (Math.abs(l1 - lon) < 180) lon = interp1(this.t, this.lon, this.tCursor);
    const [x, y] = this.xy(lat, lon);
    g.fillStyle = cssVar('--sonda'); g.strokeStyle = '#ffffff'; g.lineWidth = 2;
    g.beginPath(); g.arc(x, y, 5, 0, 2 * Math.PI); g.fill(); g.stroke();
  }
  hover(e) {
    const r = this.base.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
    let mejor = -1, dmin = 14;
    for (let i = 0; i < this.lat.length; i++) {
      const [px, py] = this.xy(this.lat[i], this.lon[i]);
      const d = Math.hypot(px - x, py - y);
      if (d < dmin) { dmin = d; mejor = i; }
    }
    if (mejor < 0) { this.tip.ocultar(); return; }
    const alt = this.v.alt?.[mejor];
    this.tip.mostrar(x, y, [
      el('b', { text: `${fmt(this.lat[mejor], 2)}°, ${fmt(this.lon[mejor], 2)}°` }), el('span', { class: 'tl', text: 'Latitud, longitud' }),
      el('span', { text: fmtFecha(this.v.mjd0 + this.t[mejor] / 86400) }),
      alt != null ? el('span', { text: `Altitud ${fmt(alt, 0)} km` }) : null,
    ]);
  }
}

// ============================================================================ Panel de resultados
function seccion(titulo, nota, ...hijos) {
  return el('section', { class: 'seccion' },
    titulo ? el('div', { class: 'seccion-titulo' }, el('h2', { text: titulo }), nota ? el('span', { text: nota }) : null) : null,
    ...hijos);
}
function kpis(lista) {
  return el('dl', { class: 'kpis' }, lista.filter(Boolean).map(([dt, valor, unidad, ancho]) =>
    el('div', { class: `kpi${ancho ? ' ancho' : ''}` }, el('dt', { text: dt }), el('dd', {}, valor, unidad && valor !== '—' ? el('small', { text: unidad }) : null))));
}
function chipsResultado(res) {
  if (!res) return el('div', { class: 'etiquetas' }, el('span', { class: 'chip', text: 'Sin ejecutar en GMAT' }));
  return el('div', { class: 'etiquetas' },
    el('span', { class: 'chip' }, 'Propagador ', el('b', { text: res.propagador })),
    res.t_ejecucion != null ? el('span', { class: 'chip' }, 'GMAT ', el('b', { text: `${fmt(res.t_ejecucion, 2)} s` })) : null,
    res.profile ? el('span', { class: 'chip', text: res.profile }) : null,
    res.desde_cache && res.guardado ? el('span', { class: 'chip', text: `Guardado ${fmtFecha(fechaAMjd(new Date(res.guardado)))}` }) : null,
    res.aproximado ? el('span', { class: 'chip aviso', text: 'Efemérides aproximadas' }) : null);
}
function acciones(res, csv) {
  return el('div', { class: 'acciones' },
    res?.script_content ? el('button', { class: 'btn btn-fantasma', type: 'button', onclick: () => verScript(res) }, icono('i-script'), 'Ver script') : null,
    csv ? el('button', { class: 'btn btn-fantasma', type: 'button', onclick: csv }, icono('i-descargar'), 'Descargar datos (CSV)') : null);
}
/** Icono del sprite SVG (los <svg> se crean con su espacio de nombres para que <use> funcione). */
function icono(id) {
  const ns = 'http://www.w3.org/2000/svg';
  const s = document.createElementNS(ns, 'svg'), u = document.createElementNS(ns, 'use');
  u.setAttribute('href', `#${id}`); s.append(u);
  return s;
}

const UI = { graficas: [] };

function construirPanel() {
  const cuerpo = $('#panel-cuerpo');
  cuerpo.replaceChildren();
  UI.graficas = [];
  UI.contador = null; UI.tablaContactos = null;
  if (S.mision === 'custom') panelCustom(cuerpo);
  else if (S.modoJ === 'transferencia') panelTransferencia(cuerpo);
  else panelEuropa(cuerpo);
}

function panelCustom(cuerpo) {
  const res = S.datos.custom, v = res?.vista, k = v?.kpi;
  const p = S.params;
  const a = p.sma, e = p.ecc, rp = a * (1 - e), ra = a * (1 + e);
  const prev = { periodo: 2 * Math.PI * Math.sqrt(a ** 3 / MU_T), hp: rp - RT, ha: ra - RT, vp: Math.sqrt(MU_T * (2 / rp - 1 / a)), va: Math.sqrt(MU_T * (2 / ra - 1 / a)) };
  const usar = k && v.elementos && ['sma', 'ecc', 'inc', 'raan', 'aop', 'ta'].every((x) => Math.abs(v.elementos[x] - p[x]) < 1e-9);
  cuerpo.append(seccion(null, null, el('div', { class: 'cabecera-panel' },
    el('h2', { text: usar ? 'Órbita propagada en GMAT' : 'Previsión kepleriana' }),
    chipsResultado(usar ? res : null))));
  const lista = usar ? [
    ['Periodo', fmtDur(k.periodo_s)], ['Vueltas simuladas', fmt(k.vueltas, 2)],
    ['Altitud del perigeo', fmt(k.alt_perigeo_km, 0), 'km'], ['Altitud del apogeo', fmt(k.alt_apogeo_km, 0), 'km'],
    ['Velocidad en perigeo', fmt(k.v_perigeo, 3), 'km/s'], ['Velocidad en apogeo', fmt(k.v_apogeo, 3), 'km/s'],
    ['Deriva del nodo (ΔRAAN)', fmt(k.delta_raan_deg, 3), '°'], ['Oscilación de SMA', fmt(k.sma_max_km - k.sma_min_km, 2), 'km'],
    ['Pasos de integración', fmt(k.pasos, 0)], ['Duración', fmtDur(k.duracion_s)],
  ] : [
    ['Periodo', fmtDur(prev.periodo)], ['Vueltas en la duración', fmt(p.duration_sec / prev.periodo, 2)],
    ['Altitud del perigeo', fmt(prev.hp, 0), 'km'], ['Altitud del apogeo', fmt(prev.ha, 0), 'km'],
    ['Velocidad en perigeo', fmt(prev.vp, 3), 'km/s'], ['Velocidad en apogeo', fmt(prev.va, 3), 'km/s'],
  ];
  cuerpo.append(seccion(usar ? 'Indicadores de la órbita' : 'Indicadores (dos cuerpos)', usar ? null : 'antes de ejecutar', kpis(lista)));
  const sec = seccion('Traza sobre la Tierra', usar ? 'latitud y longitud de GMAT' : null);
  cuerpo.append(sec);
  if (usar) {
    const gr = new GraficaTraza(sec, v);
    UI.graficas.push(gr);
    UI.traza = gr;
  } else {
    UI.traza = null;
    sec.append(el('p', { class: 'texto-suave', text: 'La traza aparece al propagar la órbita en GMAT.' }));
  }
  cuerpo.append(seccion(null, null, acciones(usar ? res : null, usar ? () => csvCustom(res) : null)));
}

function panelTransferencia(cuerpo) {
  const res = S.datos.europa, tr = res?.transferencia ?? S.datos.previa?.transferencia, k = res?.transferencia?.kpi;
  cuerpo.append(seccion(null, null, el('div', { class: 'cabecera-panel' }, el('h2', { text: 'Transferencia Tierra–Júpiter' }), chipsResultado(res))));
  if (k?.dv_total) {
    const total = k.dv_total, a = (k.vinf_salida / total) * 100, b = 100 - a;
    cuerpo.append(seccion(null, null,
      el('div', { class: 'cifra-principal' },
        el('span', { class: 'texto-suave', text: 'Δv de la misión (v∞ de salida + JOI)' }),
        el('span', { class: 'valor' }, fmt(total, 3), el('small', { text: 'km/s' }))),
      el('div', { class: 'segmentos', role: 'img', 'aria-label': `v infinito de salida ${fmt(k.vinf_salida, 3)} km/s y JOI ${fmt(k.joi, 3)} km/s` },
        el('div', { class: 'segmento lanzador', style: `flex:${a}`, text: `${fmt(k.vinf_salida, 3)}` }),
        el('div', { class: 'segmento sonda', style: `flex:${b}`, text: b > 9 ? `${fmt(k.joi, 3)}` : '' })),
      el('div', { class: 'leyenda-seg' },
        el('span', { vars: { '--c': 'var(--ink-3)' } }, el('i'), 'v∞ de salida (lanzador)'),
        el('span', { vars: { '--c': 'var(--sonda)' } }, el('i'), 'JOI (inserción en Júpiter)'))));
  }
  const tof = tr ? (tr.t_llegada - tr.t_salida) : null;
  cuerpo.append(seccion('Datos de la transferencia', null, kpis([
    ['Salida (TJI)', tr ? fmtFecha(tr.t_salida, false) : '—'], ['Llegada (JOI)', tr ? fmtFecha(tr.t_llegada, false) : '—'],
    ['Tiempo de vuelo', fmt(tof, 1), 'd'], ['C3 de lanzamiento', fmt(k?.c3, 1), 'km²/s²'],
    ['v∞ de salida', fmt(k?.vinf_salida, 3), 'km/s'], ['v∞ de llegada', fmt(k?.vinf_llegada, 3), 'km/s'],
    ['Distancia máx. al Sol', fmt(k?.r_max_ua, 2), 'UA'], ['JOI del modelo porkchop', fmt(k?.joi_modelo, 3), 'km/s'],
  ])));
  const sec = seccion('Porkchop: v∞ de salida + JOI', null);
  cuerpo.append(sec);
  UI.seccionPorkchop = sec;
  dibujarPorkchop();
}

function dibujarPorkchop() {
  const sec = UI.seccionPorkchop;
  if (!sec) return;
  sec.querySelectorAll(':scope > :not(.seccion-titulo)').forEach((n) => n.remove());
  UI.graficas = UI.graficas.filter((g) => !(g instanceof GraficaPorkchop));
  const pk = S.datos.porkchop;
  if (!pk?.ok) {
    sec.append(el('p', { class: 'texto-suave', text: pk?.error || 'Cargando el porkchop…' }));
  } else {
    const m = pk.modelo_joi;
    const fuente = (pk.fuente || '').split(': ');
    sec.append(el('p', { class: 'texto-suave', title: pk.fuente },
      `JOI a una órbita de captura de ${fmt(m.rp_rj, 0)} × ${fmt(m.ra_rj, 0)} RJ; ${pk.celdas} celdas. Fuente: ${fuente[0]}`,
      fuente[1] ? `, ${fuente[1].split('/').pop()}` : '', '.'));
    const caja = el('div', { style: 'margin-top:10px' });
    sec.append(caja);
    UI.graficas.push(new GraficaPorkchop(caja, pk));
  }
}

function panelEuropa(cuerpo) {
  const res = S.datos.europa, jv = res?.joviana, k = jv?.kpi;
  cuerpo.append(seccion(null, null, el('div', { class: 'cabecera-panel' }, el('h2', { text: 'Observación de Europa' }), chipsResultado(res))));
  if (!jv) {
    cuerpo.append(seccion(null, null, el('p', { class: 'texto-suave', text: 'Ejecuta Mision_Europa_congelada.script en GMAT para ver los contactos, las distancias y los indicadores de la campaña.' })));
    return;
  }
  const n = jv.contactos.length;
  const pips = el('div', { class: 'pips', vars: { '--n': String(n) } }, jv.contactos.map((c) => el('span', { class: `pip${c.tipo === 'real' ? ' real' : ''}` })));
  const valor = el('span', { class: 'valor' }, '0', el('small', { text: ` /${n}` }));
  cuerpo.append(seccion('Contactos con Europa', 'se cuentan durante la reproducción',
    el('div', { class: 'contador' }, valor, el('span', { class: 'texto', text: 'sobrevuelo real + simulados en resonancia' }), pips)));
  UI.contador = { valor, pips: [...pips.children], n, ultimo: -1 };
  cuerpo.append(seccion('Indicadores de la campaña', null, kpis([
    ['Sobrevuelo real (altitud)', fmt(k.alt_sobrevuelo_km, 0), 'km'], ['Duración tras el JOI', fmt(k.duracion_d, 1), 'd'],
    ['Periodo tras el JOI', fmt(k.periodo_inicial_d, 1), 'd'], ['Periodo final', fmt(k.periodo_final_d, 1), 'd'],
    ['Apojove tras el JOI', fmt(k.ra_inicial_rj, 1), 'RJ'], ['Apojove final', fmt(k.ra_final_rj, 1), 'RJ'],
    ['Δv propulsivo joviano', fmt(k.dv_propulsivo_joviano, 3), 'km/s'], ['Δv de las asistencias', fmt(k.dv_asistencias, 3), 'km/s'],
  ])));
  const sec = seccion('Distancia a Júpiter (RMAG) frente al tiempo', null);
  cuerpo.append(sec);
  const gr = new GraficaDistancias(sec, jv);
  UI.graficas.push(gr);
  UI.distancias = gr;
  // Δv por maniobra
  const man = jv.maniobras || [];
  const grupoDv = (filtro) => man.filter(filtro).reduce((s, m) => s + m.modulo, 0);
  const filas = [
    ['JOI', grupoDv((m) => /^JOI/i.test(m.nombre)), 'propulsiva'],
    ['Subida de perijove', grupoDv((m) => /perijove/i.test(m.nombre)), 'propulsiva'],
    [`TCM en apojove (${man.filter((m) => /^TCM/i.test(m.nombre)).length})`, grupoDv((m) => /^TCM/i.test(m.nombre)), 'propulsiva'],
    [`Asistencias de Europa (${man.filter((m) => m.tipo === 'asistencia').length})`, grupoDv((m) => m.tipo === 'asistencia'), 'asistencia'],
  ].filter((f) => f[1] > 0);
  const max = Math.max(...filas.map((f) => f[1]), 1e-9);
  cuerpo.append(seccion('Δv en el sistema joviano', 'km/s', el('div', { class: 'barras' }, filas.map(([nom, val, tipo]) =>
    el('div', { class: 'barra-dv' }, el('span', { class: 'nombre', text: nom, title: nom }),
      el('div', { class: 'pista' }, el('div', { class: `relleno ${tipo}`, style: `width:${Math.max(1, (val / max) * 100)}%` })),
      el('span', { class: 'cifra', text: fmt(val, 3) })))),
  el('div', { class: 'leyenda-seg', style: 'margin-top:10px' },
    el('span', { vars: { '--c': 'var(--sonda)' } }, el('i'), 'Propulsivo'),
    el('span', { vars: { '--c': 'var(--europa)' } }, el('i'), 'Gravitatorio (sin combustible)'))));
  // Contactos: fecha y periodo de la órbita resultante
  const tbody = el('tbody', {}, jv.contactos.map((c) => el('tr', {},
    el('td', {}, el('span', { class: `k${c.tipo === 'real' ? ' real' : ''}`, text: String(c.k) })),
    el('td', { text: fmtFecha(c.mjd, false), title: fmtFecha(c.mjd) }),
    el('td', { text: fmt(c.periodo_d, 1) }))));
  const tabla = el('table', { class: 'tabla tabla-contactos' },
    el('thead', {}, el('tr', {}, el('th', { text: '#' }), el('th', { text: 'Fecha' }), el('th', { text: 'Periodo [d]' }))),
    tbody);
  UI.tablaContactos = { filas: [...tbody.children], contactos: jv.contactos };
  cuerpo.append(seccion('Contactos', 'periodo tras cada contacto', tabla));
}

function actualizarPanelVivo(mjd, t) {
  if (UI.contador && S.escena?.contactos) {
    const n = S.escena.contactos.filter((c) => c.mjd <= mjd + 1e-6).length;
    if (n !== UI.contador.ultimo) {
      UI.contador.ultimo = n;
      UI.contador.valor.firstChild.textContent = String(n);
      UI.contador.pips.forEach((p, i) => p.classList.toggle('on', i < n));
      UI.tablaContactos?.filas.forEach((f, i) => {
        f.classList.toggle('alcanzado', i < n);
        f.classList.toggle('actual', i === n - 1);
      });
    }
  }
  UI.distancias?.cursor(mjd);
  UI.traza?.cursor(t);
}

// ============================================================================ CSV y script
function csvCustom(res) {
  const v = res.vista, filas = ['t_s,mjd_utc,x_km,y_km,z_km,vx_kms,vy_kms,vz_kms,lat_deg,lon_deg,alt_km,sma_km,ecc'];
  for (let i = 0; i < v.t.length; i++) {
    filas.push([v.t[i], (v.mjd0 + v.t[i] / 86400).toFixed(8), v.r[3 * i], v.r[3 * i + 1], v.r[3 * i + 2], v.v[3 * i], v.v[3 * i + 1], v.v[3 * i + 2],
      v.lat?.[i] ?? '', v.lon?.[i] ?? '', v.alt[i], v.sma[i], v.ecc[i]].join(','));
  }
  descargar(`customize_${res.propagador}.csv`, filas.join('\n'));
}
function verScript(res) {
  $('#dlg-script-titulo').textContent = res.mision === 'custom' ? 'Script generado y ejecutado' : 'Script ejecutado (copia en memoria del de active/space_physics)';
  $('#dlg-script-texto').textContent = res.script_content;
  $('#dlg-script').showModal();
}

// ============================================================================ Estado global y controlador
const S = {
  pantalla: 'menu', mision: null, modoJ: 'transferencia',
  propagador: 'RungeKutta89', params: null, defaults: null,
  playing: false, velocidad: 1, t: 0,
  datos: { custom: null, europa: null, previa: null, porkchop: null, rendimiento: null },
  rend: { escenario: 'europa', fuenteCpu: 'auto', propsSel: new Set(['GBS', 'RungeKutta89', 'PrinceDormand78', 'RungeKutta68', 'PrinceDormand45']),
          celdasCpu: 48, nucleosCpu: '1,2,4', modoCpu: 'propagar' },
  escena: null, visor: null, trabajo: null, estado: null,
};

function avisar(texto, tipo = 'error') {
  const t = $('#toast');
  t.classList.toggle('info', tipo !== 'error');
  $('#toast-texto').textContent = texto;
  t.hidden = false;
  clearTimeout(avisar._id);
  if (tipo !== 'error') avisar._id = setTimeout(() => { t.hidden = true; }, 5000);
}

function actualizarBotonesTema() {
  const noche = tema() === 'noche';
  $$('.btn-tema').forEach((b) => {
    b.setAttribute('aria-label', noche ? 'Cambiar a modo día' : 'Cambiar a modo noche');
    b.replaceChildren(icono(noche ? 'i-sol' : 'i-luna'));
  });
}
function cambiarTema() {
  const nuevo = tema() === 'noche' ? 'dia' : 'noche';
  document.documentElement.dataset.tema = nuevo;
  try { localStorage.setItem('pei2-tema', nuevo); } catch { /* navegación privada */ }
  actualizarBotonesTema();
  if (S.visor) {
    S.visor.aplicarTema();
    for (const m of S.visor.materialesLinea) m.color.set(cssVar(m.userData.varColor));
    S.escena?.aplicarTema();
  }
  UI.graficas.forEach((g) => g.dibujar());
  menuMini.forEach((m) => m.aplicarTema?.());
}

// ---------------------------------------------------------------- Menú: planetas en miniatura y brillitos
class MiniPlaneta {
  constructor(canvas, tipo) {
    this.canvas = canvas; this.tipo = tipo;
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.outputColorSpace = THREE.SRGBColorSpace;
    this.escena = new THREE.Scene();
    this.camara = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
    this.escena.add(new THREE.AmbientLight(0xffffff, 0.12));
    const luz = new THREE.DirectionalLight(0xffffff, 2.6);
    luz.position.set(-4, -2, 2.2);
    this.escena.add(luz);
    const geo = new THREE.SphereGeometry(1, 96, 64);
    geo.rotateX(Math.PI / 2);
    this.planeta = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: tipo === 'jupiter' ? texturaJupiter() : texTierra(), roughness: 0.95 }));
    const eje = new THREE.Group();
    eje.rotation.y = tipo === 'jupiter' ? 0.05 : 0.41;   // inclinación del eje de giro
    eje.add(this.planeta);
    eje.add(new THREE.Mesh(new THREE.SphereGeometry(1.035, 64, 48),
      materialAtmosfera(tipo === 'jupiter' ? '#ffcf8a' : '#7fb6ff', tipo === 'jupiter' ? 0.45 : 0.9, luz.position.clone().normalize())));
    if (tipo === 'jupiter') this.planeta.scale.set(1, 1, 0.935);
    this.escena.add(eje);
    // Órbita y cuerpo que la recorre (Europa o un satélite)
    const a = tipo === 'jupiter' ? 2.15 : 1.55, e = tipo === 'jupiter' ? 0.0 : 0.12;
    const inc = tipo === 'jupiter' ? 0.0 : 0.85;
    this.orbita = { a, e, inc };
    const pts = [];
    for (let k = 0; k <= 200; k++) pts.push(...this.pos(k / 200 * Math.PI * 2));
    this.lineaOrbita = new THREE.Line(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(pts, 3)),
      new THREE.LineBasicMaterial({ color: tipo === 'jupiter' ? 0x6cc4f0 : 0xff7aa8, transparent: true, opacity: 0.55 }));
    eje.add(this.lineaOrbita);
    const cuerpo = tipo === 'jupiter'
      ? new THREE.Mesh(new THREE.SphereGeometry(0.075, 32, 24), new THREE.MeshStandardMaterial({ map: texturaEuropa(), roughness: 1 }))
      : new THREE.Sprite(new THREE.SpriteMaterial({ map: texturaBrillo(), color: 0xff6f9f, depthWrite: false }));
    if (cuerpo.isSprite) cuerpo.scale.setScalar(0.16);
    this.cuerpo = cuerpo;
    eje.add(cuerpo);
    this.eje = eje;
    new ResizeObserver(() => this.redimensionar()).observe(canvas);
    this.redimensionar();
  }
  pos(ang) {
    const { a, e, inc } = this.orbita, r = (a * (1 - e * e)) / (1 + e * Math.cos(ang));
    return [r * Math.cos(ang), r * Math.sin(ang) * Math.cos(inc), r * Math.sin(ang) * Math.sin(inc)];
  }
  redimensionar() {
    const w = this.canvas.clientWidth || 300, h = this.canvas.clientHeight || 200;
    this.renderer.setSize(w, h, false);
    this.camara.aspect = w / h;
    // El planeta se coloca arriba a la derecha para dejar sitio al texto
    const dist = this.tipo === 'jupiter' ? 6.6 : 8.4;
    this.camara.position.set(0, -dist, dist * 0.27);
    this.camara.up.set(0, 0, 1);
    this.camara.lookAt(0, 0, 0);
    const desp = this.tipo === 'jupiter' ? [-0.19, 0.07] : [-0.17, 0.12];
    this.camara.setViewOffset(w, h, desp[0] * w, desp[1] * h, w, h);
    this.camara.updateProjectionMatrix();
  }
  render(t) {
    const dt = this.tPrev == null ? 0 : Math.min(0.1, Math.max(0, t - this.tPrev));
    this.tPrev = t;
    this.factor = (this.factor ?? 1) + ((this.rapido ? 3 : 1) - (this.factor ?? 1)) * Math.min(1, dt * 4);
    this.tAcum = (this.tAcum ?? t) + dt * this.factor;
    t = this.tAcum;
    this.planeta.rotation.z = t * (this.tipo === 'jupiter' ? 0.12 : 0.08);
    const ang = t * (this.tipo === 'jupiter' ? 0.55 : 0.9);
    this.cuerpo.position.set(...this.pos(ang));
    this.renderer.render(this.escena, this.camara);
  }
}
const menuMini = [];

function crearBrillos() {
  const cont = $('.brillos');
  const r = prng(42);
  const colores = ['#ffd28c', '#ffd28c', '#ffb0d6', '#9fe8ff', '#ffe9b0', '#c7b2ff'];
  for (let i = 0; i < 28; i++) {
    let x, y;
    do { x = 3 + r() * 94; y = 4 + r() * 70; }
    while (((x - 69) / 19) ** 2 + ((y - 44) / 33) ** 2 < 1 || (x < 56 && y > 52));
    cont.append(el('span', { class: 'brillo', vars: {
      '--x': `${x}%`, '--y': `${y}%`, '--t': `${7 + r() ** 1.6 * 20}px`, '--d': `${2 + r() * 2.8}s`, '--r': `${r() * 3.5}s`,
      '--c': colores[Math.floor(r() * colores.length)] } }));
  }
  cont.append(
    el('span', { class: 'fugaz', vars: { '--x': '8%', '--y': '12%', '--a': '22deg', '--d': '7.5s', '--r': '1.5s' } }),
    el('span', { class: 'fugaz', vars: { '--x': '40%', '--y': '6%', '--a': '30deg', '--d': '11s', '--r': '5.5s' } }));
}

// ============================================================================ Vista: Esfuerzo y paralelización
function _prepararCanvas(canvas, altoCss) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const ancho = Math.max(260, Math.floor(canvas.parentElement?.clientWidth || 520));
  canvas.style.height = `${altoCss}px`;
  canvas.width = Math.round(ancho * dpr);
  canvas.height = Math.round(altoCss * dpr);
  const ctx = canvas.getContext('2d');
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w: ancho, h: altoCss };
}

function _tipPosicion(cont, tip, cx, cy) {
  const r = cont.getBoundingClientRect();
  const x = Math.min(r.width - tip.offsetWidth - 8, Math.max(8, cx + 12));
  const y = Math.max(8, cy - tip.offsetHeight - 10);
  tip.style.left = `${x}px`;
  tip.style.top = `${y}px`;
}

class GraficaRendBarras {
  constructor(cont, { filas, unidad, dec = 2, ejeY = '', alto = 250 }) {
    this.cont = cont; this.filas = filas; this.unidad = unidad; this.dec = dec; this.ejeY = ejeY; this.alto = alto;
    this.canvas = el('canvas');
    this.tip = el('div', { class: 'tip', hidden: true });
    cont.replaceChildren(this.canvas, this.tip);
    this._rects = [];
    this.canvas.addEventListener('pointermove', (e) => this._hover(e));
    this.canvas.addEventListener('pointerleave', () => { this.tip.hidden = true; });
    this.dibujar();
  }
  dibujar() {
    const { ctx, w, h } = _prepararCanvas(this.canvas, this.alto);
    const ink = cssVar('--ink'), ink2 = cssVar('--ink-2'), line = cssVar('--line');
    const pad = { l: 54, r: 16, t: 22, b: 46 };
    const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    ctx.clearRect(0, 0, w, h);
    if (!this.filas.length) {
      ctx.fillStyle = ink2; ctx.font = '13px B612, sans-serif'; ctx.textAlign = 'center';
      ctx.fillText('Sin datos todavía. Pulsa el botón superior para ejecutar en GMAT.', w / 2, h / 2);
      return;
    }
    const maxV = Math.max(...this.filas.map((f) => f.valor || 0), 1e-9) * 1.18;
    ctx.font = '11px B612, sans-serif';
    for (let k = 0; k <= 4; k++) {
      const v = (maxV * k) / 4;
      const y = pad.t + ph - (ph * k) / 4;
      ctx.strokeStyle = line; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillStyle = ink2; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
      ctx.fillText(fmt(v, this.dec > 1 ? 1 : 0), pad.l - 8, y);
    }
    if (this.ejeY) {
      ctx.save(); ctx.fillStyle = ink2; ctx.textAlign = 'left'; ctx.textBaseline = 'top';
      ctx.fillText(this.ejeY, pad.l, 4); ctx.restore();
    }
    const n = this.filas.length;
    const paso = pw / n;
    const bw = Math.min(54, Math.max(18, paso * 0.58));
    this._rects = [];
    this.filas.forEach((f, i) => {
      const cx = pad.l + paso * (i + 0.5);
      const bh = Math.max(2, ((f.valor || 0) / maxV) * ph);
      const x = cx - bw / 2, y = pad.t + ph - bh;
      ctx.fillStyle = f.color ? cssVar(f.color) : cssVar('--accent');
      ctx.beginPath();
      ctx.roundRect(x, y, bw, bh, [5, 5, 0, 0]);
      ctx.fill();
      ctx.fillStyle = ink; ctx.font = '700 11px B612, sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
      ctx.fillText(`${fmt(f.valor, this.dec)}${this.unidad ? ' ' + this.unidad : ''}`, cx, y - 4);
      ctx.fillStyle = f.destacar ? cssVar('--sonda') : ink2;
      ctx.font = `${f.destacar ? '700 ' : ''}11px B612, sans-serif`; ctx.textBaseline = 'top';
      const lbl = f.etiqueta.length > 15 ? f.etiqueta.slice(0, 14) + '…' : f.etiqueta;
      ctx.fillText(lbl, cx, pad.t + ph + 8);
      if (f.sub) {
        ctx.fillStyle = ink2; ctx.font = '10px B612, sans-serif';
        ctx.fillText(f.sub, cx, pad.t + ph + 23);
      }
      this._rects.push({ x, y: pad.t, w: bw, h: ph, fila: f });
    });
  }
  _hover(e) {
    const r = this.canvas.getBoundingClientRect();
    const mx = e.clientX - r.left, my = e.clientY - r.top;
    const hit = this._rects.find((b) => mx >= b.x - 6 && mx <= b.x + b.w + 6 && my >= b.y && my <= b.y + b.h);
    if (!hit) { this.tip.hidden = true; return; }
    const f = hit.fila;
    this.tip.replaceChildren(
      el('b', { text: f.titulo || f.etiqueta }),
      ...(f.detalle || [`${fmt(f.valor, this.dec)} ${this.unidad}`]).map((ln) => el('span', { class: 'tl', text: ln }))
    );
    this.tip.hidden = false;
    _tipPosicion(this.cont, this.tip, mx, my);
  }
}

class GraficaSpeedup {
  constructor(cont, filas, alto = 250) {
    this.cont = cont; this.filas = filas; this.alto = alto;
    this.canvas = el('canvas');
    this.tip = el('div', { class: 'tip', hidden: true });
    cont.replaceChildren(this.canvas, this.tip);
    this._pts = [];
    this.canvas.addEventListener('pointermove', (e) => this._hover(e));
    this.canvas.addEventListener('pointerleave', () => { this.tip.hidden = true; });
    this.dibujar();
  }
  dibujar() {
    const { ctx, w, h } = _prepararCanvas(this.canvas, this.alto);
    const ink = cssVar('--ink'), ink2 = cssVar('--ink-2'), line = cssVar('--line');
    const cReal = cssVar('--europa'), cIdeal = cssVar('--ink-3');
    const pad = { l: 46, r: 22, t: 22, b: 36 };
    const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    ctx.clearRect(0, 0, w, h);
    if (!this.filas.length) return;
    const maxK = Math.max(...this.filas.map((f) => f.nucleos), 2);
    const maxS = Math.max(maxK, ...this.filas.map((f) => f.speedup || 1)) * 1.1;
    const sx = (k) => pad.l + ((k - 1) / Math.max(1, maxK - 1)) * pw;
    const sy = (s) => pad.t + ph - (s / maxS) * ph;
    ctx.font = '11px B612, sans-serif';
    for (let i = 0; i <= 4; i++) {
      const s = (maxS * i) / 4, y = sy(s);
      ctx.strokeStyle = line; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillStyle = ink2; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
      ctx.fillText(`×${fmt(s, 1)}`, pad.l - 7, y);
    }
    // Línea ideal S = K
    ctx.save(); ctx.setLineDash([5, 5]); ctx.strokeStyle = cIdeal; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(sx(1), sy(1)); ctx.lineTo(sx(maxK), sy(maxK)); ctx.stroke();
    ctx.restore();
    ctx.fillStyle = ink2; ctx.textAlign = 'right'; ctx.textBaseline = 'top';
    ctx.fillText('Ideal (S = K)', sx(maxK) - 4, sy(maxK) + 4);
    // Curva real
    ctx.strokeStyle = cReal; ctx.lineWidth = 2.6;
    ctx.beginPath();
    this.filas.forEach((f, i) => {
      const x = sx(f.nucleos), y = sy(f.speedup || 1);
      if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    });
    ctx.stroke();
    this._pts = [];
    this.filas.forEach((f) => {
      const x = sx(f.nucleos), y = sy(f.speedup || 1);
      ctx.fillStyle = cReal;
      ctx.beginPath(); ctx.arc(x, y, 5, 0, Math.PI * 2); ctx.fill();
      ctx.strokeStyle = cssVar('--surface'); ctx.lineWidth = 2; ctx.stroke();
      ctx.fillStyle = ink; ctx.font = '700 11px B612, sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'bottom';
      ctx.fillText(`×${fmt(f.speedup, 2)}`, x, y - 8);
      ctx.fillStyle = ink2; ctx.font = '11px B612, sans-serif'; ctx.textBaseline = 'top';
      ctx.fillText(`${f.nucleos}N`, x, pad.t + ph + 8);
      this._pts.push({ x, y, f });
    });
  }
  _hover(e) {
    const r = this.canvas.getBoundingClientRect();
    const mx = e.clientX - r.left, my = e.clientY - r.top;
    const hit = this._pts.find((p) => Math.hypot(mx - p.x, my - p.y) < 18);
    if (!hit) { this.tip.hidden = true; return; }
    const f = hit.f;
    this.tip.replaceChildren(
      el('b', { text: `${f.nucleos} núcleo(s) GMAT` }),
      el('span', { class: 'tl', text: `Tiempo: ${fmt(f.tiempo_s, 2)} s (${fmt(f.s_por_celda, 3)} s/celda)` }),
      el('span', { class: 'tl', text: `Speedup: ×${fmt(f.speedup, 2)} · Eficiencia: ${fmt((f.eficiencia || 0) * 100, 1)} %` })
    );
    this.tip.hidden = false;
    _tipPosicion(this.cont, this.tip, mx, my);
  }
}

class GraficaGpuLogLog {
  constructor(cont, filas, alto = 290) {
    this.cont = cont; this.filas = filas; this.alto = alto;
    this.series = [
      { clave: 'lambert_cpu', nombre: 'Lambert CPU (NumPy)', color: '--tierra', dash: [5, 4] },
      { clave: 'lambert_gpu', nombre: 'Lambert GPU (CuPy)', color: '--tierra', dash: [] },
      { clave: 'gbs_cpu', nombre: 'GBS CPU (NumPy)', color: '--jupiter', dash: [5, 4] },
      { clave: 'gbs_gpu_vectorizado', nombre: 'GBS GPU vectorizado (CuPy)', color: '--europa', dash: [7, 3, 2, 3] },
      { clave: 'gbs_gpu_kernel', nombre: 'GBS GPU kernel CUDA (1 hilo/tray.)', color: '--sonda', dash: [], ancho: 3 },
    ];
    this.canvas = el('canvas');
    this.tip = el('div', { class: 'tip', hidden: true });
    cont.replaceChildren(this.canvas, this.tip);
    this._cols = [];
    this.canvas.addEventListener('pointermove', (e) => this._hover(e));
    this.canvas.addEventListener('pointerleave', () => { this.tip.hidden = true; });
    this.dibujar();
  }
  dibujar() {
    const { ctx, w, h } = _prepararCanvas(this.canvas, this.alto);
    const ink2 = cssVar('--ink-2'), line = cssVar('--line');
    const pad = { l: 58, r: 24, t: 20, b: 42 };
    const pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
    ctx.clearRect(0, 0, w, h);
    if (!this.filas.length) return;
    const ns = this.filas.map((f) => f.N).filter(Boolean);
    const vals = this.filas.flatMap((f) => this.series.map((s) => f[s.clave]).filter((v) => v != null && v > 0));
    const xMin = Math.log10(Math.min(...ns) * 0.75), xMax = Math.log10(Math.max(...ns) * 1.3);
    const yMin = Math.floor(Math.log10(Math.min(...vals))), yMax = Math.ceil(Math.log10(Math.max(...vals)));
    const sx = (n) => pad.l + ((Math.log10(n) - xMin) / (xMax - xMin)) * pw;
    const sy = (v) => pad.t + ph - ((Math.log10(v) - yMin) / Math.max(1, yMax - yMin)) * ph;

    ctx.font = '11px B612, sans-serif';
    for (let e = yMin; e <= yMax; e++) {
      const v = 10 ** e, y = sy(v);
      ctx.strokeStyle = line; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(w - pad.r, y); ctx.stroke();
      ctx.fillStyle = ink2; ctx.textAlign = 'right'; ctx.textBaseline = 'middle';
      ctx.fillText(v >= 1 ? `${fmt(v, 0)} s` : `${v} s`, pad.l - 8, y);
    }
    this._cols = [];
    for (const f of this.filas) {
      const x = sx(f.N);
      ctx.strokeStyle = line; ctx.lineWidth = 1;
      ctx.beginPath(); ctx.moveTo(x, pad.t); ctx.lineTo(x, pad.t + ph); ctx.stroke();
      ctx.fillStyle = ink2; ctx.textAlign = 'center'; ctx.textBaseline = 'top';
      ctx.fillText(fmt(f.N, 0), x, pad.t + ph + 8);
      this._cols.push({ x, f });
    }
    ctx.fillStyle = ink2; ctx.textAlign = 'center';
    ctx.fillText('N trayectorias (celdas del porkchop, escala log-log)', pad.l + pw / 2, h - 14);

    for (const s of this.series) {
      const pts = this.filas.filter((f) => f[s.clave] != null && f[s.clave] > 0).map((f) => [sx(f.N), sy(f[s.clave])]);
      if (!pts.length) continue;
      ctx.save();
      ctx.strokeStyle = cssVar(s.color);
      ctx.lineWidth = s.ancho || 2;
      ctx.setLineDash(s.dash);
      ctx.beginPath();
      pts.forEach(([x, y], i) => (i === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y)));
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = cssVar(s.color);
      for (const [x, y] of pts) {
        ctx.beginPath(); ctx.arc(x, y, s.ancho ? 4.5 : 3.5, 0, Math.PI * 2); ctx.fill();
      }
      ctx.restore();
    }
  }
  _hover(e) {
    const r = this.canvas.getBoundingClientRect();
    const mx = e.clientX - r.left, my = e.clientY - r.top;
    let best = null, bestD = 36;
    for (const c of this._cols) {
      const d = Math.abs(mx - c.x);
      if (d < bestD) { bestD = d; best = c; }
    }
    if (!best) { this.tip.hidden = true; return; }
    const f = best.f;
    const lns = this.series.filter((s) => f[s.clave] != null).map((s) => `${s.nombre}: ${fmt(f[s.clave], f[s.clave] < 1 ? 3 : 2)} s`);
    if (f.speedup_gbs_kernel) lns.push(`Aceleración GBS kernel: ×${fmt(f.speedup_gbs_kernel, 0)}`);
    this.tip.replaceChildren(el('b', { text: `N = ${fmt(f.N, 0)} trayectorias` }), ...lns.map((t) => el('span', { class: 'tl', text: t })));
    this.tip.hidden = false;
    _tipPosicion(this.cont, this.tip, mx, my);
  }
}

async function cargarRendimiento(forzar = false) {
  if (!forzar && S.datos.rendimiento) return S.datos.rendimiento;
  const d = await api('/api/rendimiento');
  if (d.ok) S.datos.rendimiento = d;
  else avisar(d.error || 'No se pudieron cargar los datos de esfuerzo y paralelización.');
  return S.datos.rendimiento;
}

async function lanzarBenchPropagadores() {
  if (S.trabajo) return;
  const props = [...S.rend.propsSel];
  if (!props.length) { avisar('Selecciona al menos un propagador.'); return; }
  const r = await api('/api/trabajo', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mision: 'bench_propagadores', escenario: S.rend.escenario, propagadores: props }),
  });
  if (!r.ok) { avisar(r.error || 'No se pudo lanzar la comparativa.'); return; }
  seguirTrabajo(r.id, r.tipo);
}

async function lanzarBenchCpu() {
  if (S.trabajo) return;
  const nucleos = S.rend.nucleosCpu.split(',').map((x) => parseInt(x, 10)).filter((x) => Number.isFinite(x) && x >= 1);
  const r = await api('/api/trabajo', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ mision: 'bench_cpu', n_celdas: S.rend.celdasCpu, nucleos, modo: S.rend.modoCpu }),
  });
  if (!r.ok) { avisar(r.error || 'No se pudo lanzar el escalado CPU.'); return; }
  seguirTrabajo(r.id, r.tipo);
}

function esModoExtra() {
  return S.mision === 'jupiter' && (S.modoJ === 'esfuerzo' || S.modoJ === 'paralelizacion');
}

function construirVistaRendimiento() {
  const cont = $('#vista-rendimiento');
  cont.replaceChildren();
  UI.graficas = [];
  const d = S.datos.rendimiento;
  if (!d) {
    cont.append(el('p', { class: 'texto-suave', text: 'Cargando datos…' }));
    return;
  }

  // Barra de progreso si hay un benchmark corriendo
  const prog = el('div', { class: 'rend-progreso', id: 'rend-progreso', hidden: !S.trabajo },
    el('span', { class: 'giro', 'aria-hidden': 'true' }),
    el('span', { class: 'rend-progreso-txt', id: 'rend-progreso-txt', text: 'Ejecutando comparativa…' }),
    el('div', { class: 'barra-prog' }, el('i', { id: 'rend-progreso-barra', style: 'width:10%' })),
    el('span', { class: 'ejecutando-tiempo', id: 'rend-progreso-tiempo', text: '' }),
    el('button', { class: 'btn btn-fantasma', type: 'button', text: 'Cancelar', onclick: () => S.trabajo && cancelarTrabajo(S.trabajo.id) })
  );
  cont.append(prog);

  if (S.modoJ === 'esfuerzo') {
    _renderPestanaEsfuerzo(cont, d);
  } else {
    _renderPestanaParalelizacion(cont, d);
  }
}

function _renderPestanaEsfuerzo(cont, d) {
  const esc = S.rend.escenario;
  const listaProps = esc === 'europa' ? (d.propagadores?.europa ?? []) : (d.propagadores?.leo?.resultados ?? []);
  const gbs = listaProps.find((x) => x.propagador === 'GBS');
  const rkRef = listaProps.find((x) => x.propagador === 'RungeKutta89') || listaProps[0];
  const masRapido = listaProps.reduce((a, b) => ((b.t_ejecucion ?? 1e9) < (a?.t_ejecucion ?? 1e9) ? b : a), null);
  const menosPasos = listaProps.reduce((a, b) => ((b.pasos ?? 1e9) < (a?.pasos ?? 1e9) ? b : a), null);
  const decT = esc === 'leo' ? 3 : 2;

  cont.append(el('section', { class: 'rend-resumen' },
    el('div', { class: 'rend-kpi-card destacada' },
      el('span', { class: 'etq', text: 'Nuestro GBS (plugin DLL)' }),
      el('span', { class: 'val' }, gbs ? fmt(gbs.t_ejecucion, decT) : '—', el('small', { text: 's' })),
      el('span', { class: 'sub', text: gbs ? `${fmt(gbs.pasos, 0)} pasos en ${esc === 'europa' ? 'Misión Europa' : 'Órbita LEO'}` : 'Sin ejecutar en este escenario' })
    ),
    el('div', { class: 'rend-kpi-card' },
      el('span', { class: 'etq', text: 'Referencia RungeKutta89' }),
      el('span', { class: 'val' }, rkRef ? fmt(rkRef.t_ejecucion, decT) : '—', el('small', { text: 's' })),
      el('span', { class: 'sub', text: rkRef ? `${fmt(rkRef.pasos, 0)} pasos · ${esc === 'europa' ? `error ${fmt(rkRef.error_final_km, 1)} km` : `deriva ${fmt(rkRef.deriva_sma_km, 4)} km`}` : '—' })
    ),
    el('div', { class: 'rend-kpi-card' },
      el('span', { class: 'etq', text: 'Más rápido en tiempo' }),
      el('span', { class: 'val' }, masRapido ? masRapido.propagador : '—'),
      el('span', { class: 'sub', text: masRapido ? `${fmt(masRapido.t_ejecucion, decT)} s de integración en GMAT` : '—' })
    ),
    el('div', { class: 'rend-kpi-card' },
      el('span', { class: 'etq', text: 'Menor nº de pasos' }),
      el('span', { class: 'val' }, menosPasos ? fmt(menosPasos.pasos, 0) : '—', el('small', { text: 'pasos' })),
      el('span', { class: 'sub', text: menosPasos ? `${menosPasos.etiqueta}` : '—' })
    )
  ));

  const cardProp = el('section', { class: 'rend-card' });
  const segEsc = el('div', { class: 'segmentado', role: 'group', 'aria-label': 'Escenario' },
    el('button', { type: 'button', 'aria-pressed': String(esc === 'europa'), text: 'Misión Europa (congelada)',
      onclick: () => { S.rend.escenario = 'europa'; construirVistaRendimiento(); } }),
    el('button', { type: 'button', 'aria-pressed': String(esc === 'leo'), text: 'Órbita LEO (12 000 s)',
      onclick: () => { S.rend.escenario = 'leo'; construirVistaRendimiento(); } })
  );
  const btnLanzarProp = el('button', { class: 'btn btn-primario', type: 'button', disabled: !!S.trabajo, onclick: lanzarBenchPropagadores },
    icono('i-ejecutar'), el('span', { text: 'Comparar en GMAT' })
  );
  const checks = el('div', { class: 'rend-checks' }, ...(d.propagadores?.disponibles ?? []).map((p) => {
    const chk = el('input', { type: 'checkbox', checked: S.rend.propsSel.has(p.valor),
      onchange: () => { if (chk.checked) S.rend.propsSel.add(p.valor); else S.rend.propsSel.delete(p.valor); } });
    return el('label', { class: `rend-check${p.valor === 'GBS' ? ' es-gbs' : ''}` }, chk, p.etiqueta);
  }));

  const avisoSpice = esc === 'europa' && d.capacidades && !d.capacidades.europa_spice_ok
    ? el('p', { class: 'rend-nota' }, 'Aviso: falta ', el('b', { text: 'jup365.bsp' }), ' en <GMAT>\\data\\planetary_ephem\\spk\\ para re-ejecutar Europa en directo; se muestran los resultados guardados en caché (puedes lanzar en directo «Órbita LEO»).')
    : null;

  const gPropT = el('div', { class: 'grafica' });
  const gPropP = el('div', { class: 'grafica' });
  const tablaProp = el('table', { class: 'rend-tabla' },
    el('thead', {}, el('tr', {},
      el('th', { text: 'Propagador' }),
      el('th', { text: 'Tiempo GMAT' }),
      el('th', { text: 'Pasos' }),
      el('th', { text: esc === 'europa' ? 'Error final v23' : 'Deriva SMA' }),
      el('th', { text: 'Ratio vs RK89' })
    )),
    el('tbody', {}, ...(listaProps.length ? listaProps.map((r) => {
      const ratio = rkRef?.t_ejecucion && r.t_ejecucion ? r.t_ejecucion / rkRef.t_ejecucion : null;
      const errTxt = esc === 'europa'
        ? (r.error_final_km != null ? `${fmt(r.error_final_km, 2)} km` : '—')
        : (r.deriva_sma_km != null ? `${fmt(r.deriva_sma_km, 4)} km` : '—');
      return el('tr', { class: r.es_gbs ? 'fila-gbs' : '' },
        el('td', {}, r.etiqueta, r.es_gbs ? el('span', { class: 'badge-gbs', text: 'Nuestro' }) : null),
        el('td', { text: r.t_ejecucion != null ? `${fmt(r.t_ejecucion, decT)} s` : '—' }),
        el('td', { text: r.pasos != null ? fmt(r.pasos, 0) : '—' }),
        el('td', { text: errTxt }),
        el('td', { text: ratio != null ? `×${fmt(ratio, 2)}` : '—' })
      );
    }) : [el('tr', {}, el('td', { colspan: '5', class: 'texto-suave', text: 'Sin ejecuciones en este escenario. Selecciona propagadores y pulsa «Comparar en GMAT».' }))]))
  );

  cardProp.append(
    el('div', { class: 'rend-card-head' },
      el('div', {},
        el('h2', { text: 'Comparativa de esfuerzo computacional: nuestro GBS vs propagadores de GMAT' }),
        el('p', { text: 'Tiempo real de integración en GMAT, número de pasos adaptativos y precisión en la misma misión (pei2completo/esfuerzo_computacional).' })
      ),
      el('div', { class: 'rend-controles' }, segEsc, btnLanzarProp)
    ),
    checks,
    avisoSpice,
    el('div', { class: 'rend-grid-eq' },
      el('div', { class: 'rend-subpanel' }, el('h3', {}, 'Tiempo de propagación en GMAT', el('span', { text: 'menor es mejor' })), gPropT),
      el('div', { class: 'rend-subpanel' }, el('h3', {}, 'Número de pasos de integración', el('span', { text: 'esfuerzo numérico' })), gPropP)
    ),
    tablaProp
  );
  cont.append(cardProp);

  UI.graficas.push(
    new GraficaRendBarras(gPropT, {
      filas: listaProps.map((r) => ({
        etiqueta: r.propagador, titulo: r.etiqueta, valor: r.t_ejecucion ?? 0,
        color: r.es_gbs ? '--sonda' : '--accent', destacar: r.es_gbs,
        detalle: [
          `Tiempo GMAT: ${fmt(r.t_ejecucion, decT)} s (total ${fmt(r.elapsed_sec, 2)} s)`,
          `Pasos: ${fmt(r.pasos, 0)}`,
          esc === 'europa' ? `Error final vs v23: ${fmt(r.error_final_km, 2)} km` : `Deriva SMA: ${fmt(r.deriva_sma_km, 4)} km`,
        ],
      })),
      unidad: 's', dec: decT, ejeY: 'Tiempo (s)',
    }),
    new GraficaRendBarras(gPropP, {
      filas: listaProps.map((r) => ({
        etiqueta: r.propagador, titulo: r.etiqueta, valor: r.pasos ?? 0,
        color: r.es_gbs ? '--sonda' : '--europa', destacar: r.es_gbs,
        detalle: [`Pasos: ${fmt(r.pasos, 0)}`, `Tiempo GMAT: ${fmt(r.t_ejecucion, decT)} s`],
      })),
      unidad: '', dec: 0, ejeY: 'Pasos',
    })
  );
}

function _renderPestanaParalelizacion(cont, d) {
  const pg = d.cpu?.porkchop_global ?? {};
  const gpuMax = (d.gpu ?? []).reduce((a, b) => ((b.speedup_gbs_kernel || 0) > (a?.speedup_gbs_kernel || 0) ? b : a), null);
  const sp4 = pg.gmat_1_nucleo_s && pg.gmat_4_nucleos_s ? pg.gmat_1_nucleo_s / pg.gmat_4_nucleos_s : null;
  const spGpuTotal = pg.gmat_1_nucleo_s && pg.gpu_cuda_s ? pg.gmat_1_nucleo_s / pg.gpu_cuda_s : null;

  cont.append(el('section', { class: 'rend-resumen' },
    el('div', { class: 'rend-kpi-card' },
      el('span', { class: 'etq', text: '1 núcleo GMAT (serie)' }),
      el('span', { class: 'val' }, pg.gmat_1_nucleo_s ? fmt(pg.gmat_1_nucleo_s / 60, 1) : '—', el('small', { text: 'min' })),
      el('span', { class: 'sub', text: `${fmt(pg.gmat_1_nucleo_s, 0)} s en las ${fmt(pg.celdas, 0)} celdas del porkchop` })
    ),
    el('div', { class: 'rend-kpi-card' },
      el('span', { class: 'etq', text: 'Varios núcleos GMAT (4N)' }),
      el('span', { class: 'val' }, sp4 ? `×${fmt(sp4, 2)}` : '—', el('small', { text: 'speedup' })),
      el('span', { class: 'sub', text: `${fmt(pg.gmat_4_nucleos_s / 60, 1)} min (${fmt(pg.gmat_4_nucleos_s, 0)} s) con 4 sesiones MCP-GMAT` })
    ),
    el('div', { class: 'rend-kpi-card destacada' },
      el('span', { class: 'etq', text: 'GPU CUDA (kernel GBS)' }),
      el('span', { class: 'val' }, gpuMax ? `×${fmt(gpuMax.speedup_gbs_kernel, 0)}` : '—', el('small', { text: 'vs CPU' })),
      el('span', { class: 'sub', text: gpuMax ? `${fmt(gpuMax.gbs_cpu, 1)} s CPU → ${fmt(gpuMax.gbs_gpu_kernel, 2)} s GPU (${fmt(gpuMax.N, 0)} tray.)` : 'Sin benchmark GPU' })
    ),
    el('div', { class: 'rend-kpi-card' },
      el('span', { class: 'etq', text: 'Aceleración total 1N → GPU' }),
      el('span', { class: 'val' }, spGpuTotal ? `×${fmt(spGpuTotal, 0)}` : '—'),
      el('span', { class: 'sub', text: `2 294 celdas: ${fmt(pg.gmat_1_nucleo_s, 0)} s (1 núcleo) → ${fmt(pg.gpu_cuda_s, 2)} s (GPU)` })
    )
  ));

  const filasGlobal = [
    { lbl: 'GMAT — 1 núcleo (serie)', sub: 'RungeKutta89, 1 sesión', s: pg.gmat_1_nucleo_s, color: 'var(--ink-3)' },
    { lbl: 'GMAT — 4 núcleos (MCP paralelo)', sub: '4 sesiones simultáneas', s: pg.gmat_4_nucleos_s, color: 'var(--tierra)' },
    { lbl: 'CPU NumPy — Lambert + GBS', sub: 'Vectorizado en 1 CPU', s: pg.cpu_numpy_s, color: 'var(--jupiter)' },
    { lbl: 'GPU CUDA — Lambert + GBS kernel', sub: '1 hilo CUDA / trayectoria', s: pg.gpu_cuda_s, color: 'var(--sonda)' },
  ].filter((x) => x.s > 0);
  const logMin = Math.log10(Math.min(...filasGlobal.map((x) => x.s)) * 0.4);
  const logMax = Math.log10(Math.max(...filasGlobal.map((x) => x.s)));
  const tRefGlobal = filasGlobal[0]?.s || 1;
  cont.append(el('section', { class: 'rend-card' },
    el('div', { class: 'rend-card-head' },
      el('div', {},
        el('h2', { text: '1 núcleo vs varios núcleos vs GPU (Porkchop completo: 2 294 celdas)' }),
        el('p', { text: 'Comparación directa del tiempo total para resolver la malla completa Tierra–Júpiter (escala logarítmica).' })
      )
    ),
    el('div', { class: 'rend-barra-global' }, ...filasGlobal.map((f) => {
      const pct = Math.max(4, Math.min(100, ((Math.log10(f.s) - logMin) / Math.max(0.1, logMax - logMin)) * 100));
      const sp = tRefGlobal / f.s;
      const tTxt = f.s >= 120 ? `${fmt(f.s / 60, 1)} min` : f.s >= 1 ? `${fmt(f.s, 2)} s` : `${fmt(f.s * 1000, 0)} ms`;
      return el('div', { class: 'rend-fila-global' },
        el('div', { class: 'lbl' }, f.lbl, ' ', el('small', { text: `(${f.sub})` })),
        el('div', { class: 'pista' }, el('div', { class: 'fill', style: `width:${pct.toFixed(1)}%;background:${f.color}` })),
        el('div', { class: 'dato' }, tTxt, sp > 1.05 ? el('small', { text: `×${fmt(sp, sp >= 100 ? 0 : 1)}` }) : null)
      );
    }))
  ));

  const tieneCpuJson = !!d.cpu?.cpu_json?.resultados?.length;
  const tieneGmatCsv = !!d.cpu?.gmat_csv?.length;
  const usarJson = S.rend.fuenteCpu === 'cpu_json' || (S.rend.fuenteCpu === 'auto' && tieneCpuJson);
  const filasCpu = usarJson ? d.cpu.cpu_json.resultados : (d.cpu?.gmat_csv ?? []);
  const celdasCpuMostrar = usarJson ? d.cpu.cpu_json.celdas : (d.cpu?.gmat_csv?.[0]?.celdas ?? 48);

  const cardCpu = el('section', { class: 'rend-card' });
  const selCeldas = el('select', { 'aria-label': 'Celdas CPU', onchange: (e) => { S.rend.celdasCpu = parseInt(e.target.value, 10); } },
    ...[24, 48, 120, 240].map((v) => el('option', { value: String(v), text: `${v} celdas`, selected: S.rend.celdasCpu === v }))
  );
  const selNucleos = el('select', { 'aria-label': 'Núcleos CPU', onchange: (e) => { S.rend.nucleosCpu = e.target.value; } },
    ...[['1,2,4', '1 → 4 núcleos'], ['1,2,4,8', '1 → 8 núcleos'], ['1,2,4,8,16', '1 → 16 núcleos']].map(([v, txt]) =>
      el('option', { value: v, text: txt, selected: S.rend.nucleosCpu === v }))
  );
  const selModoCpu = el('select', { 'aria-label': 'Modo GMAT', onchange: (e) => { S.rend.modoCpu = e.target.value; } },
    el('option', { value: 'propagar', text: 'Modo propagar', selected: S.rend.modoCpu === 'propagar' }),
    el('option', { value: 'refinar', text: 'Modo refinar (DC)', selected: S.rend.modoCpu === 'refinar' })
  );
  const segFuenteCpu = (tieneCpuJson && tieneGmatCsv) ? el('div', { class: 'segmentado' },
    el('button', { type: 'button', 'aria-pressed': String(usarJson), text: `CPU JSON (${d.cpu.cpu_json.celdas} cel.)`,
      onclick: () => { S.rend.fuenteCpu = 'cpu_json'; construirVistaRendimiento(); } }),
    el('button', { type: 'button', 'aria-pressed': String(!usarJson), text: `Benchmark GMAT (${d.cpu.gmat_csv[0].celdas} cel.)`,
      onclick: () => { S.rend.fuenteCpu = 'gmat_csv'; construirVistaRendimiento(); } })
  ) : null;
  const btnLanzarCpu = el('button', { class: 'btn btn-primario', type: 'button', disabled: !!S.trabajo, onclick: lanzarBenchCpu },
    icono('i-ejecutar'), el('span', { text: 'Ejecutar escalado CPU' })
  );

  const gCpuT = el('div', { class: 'grafica' });
  const gCpuS = el('div', { class: 'grafica' });
  const tablaCpu = el('table', { class: 'rend-tabla' },
    el('thead', {}, el('tr', {},
      el('th', { text: 'Núcleos (sesiones GMAT)' }),
      el('th', { text: 'Tiempo total' }),
      el('th', { text: 's / celda' }),
      el('th', { text: 'Speedup' }),
      el('th', { text: 'Eficiencia paralela' })
    )),
    el('tbody', {}, ...filasCpu.map((f) => el('tr', {},
      el('td', { text: f.nucleos === 1 ? '1 núcleo (en serie)' : `${f.nucleos} núcleos en paralelo` }),
      el('td', { text: `${fmt(f.tiempo_s, 2)} s` }),
      el('td', { text: `${fmt(f.s_por_celda, 3)} s` }),
      el('td', { text: `×${fmt(f.speedup, 2)}` }),
      el('td', { text: `${fmt((f.eficiencia || 0) * 100, 1)} %` })
    )))
  );

  cardCpu.append(
    el('div', { class: 'rend-card-head' },
      el('div', {},
        el('h2', { text: `Paralelización en CPU: 1 núcleo vs varios núcleos (${fmt(celdasCpuMostrar, 0)} celdas)` }),
        el('p', { text: `Reparto dinámico de celdas reales del porkchop entre K procesos GMAT independientes vía MCP-GMAT (${d.capacidades?.cpu_nucleos ?? '?'} hilos lógicos en este PC).` })
      ),
      el('div', { class: 'rend-controles' }, segFuenteCpu, selCeldas, selNucleos, selModoCpu, btnLanzarCpu)
    ),
    el('div', { class: 'rend-grid-eq' },
      el('div', { class: 'rend-subpanel' }, el('h3', {}, 'Tiempo total (1 núcleo vs K núcleos)', el('span', { text: 'segundos' })), gCpuT),
      el('div', { class: 'rend-subpanel' }, el('h3', {}, 'Speedup real frente al ideal lineal', el('span', { text: 'S = T₁ / Tₖ' })), gCpuS)
    ),
    tablaCpu
  );
  cont.append(cardCpu);

  const filasGpu = d.gpu ?? [];
  const gGpu = el('div', { class: 'grafica' });
  const tablaGpu = el('table', { class: 'rend-tabla' },
    el('thead', {}, el('tr', {},
      el('th', { text: 'N celdas' }),
      el('th', { text: 'Lambert CPU' }),
      el('th', { text: 'Lambert GPU' }),
      el('th', { text: 'GBS CPU (NumPy)' }),
      el('th', { text: 'GBS GPU vect.' }),
      el('th', { text: 'GBS GPU kernel CUDA' }),
      el('th', { text: 'Speedup GBS' })
    )),
    el('tbody', {}, ...filasGpu.map((f) => el('tr', {},
      el('td', { text: fmt(f.N, 0) }),
      el('td', { text: f.lambert_cpu != null ? `${fmt(f.lambert_cpu, 3)} s` : '—' }),
      el('td', { text: f.lambert_gpu != null ? `${fmt(f.lambert_gpu, 3)} s` : '—' }),
      el('td', { text: f.gbs_cpu != null ? `${fmt(f.gbs_cpu, 2)} s` : '—' }),
      el('td', { text: f.gbs_gpu_vectorizado != null ? `${fmt(f.gbs_gpu_vectorizado, 2)} s` : '—' }),
      el('td', { style: 'color:var(--sonda);font-weight:700', text: f.gbs_gpu_kernel != null ? `${fmt(f.gbs_gpu_kernel, 3)} s` : '—' }),
      el('td', { style: 'color:var(--ok);font-weight:700', text: f.speedup_gbs_kernel != null ? `×${fmt(f.speedup_gbs_kernel, 0)}` : 'solo GPU' })
    )))
  );

  cont.append(el('section', { class: 'rend-card' },
    el('div', { class: 'rend-card-head' },
      el('div', {},
        el('h2', { text: 'Paralelización en GPU (CuPy y kernel CUDA propio)' }),
        el('p', { text: 'Escalado de N = 2 294 hasta 703 961 trayectorias (100 pasos × 6 niveles GBS = 4 800 evaluaciones de F por trayectoria, RTX 3050 Laptop float64).' })
      )
    ),
    el('div', { class: 'rend-grid-2' },
      el('div', { class: 'rend-subpanel' },
        el('h3', {}, 'CPU vs GPU en escala log-log', el('span', { text: 'pasa el ratón por cada N' })),
        gGpu,
        el('div', { class: 'leyenda-grafica' },
          el('span', {}, el('i', { class: 'sim-marca raya', style: 'border-color:var(--tierra)' }), 'Lambert CPU'),
          el('span', {}, el('i', { class: 'sim-marca punto', style: 'background:var(--tierra)' }), 'Lambert GPU'),
          el('span', {}, el('i', { class: 'sim-marca raya', style: 'border-color:var(--jupiter)' }), 'GBS CPU'),
          el('span', {}, el('i', { class: 'sim-marca punto', style: 'background:var(--europa)' }), 'GBS GPU vect.'),
          el('span', {}, el('i', { class: 'sim-marca punto', style: 'background:var(--sonda)' }), 'GBS GPU kernel CUDA')
        )
      ),
      el('div', { class: 'rend-subpanel' },
        el('h3', {}, 'Tabla de tiempos y aceleración', el('span', { text: 'tests/resultados/benchmark_gpu.csv' })),
        tablaGpu,
        el('p', { class: 'rend-nota', text: 'El kernel CUDA propio integra cada trayectoria entera en registros en un único lanzamiento, evitando los ~15 micro-kernels por paso de la versión vectorizada.' })
      )
    )
  ));

  UI.graficas.push(
    new GraficaRendBarras(gCpuT, {
      filas: filasCpu.map((f) => ({
        etiqueta: f.nucleos === 1 ? '1 núcleo' : `${f.nucleos} núcleos`,
        sub: `×${fmt(f.speedup, 2)}`,
        valor: f.tiempo_s,
        color: f.nucleos === 1 ? '--ink-3' : '--accent',
        detalle: [`Tiempo: ${fmt(f.tiempo_s, 2)} s`, `${fmt(f.s_por_celda, 3)} s/celda`, `Speedup: ×${fmt(f.speedup, 2)} (${fmt((f.eficiencia || 0) * 100, 1)} %)`],
      })),
      unidad: 's', dec: 1, ejeY: 'Tiempo (s)',
    }),
    new GraficaSpeedup(gCpuS, filasCpu),
    new GraficaGpuLogLog(gGpu, filasGpu)
  );
}

// ---------------------------------------------------------------- Navegación
async function abrirMision(mision) {
  S.mision = mision;
  S.pantalla = 'sim';
  if (mision === 'jupiter' && (S.modoJ === 'esfuerzo' || S.modoJ === 'paralelizacion')) {
    S.modoJ = 'transferencia';
    $$('#mision-jupiter button').forEach((x) => x.setAttribute('aria-pressed', String(x.dataset.modo === S.modoJ)));
  }
  $('#menu').hidden = true;
  $('#sim').hidden = false;
  $('#titulo-mision').textContent = mision === 'jupiter' ? 'Júpiter' : 'Customize';
  $('#mision-jupiter').hidden = mision !== 'jupiter';
  $('#mision-custom').hidden = mision !== 'custom';
  if (!S.visor) {
    try {
      S.visor = new Visor($('#visor'));
    } catch (e) {
      avisar(`No se pudo iniciar WebGL en este navegador (${e.message}). La escena 3D no estará disponible.`);
    }
  }
  if (mision === 'jupiter') {
    if (!S.datos.porkchop) api('/api/porkchop').then((d) => { S.datos.porkchop = d; dibujarPorkchop(); });
    await cargarResultadoJupiter();
  }
  construirTodo();
  document.title = `${mision === 'jupiter' ? 'Júpiter' : 'Customize'}: PEI2 — Simulador GMAT`;
}

function irMenu() {
  pausar();
  S.pantalla = 'menu';
  $('#sim').hidden = true;
  $('#menu').hidden = false;
  document.title = 'PEI2 — Simulador GMAT (MCP-GMAT)';
}

async function cargarResultadoJupiter() {
  const r = await api(`/api/resultado?mision=europa&propagador=${encodeURIComponent(S.propagador)}`);
  if (r.ok) S.datos.europa = r;
  if (!S.datos.europa) {   // sin resultado con este propagador: se muestra el último guardado con otro
    const est = await api('/api/estado');
    if (est.ok) S.estado = est;
    const otros = (est.cache ?? []).filter((c) => c.mision === 'europa').sort((a, b) => (a.fecha < b.fecha ? 1 : -1));
    if (otros.length) {
      const o = await api(`/api/resultado?mision=europa&propagador=${encodeURIComponent(otros[0].propagador)}`);
      if (o.ok) S.datos.europa = o;
    }
  }
  if (!S.datos.europa && !S.datos.previa) {
    const p = await api('/api/vista_previa');
    if (p.ok) S.datos.previa = p;
  }
}

function construirTodo() {
  pausar();
  const esRend = esModoExtra();
  $('#sim').classList.toggle('modo-rendimiento', esRend);
  $('.sim-cuerpo').hidden = esRend;
  $('#vista-rendimiento').hidden = !esRend;
  if (esRend) {
    construirVistaRendimiento();
    actualizarEstadoResultado();
    return;
  }
  if (!S.visor) {
    try { S.visor = new Visor($('#visor')); } catch (e) {
      avisar(`No se pudo iniciar WebGL en este navegador (${e.message}). La escena 3D no estará disponible.`);
    }
  }
  if (S.visor) {
    S.visor.limpiar();
    S.escena = null;
    try {
      if (S.mision === 'custom') S.escena = new EscenaCustom(S.visor, S.datos.custom?.vista ?? null, S.params);
      else if (S.modoJ === 'transferencia') {
        const res = S.datos.europa;
        const tr = res?.transferencia ?? S.datos.previa?.transferencia;
        if (tr) S.escena = new EscenaTransferencia(S.visor, tr, !!res);
      } else {
        const res = S.datos.europa;
        if (res?.joviana || S.datos.previa) S.escena = new EscenaJoviana(S.visor, res?.joviana ?? null, S.datos.previa?.joviana);
      }
    } catch (e) {
      console.error(e);
      avisar(`Error al construir la escena: ${e.message}`);
    }
    if (S.escena) {
      S.visor.encuadrar(S.escena.radioEscena, false, S.escena.centroEscena ?? new THREE.Vector3());
      S.escena.update(0);
    }
  }
  S.t = 0;
  construirLineaTiempo();
  construirLeyenda();
  construirPanel();
  actualizarEstadoResultado();
  actualizarVacio();
  actualizarHud(true);
  const hayDatos = S.mision === 'custom' ? true : !!S.datos.europa;
  if (hayDatos && !reducirMovimiento) reproducir();
}

function actualizarVacio() {
  const av = $('#aviso-vacio');
  const falta = S.mision === 'jupiter' && !S.datos.europa;
  av.hidden = !falta || !!S.trabajo;
  if (falta) $('#aviso-vacio-texto').textContent = `Aún no has ejecutado Mision_Europa_congelada.script con ${S.propagador}. Las órbitas que ves son una vista previa aproximada.`;
}

function actualizarEstadoResultado() {
  const n = $('#estado-resultado');
  n.replaceChildren();
  if (S.mision === 'jupiter' && S.modoJ === 'esfuerzo') {
    n.append('Comparativa de propagadores: ', el('b', { text: 'nuestro GBS vs GMAT' }), '.');
    return;
  }
  if (S.mision === 'jupiter' && S.modoJ === 'paralelizacion') {
    n.append('Escalado: ', el('b', { text: '1 núcleo vs varios núcleos CPU vs GPU CUDA' }), '.');
    return;
  }
  if (S.mision === 'custom') {
    const r = S.datos.custom;
    if (r?.vista) n.append('Último resultado: ', el('b', { text: r.propagador }), `, ${fmt(r.vista.kpi.pasos, 0)} pasos`);
    else n.append('Edita los elementos y pulsa Ejecutar en GMAT (o Intro).');
    return;
  }
  const r = S.datos.europa;
  if (!r) { n.append('Sin resultados guardados: se muestra una vista previa.'); return; }
  n.append('Resultado de ', el('b', { text: r.propagador }));
  if (r.guardado) n.append(`, ${r.desde_cache ? 'guardado' : 'ejecutado'} el ${fmtFecha(fechaAMjd(new Date(r.guardado)))}`);
  if (r.propagador !== S.propagador) n.append(el('span', { class: 'marca-aviso', text: `. Pulsa Ejecutar para usar ${S.propagador}.` }));
  if (r.aviso) n.append(el('span', { class: 'marca-aviso', text: ' Efemérides aproximadas.' }));
}

function construirLeyenda() {
  const ul = $('#leyenda');
  ul.replaceChildren(...(S.escena?.leyenda() ?? []).map((x) =>
    el('li', {}, el('i', { class: x.punteada ? 'punteada' : x.punto ? 'punto' : '', vars: { '--c': `var(${x.c})` } }), x.t)));
}

function construirLineaTiempo() {
  const esc = S.escena;
  const corta = esc && esc.duracion < 3 * 86400;
  $('#lt-inicio').textContent = esc ? fmtFecha(esc.mjd0, corta) : '—';
  $('#lt-fin').textContent = esc ? fmtFecha(esc.mjd0 + esc.duracion / 86400, corta) : '—';
  const cont = $('#lt-eventos');
  cont.replaceChildren(...(esc?.eventos ?? []).filter((e) => e.t >= 0 && e.t <= esc.duracion).map((e) =>
    el('span', { class: `lt-evento ${e.tipo}`, style: `left:${(e.t / esc.duracion) * 100}%`, title: e.nombre })));
}

let _ultimoHud = 0;
function actualizarHud(forzar = false) {
  const ahora = performance.now();
  if (!forzar && ahora - _ultimoHud < 90) return;
  _ultimoHud = ahora;
  const esc = S.escena;
  if (!esc) return;
  const h = esc.hud(S.t);
  $('#hud-fecha').textContent = h.fecha ?? '—';
  $('#hud-met').textContent = h.met ?? '';
  $('#hud-fase').textContent = h.fase ?? '';
  $('#hud-datos').replaceChildren(...(h.datos ?? []).flatMap(([a, b]) => [el('dt', { text: a }), el('dd', { text: b })]));
  const sl = $('#lt-slider');
  const f = esc.duracion > 0 ? S.t / esc.duracion : 0;
  if (document.activeElement !== sl) sl.value = String(Math.round(f * 1000));
  sl.style.setProperty('--p', `${(f * 100).toFixed(2)}%`);
  actualizarPanelVivo(esc.mjd0 + S.t / 86400, S.t);
}

function reproducir() {
  if (!S.escena) return;
  if (S.t >= S.escena.duracion - 1e-6) S.t = 0;
  S.playing = true;
  $('#btn-play').replaceChildren(icono('i-pausa'));
  $('#btn-play').setAttribute('aria-label', 'Pausar');
}
function pausar() {
  S.playing = false;
  $('#btn-play').replaceChildren(icono('i-play'));
  $('#btn-play').setAttribute('aria-label', 'Reproducir');
}

// ---------------------------------------------------------------- Ejecución en GMAT
function leerParams() {
  const f = $('#mision-custom');
  const p = { ...S.params, epoch: S.params?.epoch ?? S.defaults?.epoch };
  for (const n of ['sma', 'ecc', 'inc', 'raan', 'aop', 'ta', 'duration_sec']) {
    const v = parseFloat(f.elements[n].value);
    if (Number.isFinite(v)) p[n] = v;
  }
  return p;
}

async function ejecutar() {
  if (S.trabajo) return;
  if (S.mision === 'custom') {
    const f = $('#mision-custom');
    if (!f.reportValidity()) return;
    S.params = leerParams();
  }
  const cuerpo = { mision: S.mision === 'custom' ? 'custom' : 'europa', propagador: S.propagador };
  if (S.mision === 'custom') cuerpo.params = S.params;
  const r = await api('/api/trabajo', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo) });
  if (!r.ok) {
    avisar(r.error || 'No se pudo lanzar la simulación.');
    if (r._status === 409 && r.trabajo) seguirTrabajo(r.trabajo.id, r.trabajo.tipo);
    return;
  }
  seguirTrabajo(r.id, r.tipo);
}

async function seguirTrabajo(id, tipo) {
  S.trabajo = { id, tipo };
  const esBench = tipo === 'bench_propagadores' || tipo === 'bench_cpu';
  $('#ejecutando').hidden = esBench;
  $('#aviso-vacio').hidden = true;
  $('#btn-ejecutar').disabled = true;
  $('#btn-ejecutar span').textContent = 'Ejecutando…';
  if (esBench && esModoExtra()) construirVistaRendimiento();
  try {
    for (;;) {
      const r = await api(`/api/trabajo/${id}`);
      if (!r.ok && r._status !== 200) { avisar(r.error || 'Se perdió el trabajo.'); break; }
      const txt = `${r.etapa}${r.etapa.endsWith('…') ? '' : '…'}`;
      $('#ejecutando-texto').textContent = txt;
      $('#ejecutando-tiempo').textContent = `${fmt(r.transcurrido, 0)} s`;
      const rp = $('#rend-progreso');
      if (rp) {
        rp.hidden = false;
        $('#rend-progreso-txt').textContent = txt;
        $('#rend-progreso-tiempo').textContent = `${fmt(r.transcurrido, 0)} s`;
        const pct = r.progreso != null ? Math.max(8, Math.round(r.progreso * 100)) : 25;
        $('#rend-progreso-barra').style.width = `${pct}%`;
      }
      if (r.estado === 'ok') {
        const res = r.resultado;
        if (tipo === 'bench_propagadores' || tipo === 'bench_cpu') {
          if (res?.rendimiento) S.datos.rendimiento = res.rendimiento;
          else await cargarRendimiento(true);
          avisar(tipo === 'bench_cpu' ? 'Escalado CPU completado.' : 'Comparativa de propagadores completada.', 'info');
          if (esModoExtra()) construirVistaRendimiento();
        } else if (tipo === 'custom') {
          S.datos.custom = res;
          avisar(`Simulación completada en ${fmt(res.t_ejecucion ?? res.elapsed_sec, 2)} s de GMAT (${res.propagador}).`, 'info');
          if (S.mision === 'custom') construirTodo();
        } else {
          S.datos.europa = res;
          S.datos.rendimiento = null;
          avisar(`Simulación completada en ${fmt(res.t_ejecucion ?? res.elapsed_sec, 2)} s de GMAT (${res.propagador}).`, 'info');
          if (S.mision === 'jupiter') construirTodo();
        }
        break;
      }
      if (r.estado === 'error' || r.estado === 'cancelado') {
        if (r.estado === 'error') avisar(`GMAT no pudo completar la simulación.\n${r.error}`);
        else avisar('Simulación cancelada.', 'info');
        break;
      }
      await sleep(400);
    }
  } finally {
    S.trabajo = null;
    $('#ejecutando').hidden = true;
    const rp = $('#rend-progreso');
    if (rp) rp.hidden = true;
    $('#btn-ejecutar').disabled = false;
    $('#btn-ejecutar span').textContent = 'Ejecutar en GMAT';
    if (esBench && esModoExtra()) construirVistaRendimiento();
    actualizarVacio();
    actualizarEstadoResultado();
  }
}

async function cancelarTrabajo(id) {
  await api(`/api/trabajo/${id}/cancelar`, { method: 'POST' });
}

// ---------------------------------------------------------------- Bucle principal
let _ultimo = performance.now();
function bucle(ahora) {
  const dt = Math.min(0.1, (ahora - _ultimo) / 1000);
  _ultimo = ahora;
  if (S.pantalla === 'sim' && !esModoExtra()) {
    const esc = S.escena;
    if (esc && S.playing) {
      S.t += (dt * esc.duracion * S.velocidad) / DURACION_BASE_S;
      if (S.t >= esc.duracion) { S.t = esc.duracion; pausar(); }
    }
    if (esc) esc.update(S.t);
    S.visor?.render(dt);
    actualizarHud();
  } else if (S.pantalla === 'menu' && !reducirMovimiento) {
    const t = ahora / 1000;
    menuMini.forEach((m) => m.render(t));
  }
  requestAnimationFrame(bucle);
}

// ---------------------------------------------------------------- Arranque
function rellenarParams(p) {
  const f = $('#mision-custom');
  for (const n of ['sma', 'ecc', 'inc', 'raan', 'aop', 'ta', 'duration_sec']) f.elements[n].value = String(p[n]);
}

const DEFAULTS_LOCAL = { sma: 7191.9388, ecc: 0.0245, inc: 12.85, raan: 306.61, aop: 314.19, ta: 99.89, duration_sec: 12000, epoch: '01 Jan 2026 11:59:28.000' };

async function iniciar() {
  S.defaults = { ...DEFAULTS_LOCAL };
  S.params = { ...DEFAULTS_LOCAL };
  rellenarParams(S.params);
  actualizarBotonesTema();
  crearBrillos();
  try {
    menuMini.push(new MiniPlaneta($('.tarjeta-jupiter canvas'), 'jupiter'), new MiniPlaneta($('.tarjeta-custom canvas'), 'custom'));
    menuMini.forEach((m) => m.render(0));
  } catch (e) { console.warn('Sin WebGL para el menú', e); }

  $$('.tarjeta').forEach((b) => b.addEventListener('click', () => abrirMision(b.dataset.mision)));
  const marco = $('.marco-jupiter');
  const acelerar = (v) => { if (menuMini[0]) menuMini[0].rapido = v; };
  ['pointerenter', 'focusin'].forEach((ev) => marco.addEventListener(ev, () => acelerar(true)));
  ['pointerleave', 'focusout'].forEach((ev) => marco.addEventListener(ev, () => acelerar(false)));
  $$('.btn-tema').forEach((b) => b.addEventListener('click', cambiarTema));
  $('#btn-menu').addEventListener('click', irMenu);
  $('#btn-play').addEventListener('click', () => (S.playing ? pausar() : reproducir()));
  $('#btn-reinicio').addEventListener('click', () => { S.t = 0; actualizarHud(true); });
  $('#sel-velocidad').addEventListener('change', (e) => { S.velocidad = parseFloat(e.target.value); });
  $$('#vistas button').forEach((b) => b.addEventListener('click', () => {
    $$('#vistas button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    S.visor?.vista(b.dataset.vista);
  }));
  $('#btn-rotar').addEventListener('click', (e) => {
    const on = e.currentTarget.getAttribute('aria-pressed') !== 'true';
    e.currentTarget.setAttribute('aria-pressed', String(on));
    if (S.visor) S.visor.controles.autoRotate = on;
  });
  $('#btn-zoom-mas').addEventListener('click', () => S.visor?.zoom(0.72));
  $('#btn-zoom-menos').addEventListener('click', () => S.visor?.zoom(1.38));
  $('#btn-encuadrar').addEventListener('click', () => S.visor?.encuadrar(S.escena?.radioEscena, true, S.escena?.centroEscena ?? new THREE.Vector3()));
  $('#btn-ejecutar').addEventListener('click', ejecutar);
  $('#btn-ejecutar-vacio').addEventListener('click', ejecutar);
  $('#btn-cancelar').addEventListener('click', () => S.trabajo && cancelarTrabajo(S.trabajo.id));
  $('#sel-propagador').addEventListener('change', async (e) => {
    S.propagador = e.target.value;
    if (S.mision === 'jupiter') {
      const r = await api(`/api/resultado?mision=europa&propagador=${encodeURIComponent(S.propagador)}`);
      if (r.ok) { S.datos.europa = r; construirTodo(); } else { actualizarEstadoResultado(); actualizarVacio(); }
    } else actualizarEstadoResultado();
  });
  $$('#mision-jupiter button').forEach((b) => b.addEventListener('click', async () => {
    if (S.modoJ === b.dataset.modo) return;
    S.modoJ = b.dataset.modo;
    $$('#mision-jupiter button').forEach((x) => x.setAttribute('aria-pressed', String(x === b)));
    if (S.modoJ === 'esfuerzo' || S.modoJ === 'paralelizacion') {
      await cargarRendimiento();
    } else {
      if (!S.datos.porkchop) api('/api/porkchop').then((d) => { S.datos.porkchop = d; dibujarPorkchop(); });
      if (!S.datos.europa && !S.datos.previa) await cargarResultadoJupiter();
    }
    construirTodo();
  }));
  const form = $('#mision-custom');
  form.addEventListener('submit', (e) => { e.preventDefault(); ejecutar(); });
  form.addEventListener('input', () => {
    clearTimeout(form._t);
    form._t = setTimeout(() => {
      if (!form.checkValidity()) return;
      const p = leerParams();
      if (p.sma * (1 - p.ecc) <= RT) return;
      S.params = p;
      if (S.mision === 'custom') construirTodo();
    }, 350);
  });
  const sl = $('#lt-slider');
  sl.addEventListener('input', () => {
    if (!S.escena) return;
    S.t = (parseFloat(sl.value) / 1000) * S.escena.duracion;
    actualizarHud(true);
  });
  $('#btn-panel').addEventListener('click', (e) => {
    const cuerpo = $('.sim-cuerpo');
    const oculto = cuerpo.classList.toggle('sin-panel');
    e.currentTarget.setAttribute('aria-expanded', String(!oculto));
    e.currentTarget.setAttribute('aria-label', oculto ? 'Mostrar resultados' : 'Ocultar resultados');
  });
  $$('dialog [data-cerrar]').forEach((b) => b.addEventListener('click', () => b.closest('dialog').close()));
  $('#btn-copiar-script').addEventListener('click', async () => {
    try { await navigator.clipboard.writeText($('#dlg-script-texto').textContent); avisar('Script copiado al portapapeles.', 'info'); }
    catch { avisar('El navegador no permite copiar; selecciona el texto y usa Ctrl+C.'); }
  });
  $('#toast-cerrar').addEventListener('click', () => { $('#toast').hidden = true; });
  document.addEventListener('keydown', (e) => {
    if (S.pantalla !== 'sim' || e.target.closest('input, select, textarea, dialog')) return;
    if (e.code === 'Space' && !e.target.closest('button')) { e.preventDefault(); S.playing ? pausar() : reproducir(); }
    if (e.code === 'Home') { S.t = 0; actualizarHud(true); }
  });
  let _rz;
  const _ro = new ResizeObserver(() => { clearTimeout(_rz); _rz = setTimeout(() => UI.graficas.forEach((g) => g.dibujar()), 120); });
  _ro.observe($('#panel'));
  _ro.observe($('#vista-rendimiento'));

  requestAnimationFrame(bucle);

  // Estado del servidor y MCP-GMAT
  const est = await api('/api/estado');
  S.estado = est;
  const sel = $('#sel-propagador');
  const props = est.propagadores ?? [{ valor: 'RungeKutta89', etiqueta: 'RungeKutta89' }];
  sel.replaceChildren(...props.map((p) => el('option', { value: p.valor, text: p.etiqueta, selected: p.valor === S.propagador })));
  if (est.defaults && !S.datos.custom) {
    S.defaults = { ...DEFAULTS_LOCAL, ...est.defaults };
    S.params = { ...S.defaults };
    rellenarParams(S.params);
  }
  const estado = $('#estado-mcp');
  if (!est.ok) {
    estado.className = 'estado error';
    estado.lastElementChild.textContent = est.error || 'No se pudo contactar con web_app.py.';
  } else if (est.mcp?.ok) {
    estado.className = 'estado ok';
    estado.lastElementChild.textContent = `MCP-GMAT listo con el perfil ${est.mcp.perfiles[0]}`;
  } else {
    estado.className = 'estado error';
    estado.lastElementChild.textContent = `MCP-GMAT no está listo: ${est.mcp?.error ?? 'sin detalles'}`;
  }
  // Retoma trabajos que siguieran en marcha (p. ej. tras recargar la página)
  const activos = est.trabajos_activos ?? {};
  if (activos.gmat) seguirTrabajo(activos.gmat.id, activos.gmat.tipo);
}

iniciar();
