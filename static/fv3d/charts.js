// FinVeille — les graphiques en volume (guide 62) : le fil heure par heure, le portefeuille, les intérêts, les taux.
// Des objets de bureau : un socle de noyer, une règle de laiton gravée, et la donnée en émail ou en pièces de monnaie.

import { THREE, phase, overshoot, random, tag, pickFrom } from "./kit.js";
import { keyLight, ground, metal, enamel, session, planar, walnut } from "./studio.js";
import { isPhone } from "./phone.js";
import { V3, at, part, box, lathe, tour, tube, rod, mix, ruler, woodBase, ink, words, extrude, hoverStep, fr, unit, pct } from "./bench.js";

const PALE = 0x9fb6ea, DEEP = 0x2350d8;   // la gamme de bleus des données : pâle (peu, ancien), profond (beaucoup, récent)

// --- Le fil en chiffres : les dépêches heure par heure, la dernière en laiton ------------------------------------------
const DAY = [3, 2, 2, 1, 2, 4, 9, 17, 26, 31, 27, 22, 19, 21, 25, 29, 27, 22, 16, 12, 9, 7, 5, 4];
export function bars(data, pal, scene) {
  const values = (data?.values?.length ? data.values : DAY).slice(-24).map((v) => Math.max(0, +v || 0));
  const n = values.length, pitch = 0.46, w = 0.36, d = 0.8, vmax = Math.max(1, ...values), top = 0.26, H = 4.2;
  const names = data?.labels?.slice(-24) || [], labels = values.map((_, i) => names[i] ?? `${24 - n + i} h`);
  const W = n * pitch + 0.8, X = (i) => (i - (n - 1) / 2) * pitch;
  keyLight(scene, pal, { reach: W / 2 + 1.5, at: [-7, 10, 9] });
  const root = new THREE.Group();
  root.add(ground(pal, W, 2.5), woodBase(pal, W, 2.5, top, { r: 0.07, inlay: false }));
  const axis = ruler(n * pitch + 0.3, values.map((_, i) => ({ x: X(i), text: i % 3 === 0 ? labels[i] : "", major: i % 3 === 0 })), { depth: 0.46, size: 0.56 });
  root.add(at(axis, 0, top + 0.13, 0.86));
  const brass = metal("gold", 0.22);
  const cols = values.map((v, i) => {
    const h = 0.12 + H * v / vmax, now = i === n - 1, g = new THREE.Group(), color = mix(PALE, DEEP, v / vmax);
    g.add(part(box(w, h, d, 0.045).translate(0, h / 2, 0), now ? brass : enamel(color, { emissive: color, emissiveIntensity: pal.dark ? 0.12 : 0 })));
    if (now) g.add(rod([0, h, 0], [0, h + 0.55, 0], 0.016, brass), at(part(new THREE.SphereGeometry(0.09, 32, 24), enamel(0x2fd07f, { emissive: 0x2fd07f, emissiveIntensity: 0.25 })), 0, h + 0.6, 0));
    tag(g, i);
    g.position.set(X(i), top, -0.2);
    root.add(g);
    return { g, y0: top, delay: i * 0.045 };
  });
  const intro = (n - 1) * 0.045 + 0.75;
  let hover = null;
  return {
    root, studio: "studio", noOutline: true, intro,
    view: { pos: [5.0, 6.6, 18.4], look: [0, 1.75, 0], fov: 32, aspect: 1.2 },
    update(t, dt) {
      for (const c of cols) c.g.scale.y = Math.max(0.001, overshoot(t, c.delay, 0.7));
      return hoverStep(cols, hover, dt, 0.12) || t < intro;
    },
    pick: (ray) => pickFrom(ray, cols.map((c) => c.g), (id) => `${labels[id]} : ${fr(values[id])} dépêche${values[id] >= 2 ? "s" : ""}`),
    setHover(id) { hover = id == null ? null : cols[id]; },
  };
}

// --- Le portefeuille : un anneau en parts ; la hauteur dit le poids, l'émail du dessus la séance ------------------------
function sector(a0, a1, r0, r1) {
  const s = new THREE.Shape();
  s.absarc(0, 0, r1, a0, a1, false);
  s.absarc(0, 0, r0, a1, a0, true);
  return s;
}
export function ring(data, pal, scene) {
  const demo = [34, 24, 18, 14, 10].map((weight, i) => ({ name: `Action ${"ABCDE"[i]}`, weight, c: null }));
  const given = (data?.slices?.length ? data.slices : demo).map((s) => ({ ...s, weight: Math.max(0, +s.weight || 0) }));
  const sum = given.reduce((a, s) => a + s.weight, 0) || 1, wmax = Math.max(1e-6, ...given.map((s) => s.weight));
  const R = 2.75, r = 1.3, top = 0.24;
  keyLight(scene, pal, { reach: 4.6, at: [-6, 10, 6] });
  const root = new THREE.Group(), brass = metal("brass", 0.24), steel = metal(pal.dark ? 0xdde2ea : 0xd4d9e0, pal.dark ? 0.46 : 0.36);
  const disc = tour([[0, 0], [3.3, 0], [3.36, 0.04], [3.36, top - 0.06], [3.3, top], [0, top]], walnut(pal, random(5)), 192);
  planar(disc.geometry, 0.28);
  root.add(ground(pal, 7, 7), disc, tour([[3.35, 0.09], [3.385, 0.095], [3.385, 0.135], [3.35, 0.14]], brass, 192));
  // le moyeu : une poignée de laiton tournée, comme un presse-papiers
  root.add(at(lathe([[0, 0], [0.85, 0], [0.88, 0.03], [0.84, 0.09], [0.6, 0.14], [0.36, 0.22], [0.24, 0.4], [0.23, 0.52], [0.34, 0.66], [0.4, 0.82], [0.36, 0.98], [0.22, 1.08], [0, 1.1]], brass), 0, top, 0));
  const step = Math.min(0.2, 1.2 / given.length), rank = [...given].sort((a, b) => b.weight - a.weight);
  let acc = 0;
  const slices = given.map((s, i) => {
    const share = s.weight / sum, mid = Math.PI / 2 - (acc + share / 2) * Math.PI * 2, half = Math.max(0.012, share * Math.PI - 0.022);
    acc += share;
    const h = Math.max(0.3, 2.2 * s.weight / wmax), a0 = mid - half, a1 = mid + half, m = Math.min(0.09, half * 0.4);
    const curve = Math.max(6, Math.ceil(half * 40)), g = new THREE.Group();
    const tone = s.c != null ? session(pal, s.c) : mix(DEEP, PALE, rank.indexOf(s) / Math.max(1, given.length - 1));
    g.add(part(extrude(sector(a0, a1, r, R), h, 0.03, curve).rotateX(-Math.PI / 2), steel));
    g.add(at(part(extrude(sector(a0 + m * 0.7, a1 - m * 0.7, r + 0.12, R - 0.12), 0.05, 0.015, curve).rotateX(-Math.PI / 2), enamel(tone, { emissive: tone, emissiveIntensity: pal.dark ? 0.15 : 0 })), 0, h - 0.02, 0));
    if (share > 0.045) {   // le poids, écrit sur la part, face à nous
      const size = Math.min(1.15, half * 3.2), t = ink(size, size * 0.42, words(unit(share * 100, "%"), { size: 0.72, weight: 800 }), { color: new THREE.Color(tone).getHSL({}, THREE.SRGBColorSpace).l > 0.7 ? "#12285f" : "#ffffff", rough: 0.4 });
      t.rotation.x = -Math.PI / 2;
      g.add(at(t, Math.cos(mid) * (r + R) / 2, h + 0.034, -Math.sin(mid) * (r + R) / 2));
    }
    tag(g, i);
    g.position.y = top;
    root.add(g);
    return { g, y0: top, share, delay: 0.1 + i * step, ...s };
  });
  const intro = 0.1 + (given.length - 1) * step + 0.8;
  let hover = null;
  return {
    root, studio: "studio", noOutline: true, intro,
    view: { pos: [2.6, 10.2, 10.8], look: [0, 0.65, 0.1], fov: 32, aspect: 1.2 },
    update(t, dt) {
      for (const s of slices) s.g.scale.y = Math.max(0.001, overshoot(t, s.delay, 0.75));
      return hoverStep(slices, hover, dt) || t < intro;
    },
    pick: (ray) => pickFrom(ray, slices.map((s) => s.g), (id) => {
      const s = slices[id];
      return [s.name, unit(s.share * 100, "%"), s.c != null ? pct(s.c) : ""].filter(Boolean).join(", ");
    }),
    setHover(id) { hover = id == null ? null : slices[id]; },
  };
}

// --- Les intérêts composés : une pile de pièces par année ; l'argent est versé, l'or est gagné ----------------------------
export function stairs(data, pal, scene) {
  const monthly = data?.monthly ?? 100, rate = data?.rate ?? 5, years = 15, mr = rate / 100 / 12, phone = isPhone();
  const rows = Array.from({ length: years }, (_, y) => {
    const m = (y + 1) * 12, paid = monthly * m, total = mr > 0 ? monthly * ((1 + mr) ** m - 1) / mr : paid;
    return { year: y + 1, paid, total, gain: total - paid };
  });
  const most = Math.max(1, rows.at(-1).total), H = 4.6, pitch = 0.8, R = 0.36, thick = phone ? 0.16 : 0.105, base = 0.26, rnd = random(12);
  const W = years * pitch + 0.7, X = (i) => (i - (years - 1) / 2) * pitch;
  keyLight(scene, pal, { reach: W / 2 + 1.5, at: [-7, 10, 9] });
  const root = new THREE.Group();
  root.add(ground(pal, W, 2.3), woodBase(pal, W, 2.3, base, { r: 0.07, inlay: false }));
  root.add(at(ruler(years * pitch + 0.2, rows.map((row, i) => ({ x: X(i), text: `${row.year}`, major: true })), { depth: 0.46, size: 0.56 }), 0, base + 0.13, 0.78));
  root.add(at(ink(1.2, 0.2, words("ANNÉES", { size: 0.6, space: 0.12 }), { color: "#e3c48c" }), 0, 0.12, 1.152));
  // une pièce : un listel, un champ en creux, une tranche ; assez simple pour en empiler des centaines
  const e = thick / 2, coin = new THREE.LatheGeometry([[0, -e * 0.86], [R * 0.84, -e * 0.86], [R * 0.88, -e], [R * 0.97, -e], [R, -e * 0.8], [R, e * 0.8], [R * 0.97, e], [R * 0.88, e], [R * 0.84, e * 0.86], [0, e * 0.86]]
    .map(([x, y]) => new THREE.Vector2(x, y)), phone ? 24 : 48);
  const silver = metal("silver", 0.24), gold = metal("gold", 0.24), dummy = new THREE.Object3D();
  const steps = rows.map((row, i) => {
    const g = new THREE.Group(), paid = Math.max(1, Math.round(row.paid / most * H / thick)), gain = Math.round(row.gain / most * H / thick);
    const pile = [[silver, paid, 0], [gold, gain, paid]].map(([m, count, from]) => {
      const mesh = new THREE.InstancedMesh(coin, m, Math.max(1, count));
      for (let k = 0; k < count; k++) {
        dummy.position.set((rnd() - 0.5) * 0.035, (from + k + 0.5) * thick, (rnd() - 0.5) * 0.035);
        dummy.rotation.y = rnd() * 6;
        dummy.updateMatrix();
        mesh.setMatrixAt(k, dummy.matrix);
      }
      mesh.count = count;
      mesh.castShadow = mesh.receiveShadow = true;
      mesh.computeBoundingSphere();
      g.add(mesh);
      return { mesh, count, from };
    });
    tag(g, i);
    g.position.set(X(i), base, -0.25);
    root.add(g);
    return { g, y0: base, pile, all: paid + gain, delay: 0.1 + i * 0.07, ...row };
  });
  const intro = 0.1 + (years - 1) * 0.07 + 1.0;
  let hover = null;
  return {
    root, studio: "studio", noOutline: true, intro,
    view: { pos: [5.0, 6.8, 18.6], look: [0, 1.95, 0], fov: 32, aspect: 1.2 },
    update(t, dt) {
      if (t < intro || !steps.done) {   // les pièces s'empilent une à une
        for (const s of steps) {
          const shown = Math.round(s.all * phase(t, s.delay, 0.9));
          for (const p of s.pile) p.mesh.count = Math.max(0, Math.min(p.count, shown - p.from));
        }
        steps.done = t >= intro;
      }
      return hoverStep(steps, hover, dt, 0.12) || t < intro;
    },
    pick: (ray) => pickFrom(ray, steps.map((s) => s.g), (id) => `Année ${steps[id].year} : ${unit(steps[id].total, "€")} dont ${unit(steps[id].gain, "€")} d'intérêts`),
    setHover(id) { hover = id == null ? null : steps[id]; },
  };
}

// --- La courbe des taux : une lame par date, la plus récente devant, en bleu profond -------------------------------------
const CURVES = [
  [3.4, 3.5, 3.6, 3.8, 4.0, 4.3, 4.6], [3.2, 3.3, 3.5, 3.6, 3.9, 4.1, 4.4], [2.9, 3.1, 3.2, 3.5, 3.7, 4.0, 4.3],
  [2.5, 2.7, 2.9, 3.1, 3.4, 3.8, 4.1], [1.9, 2.1, 2.4, 2.7, 3.1, 3.5, 3.9], [1.2, 1.4, 1.7, 2.1, 2.6, 3.1, 3.6],
];
const AGES = ["Aujourd'hui", "Il y a 1 mois", "Il y a 3 mois", "Il y a 6 mois", "Il y a 1 an", "Il y a 2 ans"];
const TERMS = ["3 m", "6 m", "1 a", "2 a", "5 a", "10 a", "30 a"];
export function ridges(data, pal, scene) {
  const curves = (data?.curves?.length ? data.curves : CURVES).slice(0, 8), n = curves.length, m = curves[0].length;
  const all = curves.flat().map((v) => +v || 0), vmax = Math.max(1, ...all), low = Math.min(...all) * 0.7;
  const half = 3.4, gap = 0.62, thick = 0.3, top = 0.26, deep = n * gap + 1.5, zFront = (n - 1) / 2 * gap - 0.2;
  // chaque lame est un peu plus haute que celle de devant : toutes les courbes restent lisibles
  const Y = (v, k) => 0.35 + ((+v || 0) - low) / Math.max(0.01, vmax - low) * 2.5 + k * 0.5, X = (i) => -half + 2 * half * i / (m - 1);
  keyLight(scene, pal, { reach: 6, at: [-7, 10, 7] });
  const root = new THREE.Group(), brass = metal("brass", 0.22);
  root.add(ground(pal, 8.4, deep), woodBase(pal, 8.4, deep, top, { r: 0.08, inlay: false }));
  root.add(at(ruler(2 * half + 0.8, curves[0].map((_, i) => ({ x: X(i), text: m === TERMS.length ? TERMS[i] : `${i + 1}`, major: true })), { depth: 0.5, size: 0.56 }), 0, top + 0.14, zFront + 0.66));
  const blades = curves.map((ys, k) => {
    const g = new THREE.Group(), color = mix(DEEP, pal.dark ? 0x8fa4d8 : 0xc3d2f4, Math.pow(k / Math.max(1, n - 1), 0.8));
    const line = new THREE.CatmullRomCurve3(ys.map((v, i) => V3(X(i), Y(v, k), 0)), false, "centripetal").getPoints(90);
    const shape = new THREE.Shape([new THREE.Vector2(-half, 0), new THREE.Vector2(half, 0), ...line.reverse().map((p) => new THREE.Vector2(p.x, p.y))]);
    g.add(at(part(extrude(shape, thick, 0.035, 1), enamel(color, { roughness: 0.42, emissive: color, emissiveIntensity: pal.dark ? 0.1 : 0 })), 0, 0, -thick / 2));
    if (k === 0) {   // la courbe du jour : un jonc de laiton, une bille et son taux par échéance
      g.add(tube(ys.map((v, i) => [X(i), Y(v, 0) + 0.02, 0]), 0.035, brass, 120));
      ys.forEach((v, i) => {
        g.add(at(part(new THREE.SphereGeometry(0.095, 32, 24), brass), X(i), Y(v, 0) + 0.03, 0));
        const t = ink(0.86, 0.28, words(unit(+v || 0, "%", 1), { size: 0.74 }), { color: "#ffffff", rough: 0.4 });
        g.add(at(t, X(i) + (i === 0 ? 0.36 : i === m - 1 ? -0.36 : 0), Math.max(0.2, Y(v, 0) - 0.36), thick / 2 + 0.004));
      });
    }
    tag(g, k);
    g.position.set(0, top, zFront - k * gap);
    root.add(g);
    return { g, y0: top, name: AGES[k] || `Courbe ${k + 1}`, from: +ys[0] || 0, to: +ys.at(-1) || 0, delay: 0.1 + (n - 1 - k) * 0.18 };
  });
  const intro = 0.1 + (n - 1) * 0.18 + 0.85;
  let hover = null;
  return {
    root, studio: "studio", noOutline: true, intro,
    view: { pos: [4.4, 8.2, 13.6], look: [0, 1.75, 0], fov: 32, aspect: 1.2 },
    update(t, dt) {
      for (const b of blades) b.g.scale.y = Math.max(0.001, overshoot(t, b.delay, 0.8));
      return hoverStep(blades, hover, dt) || t < intro;
    },
    pick: (ray) => pickFrom(ray, blades.map((b) => b.g), (id) => `${blades[id].name} : de ${unit(blades[id].from, "%", 2)} à ${unit(blades[id].to, "%", 2)}`),
    setHover(id) { hover = id == null ? null : blades[id]; },
  };
}
