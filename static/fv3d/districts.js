// FinVeille — deux petits quartiers (guide 62), bâtis comme la ville de l'accueil : le face-à-face de Comparer, et la loupe
// posée sur une tour de Suivi.

import { THREE, phase, random, pickFrom } from "./kit.js";
import { keyLight, ground, metal, walnut, canvas, texture } from "./studio.js";
import { architect, cityKit, scatter, glow } from "./skyline.js";
import { at, part, lathe, woodBase, hoverStep } from "./bench.js";

const TOP = 0.24;
// La rue et les arbres d'une maquette : des dalles claires, une avenue sombre, et la nuit la lumière des lampadaires.
function square(pal, W, D, roads, lamps) {
  const g = new THREE.Group(), px = 110;
  const c = canvas(Math.round(W * px), Math.round(D * px), (x, w, h) => {
    const rnd = random(6), t = 0.22 * px;
    for (let j = 0; j * t < h; j++) for (let i = 0; i * t < w; i++) { const v = (pal.dark ? 118 : 196) + rnd() * 22; x.fillStyle = `rgb(${v},${v - 3},${v - 9})`; x.fillRect(i * t, j * t, t - 1.5, t - 1.5); }
    for (const [x0, z0, rw, rd] of roads) {
      const X = (x0 + W / 2) * px, Z = (z0 + D / 2) * px;
      x.fillStyle = pal.dark ? "#30343c" : "#676b72"; x.fillRect(X, Z, rw * px, rd * px);
      x.fillStyle = "rgba(240,240,236,0.9)";
      for (let k = 0.12; k < rd - 0.1; k += 0.36) x.fillRect(X + rw * px / 2 - 2, Z + k * px, 4, 0.2 * px);
      for (const z of [0.25, rd - 0.55]) for (let k = 0; k < 7; k++) x.fillRect(X + (0.07 + k * (rw - 0.08) / 7) * px, Z + z * px, 0.08 * px, 0.3 * px);
    }
  });
  const night = pal.dark ? { lightMap: texture(glow(W, D, lamps.map(([x, z]) => [x, z, 1.1, 0.7])), { srgb: true }), lightMapIntensity: 12 } : {};
  const plane = part(new THREE.PlaneGeometry(W, D).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ map: texture(c, { srgb: true }), roughness: 0.88, ...night }));
  plane.castShadow = false;
  g.add(plane);
  return g;
}
const foliage = (pal, std) => ({ bark: std(pal.dark ? 0x4a3b30 : 0x6b5644, { vertexColors: true, roughness: 0.95 }), leaf_tree: std(pal.dark ? 0x3f6339 : 0x6f9a4a, { vertexColors: true, roughness: 0.95 }) });
const bulb = (pal, std) => ({ bulb: pal.dark ? new THREE.MeshBasicMaterial({ color: 0xffdca6 }) : std(0xf4f1ea) });
function coachwork(pal, std) {
  return { paint_car: new THREE.MeshPhysicalMaterial({ vertexColors: true, roughness: 0.35, metalness: 0.25, clearcoat: 1, clearcoatRoughness: 0.08 }), glass_car: std(0x12161c, { roughness: 0.06, metalness: 0.6 }),
    tyre: std(0x17181a, { roughness: 0.9 }), head: pal.dark ? new THREE.MeshBasicMaterial({ color: 0xfff1d0 }) : std(0xf4f6f8), tail: pal.dark ? new THREE.MeshBasicMaterial({ color: 0xff4038 }) : std(0xb3231c) };
}
function rise(towers, t) {   // les tours montent, puis leurs fenêtres s'allument
  for (const tw of towers) {
    tw.body.scale.y = Math.max(0.001, phase(t, tw.delay, 0.9));
    tw.facade.emissiveIntensity = tw.facade.userData.lit * 0.8 * phase(t, tw.delay + 0.6, 0.6);
  }
}

// --- Comparer : deux quartiers de part et d'autre d'une avenue, aux couronnements bleus et violets -----------------------
// Chaque ligne : [distance à l'avenue, profondeur, hauteur, largeur, forme, façade].
const DUEL = {
  a: [[1.55, -1.65, 3.0, 1.05, "taper", "glass"], [1.55, 0.05, 4.1, 1.1, "setback", "stone"], [1.55, 1.7, 2.1, 1.0, "round", "bands"], [3.05, -1.0, 2.7, 1.05, "slant", "glass"], [3.05, 0.95, 1.9, 1.1, "plain", "fins"]],
  b: [[1.55, -1.65, 3.7, 1.05, "fins", "fins"], [1.55, 0.05, 2.6, 1.1, "circle", "glass"], [1.55, 1.7, 3.1, 1.0, "slant", "bands"], [3.05, -1.0, 2.2, 1.05, "round", "glass"], [3.05, 0.95, 2.7, 1.1, "taper", "stone"]],
};
export function duel(data, pal, scene) {
  keyLight(scene, pal, { reach: 6, at: [-8, 12, 9], power: pal.dark ? 1.6 : 1.9, color: pal.dark ? 0xaebdf0 : 0xfff0da });
  const root = new THREE.Group(), rnd = random(21), W = 8.0, D = 5.2;
  const lamps = [-1.9, 0, 1.9].flatMap((z) => [[-0.78, z], [0.78, z]]);
  root.add(ground(pal, W + 0.5, D + 0.5), woodBase(pal, W + 0.5, D + 0.5, TOP, { r: 0.09, inlay: false }), at(square(pal, W, D, [[-0.6, -D / 2, 1.2, D]], lamps), 0, TOP + 0.004, 0));
  const { shared, std, build } = architect(pal, rnd, root), towers = [];
  const names = { a: data?.a || "Groupe A", b: data?.b || "Groupe B" };
  for (const side of ["a", "b"]) DUEL[side].forEach(([dx, z, h, w, style, kind], k) => {
    const id = towers.length, tone = side === "a" ? (pal.dark ? 0x3f78ff : 0x2456e6) : (pal.dark ? 0x9a72f2 : 0x7447d6);
    towers.push({ ...build({}, id, { style, kind, w, d: w, h, x: side === "a" ? -dx : dx, z, y: TOP, tone, delay: 0.1 + (k * 2 + (side === "a" ? 0 : 1)) * 0.07, front: style !== "plain" }), y0: TOP, side, k });
  });
  let fresh = false, hover = null;
  cityKit().then((kit) => {
    towers.forEach((t) => t.dress(kit));
    const trees = [-2.35, -0.85, 0.85, 2.35].flatMap((z) => [-1, 1].map((s) => [s * 0.82, TOP, z, rnd() * 6, 0.5])).concat([-1, 1].flatMap((s) => [[s * 3.5, TOP, 2.2, 1, 0.55], [s * 2.6, TOP, 2.25, 2, 0.48], [s * 3.6, TOP, -2.1, 3, 0.55], [s * 2.7, TOP, 0.0, 4, 0.42]]));
    scatter(root, shared, kit.tree_a, trees.filter((_, i) => i % 2), foliage(pal, std));
    scatter(root, shared, kit.tree_b, trees.filter((_, i) => i % 2 === 0), foliage(pal, std));
    scatter(root, shared, kit.lamp, lamps.map(([x, z]) => [x, TOP, z, x < 0 ? -Math.PI / 2 : Math.PI / 2, 0.68]), bulb(pal, std));
    const cars = [[-0.3, -1.2, 1], [-0.3, 0.75, 1], [0.3, -0.4, -1], [0.3, 1.5, -1]], paint = [0xf2f2f0, 0xb0332c, 0x24508f, 0x2a2d33];
    scatter(root, shared, kit.car, cars.map(([x, z, s]) => [x, TOP + 0.006, z, s * -Math.PI / 2, 0.42]), coachwork(pal, std), { paint_car: paint.map((c) => new THREE.Color(c)) });
    fresh = true;
  }).catch(() => {});
  return {
    root, studio: "sky", env: pal.dark ? 2.6 : 0.85, noOutline: true, intro: 2.2, stale: () => fresh,
    view: { pos: [5.0, 7.6, 14.6], look: [0, 1.95, 0], fov: 31, aspect: 1.2 },
    update(t, dt) {
      const now = fresh;
      fresh = false;
      if (t <= 2.2 || t >= 99) rise(towers, t);
      return hoverStep(towers, hover, dt) || t < 2.2 || now;
    },
    pick: (ray) => pickFrom(ray, towers.map((tw) => tw.g), (id) => `${names[towers[id].side]}, tour ${towers[id].k + 1}`),
    setHover(id) { hover = id == null ? null : towers[id]; },
  };
}

// --- Suivi : un quartier de sept tours, et une loupe de laiton au-dessus de celle que l'on suit ---------------------------
// Chaque ligne : [x, z, hauteur, forme, façade] ; la dernière est celle que la loupe examine.
const LENS_TOWERS = [[-2.3, -1.25, 1.9, "round", "glass"], [-0.85, -1.4, 2.7, "slant", "bands"], [0.75, -1.35, 2.1, "fins", "fins"], [2.25, -1.1, 1.6, "circle", "glass"],
  [2.2, 0.75, 1.3, "plain", "stone"], [-2.35, 0.6, 1.2, "plain", "bands"], [-0.35, 0.5, 2.1, "taper", "glass"]];
export function lens(data, pal, scene) {
  keyLight(scene, pal, { reach: 5, at: [-7, 11, 8], power: pal.dark ? 1.6 : 1.9, color: pal.dark ? 0xaebdf0 : 0xfff0da });
  const root = new THREE.Group(), rnd = random(33), W = 6.6, D = 4.6, lamps = [[-1.4, 1.75], [0.9, 1.75], [3.0, 1.75]];
  root.add(ground(pal, W + 0.5, D + 0.5), woodBase(pal, W + 0.5, D + 0.5, TOP, { r: 0.09, inlay: false }), at(square(pal, W, D, [], lamps), 0, TOP + 0.004, 0));
  const { shared, std, build } = architect(pal, rnd, root), names = data?.names || [];
  const towers = LENS_TOWERS.map(([x, z, h, style, kind], i) => ({ ...build({}, i, { style, kind, w: i === 6 ? 1.15 : 1.0, d: i === 6 ? 1.15 : 1.0, h, x, z, y: TOP,
    tone: i === 6 ? (pal.dark ? 0x3f78ff : 0x2456e6) : null, delay: 0.1 + i * 0.08, front: style !== "plain" }), y0: TOP, name: names[i] || `Valeur ${i + 1}` }));
  const aim = towers[6], R = 1.0;
  // la loupe : une monture de laiton, un verre bombé, un manche de noyer tourné
  const loupe = new THREE.Group(), brass = metal("brass", 0.18), steel = metal("steel", 0.25);
  loupe.add(part(new THREE.TorusGeometry(R, 0.085, 24, 128), brass), at(part(new THREE.TorusGeometry(R - 0.075, 0.03, 12, 128), steel), 0, 0, 0.03));
  const glass = new THREE.Mesh(new THREE.SphereGeometry(1, 96, 48).scale(R - 0.05, R - 0.05, 0.13), new THREE.MeshStandardMaterial({ color: 0x9fc4ff, transparent: true, opacity: pal.dark ? 0.07 : 0.16, roughness: 0.25, depthWrite: false, envMapIntensity: 0.5 }));
  loupe.add(glass);
  const handle = new THREE.Group();
  const grip = lathe([[0, 0.42], [0.1, 0.42], [0.115, 0.6], [0.105, 0.9], [0.13, 1.35], [0.165, 1.85], [0.16, 2.05], [0.1, 2.12], [0, 2.12]], walnut(pal, random(5)), 64);
  handle.add(lathe([[0, 0], [0.07, 0], [0.075, 0.12], [0.12, 0.16], [0.125, 0.4], [0.1, 0.45], [0, 0.45]], brass, 64), grip, at(part(new THREE.SphereGeometry(0.09, 32, 20), brass), 0, 2.13, 0));
  handle.position.set(R * 0.79, -R * 0.61, 0);
  handle.rotation.z = -Math.PI / 2 - 0.66;
  loupe.add(handle);
  loupe.rotation.set(-0.42, 0.3, 0);   // tournée vers nous : on voit la tour à travers
  root.add(loupe);
  let fresh = false, hover = null;
  cityKit().then((kit) => {
    towers.forEach((t) => t.dress(kit));
    const trees = [[-3.0, 1.7], [-1.9, 1.9], [0.2, 1.85], [1.5, 1.9], [3.0, -0.2], [-3.0, -0.4], [1.0, 0.3], [-1.45, 0.1]].map(([x, z], i) => [x, TOP, z, i, 0.48 + (i % 3) * 0.06]);
    scatter(root, shared, kit.tree_a, trees.filter((_, i) => i % 2), foliage(pal, std));
    scatter(root, shared, kit.tree_b, trees.filter((_, i) => i % 2 === 0), foliage(pal, std));
    scatter(root, shared, kit.lamp, lamps.map(([x, z]) => [x, TOP, z + 0.2, 0, 0.68]), bulb(pal, std));
    fresh = true;
  }).catch(() => {});
  return {
    root, studio: "sky", env: pal.dark ? 2.6 : 0.85, noOutline: true, intro: 2.2, stale: () => fresh,
    view: { pos: [3.6, 6.6, 13.2], look: [0.1, 1.55, 0], fov: 30, aspect: 1.2 },
    update(t, dt) {
      const now = fresh, down = phase(t, 0.9, 1.1);
      fresh = false;
      if (t <= 2.2 || t >= 99) rise(towers, t);
      loupe.position.set(aim.x + 0.3, TOP + aim.top + 0.05 + (1 - down) * 2.6, aim.z + 1.15);   // elle descend devant le sommet de la tour
      return hoverStep(towers, hover, dt) || t < 2.2 || now;
    },
    pick: (ray) => pickFrom(ray, towers.map((tw) => tw.g), (id) => towers[id].name),
    setHover(id) { hover = id == null ? null : towers[id]; },
  };
}
