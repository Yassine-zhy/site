// FinVeille — le studio photo des maquettes (guide 61) : ce qui fait qu'un objet a l'air vrai.
//
// Un métal n'a pas de couleur propre : il montre la pièce autour de lui. Les maquettes sont donc éclairées comme un
// produit chez un photographe (de grands panneaux lumineux dans une pièce sombre), ou comme une ville dehors (un ciel).
// S'y ajoutent des matières complètes (couleur, relief et brillance dessinés ensemble) et une ombre de contact.
//
// Une maquette le demande en rendant `studio: "studio"` ou `studio: "sky"` ; vitrines.js règle alors le rendu.

import * as THREE from "./three.module.min.js";
import { isPhone } from "./phone.js";

const VERSION = new URL(import.meta.url).search;
export const asset = (name) => new URL(`./img/${name}${VERSION}`, import.meta.url).href;

// --- La pièce qui se reflète dans les objets -------------------------------------------------------------------------
function panel(scene, color, power, w, h, pos) {
  const m = new THREE.Mesh(new THREE.PlaneGeometry(w, h),
    new THREE.MeshBasicMaterial({ color: new THREE.Color(color).multiplyScalar(power), side: THREE.DoubleSide }));
  m.position.set(...pos);
  m.lookAt(0, 0, 0);
  scene.add(m);
}
function dome(scene, stops) {   // un dégradé du bas (−1) vers le haut (+1) : [hauteur, couleur, intensité]
  const geo = new THREE.SphereGeometry(40, 32, 48), p = geo.attributes.position, col = new Float32Array(p.count * 3);
  const list = stops.map(([y, c, k]) => [y, new THREE.Color(c).multiplyScalar(k)]), c = new THREE.Color();
  for (let i = 0; i < p.count; i++) {
    const y = p.getY(i) / 40;
    let j = 0;
    while (j < list.length - 2 && y > list[j + 1][0]) j++;
    const [a, ca] = list[j], [b, cb] = list[j + 1];
    c.copy(ca).lerp(cb, Math.min(1, Math.max(0, (y - a) / (b - a)))).toArray(col, i * 3);
  }
  geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
  scene.add(new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide })));
}
export function environment(renderer, kind, dark) {
  const scene = new THREE.Scene();
  if (kind === "sky") {
    dome(scene, dark
      ? [[-1, 0x0a0b10, 1], [-0.05, 0x1a1a22, 1], [0.02, 0x6b5a5c, 0.9], [0.18, 0x2c3a63, 0.9], [1, 0x0b1230, 1]]
      : [[-1, 0x8c877c, 0.8], [-0.03, 0xb9b4a8, 0.9], [0.03, 0xf4f1ea, 1.5], [0.3, 0xc6d8ea, 1.25], [1, 0x7fa3cb, 1.05]]);
    panel(scene, dark ? 0x8fa6e8 : 0xfff0d8, dark ? 3 : 16, 7, 7, [-18, 22, 14]);
  } else {
    dome(scene, dark
      ? [[-1, 0x15171d, 1], [-0.1, 0x2b2f39, 1], [0.4, 0x4a5160, 1], [1, 0x5a6272, 1]]
      : [[-1, 0x8f8d88, 0.7], [-0.1, 0xb4b6ba, 0.75], [0.4, 0xd4d8de, 0.8], [1, 0xf2f4f7, 0.95]]);
    const k = dark ? 1 : 1.15;
    panel(scene, 0xfff3e2, 9 * k, 16, 9, [-7, 17, 9]);      // la grande boîte à lumière, au-dessus à gauche
    panel(scene, 0xffffff, 7 * k, 3, 18, [-19, 4, 5]);      // une bande verticale à gauche : la ligne claire des métaux
    panel(scene, 0xcfdcff, 8 * k, 4, 16, [18, 5, -5]);      // à droite et derrière, plus froide : la silhouette
    panel(scene, 0xffe9cf, 3.2 * k, 5, 12, [-8, 5, 21]);    // devant, à gauche : la face des objets passe du clair à l'ombre
    panel(scene, 0xfff6ea, 1.5 * k, 9, 6, [9, 1, 21]);
    panel(scene, 0xe6ebf5, 1.1 * k, 26, 7, [0, 10, -22]);   // au fond : ce que montrent les surfaces à plat vues d'en haut
  }
  const pmrem = new THREE.PMREMGenerator(renderer);
  const texture = pmrem.fromScene(scene, 0.015).texture;
  pmrem.dispose();
  scene.traverse((o) => { o.geometry?.dispose(); o.material?.dispose(); });
  return texture;
}

// La lumière directe : elle porte l'ombre. Le reste vient de la pièce (environment).
export function keyLight(scene, pal, { reach = 5, at = [-5, 10, 6], power = 1, color = null, map = 2048 } = {}) {
  const phone = isPhone();
  const key = new THREE.DirectionalLight(color ?? (pal.dark ? 0xffeedd : 0xfff5e8), (pal.dark ? 1.5 : 1.9) * power);
  key.position.set(...at);
  key.castShadow = true;
  key.shadow.mapSize.set(phone ? 512 : map, phone ? 512 : map);
  Object.assign(key.shadow.camera, { left: -reach, right: reach, top: reach, bottom: -reach, near: 0.5, far: 60 });
  key.shadow.bias = -0.0003;
  key.shadow.normalBias = 0.02;
  key.shadow.radius = phone ? 2 : 5;
  scene.add(key);
  return key;   // skyline.js fige ses ombres quand seules les voitures bougent
}

// --- L'objet touche la page : son ombre portée, et une ombre de contact plus dense juste dessous ----------------------
let blob = null;
function blobTexture() {
  if (blob) return blob;
  const c = document.createElement("canvas");
  c.width = c.height = 256;
  const x = c.getContext("2d"), g = x.createRadialGradient(128, 128, 0, 128, 128, 128);
  for (let i = 0; i <= 12; i++) { const r = i / 12; g.addColorStop(r, `rgba(0,0,0,${Math.pow(1 - r, 1.8).toFixed(3)})`); }
  x.fillStyle = g;
  x.fillRect(0, 0, 256, 256);
  return (blob = new THREE.CanvasTexture(c));
}
export function ground(pal, w, d, { cast = 1 } = {}) {
  const g = new THREE.Group(), size = Math.max(w, d) * 3;
  const catcher = new THREE.Mesh(new THREE.PlaneGeometry(size, size).rotateX(-Math.PI / 2),
    new THREE.ShadowMaterial({ opacity: (pal.dark ? 0.45 : 0.16) * cast }));
  catcher.receiveShadow = true;
  catcher.position.y = -0.002;
  const contact = new THREE.Mesh(new THREE.PlaneGeometry(w * 1.5, d * 1.5).rotateX(-Math.PI / 2),
    new THREE.MeshBasicMaterial({ map: blobTexture(), transparent: true, depthWrite: false, opacity: pal.dark ? 0.7 : 0.38 }));
  contact.position.y = -0.004;
  catcher.raycast = contact.raycast = () => {};
  g.userData.floor = true;   // caché dans le reflet (Mirror)
  g.add(catcher, contact);
  return g;
}

// --- Les matières ----------------------------------------------------------------------------------------------------
export const METALS = { gold: 0xf2b84b, silver: 0xd9dce1, bronze: 0xc98252, brass: 0xc9a05a, steel: 0xaab0b8 };
export function metal(name, rough = 0.25, o = {}) {
  return new THREE.MeshPhysicalMaterial({ color: METALS[name] ?? name, metalness: 1, roughness: rough, envMapIntensity: 1.1, ...o });
}
export function enamel(color, o = {}) {   // un émail : une couleur franche sous une couche de verre
  return new THREE.MeshPhysicalMaterial({ color, roughness: 0.35, metalness: 0, clearcoat: 1, clearcoatRoughness: 0.06, ...o });
}
export const session = (pal, c) => (c ?? 0) >= 0 ? (pal.dark ? 0x25b863 : 0x178a47) : (pal.dark ? 0xf04b44 : 0xcf342c);

export function canvas(w, h, draw) {
  const c = document.createElement("canvas");
  c.width = w; c.height = h;
  draw(c.getContext("2d", { willReadFrequently: true }), w, h);
  return c;
}
export function texture(c, { srgb = false, repeat = false } = {}) {
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.anisotropy = 8;
  return t;
}
// Un dessin en niveaux de gris (blanc : haut) devient une carte de relief : chaque pixel dit vers où penche la surface.
// Plus net que bumpMap, et lissé de loin par les mipmaps.
export function normalMap(c, strength = 2, repeat = false) {
  const w = c.width, h = c.height, src = c.getContext("2d", { willReadFrequently: true }).getImageData(0, 0, w, h).data;
  const out = canvas(w, h, (x) => {
    const img = x.createImageData(w, h), at = (i, j) => src[(((j + h) % h) * w + (i + w) % w) * 4] / 255;
    for (let j = 0, k = 0; j < h; j++) for (let i = 0; i < w; i++, k += 4) {
      const dx = (at(i - 1, j) - at(i + 1, j)) * strength, dy = (at(i, j + 1) - at(i, j - 1)) * strength;
      const n = 1 / Math.sqrt(dx * dx + dy * dy + 1);
      img.data[k] = (dx * n * 0.5 + 0.5) * 255;
      img.data[k + 1] = (dy * n * 0.5 + 0.5) * 255;
      img.data[k + 2] = (n * 0.5 + 0.5) * 255;
      img.data[k + 3] = 255;
    }
    x.putImageData(img, 0, 0);
  });
  return texture(out, { repeat });
}

// Le noyer : des veines étirées, dessinées une fois. Les coordonnées de texture suivent le plan de la planche (planar).
let grain = null;
export function walnut(pal, rnd) {
  grain ??= canvas(512, 512, (x) => {
    x.fillStyle = "#6a432a";
    x.fillRect(0, 0, 512, 512);
    for (let i = 0; i < 420; i++) {
      const y = rnd() * 512, a = 0.05 + rnd() * 0.16, bend = 6 + rnd() * 16, p = rnd() * 6;
      x.strokeStyle = rnd() < 0.62 ? `rgba(38,20,10,${a})` : `rgba(190,130,84,${a * 0.8})`;
      x.lineWidth = 0.6 + rnd() * 2.6;
      x.beginPath();
      for (let u = 0; u <= 512; u += 32) x.lineTo(u, y + Math.sin(u / 512 * Math.PI * 2 + p) * bend);
      x.stroke();
    }
  });
  const map = texture(grain, { srgb: true, repeat: true });
  return new THREE.MeshPhysicalMaterial({ map, color: pal.dark ? 0xb8a898 : 0xffffff, roughness: 0.42, clearcoat: 0.5, clearcoatRoughness: 0.25 });
}
export function planar(geo, scale = 0.4) {
  const p = geo.attributes.position, uv = geo.attributes.uv;
  for (let i = 0; i < p.count; i++) uv.setXY(i, (p.getX(i) + p.getY(i) * 0.3) * scale, p.getZ(i) * scale);
  return geo;
}
// Une pièce tournée : le profil [rayon, hauteur] ; les angles restent vifs (chaque segment a ses propres normales)
export function turned(points, material, seg = 128) {
  const sharp = [];
  points.forEach((p, i) => { sharp.push(p); if (i && i < points.length - 1) sharp.push([p[0], p[1] + 1e-5]); });
  return new THREE.Mesh(new THREE.LatheGeometry(sharp.map(([x, y]) => new THREE.Vector2(x, y)), seg), material);
}
export function shadows(root, cast = true) {
  root.traverse((m) => { if (m.isMesh) { m.castShadow = cast; m.receiveShadow = true; } });
  return root;
}

// --- Le lointain se perd dans la page (étape 63) -----------------------------------------------------------------------
// Pas une brume d'une couleur donnée : la matière elle-même devient transparente avec la distance, donc le décor se
// dissout dans le fond du bloc, quel que soit le thème. `veil.value` : [début, fin] en distance à la caméra.
export function dissolve(root, veil) {
  root.traverse((o) => {
    for (const m of [].concat(o.material || [])) {
      if (m.userData.veiled) continue;
      m.userData.veiled = true;
      m.onBeforeCompile = (shader) => {
        shader.uniforms.fvVeil = veil;
        shader.fragmentShader = shader.fragmentShader.replace("void main() {", "uniform vec2 fvVeil;\nvoid main() {")
          .replace("#include <dithering_fragment>", `#include <dithering_fragment>
          gl_FragColor *= 1.0 - smoothstep(fvVeil.x, fvVeil.y, 1.0 / gl_FragCoord.w);`);
      };
      m.customProgramCacheKey = () => "fv-veil";
      m.needsUpdate = true;
    }
  });
}

// --- Le sol poli (étape 63) : l'objet s'y reflète ------------------------------------------------------------------------
// Un reflet dans un sol plat, c'est l'objet retourné sous le sol, vu par la même caméra : on le dessine à part, plus petit,
// puis le sol le montre, un peu flou et de plus en plus effacé loin de l'objet.
export class Mirror {
  constructor(scene, pivot, dark) {
    Object.assign(this, { scene, pivot });
    this.target = new THREE.WebGLRenderTarget(2, 2, { type: THREE.HalfFloatType, samples: 2 });
    this.material = new THREE.ShaderMaterial({
      transparent: true, depthWrite: false, premultipliedAlpha: true, toneMapped: false,
      uniforms: { map: { value: this.target.texture }, size: { value: new THREE.Vector2(1, 1) }, power: { value: dark ? 0.34 : 0.2 } },
      vertexShader: "varying vec2 at; void main() { at = position.xz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
      fragmentShader: `uniform sampler2D map; uniform vec2 size; uniform float power; varying vec2 at;
        void main() {
          vec2 uv = gl_FragCoord.xy / size, px = 1.6 / size; vec4 sum = vec4(0.0);
          for (int i = -2; i <= 2; i++) for (int j = -2; j <= 2; j++) sum += texture2D(map, uv + vec2(i, j) * px);
          gl_FragColor = sum / 25.0 * power * (1.0 - smoothstep(2.0, 7.0, length(at)));
        }`,
    });
    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(40, 40).rotateX(-Math.PI / 2).translate(0, -0.006, 0), this.material);
    this.floor.renderOrder = -1;
    this.floor.raycast = () => {};
    scene.add(this.floor);
  }
  draw(renderer, camera) {
    const size = renderer.getDrawingBufferSize(this.material.uniforms.size.value), grounds = [], shadow = renderer.shadowMap;
    this.target.setSize(Math.ceil(size.x / 2), Math.ceil(size.y / 2));
    this.pivot.traverse((o) => { if (o.userData.floor && o.visible) { o.visible = false; grounds.push(o); } });
    this.floor.visible = false;
    const auto = shadow.autoUpdate, y = this.pivot.scale.y;
    shadow.autoUpdate = false;
    this.pivot.scale.y = -y;
    renderer.setRenderTarget(this.target);
    renderer.clear();
    renderer.render(this.scene, camera);
    renderer.setRenderTarget(null);
    this.pivot.scale.y = y;
    shadow.autoUpdate = auto;
    this.floor.visible = true;
    grounds.forEach((o) => { o.visible = true; });
  }
  dispose() { this.target.dispose(); }
}
