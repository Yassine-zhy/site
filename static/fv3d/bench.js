// FinVeille — l'établi (guide 62) : les gestes communs à toutes les maquettes (découper, tourner, graver, imprimer).

import { THREE, RoundedBoxGeometry, random } from "./kit.js";
import { metal, walnut, planar, turned, canvas, texture } from "./studio.js";

export const FONT = "Inter, \"Helvetica Neue\", Arial, sans-serif", SERIF = "\"Playfair Display\", Georgia, \"Times New Roman\", serif";
export const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
const NN = "\u202f";   // l'espace fine insécable : avant % et €, et entre les milliers
export const fr = (v, d = 0) => {   // un nombre à la française : 16 289 ou 1,20
  const [int, dec] = Math.abs(v).toFixed(d).split(".");
  return `${v < 0 ? "−" : ""}${int.replace(/\B(?=(\d{3})+(?!\d))/g, NN)}${dec ? `,${dec}` : ""}`;
};
export const unit = (v, u, d = 0) => `${fr(v, d)}${NN}${u}`;
export const pct = (v, d = 2) => `${v > 0 ? "+" : ""}${unit(v, "%", d)}`;
export const at = (m, x, y, z) => { m.position.set(x, y, z); return m; };
export const part = (geo, m) => { const o = new THREE.Mesh(geo, m); o.castShadow = o.receiveShadow = true; return o; };
export const mix = (a, b, k) => new THREE.Color(a).lerp(new THREE.Color(b), k);
export const box = (w, h, d, r = 0.03) =>
  new RoundedBoxGeometry(w, h, d, 3, Math.max(1e-4, Math.min(r, w / 2 - 1e-4, h / 2 - 1e-4, d / 2 - 1e-4)));
export const lathe = (points, m, seg = 96) => part(new THREE.LatheGeometry(points.map(([r, y]) => new THREE.Vector2(r, y)), seg), m);
export const tour = (points, m, seg = 96) => { const o = turned(points, m, seg); o.castShadow = o.receiveShadow = true; return o; };
export function roundedRect(w, h, r) {   // un rectangle aux angles arrondis, centré sur l'origine
  const s = new THREE.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y);
  s.lineTo(x + w - r, y); s.absarc(x + w - r, y + r, r, -Math.PI / 2, 0);
  s.lineTo(x + w, y + h - r); s.absarc(x + w - r, y + h - r, r, 0, Math.PI / 2);
  s.lineTo(x + r, y + h); s.absarc(x + r, y + h - r, r, Math.PI / 2, Math.PI);
  s.lineTo(x, y + r); s.absarc(x + r, y + r, r, Math.PI, Math.PI * 1.5);
  return s;
}
// Découper une forme dans l'épaisseur, bords adoucis. Deux points confondus feraient une encoche dans le biseau : on les ôte.
const clean = (pts) => pts.filter((p, i) => p.distanceTo(pts[(i + 1) % pts.length]) > 1e-4);
function tidy(shape, curve) {
  const { shape: outer, holes } = shape.extractPoints(curve), s = new THREE.Shape(clean(outer));
  s.holes = holes.map((h) => new THREE.Path(clean(h)));
  return s;
}
export const extrude = (shape, depth, bevel = 0.02, curve = 12) => new THREE.ExtrudeGeometry(tidy(shape, curve),
  { depth: Math.max(0.001, depth - 2 * bevel), bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelOffset: -bevel, bevelSegments: 3, curveSegments: curve })
  .translate(0, 0, bevel);
export function rod(a, b, r, m, seg = 20) {   // une tige entre deux points
  const A = V3(...a), B = V3(...b), o = part(new THREE.CylinderGeometry(r, r, A.distanceTo(B), seg), m);
  o.position.copy(A).add(B).multiplyScalar(0.5);
  o.quaternion.setFromUnitVectors(V3(0, 1, 0), B.sub(A).normalize());
  return o;
}
export const tube = (points, r, m, seg = 80) => part(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map((p) => V3(...p))), seg, r, 12), m);
export function screw(m, r = 0.05) {   // une vis à tête fendue, tête vers +y
  const g = new THREE.Group(), dark = new THREE.MeshStandardMaterial({ color: 0x14110d, roughness: 0.9 });
  g.add(lathe([[0, r * 0.6], [r * 0.7, r * 0.5], [r, r * 0.15], [r, 0]].reverse(), m, 28), at(part(new THREE.BoxGeometry(r * 1.5, r * 0.1, r * 0.2), dark), 0, r * 0.58, 0));
  g.rotation.y = r * 77;
  return g;
}
// Le survol : chaque pièce `it` (groupe `g`, hauteur de repos `y0`) se soulève doucement ; vrai tant qu'elle bouge.
export function hoverStep(items, hover, dt, lift = 0.12) {
  let moving = false;
  const k = 1 - Math.exp(-dt * 12);
  for (const it of items) {
    const target = it === hover ? lift : 0, now = it.lift ?? 0;
    if (Math.abs(now - target) > 0.002) { it.lift = now + (target - now) * k; moving = true; } else it.lift = target;
    it.g.position.y = (it.y0 ?? 0) + it.lift;
  }
  return moving;
}

// Un socle de noyer à bord adouci, avec un filet de laiton incrusté ; le dessus est à y = h.
export function woodBase(pal, w, d, h = 0.18, { r = 0.06, inlay = true } = {}) {
  const g = new THREE.Group();
  g.add(part(planar(box(w, h, d, r), 0.28).translate(0, h / 2, 0), walnut(pal, random(5))));
  if (inlay) {
    const s = roundedRect(w - 0.24, d - 0.24, 0.05);
    s.holes.push(new THREE.Path(roundedRect(w - 0.3, d - 0.3, 0.04).getPoints(6)));
    const line = part(new THREE.ShapeGeometry(s, 6).rotateX(-Math.PI / 2), metal("brass", 0.3));
    line.castShadow = false;
    g.add(at(line, 0, h + 0.002, 0));
  }
  return g;
}
// De l'encre (ou une gravure noircie) posée sur une surface : seul le dessin est visible, et il reçoit la lumière.
export function ink(w, h, draw, { color = "#1d1710", px = 220, rough = 0.8, m = {} } = {}) {
  const t = texture(canvas(Math.min(4096, Math.round(w * px)), Math.round(h * px), (x, cw, ch) => { x.fillStyle = x.strokeStyle = color; draw(x, cw, ch); }), { srgb: true });
  const o = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshStandardMaterial({ map: t, transparent: true, depthWrite: false, roughness: rough,
    polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2, ...m }));
  o.receiveShadow = true;
  o.raycast = () => {};
  return o;
}
export const words = (text, { size = 0.6, weight = 700, font = FONT, space = 0 } = {}) => (x, w, h) => {
  x.font = `${weight} ${h * size}px ${font}`;
  x.letterSpacing = `${h * space}px`;
  x.textAlign = "center"; x.textBaseline = "middle";
  x.fillText(text, w / 2 + h * space / 2, h * 0.53);
};
// Une règle de laiton inclinée vers nous, graduée et gravée. `items` : [{ x (depuis le centre), text, major }].
export function ruler(length, items, { depth = 0.42, size = 0.6 } = {}) {
  const outer = new THREE.Group(), g = new THREE.Group();
  outer.add(g);
  g.rotation.x = 0.6;
  g.add(part(box(length, 0.06, depth, 0.02), metal("brass", 0.34)));
  const marks = ink(length, depth, (x, w, h) => {
    x.textAlign = "center"; x.textBaseline = "middle";
    for (const it of items) {
      const p = (it.x / length + 0.5) * w;
      x.fillRect(p - 1.5, h * 0.05, 3, h * (it.major ? 0.24 : 0.14));
      if (it.text) { x.font = `700 ${h * size * 0.9}px ${FONT}`; x.fillText(it.text, p, h * 0.64); }
    }
  }, { px: 260 });
  marks.rotation.x = -Math.PI / 2;
  g.add(at(marks, 0, 0.032, 0));
  return outer;
}
// Le bord d'un bloc de feuilles : des filets fins, selon la hauteur.
export function sheets(geo, scale = 6) {
  const p = geo.attributes.position, uv = geo.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) + p.getZ(i), p.getY(i) * scale);
  return geo;
}
export function pageEdge(pal) {
  const rnd = random(5);
  const c = canvas(64, 256, (x) => {
    x.fillStyle = "#efe7d6"; x.fillRect(0, 0, 64, 256);
    for (let y = 0; y < 256; y += 5) { x.fillStyle = `rgba(110,88,58,${0.15 + rnd() * 0.4})`; x.fillRect(0, y, 64, 1.6); }
  });
  return new THREE.MeshStandardMaterial({ map: texture(c, { srgb: true, repeat: true }), roughness: 0.95, color: pal.dark ? 0xd2ccc0 : 0xffffff });
}
export function paperMat(pal, w, h, draw, o = {}) {   // une feuille imprimée
  const t = texture(canvas(w, h, (x) => { x.fillStyle = o.stock ?? "#f5f0e4"; x.fillRect(0, 0, w, h); draw(x, w, h); }), { srgb: true });
  return new THREE.MeshStandardMaterial({ map: t, roughness: 0.92, color: pal.dark ? 0xd6d3cc : 0xffffff, side: THREE.DoubleSide, ...o.m });
}
let weave = null;
export function cloth(color, o = {}) {   // une toile de relieur : la trame du tissu, très fine
  weave ??= canvas(128, 128, (x) => {
    const r = random(9);
    for (let j = 0; j < 32; j++) for (let i = 0; i < 32; i++) { const g = ((i + j) % 2 ? 150 : 95) + r() * 40; x.fillStyle = `rgb(${g},${g},${g})`; x.fillRect(i * 4, j * 4, 4, 4); }
  });
  const t = texture(weave, { repeat: true });
  t.repeat.set(5, 5);
  return new THREE.MeshStandardMaterial({ color, roughness: 0.88, bumpMap: t, bumpScale: 0.6, ...o });
}
export const leather = (color, o = {}) => new THREE.MeshPhysicalMaterial({ color, roughness: 0.55, clearcoat: 0.25, clearcoatRoughness: 0.5, ...o });
export const china = (color = 0xf1efe9) => new THREE.MeshPhysicalMaterial({ color, roughness: 0.28, clearcoat: 1, clearcoatRoughness: 0.05 });
export const glassMat = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0xffffff, transparent: true, opacity: 0.14, roughness: 0.02, metalness: 0,
  clearcoat: 1, clearcoatRoughness: 0.02, depthWrite: false, envMapIntensity: 1.6, ...o });
export function glasses(m) {   // une paire de lunettes, posée à plat : deux verres, un pont, deux branches repliées
  const g = new THREE.Group(), rim = roundedRect(0.62, 0.48, 0.2);
  rim.holes.push(new THREE.Path(roundedRect(0.54, 0.4, 0.17).getPoints(10)));
  for (const s of [-1, 1]) {
    const f = new THREE.Group();
    f.add(part(extrude(rim, 0.05, 0.012), m));
    const lens = new THREE.Mesh(new THREE.ShapeGeometry(roundedRect(0.55, 0.41, 0.17)), glassMat({ opacity: 0.18 }));
    lens.position.z = 0.025;
    f.add(lens);
    g.add(at(f, s * 0.39, 0, 0));
    g.add(tube([[s * 0.68, 0.1, 0.02], [s * 0.72, 0.1, -0.1], [s * 0.6, 0.02, -0.24], [-s * 0.1, 0.0, -0.27 - (s > 0 ? 0.05 : 0)], [-s * 0.55, -0.1, -0.2]], 0.021, m, 48));
  }
  g.add(tube([[-0.1, 0.05, 0.03], [0, 0.09, 0.05], [0.1, 0.05, 0.03]], 0.022, m, 16));
  return g;
}
