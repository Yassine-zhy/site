// FinVeille — les objets (guide 62) : la cloche des alertes, l'assistant, les réglages, les services, le logo.

import { THREE, phase, overshoot, tag, pickFrom } from "./kit.js";
import { keyLight, ground, metal, enamel, canvas, texture } from "./studio.js";
import {
  V3, at, part, box, lathe, roundedRect, extrude, rod, tube, screw, woodBase, ink, words, china, glassMat,
} from "./bench.js";

// --- Les alertes : une cloche de bronze dans son portique de noyer ; un clic la fait sonner --------------------------------
// Le profil de la cloche, de la gorge au sommet : l'intérieur (creux), la lèvre, puis l'extérieur (pavillon, taille, épaule).
const BELL_IN = [[0, 2.18], [0.22, 2.13], [0.38, 1.97], [0.5, 1.75], [0.6, 1.42], [0.7, 1.04], [0.84, 0.66], [0.97, 0.36],
  [1.05, 0.14], [1.08, 0.03]];
const BELL_OUT = [[1.26, 0.035], [1.24, 0.12], [1.14, 0.3], [1.0, 0.58], [0.86, 0.92], [0.76, 1.28], [0.68, 1.62], [0.58, 1.92],
  [0.45, 2.14], [0.28, 2.27], [0.12, 2.34], [0, 2.36]];
function bellProfile() {
  const spline = (pts, n) => new THREE.SplineCurve(pts.map(([r, y]) => new THREE.Vector2(r, y))).getPoints(n);
  return [...spline(BELL_IN, 40), new THREE.Vector2(1.12, 0), new THREE.Vector2(1.2, 0), ...spline(BELL_OUT, 48)];
}
const bellRadius = (y) => {   // le rayon extérieur à une hauteur donnée
  for (let i = 1; i < BELL_OUT.length; i++) {
    const [r0, y0] = BELL_OUT[i - 1], [r1, y1] = BELL_OUT[i];
    if (y >= y0 && y <= y1) return r0 + (r1 - r0) * (y - y0) / (y1 - y0);
  }
  return 0.5;
};
export function bell(data, pal, scene) {
  keyLight(scene, pal, { reach: 4.6, at: [-6, 9, 7] });
  const root = new THREE.Group(), top = 0.26, bronze = metal(0xdba55a, 0.27), brass = metal("brass", 0.22), steel = metal("steel", 0.25);
  root.add(ground(pal, 4.8, 2.6), woodBase(pal, 4.8, 2.6, top, { r: 0.08 }));
  // le portique : deux montants galbés, un joug, des équerres de laiton
  const joug = woodBase(pal, 4.3, 0.42, 0.42, { r: 0.09, inlay: false });
  root.add(at(joug, 0, top + 3.72, 0));
  for (const s of [-1, 1]) {
    const post = woodBase(pal, 0.36, 0.5, 3.76, { r: 0.07, inlay: false });
    root.add(at(post, s * 1.78, top - 0.02, 0), at(part(box(0.5, 0.12, 0.66, 0.03), brass), s * 1.78, top + 0.06, 0));
    root.add(rod([s * 1.62, top + 3.1, 0], [s * 1.0, top + 3.76, 0], 0.05, brass), at(part(new THREE.SphereGeometry(0.14, 32, 24), brass), s * 1.78, top + 4.26, 0));
    for (const z of [-1, 1]) { const v = screw(steel, 0.05); v.rotation.x = z * Math.PI / 2; root.add(at(v, s * 1.78, top + 3.94, z * 0.21)); }
  }
  const pivot = new THREE.Group();   // la cloche pend du joug et se balance autour de lui
  pivot.position.y = top + 3.7;
  root.add(pivot);
  pivot.add(at(part(box(0.5, 0.1, 0.34, 0.03), brass), 0, -0.02, 0), rod([0, 0, 0], [0, -0.3, 0], 0.07, brass),
    at(part(new THREE.TorusGeometry(0.15, 0.045, 14, 48), brass), 0, -0.36, 0));
  const swing = new THREE.Group();
  swing.position.y = -2.95;
  pivot.add(swing);
  const body = lathe(bellProfile().map((p) => [p.x, p.y]), bronze, 160);
  body.material = Object.assign(bronze.clone(), { side: THREE.DoubleSide });
  swing.add(body, at(lathe([[0.3, 0], [0.3, 0.05], [0.2, 0.1], [0.1, 0.24], [0, 0.26]], bronze), 0, 2.32, 0));
  for (const [y, r] of [[0.2, 0.03], [0.32, 0.018], [1.62, 0.018], [1.7, 0.028], [1.78, 0.018]]) swing.add(at(part(new THREE.TorusGeometry(bellRadius(y) + 0.004, r, 12, 160).rotateX(Math.PI / 2), bronze), 0, y, 0));
  const clapper = new THREE.Group();
  clapper.position.y = 2.1;
  clapper.add(rod([0, 0, 0], [0, -1.8, 0], 0.035, steel), at(part(new THREE.SphereGeometry(0.2, 32, 24), steel), 0, -1.9, 0), rod([0, -2.0, 0], [0, -2.25, 0], 0.045, steel));
  swing.add(clapper);
  // la pastille de notification, comme sur une appli : un émail rouge et son « 1 »
  const badge = new THREE.Group();
  badge.add(part(new THREE.CylinderGeometry(0.36, 0.36, 0.07, 64).rotateX(Math.PI / 2), brass), at(part(new THREE.CylinderGeometry(0.315, 0.315, 0.08, 64).rotateX(Math.PI / 2), enamel(0xe23a32)), 0, 0, 0.005),
    at(ink(0.5, 0.5, words("1", { size: 0.82, weight: 800 }), { color: "#ffffff", rough: 0.4 }), 0, 0, 0.048));
  badge.position.set(0.58, 1.95, 0.62);
  badge.rotation.y = 0.45;
  swing.add(badge);
  let volley = -1;   // un clic sonne une nouvelle volée : le temps depuis le clic (-1 : au repos)
  return {
    root, studio: "studio", noOutline: true, intro: 2.5,
    view: { pos: [3.4, 4.6, 12.4], look: [0, 2.35, 0], fov: 30, aspect: 1.2 },
    poke() { volley = 0; },
    update(t, dt) {
      if (volley >= 0) volley += dt;
      const s = volley >= 0 ? volley : t - 0.5, u = Math.min(1, Math.max(0, s / 1.9)), fade = (1 - u) * (1 - u);
      pivot.rotation.x = 0.42 * Math.sin(u * Math.PI * 5) * fade;
      clapper.rotation.x = -0.75 * Math.sin(u * Math.PI * 5 - 0.9) * fade * Math.min(1, u * 6);
      badge.scale.setScalar(Math.max(0.001, volley >= 0 ? 1 + 0.25 * Math.sin(u * Math.PI) : overshoot(t, 1.5, 0.6)));
      if (volley > 1.95) volley = -1;
      return t < 2.5 || volley >= 0;
    },
  };
}

// --- L'assistant : une sphère armillaire ; au centre, un globe de verre bleu ; sur les anneaux, les questions ----------------
export function orb(data, pal, scene) {
  keyLight(scene, pal, { reach: 4.4, at: [-6, 9, 7] });
  const root = new THREE.Group(), brass = metal("brass", 0.2), top = 0.26, cy = 3.05;
  const foot = woodBase(pal, 2.7, 2.7, top, { r: 0.09 });
  root.add(ground(pal, 2.9, 2.9), foot);
  root.add(at(lathe([[0, 0], [0.62, 0], [0.64, 0.04], [0.56, 0.1], [0.3, 0.16], [0.16, 0.3], [0.12, 0.46], [0.18, 0.54], [0.18, 0.6], [0.1, 0.66], [0.08, 0.9], [0, 0.9]], brass), 0, top, 0));
  const core = new THREE.Group();
  core.position.y = cy;
  root.add(core);
  // le cœur : un réseau de billes d'or relié par des tiges, dans une boule de verre teinté
  const heart = new THREE.Group(), gold = metal("gold", 0.2), ico = new THREE.IcosahedronGeometry(0.5, 0), seen = new Map(), p = ico.attributes.position;
  for (let i = 0; i < p.count; i++) { const v = V3(p.getX(i), p.getY(i), p.getZ(i)); seen.set(v.toArray().map((x) => x.toFixed(2)).join(), v); }
  const nodes = [...seen.values()];
  nodes.forEach((v, i) => {
    heart.add(at(part(new THREE.SphereGeometry(0.075, 24, 16), gold), ...v.toArray()), rod([0, 0, 0], v.toArray(), 0.014, gold, 8));
    for (const o of nodes.slice(i + 1)) if (v.distanceTo(o) < 0.6) heart.add(rod(v.toArray(), o.toArray(), 0.014, gold, 8));
  });
  const pearl = 0x4f86ff;
  heart.add(part(new THREE.SphereGeometry(0.2, 48, 32), enamel(pearl, { emissive: pearl, emissiveIntensity: pal.dark ? 0.9 : 0.35 })));
  const globe = new THREE.Mesh(new THREE.SphereGeometry(0.98, 96, 64), glassMat({ color: pal.dark ? 0x9fc0ff : 0x7da6ff, opacity: pal.dark ? 0.2 : 0.24, envMapIntensity: 0.7 }));
  globe.castShadow = false;
  core.add(heart, globe);
  // les anneaux : des bandes de laiton, inclinées les unes sur les autres ; un arceau les tient au pied
  const band = (r, w, t) => {
    const s = new THREE.Shape();
    s.absarc(0, 0, r + t, 0, Math.PI * 2, false);
    s.holes.push(new THREE.Path().absarc(0, 0, r, 0, Math.PI * 2, true));
    return part(extrude(s, w, 0.012, 160).translate(0, 0, -w / 2), brass);
  };
  const cradle = band(2.02, 0.1, 0.07);
  core.add(cradle);
  const orbits = [[1.86, 1.18, 0.0, 0.2], [1.68, 1.75, 0.62, 1.2], [1.5, 1.4, -0.75, 2.2]].map(([r, tx, ty, a]) => {
    const g = new THREE.Group();
    g.rotation.set(tx, ty, 0);
    g.add(band(r, 0.075, 0.05));
    core.add(g);
    return { g, r: r + 0.03, a };
  });
  core.add(rod([0, 2.02, 0], [0, 2.3, 0], 0.035, brass), at(part(new THREE.SphereGeometry(0.085, 24, 16), brass), 0, 2.34, 0));
  // les questions : des bulles d'émail blanc ; chacune porte une des questions suggérées, un clic la pose
  const questions = data.questions || [], bubble = roundedRect(0.66, 0.46, 0.14), tail = new THREE.Shape([new THREE.Vector2(-0.2, -0.2), new THREE.Vector2(0.0, -0.2), new THREE.Vector2(-0.2, -0.36)]);
  const white = china(), blue = enamel(0x2f5fff), cards = [];
  orbits.forEach((o, i) => [0, 1].forEach((j) => {
    const n = i * 2 + j, g = new THREE.Group(), m = j ? blue : white;
    g.add(part(extrude(bubble, 0.09, 0.025), m), part(extrude(tail, 0.09, 0.015), m));
    for (const x of [-0.16, 0, 0.16]) g.add(at(part(new THREE.SphereGeometry(0.036, 16, 12), j ? white : blue), x, 0, 0.09));
    tag(g, n);
    core.add(g);
    cards.push({ g, o, a: o.a + j * Math.PI, delay: 0.7 + n * 0.1, question: questions[n % Math.max(1, questions.length)], s: 0 });
  }));
  let hover = null;
  const spot = new THREE.Vector3();
  return {
    root, studio: "studio", noOutline: true, intro: 2.3,
    view: { pos: [1.6, 4.7, 12.4], look: [0, 2.62, 0], fov: 30, aspect: 1.15 },
    update(t) {
      const spin = 1 - phase(t, 0.1, 1.8);
      orbits.forEach((o, i) => { o.g.rotation.z = spin * (i % 2 ? -2.4 : 2.4); });
      heart.rotation.set(0.3, 0.4 + spin * 3, 0);
      let moving = t < 2.3;
      for (const c of cards) {   // une bulle suit son anneau et reste face à nous ; celle que l'on vise grandit
        const a = c.a + spin * 1.6;
        c.g.position.copy(spot.set(Math.cos(a) * c.o.r, Math.sin(a) * c.o.r, 0).applyEuler(c.o.g.rotation).multiplyScalar(1.06));
        c.g.rotation.set(-0.1, 0.12, 0);
        const goal = Math.max(0.001, phase(t, c.delay, 0.5)) * (c === hover ? 1.3 : 1);
        if (Math.abs(c.s - goal) > 0.002) { c.s += (goal - c.s) * 0.35; moving = true; }
        c.g.scale.setScalar(Math.max(0.001, c.s));
      }
      return moving;
    },
    pick: (ray) => (questions.length ? pickFrom(ray, cards.map((c) => c.g), (id) => cards[id].question, (id) => cards[id].question) : null),
    setHover(id) { hover = id == null || id === "all" ? null : cards[id]; },
  };
}

// --- Les réglages : trois engrenages à denture en développante, montés comme un mouvement d'horlogerie ------------------------
// Le module est 0,2 : le rayon primitif vaut dents × 0,1. Flancs en développante de cercle (angle de pression 20°).
function gearShape(N, rp, bore, holes) {
  const pa = 20 * Math.PI / 180, rb = rp * Math.cos(pa), ra = rp + 0.13, rr = rp - 0.16, step = Math.PI * 2 / N, inv = (a) => Math.tan(a) - a;
  const half = (r) => 0.96 * Math.PI / (2 * N) + inv(pa) - inv(Math.acos(Math.min(1, rb / r)));   // demi-épaisseur angulaire à r
  const r0 = Math.max(rr, rb), pts = [], p = (r, a) => pts.push([Math.cos(a) * r, Math.sin(a) * r]);
  for (let i = 0; i < N; i++) {
    const c = i * step;
    if (rr < rb) p(rr, c - half(rb));
    for (let k = 0; k <= 6; k++) { const r = r0 + (ra - r0) * k / 6; p(r, c - half(r)); }
    for (let k = 1; k < 3; k++) p(ra, c - half(ra) + 2 * half(ra) * k / 3);
    for (let k = 6; k >= 0; k--) { const r = r0 + (ra - r0) * k / 6; p(r, c + half(r)); }
    if (rr < rb) p(rr, c + half(rb));
    const a0 = c + half(r0), a1 = c + step - half(r0);   // le fond de la denture jusqu'à la dent suivante
    for (let k = 1; k < 3; k++) p(rr, a0 + (a1 - a0) * k / 3);
  }
  const s = new THREE.Shape();
  pts.forEach(([x, y], i) => (i ? s.lineTo(x, y) : s.moveTo(x, y)));
  const hole = (x, y, r) => { const h = new THREE.Path(); h.absarc(x, y, r, 0, Math.PI * 2, true); s.holes.push(h); };
  hole(0, 0, bore);
  const [count, ringR, holeR] = holes;
  for (let k = 0; k < count; k++) { const a = k / count * Math.PI * 2 + Math.PI / count; hole(Math.cos(a) * ringR, Math.sin(a) * ringR, holeR); }
  return s;
}
export function gear(data, pal, scene) {
  keyLight(scene, pal, { reach: 4.8, at: [-6, 9, 8] });
  const root = new THREE.Group(), brass = metal("brass", 0.24), steel = metal(pal.dark ? 0xe2e6ec : 0xc6ccd4, pal.dark ? 0.42 : 0.3), blued = metal(0x2c4fb8, 0.2);
  // A (16 dents) engrène B (10 dents) qui engrène C (8 dents). Les phases sont réglées pour que chaque dent
  // arrive dans un creux : la dent de A vise B, un creux de B regarde A, et une dent de B vise C.
  const A = { teeth: 16, R: 1.6, hole: 0.2, hub: 0.44, x: -1.4, y: 1.95, holes: [6, 0.95, 0.3], m: metal("gold", 0.27) };
  const B = { teeth: 10, R: 1.0, hole: 0.15, hub: 0.32, y: 1.3, holes: [5, 0.6, 0.16], m: steel };
  const C = { teeth: 8, R: 0.8, hole: 0.13, hub: 0.26, holes: [4, 0.45, 0.1], m: enamel(0x2f5fff, { roughness: 0.28 }) };
  const dAB = A.R + B.R, alpha = Math.atan2(B.y - A.y, Math.sqrt(dAB * dAB - (B.y - A.y) ** 2));
  B.x = A.x + Math.cos(alpha) * dAB;
  A.off = alpha;
  const pB = Math.PI * 2 / B.teeth, pC = Math.PI * 2 / C.teeth;
  B.off = alpha + Math.PI - pB / 2;
  const beta = B.off + Math.round((1.0 - B.off) / pB) * pB;
  C.x = B.x + Math.cos(beta) * (B.R + C.R);
  C.y = B.y + Math.sin(beta) * (B.R + C.R);
  C.off = beta + Math.PI - pC / 2;
  const sign = [1, -A.teeth / B.teeth, A.teeth / C.teeth];   // la vitesse de chacun, rapportée à celle de A
  const lift = 0.36, cx = (A.x - A.R + C.x + C.R) / 2, pw = C.x + C.R - (A.x - A.R) + 1.15, ph = 4.3, top = 0.26, cy = top + ph / 2 - 0.04;
  root.add(ground(pal, pw + 0.7, 2), at(woodBase(pal, pw + 0.7, 2, top, { r: 0.08 }), cx, 0, 0));
  // la platine : de l'ardoise sombre, cerclée de laiton, vissée aux quatre coins
  const slate = new THREE.MeshPhysicalMaterial({ color: pal.dark ? 0x2a3040 : 0x2c3446, roughness: 0.5, clearcoat: 0.3, clearcoatRoughness: 0.35 });
  const frame = roundedRect(pw, ph, 0.24);
  frame.holes.push(new THREE.Path(roundedRect(pw - 0.16, ph - 0.16, 0.17).getPoints(10)));
  root.add(at(part(extrude(roundedRect(pw - 0.04, ph - 0.04, 0.22), 0.14, 0.02), slate), cx, cy, -0.62), at(part(extrude(frame, 0.2, 0.025), brass), cx, cy, -0.64));
  for (const sx of [-1, 1]) for (const sy of [-1, 1]) { const s = screw(brass, 0.08); s.rotation.x = Math.PI / 2; root.add(at(s, cx + sx * (pw / 2 - 0.3), cy + sy * (ph / 2 - 0.3), -0.48)); }
  const gears = [A, B, C].map((s, i) => {
    const spin = new THREE.Group(), g = new THREE.Group();
    const holes = new THREE.ExtrudeGeometry(gearShape(s.teeth, s.R, s.hole, s.holes), { depth: 0.3, bevelEnabled: true, bevelThickness: 0.03, bevelSize: 0.022, bevelSegments: 3, curveSegments: 24 }).translate(0, 0, -0.15);
    spin.add(part(holes, s.m));
    const boss = lathe([[0, 0.13], [s.hub * 0.55, 0.13], [s.hub * 0.6, 0.11], [s.hub * 0.8, 0.1], [s.hub, 0.05], [s.hub, 0]].reverse(), i === 1 ? brass : steel, 64);
    boss.rotation.x = Math.PI / 2;
    spin.add(at(boss, 0, 0, 0.17));
    for (let k = 0; k < 5; k++) { const a = k / 5 * Math.PI * 2, v = screw(blued, s.hub * 0.13); v.rotation.x = Math.PI / 2; spin.add(at(v, Math.cos(a) * s.hub * 0.72, Math.sin(a) * s.hub * 0.72, 0.265)); }
    const cap = screw(blued, s.hub * 0.42);
    cap.rotation.x = Math.PI / 2;
    g.add(spin, rod([0, 0, -0.5], [0, 0, 0.2], s.hole - 0.02, steel), at(cap, 0, 0, 0.295));
    g.position.set(s.x, s.y + lift, 0);
    root.add(g);
    return { g, spin, s, k: sign[i], delay: 0.05 + i * 0.15 };
  });
  const intro = 2.3;
  let extra = 0, from = 0, clock = -1;
  return {
    root, studio: "studio", noOutline: true, intro,
    view: { pos: [3.2, 4.8, 13.0], look: [cx, 2.1, 0], fov: 30, aspect: 1.2 },
    poke() { from = extra; clock = 0; },
    update(t, dt) {
      if (clock >= 0) {   // un clic : un quart de tour de plus, en douceur (les rapports gardent les dents engrenées)
        clock += dt;
        const k = phase(clock, 0, 0.9);
        extra = from + k * Math.PI / 2;
        if (k >= 1) clock = -1;
      }
      const turn = (1 - phase(t, 0.15, 1.9)) * Math.PI * 2.4 + extra;   // ils tournent ensemble, puis s'arrêtent bien engrenés
      for (const it of gears) {
        it.g.scale.setScalar(Math.max(0.001, overshoot(t, it.delay, 0.7)));
        it.spin.rotation.z = it.s.off + it.k * turn;
      }
      return t < intro || clock >= 0;
    },
  };
}

// --- La configuration : le pupitre des services, ses boutons, ses interrupteurs et ses câbles ---------------------------------
export function console3d(data, pal, scene) {
  keyLight(scene, pal, { reach: 4.6, at: [-6, 9, 6] });
  const root = new THREE.Group(), W = 5.4, D = 3.5, tilt = 0.3;
  root.add(ground(pal, W + 0.6, D + 0.2));
  // les flancs de noyer, taillés en biais comme ceux d'un vieux synthétiseur
  const side = new THREE.Shape([[-1.75, 0], [1.75, 0], [1.75, 0.5], [1.62, 0.66], [-1.6, 1.72], [-1.75, 1.6]].map(([x, y]) => new THREE.Vector2(x, y)));
  const wood = woodBase(pal, 1, 1, 0.1, { inlay: false }).children[0].material;
  for (const s of [-1, 1]) {
    const geo = extrude(side, 0.24, 0.04).rotateY(-Math.PI / 2).translate(0.12, 0, 0), p = geo.attributes.position, uv = geo.attributes.uv;
    for (let i = 0; i < p.count; i++) uv.setXY(i, p.getZ(i) * 0.28, p.getY(i) * 0.28);
    root.add(at(part(geo, wood), s * (W / 2 + 0.02), 0, 0));
  }
  const shell = new THREE.MeshPhysicalMaterial({ color: pal.dark ? 0x2b3242 : 0x2a3142, roughness: 0.45, metalness: 0.2, clearcoat: 0.3, clearcoatRoughness: 0.4 });
  root.add(at(part(box(W - 0.2, 0.55, D - 0.24, 0.05), shell), 0, 0.3, 0));
  const deck = new THREE.Group();   // le pupitre incliné : tout ce qui suit est posé dessus, x à droite, z vers nous
  deck.position.set(0, 1.0, 0);
  deck.rotation.x = tilt + 0.02;
  root.add(deck);
  deck.add(at(part(box(W - 0.2, 0.5, D - 0.12, 0.05), shell), 0, -0.1, 0));
  const top = 0.15, steel = metal(0xc6ccd4, 0.22), brass = metal("brass", 0.22), dark = china(0x15171c), light = "#e8ecf4";
  const label = (text, x, z, w = 1.1, size = 0.7) => { const t = ink(w, 0.17, words(text, { size, weight: 600, space: 0.06 }), { color: light }); t.rotation.x = -Math.PI / 2; deck.add(at(t, x, top + 0.004, z)); };
  const SERVICES = ["COURS", "ACTUS", "TAUX", "ALERTES"], xs = [-1.95, -0.65, 0.65, 1.95], toggles = [], knobs = [];
  SERVICES.forEach((name, i) => {
    const x = xs[i], on = i !== 3;
    // le voyant : vert, le service est branché ; rouge, il attend sa clé
    const color = on ? 0x35e08a : 0xff5a4d;
    deck.add(at(lathe([[0.1, 0], [0.12, 0.02], [0.12, 0.05], [0.09, 0.06]], steel, 40), x - 0.42, top, -1.32), at(part(new THREE.SphereGeometry(0.088, 32, 20), enamel(color, { emissive: color, emissiveIntensity: pal.dark ? 0.9 : 0.45 })), x - 0.42, top + 0.04, -1.32));
    // le bouton rotatif : une jupe graduée, une calotte moletée, un index blanc
    const knob = new THREE.Group(), grip = [], seg = 144;
    for (let k = 0; k < seg; k++) { const a = k / seg * Math.PI * 2, r = 0.3 + (k % 6 < 3 ? 0.014 : -0.008); grip.push(new THREE.Vector2(Math.cos(a) * r, Math.sin(a) * r)); }
    knob.add(lathe([[0, 0], [0.38, 0], [0.38, 0.03], [0.34, 0.07], [0, 0.07]], dark, 72), at(part(extrude(new THREE.Shape(grip), 0.26, 0.02, 1).rotateX(-Math.PI / 2), dark), 0, 0.06, 0),
      at(lathe([[0, 0.02], [0.22, 0.02], [0.245, 0], [0.245, -0.01]].reverse(), steel, 64), 0, 0.325, 0), at(part(box(0.04, 0.02, 0.2, 0.008), enamel(0xffffff)), 0, 0.345, -0.13));
    const dial = ink(1.16, 1.16, (c, w, h) => {
      c.lineWidth = w * 0.012;
      for (let k = 0; k <= 10; k++) { const a = (-225 + k * 27) * Math.PI / 180, r = w * 0.39; c.beginPath(); c.moveTo(w / 2 + Math.cos(a) * r, h / 2 + Math.sin(a) * r); c.lineTo(w / 2 + Math.cos(a) * r * (k % 5 ? 1.09 : 1.16), h / 2 + Math.sin(a) * r * (k % 5 ? 1.09 : 1.16)); c.stroke(); }
    }, { color: light });
    dial.rotation.x = -Math.PI / 2;
    deck.add(at(dial, x, top + 0.003, -0.62), at(knob, x, top, -0.62));
    knobs.push({ g: knob, to: [0.9, -0.5, 0.2, -1.7][i] });
    label(name, x + 0.14, -1.32, 0.95);
    // l'interrupteur à bascule, puis la prise
    deck.add(at(part(new THREE.CylinderGeometry(0.13, 0.13, 0.05, 6), steel), x, top + 0.025, 0.5), at(lathe([[0.1, 0], [0.1, 0.05], [0.06, 0.09], [0, 0.09]], steel, 40), x, top + 0.04, 0.5));
    const lever = new THREE.Group();
    lever.add(lathe([[0, 0], [0.035, 0], [0.045, 0.3], [0.06, 0.36], [0.05, 0.42], [0, 0.44]], steel, 32));
    deck.add(at(lever, x, top + 0.09, 0.5));
    toggles.push({ g: lever, on });
    deck.add(at(part(new THREE.TorusGeometry(0.13, 0.04, 14, 48).rotateX(Math.PI / 2), brass), x, top + 0.02, 1.16), at(part(new THREE.CircleGeometry(0.1, 32).rotateX(-Math.PI / 2), dark), x, top + 0.006, 1.16));
  });
  // deux câbles de liaison, chacun de la couleur de la marque
  const cable = (a, b, high, color) => {
    const m = new THREE.MeshPhysicalMaterial({ color, roughness: 0.4, clearcoat: 0.5 });
    for (const x of [a, b]) deck.add(at(lathe([[0, 0], [0.085, 0], [0.085, 0.3], [0.06, 0.38], [0.045, 0.5], [0, 0.5]], m, 32), x, top + 0.02, 1.16));
    deck.add(tube([[a, top + 0.45, 1.16], [a + 0.02, top + 0.7, 1.2], [a + (b - a) * 0.25, top + high, 1.5], [a + (b - a) * 0.75, top + high, 1.5], [b - 0.02, top + 0.7, 1.2], [b, top + 0.45, 1.16]], 0.045, m, 120));
  };
  cable(xs[0], xs[1], 0.62, 0x2f6bff);
  cable(xs[1] + 1.3, xs[3], 0.62, 0x35c98a);
  let flip = -1, state = 1;
  return {
    root, studio: "studio", noOutline: true, intro: 2,
    view: { pos: [2.9, 6.6, 9.6], look: [0, 0.85, 0.05], fov: 30, aspect: 1.2 },
    poke() { flip = 0; state = -state; },   // un clic : le dernier interrupteur bascule
    update(t, dt) {
      knobs.forEach((k, i) => { k.g.rotation.y = k.to - (1 - phase(t, 0.2 + i * 0.12, 1.1)) * 3.5; });
      if (flip >= 0) { flip += dt; if (flip > 0.4) flip = -1; }
      toggles.forEach((s, i) => {
        const want = (i === 3 ? -state : 1) * (s.on || i === 3 ? 1 : -1), goal = -0.42 * want * (t < 1 + i * 0.12 ? -1 : 1);
        s.g.rotation.x += (goal - s.g.rotation.x) * Math.min(1, dt * 18);
      });
      return t < 2 || flip >= 0;
    },
  };
}

// --- À propos : la marque FinVeille, une tuile d'émail bleu cerclée d'acier, sur son socle ---------------------------------------
export function logo(data, pal, scene) {
  keyLight(scene, pal, { reach: 4.4, at: [-5, 8, 9] });
  const root = new THREE.Group(), S = 4 / 64, X = (x) => (x - 32) * S, Y = (y) => (32 - y) * S, top = 0.36;   // les coordonnées de logo.svg
  root.add(ground(pal, 4.4, 2.2), woodBase(pal, 4.4, 2.2, top, { r: 0.09 }));
  const tile = new THREE.Group(), outline = roundedRect(4, 4, 16 * S), chrome = metal("silver", 0.14);
  tile.add(at(part(extrude(outline, 0.46, 0.06, 32), chrome), 0, 0, -0.23));
  const inner = roundedRect(3.84, 3.84, 0.93), geo = extrude(inner, 0.08, 0.025, 32), p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) geo.attributes.uv.setXY(i, p.getX(i) / 3.84 + 0.5, p.getY(i) / 3.84 + 0.5);
  const blue = texture(canvas(256, 256, (x) => { const g = x.createLinearGradient(0, 0, 256, 256); g.addColorStop(0, "#3b6cff"); g.addColorStop(1, "#1536b4"); x.fillStyle = g; x.fillRect(0, 0, 256, 256); }), { srgb: true });
  tile.add(at(part(geo, enamel(0xffffff, { map: blue, roughness: 0.3 })), 0, 0, 0.2));
  const white = china(0xf3f6ff), marks = [], z = 0.27;
  const inlay = (shape, depth, x, y, start, m) => { const o = part(extrude(shape, depth, 0.03, 20), m); tile.add(at(o, x, y, z)); marks.push([o, start]); };
  // le F en une seule pièce : la hampe et la barre se rejoignent sans couture
  const F = new THREE.Shape(), r = 3.5 * S, [x0, x1, x2, y0, y1, y2] = [X(16), X(25.5), X(48), Y(51), Y(22.5), Y(13)];
  F.moveTo(x0 + r, y0);
  F.lineTo(x1 - r, y0); F.absarc(x1 - r, y0 + r, r, -Math.PI / 2, 0);
  F.lineTo(x1, y1); F.lineTo(x2 - r, y1); F.absarc(x2 - r, y1 + r, r, -Math.PI / 2, 0);
  F.lineTo(x2, y2 - r); F.absarc(x2 - r, y2 - r, r, 0, Math.PI / 2);
  F.lineTo(x0 + r, y2); F.absarc(x0 + r, y2 - r, r, Math.PI / 2, Math.PI);
  F.lineTo(x0, y0 + r); F.absarc(x0 + r, y0 + r, r, Math.PI, Math.PI * 1.5);
  inlay(F, 0.16, 0, 0, 0.9, white);
  // la courbe : une ligne brisée épaisse, à bouts ronds
  const way = [[25.5, 38.5], [32, 33.2], [38, 36.2], [46, 28.5]].map(([a, b]) => new THREE.Vector2(X(a), Y(b)));
  for (let i = 0; i < 3; i++) {
    const a = way[i], b = way[i + 1], bar = new THREE.Group(), len = a.distanceTo(b), w = 5.5 * S;
    const o = part(extrude(roundedRect(len + w, w, w / 2 - 0.001), 0.152 - i * 0.003, 0.03, 20), white);
    o.rotation.z = Math.atan2(b.y - a.y, b.x - a.x);
    bar.add(o);
    tile.add(at(bar, (a.x + b.x) / 2, (a.y + b.y) / 2, z));
    marks.push([bar, 1.1 + i * 0.1]);
  }
  const dot = part(new THREE.SphereGeometry(5 * S, 48, 32).scale(1, 1, 0.62), enamel(0x6ee7a8, { roughness: 0.25 }));
  marks.push([dot, 1.5]);
  tile.add(at(dot, X(46.5), Y(28), z + 0.13));
  const stand = new THREE.Group();
  stand.add(at(tile, 0, 2, 0));
  stand.position.y = top - 0.05;
  stand.rotation.x = -0.05;
  root.add(stand, at(part(box(2.9, 0.12, 0.66, 0.03), metal("brass", 0.24)), 0, top + 0.03, 0));
  return {
    root, studio: "studio", noOutline: true, intro: 2.2,
    view: { pos: [4.0, 4.4, 12.0], look: [0, 2.2, 0], fov: 29, aspect: 1.2 },
    update(t) {
      const k = phase(t, 0.1, 1.2);
      stand.rotation.y = (1 - k) * -Math.PI * 1.4;
      stand.scale.setScalar(Math.max(0.001, k));
      for (const [m, start] of marks) m.scale.z = Math.max(0.001, overshoot(t, start, 0.5));
      return t < 2.2;
    },
  };
}
