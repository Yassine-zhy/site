// FinVeille — le quartier d'affaires de l'accueil, refait à l'étape 61.
//
// Les entreprises du jour au premier rang (la hauteur : leur taille ; le couronnement vert ou rouge : leur séance), les
// autres valeurs de la zone derrière. Les pieds, les sommets, les voitures, les arbres et les lampadaires sont modelés
// dans Blender (tools/blender/city.py) ; les façades sont tendues ici entre le pied et le sommet, à la bonne hauteur.

import { THREE, RoundedBoxGeometry, signed, phase, random, tag, pickFrom } from "./kit.js";
import { GLTFLoader } from "./addons/GLTFLoader.js";
import { isPhone } from "./phone.js";
import { asset, keyLight, metal, session, canvas, texture, normalMap, dissolve } from "./studio.js";

// --- Les pièces de Blender, chargées une fois : { nom : [{ geo, mat }] } ---------------------------------------------
let kitPromise = null;
export function cityKit() {
  return (kitPromise ??= new GLTFLoader().loadAsync(asset("city.glb")).then((file) => {
    const kit = {};
    for (const node of file.scene.children) {
      kit[node.name] = [];
      node.traverse((m) => { if (m.isMesh) kit[node.name].push({ geo: m.geometry, mat: m.material.name }); });
    }
    return kit;
  }).catch((e) => { kitPromise = null; throw e; }));
}

// --- Les façades : couleur, relief, brillance et lumières dessinés sur la même trame de fenêtres ------------------------
const CELL = 0.165, TILE = 8, LIGHTS = 16;   // un étage ; les étages d'un carreau de façade ; ceux d'un carreau de lumières
// pour chaque type : le vitrage dans une trame (x, y, largeur, hauteur, de 0 à 1) et les couleurs
const FACADES = {
  glass: { pane: [0.05, 0.2, 0.9, 0.76], wall: "#8f979f", glass: "#b3c6d0", wallMetal: 0.8, wallRough: 0.35 },
  stone: { pane: [0.24, 0.17, 0.52, 0.66], wall: "#d6cab4", glass: "#8a9ca8", wallMetal: 0, wallRough: 0.85 },
  bands: { pane: [0, 0.34, 1, 0.52], wall: "#dcdcd8", glass: "#93a8b2", wallMetal: 0, wallRough: 0.6 },
  fins: { pane: [0.16, 0.08, 0.68, 0.84], wall: "#c4a27a", glass: "#7d8d95", wallMetal: 0.7, wallRough: 0.4 },
};
const drawn = new Map();
const keep = (key, make) => { if (!drawn.has(key)) drawn.set(key, make()); return drawn.get(key); };
function facadeCanvases(kind) {
  return keep(kind, () => {
    const f = FACADES[kind], S = 512, c = S / TILE, [px, py, pw, ph] = f.pane;
    const cells = (x, draw) => { for (let j = 0; j < TILE; j++) for (let i = 0; i < TILE; i++) draw(i * c + px * c, j * c + py * c, pw * c, ph * c, x); };
    const color = canvas(S, S, (x) => {
      const rnd = random(kind.length * 31 + 5);
      x.fillStyle = f.wall; x.fillRect(0, 0, S, S);
      for (let j = 0; j < TILE; j++) for (let i = 0; i < TILE; i++) {   // des panneaux, jamais tout à fait de la même teinte
        x.fillStyle = `rgba(${rnd() < 0.5 ? "0,0,0" : "255,255,255"},${rnd() * 0.07})`; x.fillRect(i * c, j * c, c, c);
      }
      cells(x, (a, b, w, h) => {
        x.fillStyle = f.glass; x.fillRect(a, b, w, h);
        x.fillStyle = `rgba(${rnd() < 0.5 ? "10,25,40" : "225,240,250"},${rnd() * 0.16})`; x.fillRect(a, b, w, h);
        if (rnd() < 0.3) { x.fillStyle = "rgba(236,232,222,0.5)"; x.fillRect(a, b, w, h * (0.2 + rnd() * 0.4)); }   // un store baissé
        x.fillStyle = "rgba(0,0,0,0.35)"; x.fillRect(a, b, w, 3);   // l'ombre du linteau
        x.fillStyle = "rgba(20,26,32,0.6)"; x.fillRect(a + w / 2 - 1, b, 2, h);
      });
    });
    const height = canvas(S, S, (x) => {
      x.fillStyle = "#fff"; x.fillRect(0, 0, S, S);
      cells(x, (a, b, w, h) => { x.fillStyle = "#555"; x.fillRect(a, b, w, h); x.fillStyle = "#999"; x.fillRect(a + w / 2 - 1, b, 2, h); });
      if (kind !== "stone") return;
      x.fillStyle = "#c4c4c4";
      for (let j = 0; j < TILE; j++) x.fillRect(0, j * c, S, 2);
    });
    const orm = canvas(S, S, (x) => {   // vert : rugosité ; bleu : métal (le verre reflète le ciel comme un miroir teinté)
      x.fillStyle = `rgb(255,${f.wallRough * 255},${f.wallMetal * 255})`; x.fillRect(0, 0, S, S);
      cells(x, (a, b, w, h) => { x.fillStyle = "rgb(255,28,225)"; x.fillRect(a, b, w, h); });
    });
    return { color, height, orm };
  });
}
function lightsCanvas(kind) {   // la nuit : des étages encore au travail, des bureaux éteints, des lumières plus ou moins chaudes
  return keep(`lights-${kind}`, () => canvas(512, 512, (x, S) => {
    const rnd = random(kind.length * 7 + 2), c = S / LIGHTS, [px, py, pw, ph] = FACADES[kind].pane;
    x.fillStyle = "#000"; x.fillRect(0, 0, S, S);
    for (let j = 0; j < LIGHTS; j++) {
      const busy = rnd() < 0.2 ? 0.88 : 0.12 + rnd() * 0.32;
      for (let i = 0; i < LIGHTS; i++) {
        if (rnd() > busy) continue;
        const a = i * c + px * c, b = j * c + py * c, w = pw * c, h = ph * c, l = 0.3 + rnd() * 0.7;
        const [r, g, u] = rnd() < 0.75 ? [255, 206, 142] : [224, 232, 255];
        const s = x.createLinearGradient(0, b, 0, b + h);   // plus clair près du plafond
        s.addColorStop(0, `rgba(${r},${g},${u},${l})`);
        s.addColorStop(1, `rgba(${r * 0.7},${g * 0.6},${u * 0.5},${l * 0.6})`);
        x.fillStyle = s; x.fillRect(a, b, w, h);
        x.fillStyle = "rgba(0,0,0,0.6)"; x.fillRect(a + w / 2 - 0.5, b, 1, h);
        if (rnd() < 0.35) x.fillRect(a + rnd() * w * 0.6, b + h * 0.55, w * 0.3, h * 0.45);   // un meuble, quelqu'un
      }
    }
  }));
}

// --- Les formes ------------------------------------------------------------------------------------------------------
const STYLES = [["setback", "stone"], ["round", "glass"], ["slant", "bands"], ["fins", "fins"], ["circle", "glass"], ["taper", "glass"], ["round", "bands"], ["setback", "fins"]];
const CURB = 0.035;   // la hauteur d'un trottoir
const PLAN = { setback: "square", round: "round", fins: "chamfer", taper: "square", circle: "circle", slant: "square", plain: "square" };
const CROWN = { setback: 1.57, round: 0.24, fins: 0.44, taper: 0.97, circle: 0.18, slant: 0.68, plain: 0.16 };
function outline(plan) {   // les mêmes contours que dans tools/blender/city.py, dans le sens où la façade regarde dehors
  const r = 0.5, pts = [];
  if (plan === "square") return [[-r, r], [r, r], [r, -r], [-r, -r]];
  if (plan === "chamfer") { const c = 0.17; return [[-r + c, r], [r - c, r], [r, r - c], [r, -r + c], [r - c, -r], [-r + c, -r], [-r, -r + c], [-r, r - c]]; }
  if (plan === "round") {
    const c = 0.3;
    for (const [q, [sx, sz]] of [[1, 1], [1, -1], [-1, -1], [-1, 1]].entries()) for (let i = 0; i < 7; i++) {
      const a = Math.PI / 2 - q * Math.PI / 2 - i / 6 * Math.PI / 2;
      pts.push([sx * (r - c) + Math.cos(a) * c, sz * (r - c) + Math.sin(a) * c]);
    }
    return pts;
  }
  for (let i = 0; i < 48; i++) pts.push([Math.cos(-i / 48 * Math.PI * 2) * r, Math.sin(-i / 48 * Math.PI * 2) * r]);
  return pts;
}
// Le fût d'une tour : chaque pan compte un nombre entier de fenêtres, et chaque tour part d'un autre coin du dessin.
function shaft(plan, w, d, h, shift) {
  const pts = outline(plan).map(([x, z]) => [x * w, z * d]), n = pts.length, smooth = n > 8, pos = [], nor = [], uv = [], idx = [];
  const len = pts.map((p, i) => { const q = pts[(i + 1) % n]; return Math.hypot(q[0] - p[0], q[1] - p[1]); });
  const total = len.reduce((a, b) => a + b, 0), all = Math.max(4, Math.round(total / CELL)), floors = Math.max(2, Math.round(h / CELL));
  const face = pts.map((p, i) => { const q = pts[(i + 1) % n], l = len[i] || 1; return [-(q[1] - p[1]) / l, (q[0] - p[0]) / l]; });
  let u = Math.floor(shift * LIGHTS);
  const v0 = Math.floor(shift * 97 % LIGHTS);
  for (let i = 0; i < n; i++) {
    const p = pts[i], q = pts[(i + 1) % n], du = smooth ? len[i] / total * all : Math.max(1, Math.round(len[i] / CELL));
    const mix = (a, b) => { const x = a[0] + b[0], z = a[1] + b[1], l = Math.hypot(x, z) || 1; return [x / l, z / l]; };
    const na = smooth ? mix(face[(i + n - 1) % n], face[i]) : face[i], nb = smooth ? mix(face[i], face[(i + 1) % n]) : face[i], k = pos.length / 3;
    for (const [pt, nn, uu] of [[p, na, u], [q, nb, u + du]]) for (const top of [0, 1]) {
      pos.push(pt[0], top * h, pt[1]); nor.push(nn[0], 0, nn[1]); uv.push(uu / LIGHTS, (v0 + top * floors) / LIGHTS);
    }
    idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3);
    u += du;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  return g;
}
function wrapFacade(geo, scale) {   // la même trame sur un volume de Blender (gradins, verrière) : projetée face par face
  const g = geo.clone(), p = g.attributes.position, n = g.attributes.normal, uv = [];
  for (let i = 0; i < p.count; i++) {
    const nx = n.getX(i), nz = n.getZ(i), l = Math.hypot(nx, nz), y = l > 0.05 ? p.getY(i) / Math.max(l, 0.4) : p.getZ(i);
    uv.push((l > 0.05 ? (p.getX(i) * nz - p.getZ(i) * nx) / l : p.getX(i)) * scale / CELL / LIGHTS, y * scale / CELL / LIGHTS);
  }
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  return g;
}

// --- Le sol : l'asphalte et ses marquages ; la nuit, la lumière que les lampadaires et les halls y posent ---------------
function streets(pal, W, D, roads, cross, roadW, crossW) {
  const px = isPhone() ? 64 : 120;
  return canvas(Math.round(W * px), Math.round(D * px), (x, w, h) => {
    const rnd = random(11), X = (v) => (v + W / 2) * px, Z = (v) => (v + D / 2) * px;
    x.fillStyle = pal.dark ? "#3a3d44" : "#6d7075"; x.fillRect(0, 0, w, h);
    for (let i = 0; i < w * h / 90; i++) { x.fillStyle = rnd() < 0.5 ? "rgba(0,0,0,0.10)" : "rgba(255,255,255,0.08)"; x.fillRect(rnd() * w, rnd() * h, 2, 2); }
    x.fillStyle = "rgba(240,240,236,0.85)";
    for (const z of roads) {
      const free = (v) => cross.every((c) => Math.abs(v - c) > crossW / 2 + 0.3);
      for (let v = -W / 2 + 0.1; v < W / 2; v += 0.3) if (free(v + 0.08)) x.fillRect(X(v), Z(z) - 1.2, 0.16 * px, 2.4);
      for (const c of cross) for (const s of [-1, 1]) for (let k = 0; k < 6; k++) {   // les passages piétons
        x.fillRect(X(c + s * (crossW / 2 + 0.13)) - 0.065 * px, Z(z - roadW / 2 + 0.045 + k * (roadW - 0.05) / 6), 0.13 * px, 0.048 * px);
      }
    }
  });
}
export function glow(W, D, spots, size = 512) {
  return canvas(size, Math.round(size * D / W), (x, w, h) => {
    x.fillStyle = "#06080e"; x.fillRect(0, 0, w, h);
    x.globalCompositeOperation = "lighter";
    for (const [a, b, r, l] of spots) {
      const cx = (a / W + 0.5) * w, cy = (b / D + 0.5) * h, R = r / W * w, g = x.createRadialGradient(cx, cy, 0, cx, cy, R);
      g.addColorStop(0, `rgba(255,190,115,${l})`); g.addColorStop(0.45, `rgba(255,165,90,${l * 0.35})`); g.addColorStop(1, "rgba(255,150,70,0)");
      x.fillStyle = g; x.fillRect(cx - R, cy - R, 2 * R, 2 * R);
    }
  });
}

// Semer des pièces de Blender : une seule instance par matière. `places` : [x, y, z, angle, taille].
const dummy = new THREE.Object3D();
export const scatter = (root, shared, parts, places, mats, colors = null) => {
  const made = [];
  for (const { geo, mat } of parts || []) {
    const m = new THREE.InstancedMesh(geo, mats[mat] || shared[mat] || shared.stone, places.length);
    places.forEach(([x, y, z, turn, s], i) => {
      dummy.position.set(x, y, z); dummy.rotation.set(0, turn, 0); dummy.scale.setScalar(s); dummy.updateMatrix();
      m.setMatrixAt(i, dummy.matrix);
      if (colors?.[mat]) m.setColorAt(i, colors[mat][i]);
    });
    m.castShadow = !isPhone();
    m.receiveShadow = true;
    m.raycast = () => {};
    root.add(m);
    made.push(m);
  }
  return made;
};

// L'architecte : les matières du quartier et `build`, qui monte une tour. Partagé avec Comparer et Suivi (districts.js).
export function architect(pal, rnd, root) {
  const phone = isPhone();
  const sheets = {};
  const facadeMat = (kind, tint) => {
    const s = (sheets[kind] ??= (() => {
      const c = facadeCanvases(kind), tile = (t) => { t.repeat.setScalar(LIGHTS / TILE); return t; };
      return { map: tile(texture(c.color, { srgb: true, repeat: true })), roughnessMap: tile(texture(c.orm, { repeat: true })),
        normalMap: phone ? null : tile(normalMap(c.height, 1.6, true)), emissiveMap: pal.dark ? texture(lightsCanvas(kind), { srgb: true, repeat: true }) : null };
    })());
    const m = new THREE.MeshStandardMaterial({ map: s.map, roughnessMap: s.roughnessMap, metalnessMap: s.roughnessMap, normalMap: s.normalMap,
      roughness: 1, metalness: 1, color: new THREE.Color(tint).multiplyScalar(pal.dark ? 0.75 : 1) });
    if (pal.dark) { m.emissiveMap = s.emissiveMap; m.emissive.set(0xffffff); m.emissiveIntensity = 0; }
    m.userData.lit = pal.dark ? 1.25 : 0;
    return m;
  };
  const std = (color, o) => new THREE.MeshStandardMaterial({ color, roughness: 0.7, ...o });
  const shared = {
    stone: std(pal.dark ? 0x5c5f67 : 0xd9d4ca), deck: std(pal.dark ? 0x3a3d44 : 0xa8a9a8, { roughness: 0.95 }),
    frame: metal(pal.dark ? 0x9298a3 : 0xb4b9c0, 0.32), plant: std(pal.dark ? 0x565a63 : 0xb6b9bd, { metalness: 0.4, roughness: 0.5 }),
    lobby: new THREE.MeshPhysicalMaterial({ color: pal.dark ? 0x3a2f22 : 0x33444f, roughness: 0.08, metalness: 0.5,
      emissive: pal.dark ? 0xffc88e : 0x000000, emissiveIntensity: pal.dark ? 0.5 : 0 }),
    leaf: std(pal.dark ? 0x3d5a3a : 0x6f9450, { roughness: 0.95 }), paint: std(0xf2f2ee), beacon: new THREE.MeshBasicMaterial({ color: 0xff5148 }),
  };
  const crownMat = (c, tone) => {   // la séance : le bandeau du sommet, vert ou rouge ; gris sans cours
    const col = tone ?? (c == null ? (pal.dark ? 0x6a6e78 : 0xa9adb3) : session(pal, c));
    return new THREE.MeshPhysicalMaterial({ color: col, roughness: 0.4, clearcoat: 0.6, clearcoatRoughness: 0.2, emissive: col, emissiveIntensity: pal.dark ? 0.55 : 0.1 });
  };
  const cast = (m) => { m.castShadow = !phone; m.receiveShadow = true; return m; };
  const TINTS = { glass: [0xffffff, 0xd8ecff, 0xe2f2ee], stone: [0xffffff, 0xf3dfc8, 0xe6e6e8], bands: [0xffffff, 0xf0e8dc], fins: [0xffffff, 0xc9ccd2] };

  // --- les tours. En attendant les pièces de Blender : le fût et un toit plat de la couleur de la séance.
  const build = (t, i, { style, kind, w, d, h, x, z, delay, front, y = CURB, tone = null }) => {
    const g = new THREE.Group(), body = new THREE.Group(), facade = facadeMat(kind, TINTS[kind][i % TINTS[kind].length]), crown = crownMat(t.c, tone);
    if (!front) facade.userData.lit *= 0.6;
    const foot = front ? 0.345 * w : 0, tall = Math.max(CELL * 2, h - foot);
    const wall = cast(new THREE.Mesh(shaft(PLAN[style], w, d, tall, rnd()), facade));
    wall.position.y = foot;
    const lid = cast(new THREE.Mesh(new THREE.BoxGeometry(w * 0.98, 0.08, d * 0.98), crown));
    lid.position.y = h;
    body.add(wall, lid);
    body.scale.y = 0.001;
    g.add(body);
    g.position.set(x, y, z);
    tag(g, i);
    root.add(g);
    const dress = (kit) => {
      body.remove(lid);
      for (const [name, y] of front ? [[`${style}_base`, 0], [`${style}_top`, h]] : [["plain_top", h]]) for (const { geo, mat } of kit[name] || []) {
        const part = cast(new THREE.Mesh(mat === "facade" ? wrapFacade(geo, w) : geo, mat === "facade" ? facade : mat === "session" ? crown : shared[mat] || shared.stone));
        part.scale.set(w, front ? w : 0.72, d);
        part.position.y = y;
        part.userData = { ...wall.userData };
        body.add(part);
      }
    };
    return { ...t, h, top: h + CROWN[style] * w, x, z, g, body, facade, delay, dress };
  };
  return { shared, std, cast, build, facadeMat };
}

// Des immeubles sans donnée, fondus en une seule forme par façade : le reste de la ville, à l'arrière et sur les côtés.
function town(root, facadeMat, lids, list) {
  const kinds = {};
  for (const b of list) (kinds[b.kind] ??= []).push(b);
  for (const [kind, items] of Object.entries(kinds)) {
    const pos = [], nor = [], uv = [], idx = [];
    for (const { x, z, w, d, h, shift, plan } of items) {
      const g = shaft(plan, w, d, h, shift), p = g.attributes.position, k = pos.length / 3;
      for (let i = 0; i < p.count; i++) pos.push(p.getX(i) + x, p.getY(i) + CURB, p.getZ(i) + z);
      nor.push(...g.attributes.normal.array); uv.push(...g.attributes.uv.array);
      for (const i of g.index.array) idx.push(i + k);
      g.dispose();
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
    g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
    g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
    g.setIndex(idx);
    const mat = facadeMat(kind, 0xffffff);
    if (mat.emissiveMap) mat.emissiveIntensity = 0.62;
    const m = new THREE.Mesh(g, mat);
    m.castShadow = m.receiveShadow = true;
    m.raycast = () => {};
    root.add(m);
  }
  const roof = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 1, 1), lids, list.length * 2), o = new THREE.Object3D();
  list.forEach(({ x, z, w, d, h, shift, plan }, i) => {   // une acrotère et un local technique
    const s = plan === "square" ? 1.02 : 0.7;
    o.position.set(x, h + CURB, z); o.scale.set(w * s, 0.06, d * s); o.updateMatrix(); roof.setMatrixAt(i * 2, o.matrix);
    o.position.set(x + (shift - 0.5) * w * 0.3, h + CURB + 0.09, z); o.scale.set(w * 0.42, 0.16, d * 0.36); o.updateMatrix(); roof.setMatrixAt(i * 2 + 1, o.matrix);
  });
  roof.castShadow = roof.receiveShadow = true;
  roof.raycast = () => {};
  root.add(roof);
}

let slow = false;   // une machine qui peine : plus de voitures jusqu'au prochain chargement
export function skyline(data, pal, scene) {
  let shaded = false;
  const around0 = !!data.pose;
  const phone = isPhone(), root = new THREE.Group(), rnd = random(7), given = (data.towers || []).slice(0, 8);
  // Étape 64 : la plus haute au milieu, les autres de part et d'autre, comme un vrai centre-ville
  if (!around0) { const tall = [...given].sort((a, b) => (b.w || 0) - (a.w || 0)); given.length = 0; tall.forEach((t, i) => (i % 2 ? given.push(t) : given.unshift(t))); }
  // Étape 63 : plus de maquette posée sur un plateau. La ville déborde du cadre de tous les côtés et se perd au loin.
  const n = Math.max(1, given.length), step = 2.6, fw = 1.15, W = n * step + 1.4, SIDE = Math.max(phone ? 3 : 7, 9 - n), cols = n + 2 * SIDE;
  // deux avenues (devant, puis entre les deux rangs), une rue transversale entre deux entreprises du jour
  const GW = cols * step, FRONT = phone ? 5.6 : 9.4, BACK = -4.4, GD = FRONT - BACK, cz = (FRONT + BACK) / 2, ROADS = [1.5, -1.25, 4.3], roadW = 0.56, crossW = 0.4;
  const cross = [...Array(cols - 1).keys()].map((k) => (k + 1 - cols / 2) * step);
  const veil = { value: new THREE.Vector2(60, 90) };
  const sun = keyLight(scene, pal, { reach: Math.max(13, W * 0.75), at: [-9, 13, 10], power: 1.9, color: pal.dark ? 0xaebdf0 : 0xfff0da, map: 4096 });

  const lampAt = [];
  for (const [z, s] of [[ROADS[0] - roadW / 2 - 0.07, 1], [ROADS[0] + roadW / 2 + 0.07, -1], [ROADS[1] - roadW / 2 - 0.07, 1], [ROADS[2] - roadW / 2 - 0.07, 1]]) {
    for (let k = 0; k < cols * 2; k++) lampAt.push([(k - cols + 0.5) * step / 2 + (s < 0 ? 0.3 : 0), z, s]);
  }
  const night = pal.dark ? texture(glow(GW, GD, [...lampAt.map(([x, z, s]) => [x, z + s * 0.1 - cz, 0.75, 0.55]),
    ...[...Array(cols).keys()].map((k) => [(k - (cols - 1) / 2) * step, 0.5 - cz, 1.15, 0.5])], 2048), { srgb: true }) : null;
  const lit = (o) => new THREE.MeshStandardMaterial({ ...o, ...(night ? { lightMap: night, lightMapIntensity: 15 } : {}) });
  const flatUV = (g) => {   // le plan du quartier, vu de dessus : le même repère pour l'asphalte, les trottoirs et la lumière
    const p = g.attributes.position, uv = g.attributes.uv;
    for (let i = 0; i < p.count; i++) uv.setXY(i, p.getX(i) / GW + 0.5, 0.5 - (p.getZ(i) - cz) / GD);
    return g;
  };
  const far = new THREE.Mesh(new THREE.PlaneGeometry(GW * 2, 80).rotateX(-Math.PI / 2).translate(0, -0.01, -22),
    new THREE.MeshStandardMaterial({ color: pal.dark ? 0x23262e : 0xa9aba9, roughness: 0.95 }));
  const road = new THREE.Mesh(flatUV(new THREE.PlaneGeometry(GW, GD).rotateX(-Math.PI / 2).translate(0, 0.001, cz)),
    lit({ map: texture(streets(pal, GW, GD, ROADS.map((z) => z - cz), cross, roadW, crossW), { srgb: true }), roughness: 0.9 }));
  root.add(far, road);
  // les îlots : de vrais trottoirs en saillie, dallés, avec un carré d'herbe derrière chaque tour
  const paving = texture(canvas(256, 256, (x) => {
    const r = random(4);
    for (let j = 0; j < 8; j++) for (let i = 0; i < 8; i++) { const g = 206 + r() * 26; x.fillStyle = `rgb(${g},${g - 4},${g - 11})`; x.fillRect(i * 32, j * 32, 32, 32); }
    x.fillStyle = "rgba(90,86,78,0.4)";
    for (let k = 0; k < 8; k++) { x.fillRect(k * 32, 0, 1.5, 256); x.fillRect(0, k * 32, 256, 1.5); }
  }), { srgb: true, repeat: true });
  paving.repeat.set(GW * 1.1, GD * 1.1);
  const walk = lit({ map: paving, color: pal.dark ? 0x8a8d96 : 0xd0cec8, roughness: 0.85 }), lawn = lit({ color: pal.dark ? 0x30452f : 0x7f9f5c, roughness: 1 });
  const xs = [-GW / 2, ...cross.flatMap((c) => [c - crossW / 2, c + crossW / 2]), GW / 2], r2 = roadW / 2;
  const zs = [[ROADS[2] + r2, FRONT], [ROADS[0] + r2, ROADS[2] - r2], [ROADS[1] + r2, ROADS[0] - r2], [BACK, ROADS[1] - r2]];
  const block = (x0, x1, z0, z1, h, m) => root.add(new THREE.Mesh(flatUV(new RoundedBoxGeometry(x1 - x0, h, z1 - z0, 2, h * 0.3)
    .translate((x0 + x1) / 2, h / 2, (z0 + z1) / 2)), m));
  for (let i = 0; i < xs.length; i += 2) for (const [r, [z0, z1]] of zs.entries()) {
    block(xs[i], xs[i + 1], z0, z1, CURB, walk);
    const mid = (Math.floor(i / 2) - (cols - 1) / 2) * step;
    if (r === 2) for (const s of [-1, 1]) block(mid + s * 0.92 - 0.09, mid + s * 0.92 + 0.09, -0.62, 0.62, CURB + 0.02, lawn);
    if (r === 0 && !phone) block(xs[i] + 0.4, xs[i + 1] - 0.4, z0 + 0.45, z1 - 0.3, CURB + 0.02, lawn);
    if (r === 1) for (const s of [-1, 1]) block(mid + s * 0.52 - 0.4, mid + s * 0.52 + 0.4, z0 + 0.42, z1 - 0.42, CURB + 0.02, lawn);   // un square devant
  }
  root.children.forEach((m) => { m.receiveShadow = true; m.raycast = () => {}; });

  // --- les matières du quartier
  const wmax = Math.max(...given.map((t) => t.w || 1), ...(data.crowd || []).map((t) => t.w || 1), 1);
  const { shared, std, cast, build, facadeMat } = architect(pal, rnd, root);
  const tallness = (t, low, gain) => low + gain * Math.sqrt((t.w || 1) / wmax);
  const towers = given.map((t, k) => {
    const [style, kind] = STYLES[(k + (data.style || 0)) % STYLES.length];
    return build(t, k, { style, kind, w: fw, d: fw, h: tallness(t, 1.6, 4.4), x: (k - (n - 1) / 2) * step, z: 0, delay: 0.2 + k * 0.1, front: true });
  });
  const around = data.pose ? (k) => (Math.floor(k / 2) + 1) * step * (k % 2 ? -1 : 1) : null;   // fiche : ses voisines de part et d'autre
  const crowd = (data.crowd || []).slice(0, around ? 6 : n * 2).map((t, k) => {
    const side = k < n ? -1 : 1, kinds = ["stone", "bands", "glass", "stone", "fins"];
    if (around) {
      const [style, kind] = STYLES[(k + (data.style || 0) + 1) % STYLES.length];
      return build(t, given.length + k, { style, kind, w: 0.98, d: 0.98, h: tallness(t, 1.1, 3.2), x: around(k), z: 0, delay: 0.4 + k * 0.05, front: true });
    }
    return build(t, given.length + k, { style: "plain", kind: kinds[(k * 3 + (k < n ? 0 : 1)) % 5], w: 0.68 + rnd() * 0.14, d: 0.66 + rnd() * 0.1,
      h: tallness(t, 0.7, 2.4), x: (k % n - (n - 1) / 2) * step + side * 0.6, z: -2.5 - (k < n ? 0 : 0.35), delay: 0.5 + k * 0.03, front: false });
  });
  const everyone = [...towers, ...crowd];

  // --- le reste de la ville : gris, sans vert ni rouge, pour ne rien faire croire
  const others = [], KINDS = ["stone", "bands", "glass", "stone", "fins"], taken = around ? Math.ceil(crowd.length / 2) : 0, r3 = random(23);
  const plant = (x, z, w, h) => others.push({ x, z, w, d: w * (0.9 + r3() * 0.2), h, shift: r3(), kind: KINDS[Math.floor(r3() * 5)], plan: r3() < 0.75 ? "square" : "chamfer" });
  for (let k = 0; k < cols; k++) {
    const x = (k - (cols - 1) / 2) * step, out = Math.abs(x) - (n - 1) / 2 * step;   // la distance à la rangée des entreprises
    if (out > 0.1 + taken * step) plant(x, 0, 0.9 + r3() * 0.25, 0.9 + r3() * 1.7);
    if (out > 0.1 || around) for (const s of [-1, 1]) plant(x + s * 0.6, -2.6 - r3() * 0.3, 0.7 + r3() * 0.2, 0.8 + r3() * 1.6);
  }
  for (let z = BACK - 1; z > (phone ? -14 : -30); z -= 2.3) for (let x = -GW / 2; x < GW / 2; x += 1.5 + r3() * 0.7) plant(x, z + r3() * 0.6, 0.8 + r3() * 0.5, 0.7 + r3() ** 2 * 3.4);
  town(root, facadeMat, shared.deck, others);

  // le repère de l'entreprise montrée : un liseré au sol autour de son socle, comme sur un plan
  const padMat = new THREE.MeshBasicMaterial({ color: pal.dark ? 0xffffff : 0x1d1d1f, transparent: true, opacity: 0 });
  const pad = new THREE.Group(), side = fw + 0.44, bar = 0.035;
  for (const [w, d, x, z] of [[side, bar, 0, side / 2], [side, bar, 0, -side / 2], [bar, side, side / 2, 0], [bar, side, -side / 2, 0]]) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, 0.01, d).translate(x, CURB + 0.026, z), padMat);
    m.raycast = () => {};
    pad.add(m);
  }
  root.add(pad);

  // --- la rue, semée dès que les pièces de Blender arrivent
  const clear = (x) => cross.every((v) => Math.abs(x - v) > crossW / 2 + 0.24);
  const treesAt = [[], []];
  for (const [z, gap] of [[ROADS[0] - r2 - 0.15, 0.62], [ROADS[0] + r2 + 0.17, 0.62], [ROADS[1] - r2 - 0.2, 0.62], [ROADS[1] + r2 + 0.13, 0.7],
    [2.55, 0.7], [3.25, 0.8], [ROADS[2] - r2 - 0.17, 0.62], ...(phone ? [] : [[ROADS[2] + r2 + 0.17, 0.62], [5.7, 0.8], [6.6, 0.7], [7.6, 0.9]])]) {
    for (let x = -GW / 2 + 0.4; x < GW / 2 - 0.3; x += gap) {
      const door = z > 0 && z < 1.4 && towers.some((t) => Math.abs(t.x - x) < 0.36);   // l'entrée reste dégagée
      if (clear(x) && !door && rnd() < (z > 2 && z < 3.5 ? 0.6 : 0.92)) treesAt[rnd() < 0.5 ? 0 : 1].push([x + (rnd() - 0.5) * 0.1, CURB, z, rnd() * 6, 0.4 + rnd() * 0.16]);
    }
  }
  const paints = (pal.dark ? [0xb9bdc4, 0x30333a, 0x6e2a28, 0x27406e, 0x8b8f97] : [0xf4f4f2, 0xb4b8be, 0x24272c, 0x24508f, 0xb0332c, 0x7a7f86]).map((c) => new THREE.Color(c));
  const carsAt = [];
  for (const z of ROADS) for (const dir of [1, -1]) {
    for (let x = -GW / 2 + 0.4 + rnd(); x < GW / 2 - 0.3; x += phone ? 1.9 : 0.75 + rnd() * 1.3) carsAt.push([x, 0.002, z + dir * 0.135, dir > 0 ? 0 : Math.PI, 0.29]);
  }
  // Les voitures roulent (ordinateur seulement) : 30 images par seconde, et tout s'arrête si la machine peine
  let cars = null, wait = 0, frames = 0, spent = 0;
  const speeds = carsAt.map(() => 0.55 + rnd() * 0.3), lively = !phone && !around0 && matchMedia("(hover: hover) and (pointer: fine)").matches
    && !matchMedia("(prefers-reduced-motion: reduce)").matches;
  const drive = (dt) => {
    if (!cars || !lively || slow) return false;
    if (++frames > 8) spent += dt;   // les premières images compilent les matières : elles ne comptent pas
    if (frames === 60) { if (spent / 52 > 1 / 27) { slow = true; return false; } frames = 8; spent = 0; }
    if ((wait += dt) < 1 / 32) return false;
    carsAt.forEach((c, i) => {
      const dir = c[3] ? -1 : 1;
      c[0] += dir * speeds[i % 2 ? i : 0] * wait;
      if (c[0] * dir > GW / 2 - 0.3) c[0] -= dir * (GW - 0.6);
      dummy.position.set(c[0], c[1], c[2]); dummy.rotation.set(0, c[3], 0); dummy.scale.setScalar(c[4]); dummy.updateMatrix();
      for (const m of cars) m.setMatrixAt(i, dummy.matrix);
    });
    for (const m of cars) m.instanceMatrix.needsUpdate = true;
    wait = 0;
    return true;
  };
  let fresh = false, gone = false;
  root.addEventListener("removed", () => { gone = true; });
  cityKit().then((kit) => {
    if (gone) return;
    everyone.forEach((t) => t.dress(kit));
    const green = (list) => list.map(() => new THREE.Color().setHSL(0.25 + rnd() * 0.05, pal.dark ? 0.3 : 0.38, (pal.dark ? 0.24 : 0.36) + rnd() * 0.08));
    const wood = { bark: std(pal.dark ? 0x4a3b30 : 0x6b5644, { vertexColors: true, roughness: 0.95 }), leaf_tree: std(0xffffff, { vertexColors: true, roughness: 0.95 }) };
    ["tree_a", "tree_b"].forEach((name, i) => scatter(root, shared, kit[name], treesAt[i], wood, { leaf_tree: green(treesAt[i]) }));
    const coat = new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.35, metalness: 0.25, clearcoat: 1, clearcoatRoughness: 0.08 });
    cars = scatter(root, shared, kit.car, carsAt, { paint_car: coat, glass_car: std(0x12161c, { roughness: 0.06, metalness: 0.6 }), tyre: std(0x17181a, { roughness: 0.9 }),
      head: pal.dark ? new THREE.MeshBasicMaterial({ color: 0xfff1d0 }) : std(0xf4f6f8, { roughness: 0.2 }),
      tail: pal.dark ? new THREE.MeshBasicMaterial({ color: 0xff4038 }) : std(0xb3231c, { roughness: 0.3 }) },
    { paint_car: carsAt.map((_, i) => paints[(i * 7 + Math.floor(i / 3)) % paints.length]) });
    scatter(root, shared, kit.lamp, lampAt.map(([x, z, s]) => [x, CURB, z, s > 0 ? 0 : Math.PI, 0.62]),
      { bulb: pal.dark ? new THREE.MeshBasicMaterial({ color: 0xffdca6 }) : std(0xf4f1ea) });
    if (lively) for (const m of cars) { m.castShadow = false; m.frustumCulled = false; }
    dissolve(root, veil);
    fresh = true;
  }).catch(() => {});   // sans le fichier, les tours simples restent

  dissolve(root, veil);   // le lointain s'efface dans le fond du bloc

  let chapter = "film", hover = null;
  const view = { pos: [4, 6, 19], look: [0, 2, 0], fov: 28, aspect: 1.6 };
  const current = () => chapter.startsWith("n:") ? towers.find((x) => x.n === chapter.slice(2)) || null : null;
  // Toute la rangée tient dans l'emplacement ; la caméra se rapproche un peu de l'entreprise montrée. Au-delà, la ville
  // continue jusqu'aux bords de la carte.
  let asp = 2, clock = 0;
  const shot = (tower, picked) => {
    const fov = (view.fov * Math.PI) / 180, tan = 2 * Math.tan(fov / 2);
    const top = Math.max(...towers.map((t) => t.top), 2) + 1.5;   // la plus haute tour et son étiquette
    const pano = !around && asp >= 2.2;   // le titre est posé sur le ciel, à gauche : la caméra bouge à peine
    const d = around ? top / tan * 1.05 : Math.max((W - 0.6) / (tan * Math.min(asp, 3.2)), top / tan * 1.06) * (!picked ? 1 : pano ? 0.94 : 0.78);
    // l'arrivée : la caméra descend vers la ville en 2,6 s, puis ne bouge plus que pour montrer l'entreprise choisie
    const far = 1 - Math.min(1, clock / 2.6), air = far * far * far;
    const a = (around ? -0.5 : picked ? 0.1 - tower.x * 0.03 : 0.1) + air * 0.75;
    const lx = pano ? Math.min((tower?.x || 0) * 0.3, 0.3) : picked ? tower.x * 0.5 : 0;   // la rangée au milieu ; un clic la décale un peu vers l'entreprise choisie
    const y = picked && !pano ? Math.max(tower.top * 0.62, top * 0.36) : top * 0.5;
    veil.value.set(d + 3.5, d + 25);
    const r = d * (1 + air * 0.35);
    return { pos: [lx + Math.sin(a) * r, y + d * ((around ? 0.1 : picked ? 0.13 : 0.15) + air * 0.55), Math.cos(a) * r + 0.3], look: [lx, y - 0.35, -0.3] };
  };
  return {
    root, studio: "sky", env: pal.dark ? 3 : 0.85, view, intro: Math.max(2.7, 0.2 + n * 0.1 + 1.2), noOutline: true, fixed: true, stale: () => fresh,
    frame(value) { asp = Math.max(0.6, value); },
    pose(kind, picked = false) {
      chapter = kind;
      const t = current();
      return shot(t, !!(picked && t && !around));
    },
    update(t, dt) {
      let moving = fresh;
      clock = t;
      sun.shadow.autoUpdate = t < 99 || fresh || !shaded;   // la ville est finie : ses ombres sont gardées
      shaded = t >= 99 && !fresh;
      fresh = false;
      if (t >= 99 && drive(dt)) moving = true;
      const shown = current(), k = 1 - Math.exp(-dt * 4);
      for (const tw of everyone) {   // les tours montent une à une, sans rebond, comme un plan qui se construit
        const s = Math.max(0.001, phase(t, tw.delay, 0.9));
        if (tw.body.scale.y !== s) { tw.body.scale.y = s; moving = true; }
        const m = tw.facade, front = towers.includes(tw), base = m.userData.lit * phase(t, tw.delay + 0.6, 0.5);
        const goal = front ? (shown && tw !== shown ? base * 0.35 : base * (tw === shown || tw === hover ? 1.6 : 1)) : base * (tw === hover ? 1.8 : 1);
        if (Math.abs(m.emissiveIntensity - goal) > 0.003 && pal.dark) { m.emissiveIntensity += (goal - m.emissiveIntensity) * (t < 99 ? 1 : k); moving = true; }
      }
      const goalPad = shown ? 0.85 : 0;
      if (shown) { const dx = shown.x - pad.position.x; if (Math.abs(dx) > 0.002) { pad.position.x += dx * Math.min(1, k * 1.5); moving = true; } }
      if (Math.abs(padMat.opacity - goalPad) > 0.004) { padMat.opacity += (goalPad - padMat.opacity) * k; moving = true; }
      return moving;
    },
    pick: (ray) => pickFrom(ray, everyone.map((t) => t.g), (id) => `${everyone[id].n}${everyone[id].c != null ? `, ${signed(everyone[id].c)}` : ""}`,
      (id) => everyone[id].n),
    setHover(id) { hover = id == null ? null : everyone[id]; },
    labels() {   // la seule entreprise choisie en couleur ; les autres noms sont dans les pastilles
      const shown = current();
      return towers.filter((t) => !shown || t === shown).map((t) => ({
        id: t.n, text: t === shown && t.c != null ? `${t.n}  ${signed(t.c)}` : t.n, tone: t === shown ? ((t.c ?? 0) >= 0 ? "up" : "down") : "",
        pos: new THREE.Vector3(t.x, t.top + 0.1, 0), opacity: 1 }));
    },
  };
}
