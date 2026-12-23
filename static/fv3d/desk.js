// FinVeille — les maquettes de papier (guide 62) : le brief, les favoris, le glossaire, le quiz, le compte.

import { THREE, phase, overshoot, random, tag, pickFrom } from "./kit.js";
import { keyLight, ground, metal, enamel, canvas, texture } from "./studio.js";
import {
  FONT, SERIF, V3, at, part, box, lathe, roundedRect, extrude, rod, woodBase, ink, words, sheets, pageEdge, paperMat, cloth, leather, china,
  glasses,
} from "./bench.js";

const INSIDE = [["Les taux se détendent", "sur toute la courbe"], ["Les résultats portent", "les valeurs du luxe"]];
function newspaper(x, W, H, front, seed) {   // une page de journal : en-tête, titres, colonnes, photo
  const rnd = random(seed), M = 54, gap = 26, cw = (W - 2 * M - 2 * gap) / 3;
  const fg = "rgba(18,28,70,.92)", mid = "rgba(40,58,140,.5)";
  const acc = "rgba(60,90,230,1)";
  const date = new Date().toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const rule = (y, t = 2, a = M, b = W - M) => { x.fillStyle = fg; x.fillRect(a, y, b - a, t); };
  const fit = (text, max, size, font) => {   // la plus grande taille qui tient dans la largeur
    x.font = `${font} ${size}px ${SERIF}`;
    while (x.measureText(text).width > max && size > 10) { size -= 2; x.font = `${font} ${size}px ${SERIF}`; }
    return size;
  };
  const text = (x0, y0, wd, count, step = 17) => {   // des paragraphes suggérés : des barres fines de longueurs variées
    x.fillStyle = mid;
    let y = y0, left = 0;
    for (let i = 0; i < count; i++) {
      if (left === 0) left = 4 + Math.floor(rnd() * 5);
      left--;
      x.fillRect(x0, y, left === 0 ? wd * (0.25 + rnd() * 0.55) : wd, 6);
      y += left === 0 ? step * 1.9 : step;
    }
  };
  x.textBaseline = "alphabetic";
  x.fillStyle = mid;
  x.font = `600 17px ${FONT}`;
  x.textAlign = "left";
  x.fillText(front ? `N° 412 — ${date.toUpperCase()}` : "ÉCONOMIE — MARCHÉS — ENTREPRISES", M, 62);
  x.textAlign = "right";
  x.fillText(front ? "1,20 €" : "— 4 —", W - M, 62);
  rule(76, 3);
  let y = 330;
  if (front) {
    x.fillStyle = fg;
    x.textAlign = "center";
    x.font = `900 ${fit("LE BRIEF", W - 2 * M - 160, 190, 900)}px ${SERIF}`;
    x.fillText("LE BRIEF", W / 2, 232);
    rule(254, 4);
    rule(264, 1);
    x.fillStyle = mid;
    x.font = `700 15px ${FONT}`;
    x.textAlign = "left";
    x.fillText("ÉDITION DU MATIN", M, 292);
    x.textAlign = "center";
    x.fillText("MARCHÉS, ÉCONOMIE, ENTREPRISES", W / 2, 292);
    x.textAlign = "right";
    x.fillText("BOURSE, TAUX, CRYPTOS", W - M, 292);
    rule(304, 1);
    y = 372;
  }
  x.fillStyle = fg;
  x.textAlign = "left";
  const head = front ? ["Les marchés européens", "ouvrent en nette hausse"] : INSIDE[seed % INSIDE.length];
  const size = Math.min(...head.map((s) => fit(s, 2 * cw + gap, 60, 800)));
  x.font = `800 ${size}px ${SERIF}`;
  head.forEach((s, i) => x.fillText(s, M, y + i * (size + 8)));
  y += head.length * (size + 8) - 6;
  text(M, y + 8, 2 * cw + gap, 3, 15);   // le chapeau
  const py = y + 82, ph = front ? 240 : 190, pw = 2 * cw + gap;   // la photo
  const grad = x.createLinearGradient(M, py, M + pw, py + ph);
  grad.addColorStop(0, "rgba(90,120,255,.5)");
  grad.addColorStop(1, "rgba(160,176,240,.55)");
  x.fillStyle = grad;
  x.fillRect(M, py, pw, ph);
  x.fillStyle = "rgba(255,200,120,.9)";
  x.beginPath(); x.arc(M + pw * 0.72, py + ph * 0.34, 26, 0, Math.PI * 2); x.fill();
  for (let i = 0; i < 24; i++) {   // une ligne d'horizon d'immeubles
    const bw = pw / 24, bh = 30 + rnd() * (ph * 0.55);
    x.fillStyle = "rgba(30,44,120,.4)";
    x.fillRect(M + i * bw + 2, py + ph - bh, bw - 4, bh);
    x.fillStyle = "rgba(255,255,255,.7)";
    for (let k = 0; k < bh / 22; k++) if (rnd() < 0.45) x.fillRect(M + i * bw + 7 + rnd() * (bw - 20), py + ph - bh + 8 + k * 20, 4, 5);
  }
  x.strokeStyle = fg;
  x.lineWidth = 2;
  x.strokeRect(M, py, pw, ph);
  x.fillStyle = mid;
  x.fillRect(M, py + ph + 12, pw * 0.55, 6);   // la légende
  // la colonne de droite : l'essentiel, en liste
  const sx = M + 2 * (cw + gap), sy = y - (size + 8) * head.length + 8;
  x.fillStyle = acc;
  x.fillRect(sx, sy, cw, 8);
  x.font = `800 22px ${FONT}`;
  x.fillText(front ? "L'ESSENTIEL" : "EN CHIFFRES", sx, sy + 40);
  for (let i = 0; i < 4; i++) {
    const yy = sy + 78 + i * 112;
    x.fillStyle = acc;
    x.fillRect(sx, yy, 10, 10);
    x.fillStyle = fg;
    x.fillRect(sx + 24, yy, cw * (0.78 - rnd() * 0.2), 9);
    x.fillStyle = mid;
    x.fillRect(sx + 24, yy + 22, cw * (0.7 - rnd() * 0.2), 6);
    x.fillRect(sx + 24, yy + 40, cw * (0.55 - rnd() * 0.2), 6);
    x.fillRect(sx + 24, yy + 58, cw * (0.62 - rnd() * 0.2), 6);
  }
  // le bas de page : trois colonnes de texte séparées de filets, chacune avec son intertitre
  const by = py + ph + 56;
  rule(by - 14, 2);
  for (let c = 0; c < 3; c++) {
    const cx = M + c * (cw + gap);
    x.fillStyle = fg;
    x.fillRect(cx, by, cw * 0.7, 11);
    text(cx, by + 30, cw, Math.floor((H - 70 - by - 30) / 17), 17);
    if (c) { x.fillStyle = mid; x.fillRect(cx - gap / 2, by, 1.5, H - 70 - by); }
  }
  rule(H - 52, 1);
  x.fillStyle = mid;
  x.font = `600 14px ${FONT}`;
  x.textAlign = "center";
  x.fillText("FINVEILLE, LA VEILLE FINANCIÈRE DU MATIN", W / 2, H - 28);
}

// Une feuille souple : un plan finement découpé, dont `height(u, v)` (de 0 à 1) donne la hauteur.
function sheet(w, d, height, m) {
  const geo = new THREE.PlaneGeometry(w, d, 48, 12).rotateX(-Math.PI / 2), p = geo.attributes.position;
  for (let i = 0; i < p.count; i++) p.setY(i, height(p.getX(i) / w + 0.5, p.getZ(i) / d + 0.5));
  geo.computeVertexNormals();
  return part(geo, m);
}

// --- Le brief : le journal du matin sur une table de noyer, un café, des lunettes ------------------------------------
export function paper(data, pal, scene) {
  keyLight(scene, pal, { reach: 4.2, at: [-6, 8, 4] });
  const root = new THREE.Group(), top = 0.2;
  root.add(ground(pal, 6, 4.8), woodBase(pal, 6, 4.8, top, { r: 0.09 }));
  const page = (front, seed) => paperMat(pal, 1024, 1338, (x) => newspaper(x, 1024, 1338, front, seed));
  const plain = paperMat(pal, 64, 64, () => {}, { stock: "#ece5d5" });
  const daily = (m, seed, curl) => {   // un journal : des feuilles un peu décalées, dont le bord droit se soulève
    const g = new THREE.Group(), rnd = random(seed);
    for (let i = 0; i < 6; i++) {
      const s = sheet(2.75, 3.5, (u, v) => 0.012 + i * 0.017 + curl * (0.3 + i * 0.14) * Math.pow(Math.max(0, u - 0.45) / 0.55, 2.4) * (0.55 + 0.45 * v), i === 5 ? m : plain);
      if (i < 5) s.position.set((rnd() - 0.4) * 0.05, 0, (rnd() - 0.5) * 0.05);
      g.add(s);
    }
    return g;
  };
  const papers = [{ g: daily(page(false, 9), 3, 0.1), rot: 0.2, x: -0.75, y: top, z: -0.1 }, { g: daily(page(true, 5), 4, 0.3), rot: -0.07, x: -0.95, y: top + 0.11, z: 0.1 }];
  papers.forEach((p) => root.add(p.g));
  // la tasse et sa soucoupe : une porcelaine blanche à filet doré
  const cup = new THREE.Group(), white = china(), gold = metal("gold", 0.2);
  cup.add(lathe([[0, 0.02], [0.34, 0.02], [0.36, 0.04], [0.5, 0.07], [0.72, 0.14], [0.76, 0.16], [0.745, 0.175], [0.5, 0.11], [0.32, 0.08], [0, 0.08]], white),
    lathe([[0, 0.09], [0.22, 0.09], [0.25, 0.13], [0.36, 0.24], [0.44, 0.42], [0.475, 0.68], [0.465, 0.69], [0.45, 0.68], [0.42, 0.44], [0.33, 0.25], [0, 0.2]], white),
    at(part(new THREE.TorusGeometry(0.466, 0.01, 10, 96).rotateX(Math.PI / 2), gold), 0, 0.688, 0),
    at(part(new THREE.TorusGeometry(0.755, 0.008, 10, 96).rotateX(Math.PI / 2), gold), 0, 0.17, 0));
  const coffee = part(new THREE.CircleGeometry(0.437, 64).rotateX(-Math.PI / 2), new THREE.MeshPhysicalMaterial({ color: 0x2a1408, roughness: 0.12, clearcoat: 1 }));
  const crema = part(new THREE.RingGeometry(0.36, 0.437, 64).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x8a5a2e, roughness: 0.5 }));
  cup.add(at(coffee, 0, 0.58, 0), at(crema, 0, 0.583, 0));
  const ear = new THREE.CatmullRomCurve3([V3(0.42, 0.58, 0), V3(0.62, 0.6, 0), V3(0.68, 0.42, 0), V3(0.56, 0.27, 0), V3(0.36, 0.28, 0)]);
  cup.add(part(new THREE.TubeGeometry(ear, 40, 0.036, 12), white));
  cup.position.set(1.95, top, -1.05);
  cup.rotation.y = -0.6;
  // une cuillère sur la soucoupe
  const steel = metal("silver", 0.16), spoon = new THREE.Group();
  spoon.add(part(new THREE.SphereGeometry(0.1, 24, 16).scale(1, 0.25, 1.5), steel), rod([0, 0.02, 0.12], [0, 0.1, 0.85], 0.018, steel));
  spoon.position.set(0.2, 0.2, 0.32);
  spoon.rotation.y = 0.9;
  cup.add(spoon);
  const specs = glasses(new THREE.MeshPhysicalMaterial({ color: 0x2a1a12, roughness: 0.2, clearcoat: 1 }));
  specs.position.set(1.75, top + 0.26, 1.05);
  specs.rotation.set(-0.12, -0.35, 0);
  root.add(cup, specs);
  return {
    root, studio: "studio", noOutline: true, intro: 1.8,
    view: { pos: [2.6, 8.0, 8.3], look: [-0.1, 0.2, 0.1], fov: 32, aspect: 1.2 },
    update(t) {
      for (const [i, p] of papers.entries()) {   // les journaux glissent sur la table
        const k = phase(t, 0.1 + i * 0.3, 0.9);
        p.g.position.set(p.x - (1 - k) * 1.2, p.y + (1 - k) * 1.6, p.z);
        p.g.rotation.y = p.rot + (1 - k) * 0.5;
      }
      return t < 1.8;
    },
  };
}

// --- Les favoris : un livre ouvert à la bonne page, et son signet de soie bleue -----------------------------------------
const PAGE = [[0, 0.16], [0.08, 0.3], [0.3, 0.44], [0.7, 0.46], [1.3, 0.38], [1.9, 0.27], [2.15, 0.22]];   // le galbe d'une page [x, hauteur]
const galbe = new THREE.CatmullRomCurve3(PAGE.map(([x, y]) => new THREE.Vector3(x, y, 0)), false, "centripetal").getSpacedPoints(60);
const pageHeight = (x) => { for (let i = 1; i < galbe.length; i++) if (x <= galbe[i].x) { const a = galbe[i - 1], b = galbe[i]; return a.y + (b.y - a.y) * (x - a.x) / Math.max(1e-6, b.x - a.x); } return PAGE.at(-1)[1]; };
export function bookmark(data, pal, scene) {
  keyLight(scene, pal, { reach: 4, at: [-6, 8, 5] });
  const root = new THREE.Group(), top = 0.18, D = 3.05, W = 2.15;
  root.add(ground(pal, 5.6, 4.6), woodBase(pal, 5.6, 4.6, top));
  const book = new THREE.Group();
  book.position.y = top;
  root.add(book);
  const skin = leather(pal.dark ? 0x22325c : 0x1f3266), edge = pageEdge(pal);
  book.add(at(part(box(2 * W + 0.24, 0.07, D + 0.2, 0.03), skin), 0, 0.035, 0));
  for (const s of [-1, 1]) {
    const shape = new THREE.Shape([new THREE.Vector2(0, 0.07), ...galbe.map((p) => new THREE.Vector2(p.x, p.y)), new THREE.Vector2(W + 0.03, 0.07)]);
    const block = sheets(new THREE.ExtrudeGeometry(shape, { depth: D, bevelEnabled: false, curveSegments: 1 }).translate(0, 0, -D / 2), 3);
    const half = part(block, edge);
    half.scale.x = s;
    const face = sheet(W, D, (u) => pageHeight(s > 0 ? u * W : (1 - u) * W) + 0.004, paperMat(pal, 1024, 1452, (x) => newspaper(x, 1024, 1452, false, s > 0 ? 9 : 8)));
    face.position.x = s * W / 2;
    book.add(half, face);
  }
  // la page qui se tourne pendant le montage, puis se pose à gauche
  const leaf = new THREE.Group(), flap = sheet(W, D, (u) => Math.sin(u * Math.PI) * 0.12, paperMat(pal, 1024, 1452, (x) => newspaper(x, 1024, 1452, false, 8)));
  flap.position.x = W / 2;
  leaf.add(flap);
  leaf.position.y = 0.34;
  book.add(leaf);
  // le signet : un ruban qui suit la page, passe par-dessus la tranche et repose sur le bois
  const x0 = 0.95, way = new THREE.CatmullRomCurve3([[0.1, 0.34, -1.5], [0.4, 0.475, -0.9], [0.72, 0.48, -0.1], [x0 - 0.06, 0.46, 0.8], [x0, 0.445, 1.42], [x0 + 0.02, 0.41, 1.56],
    [x0 + 0.03, 0.22, 1.64], [x0 + 0.05, 0.04, 1.76], [x0 + 0.1, 0.016, 2.1]].map((p) => V3(...p)), false, "centripetal");
  const n = 90, wide = 0.15, pos = [], idx = [];
  for (let i = 0; i <= n; i++) {
    const p = way.getPointAt(i / n), notch = i === n ? 0.12 : 0;
    pos.push(p.x - wide, p.y + 0.012, p.z + notch, p.x, p.y + 0.02, p.z - notch * 0.2, p.x + wide, p.y + 0.012, p.z + notch);
    if (i) for (const o of [0, 1]) { const a = (i - 1) * 3 + o, b = i * 3 + o; idx.push(a, b, a + 1, a + 1, b, b + 1); }
  }
  const rg = new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  rg.setIndex(idx);
  rg.computeVertexNormals();
  const silk = part(rg, new THREE.MeshPhysicalMaterial({ color: 0x2f5fff, roughness: 0.42, sheen: 1, sheenColor: 0x9db8ff, sheenRoughness: 0.4, side: THREE.DoubleSide }));
  book.add(silk);
  // un stylo-plume posé à côté
  const pen = new THREE.Group(), black = china(0x15161a), gold = metal("gold", 0.2);
  const barrel = lathe([[0, 0], [0.05, 0.02], [0.085, 0.3], [0.09, 1.0], [0.095, 1.02], [0.1, 1.5], [0.09, 1.95], [0.05, 2.02], [0, 2.03]], black, 40);
  pen.add(barrel, at(part(new THREE.TorusGeometry(0.096, 0.012, 8, 40).rotateX(Math.PI / 2), gold), 0, 1.02, 0), at(part(box(0.035, 0.75, 0.02, 0.01), gold), 0, 1.5, 0.115));
  pen.rotation.set(Math.PI / 2, 0, -1.35);
  pen.position.set(-2.25, top + 0.1, 1.98);
  root.add(pen);
  return {
    root, studio: "studio", noOutline: true, intro: 2.2,
    view: { pos: [2.4, 7.5, 8.2], look: [-0.05, 0.3, 0.15], fov: 32, aspect: 1.2 },
    update(t) {
      const k = phase(t, 0.2, 1.3);
      leaf.rotation.z = k * (Math.PI - 0.06);
      leaf.visible = k < 0.995;
      rg.setDrawRange(0, Math.floor(idx.length / 12 * phase(t, 0.9, 1.1)) * 12);   // le ruban se déroule
      return t < 2.2;
    },
  };
}

// --- Le glossaire : quatre livres reliés, titres à l'or fin ; un clic cherche leur sujet -------------------------------
const TITLES = ["INDICES", "OBLIGATIONS", "ACTIONS", "GLOSSAIRE"];
function gilded(color, w, h, draw) {   // de la toile, et un dessin à l'or : la même forme donne la couleur, la brillance et le métal
  const paint = (bg, fg) => canvas(w, h, (x) => { x.fillStyle = bg; x.fillRect(0, 0, w, h); x.fillStyle = x.strokeStyle = fg; draw(x, w, h); });
  const orm = texture(paint("rgb(255,224,0)", "rgb(255,70,255)"));
  return new THREE.MeshStandardMaterial({ map: texture(paint(`#${new THREE.Color(color).getHexString()}`, "#f0c268"), { srgb: true }), roughnessMap: orm, metalnessMap: orm, roughness: 1, metalness: 1 });
}
function volume(pages, W, h, D, color, title) {
  const g = new THREE.Group(), cover = cloth(color), tc = 0.06, r = h / 2, sz = D / 2 - r, depth = D / 2 + sz, zc = (sz - D / 2) / 2;
  const half = (len, extra = 0, from = -Math.PI / 2, span = Math.PI, open = false) =>
    new THREE.CylinderGeometry(r + extra, r + extra, len, 48, 1, open, from, span).rotateZ(Math.PI / 2).translate(0, h / 2, sz);
  g.add(at(part(box(W, tc, depth, 0.02), cover), 0, tc / 2, zc), at(part(box(W, tc, depth, 0.02), cover), 0, h - tc / 2, zc), part(half(W), cover),
    part(sheets(box(W - 0.14, h - 2 * tc + 0.004, depth - 0.1, 0.01).translate(0, h / 2, zc - 0.03), 3), pages));
  g.add(part(half(W * 0.62, 0.006, -Math.PI / 2 + 0.35, Math.PI - 0.7, true), gilded(color, 256, 1024, (x, w, H) => {
    x.translate(w / 2, H / 2); x.rotate(Math.PI / 2);
    x.font = `700 ${Math.min(120, 1000 / title.length * 1.05)}px ${SERIF}`; x.textAlign = "center"; x.textBaseline = "middle"; x.letterSpacing = "8px";
    x.fillText(title, 4, 6);
  })));
  const gold = metal("gold", 0.28);
  for (const x of [-0.42, -0.37, 0.37, 0.42]) g.add(part(half(0.03, 0.012, -Math.PI / 2 + 0.15, Math.PI - 0.3).translate(x * W, 0, 0), gold));   // les nerfs
  return { g, zc, depth };
}
export function books(data, pal, scene) {
  keyLight(scene, pal, { reach: 3.6, at: [-5, 9, 6] });
  const root = new THREE.Group();
  root.add(ground(pal, 4, 3.2));
  const pages = pageEdge(pal);
  const specs = [{ w: 3.5, h: 0.66, d: 2.5, c: 0x2c5140, ry: 0.1, x: 0.05 }, { w: 2.95, h: 0.54, d: 2.15, c: 0x7c2830, ry: -0.2, x: -0.25 },
    { w: 3.3, h: 0.6, d: 2.35, c: pal.dark ? 0x2b4fb0 : 0x24469f, ry: 0.2, x: 0.2 }, { w: 2.7, h: 0.48, d: 1.95, c: 0x2c2733, ry: -0.1, x: 0.05 }];
  let y = 0;
  const stack = specs.map((s, i) => {
    const { g: b, zc, depth } = volume(pages, s.w, s.h, s.d, s.c, TITLES[i]);
    b.position.x = s.x;
    b.rotation.y = s.ry;
    if (i === 3) {   // le plat du dessus : un encadrement et un « A » dorés
      const plate = part(new THREE.PlaneGeometry(s.w - 0.24, depth - 0.2).rotateX(-Math.PI / 2), gilded(0x1b1820, 1024, 700, (x, w, h) => {
        x.lineWidth = 9; x.strokeRect(34, 34, w - 68, h - 68); x.lineWidth = 3; x.strokeRect(54, 54, w - 108, h - 108);
        x.font = `700 430px ${SERIF}`; x.textAlign = "center"; x.textBaseline = "middle"; x.fillText("A", w * 0.32, h * 0.54);
        x.font = `600 52px ${SERIF}`; x.textAlign = "left"; x.fillText("Le vocabulaire", w * 0.52, h * 0.45); x.fillText("de la finance", w * 0.52, h * 0.56);
      }));
      plate.castShadow = false;
      b.add(at(plate, 0, s.h + 0.004, zc));
      const specs = glasses(new THREE.MeshPhysicalMaterial({ color: 0x24170f, roughness: 0.2, clearcoat: 1 }));
      specs.scale.setScalar(0.8);
      specs.position.set(0.62, s.h + 0.2, 0.28);
      specs.rotation.set(-0.12, 0.35, 0);
      b.add(specs);
    }
    const holder = new THREE.Group().add(b), rest = y;
    holder.position.y = y;
    y += s.h;
    root.add(holder);
    tag(holder, i);
    return { holder, rest, delay: 0.1 + i * 0.25, title: TITLES[i] };
  });
  const intro = 1.9;
  let hover = null;
  // un clic sur un livre cherche son sujet dans le glossaire (le dessus de la pile : tout le glossaire)
  const terms = { GLOSSAIRE: "", ACTIONS: "action", OBLIGATIONS: "obligation", INDICES: "indice" };
  return {
    root, studio: "studio", noOutline: true, intro,
    view: { pos: [3.4, 4.9, 8.6], look: [0, 1.12, 0.1], fov: 30, aspect: 1.2 },
    update(t) {
      let moving = t < intro;
      for (const b of stack) {
        const k = phase(t, b.delay, 0.8), out = b === hover ? 0.35 : 0;   // le livre visé sort de la pile
        b.holder.position.y = b.rest + (1 - k) * 3.5;
        b.holder.rotation.y = (1 - k) * 0.7;
        const z = b.holder.position.z + (out - b.holder.position.z) * 0.25;
        if (Math.abs(z - out) > 0.002) moving = true;
        b.holder.position.z = z;
      }
      return moving;
    },
    pick: (ray) => pickFrom(ray, stack.map((b) => b.holder), (id) => stack[id].title.charAt(0) + stack[id].title.slice(1).toLowerCase(),
      (id) => terms[stack[id].title] ?? stack[id].title.toLowerCase()),
    setHover(id) { hover = id == null || id === "all" ? null : stack[id]; },
  };
}

// --- Le quiz : quatre cartes dans leur porte-cartes ; la bonne réponse se lève ------------------------------------------
export function quiz(data, pal, scene) {
  keyLight(scene, pal, { reach: 3.6, at: [-5, 8, 7] });
  const root = new THREE.Group(), W = 1.35, H = 2.0;
  root.add(ground(pal, 4.4, 1.9));
  const base = woodBase(pal, 4.4, 1.6, 0.42, { r: 0.08, inlay: false });
  root.add(base, at(part(box(4.0, 0.05, 0.05, 0.015), metal("brass", 0.25)), 0, 0.4, 0.62));
  const plate = part(box(1.3, 0.2, 0.03, 0.01), metal("brass", 0.3));
  root.add(at(plate, 0, 0.21, 0.805), at(ink(1.3, 0.2, words("QUIZ", { size: 0.62, space: 0.12 })), 0, 0.21, 0.822));
  const cards = ["A", "B", "C", "D"].map((letter, i) => {
    const right = i === 2, tone = right ? "#137a43" : "#1d3f9e";
    const g = new THREE.Group(), card = new THREE.Group();
    const face = paperMat(pal, 540, 800, (x, w, h) => {
      x.strokeStyle = x.fillStyle = tone;
      x.lineWidth = 8; x.beginPath(); x.roundRect(36, 36, w - 72, h - 72, 26); x.stroke();
      x.lineWidth = 2; x.beginPath(); x.roundRect(50, 50, w - 100, h - 100, 18); x.stroke();
      x.textAlign = "center"; x.textBaseline = "middle";
      x.font = `800 340px ${FONT}`; x.fillText(letter, w / 2, h * 0.47);
      for (const s of [0, 1]) { x.save(); x.translate(s ? w - 96 : 96, s ? h - 104 : 104); x.rotate(s * Math.PI); x.font = `800 72px ${FONT}`; x.fillText(letter, 0, 0); x.restore(); }
    }, { stock: "#faf7ef" });
    const outline = roundedRect(W, H, 0.11), print = new THREE.ShapeGeometry(outline, 10), p = print.attributes.position;
    for (let k = 0; k < p.count; k++) print.attributes.uv.setXY(k, p.getX(k) / W + 0.5, p.getY(k) / H + 0.5);
    card.add(part(extrude(outline, 0.045, 0.008), new THREE.MeshStandardMaterial({ color: pal.dark ? 0xc9c4b8 : 0xe8e2d3, roughness: 0.8 })), at(part(print, face), 0, 0, 0.047));
    card.position.y = H / 2;
    g.add(card);
    if (right) {   // le jeton vert de la bonne réponse
      const badge = new THREE.Group(), tick = new THREE.Shape([[-0.13, 0.0], [-0.09, 0.045], [-0.035, -0.01], [0.095, 0.125], [0.135, 0.085], [-0.035, -0.095]].map(([x, y]) => new THREE.Vector2(x, y)));
      badge.add(part(new THREE.CylinderGeometry(0.3, 0.3, 0.07, 64).rotateX(Math.PI / 2), metal("gold", 0.22)),
        at(part(new THREE.CylinderGeometry(0.262, 0.262, 0.08, 64).rotateX(Math.PI / 2), enamel(0x1f9d57)), 0, 0, 0.004), at(part(extrude(tick, 0.04, 0.008), china()), 0, 0, 0.044));
      at(badge, W * 0.42, H * 0.95, 0.09);
      g.add(badge);
      g.userData.badge = badge;
    }
    root.add(g);
    return { g, i, right };
  });
  return {
    root, studio: "studio", noOutline: true, intro: 2,
    view: { pos: [1.5, 3.6, 9.4], look: [0, 1.3, 0], fov: 28, aspect: 1.15 },
    update(t) {
      for (const it of cards) {
        const k = phase(t, 0.15 + it.i * 0.13, 0.7), a = (it.i - 1.5) * 0.17 * k;
        it.g.position.set((it.i - 1.5) * 0.86 * k, 0.1 + (1 - k) * 1.8 - Math.abs(it.i - 1.5) * 0.05 + (it.right ? 0.29 * phase(t, 1.1, 0.7) : 0), 0.36 - it.i * 0.16);
        it.g.rotation.set(-0.1, 0, -a);
        it.g.scale.setScalar(Math.max(0.001, k));
        it.g.userData.badge?.scale.setScalar(Math.max(0.001, overshoot(t, 1.5, 0.45)));
      }
      return t < 2;
    },
  };
}

// --- Le compte : la carte de membre sur son support, et une clé ----------------------------------------------------------
export function member(data, pal, scene) {
  keyLight(scene, pal, { reach: 3.8, at: [-5, 8, 7] });
  const root = new THREE.Group(), W = 3.3, H = 2.08, top = 0.3;
  root.add(ground(pal, 4.6, 2.9), woodBase(pal, 4.6, 2.9, top));
  const stand = new THREE.Group(), outline = roundedRect(W, H, 0.17), card = new THREE.Group();
  const face = canvas(1320, 832, (x, w, h) => {
    const g = x.createLinearGradient(0, 0, w, h);
    g.addColorStop(0, "#1b3a94"); g.addColorStop(1, "#0b1638");
    x.fillStyle = g; x.fillRect(0, 0, w, h);
    x.strokeStyle = "rgba(255,255,255,0.055)"; x.lineWidth = 3;
    for (let i = 0; i < 26; i++) { x.beginPath(); x.arc(w * 1.02, h * 1.1, 80 + i * 46, 0, 7); x.stroke(); }
    const s = 128 / 64, tile = x.createLinearGradient(80, 76, 208, 204);   // le logo
    tile.addColorStop(0, "#3b6cff"); tile.addColorStop(1, "#1536b4");
    x.save(); x.translate(80, 76); x.scale(s, s);
    x.fillStyle = tile; x.beginPath(); x.roundRect(0, 0, 64, 64, 16); x.fill();
    x.fillStyle = "#fff"; x.beginPath(); x.roundRect(16, 13, 9.5, 38, 3.5); x.roundRect(16, 13, 32, 9.5, 3.5); x.fill();
    x.strokeStyle = "#fff"; x.lineWidth = 5.5; x.lineCap = x.lineJoin = "round";
    x.beginPath(); x.moveTo(25.5, 38.5); x.lineTo(32, 33.2); x.lineTo(38, 36.2); x.lineTo(46, 28.5); x.stroke();
    x.fillStyle = "#6ee7a8"; x.beginPath(); x.arc(46.5, 28, 5, 0, 7); x.fill();
    x.restore();
    x.fillStyle = "#fff"; x.textBaseline = "middle"; x.font = `700 76px ${FONT}`; x.fillText("FinVeille", 240, 142);
    x.fillStyle = "#e9c46f"; x.font = `600 40px ${FONT}`; x.letterSpacing = "10px"; x.fillText("CARTE DE MEMBRE", 84, h - 96);
  });
  const print = new THREE.ShapeGeometry(outline, 16), p = print.attributes.position;
  for (let k = 0; k < p.count; k++) print.attributes.uv.setXY(k, p.getX(k) / W + 0.5, p.getY(k) / H + 0.5);
  const gold = metal("gold", 0.22);
  card.add(part(extrude(outline, 0.07, 0.015), gold), at(part(print, new THREE.MeshPhysicalMaterial({ map: texture(face, { srgb: true }), roughness: 0.4, metalness: 0.2, clearcoat: 1, clearcoatRoughness: 0.12 })), 0, 0, 0.072));
  // le portrait : une silhouette en relief dans un médaillon
  const medal = new THREE.Group();
  medal.add(part(new THREE.TorusGeometry(0.47, 0.03, 16, 96), gold), part(new THREE.CircleGeometry(0.47, 64), enamel(0x2a55d8)));
  medal.add(at(part(new THREE.SphereGeometry(0.16, 32, 24).scale(1, 1.1, 0.45), china()), 0, 0.12, 0.02));
  const bust = new THREE.Shape();
  bust.absarc(0, -0.38, 0.31, 0.12, Math.PI - 0.12, false);
  medal.add(at(part(extrude(bust, 0.07, 0.025), china()), 0, 0, 0.004));
  card.add(at(medal, 1.02, 0.02, 0.085));
  card.position.y = H / 2;
  stand.add(card);
  stand.position.set(0, top - 0.02, -0.35);
  stand.rotation.set(-0.2, 0.06, 0);
  root.add(stand, at(part(box(W * 0.9, 0.16, 0.12, 0.03), metal("brass", 0.26)), 0, top + 0.08, -0.22));
  // la clé et son étiquette de cuir
  const key = new THREE.Group(), brass = metal("brass", 0.22);
  key.add(part(new THREE.TorusGeometry(0.2, 0.05, 16, 64), brass), rod([0.22, 0, 0], [1.25, 0, 0], 0.045, brass), at(part(new THREE.TorusGeometry(0.06, 0.02, 10, 32).rotateY(Math.PI / 2), brass), 0.33, 0, 0));
  for (const [x, l] of [[1.02, 0.2], [1.12, 0.14], [1.2, 0.22]]) key.add(at(part(box(0.06, l, 0.05, 0.01), brass), x, -l / 2 - 0.02, 0));
  const label = roundedRect(0.85, 0.42, 0.1);
  const hide = part(extrude(label, 0.05, 0.015), leather(0x2f5fe0));
  key.add(at(hide, -0.72, 0.03, -0.03), at(part(new THREE.TorusGeometry(0.12, 0.014, 8, 40).rotateX(0.9), gold), -0.27, 0, 0));
  key.rotation.set(-Math.PI / 2, 0, 0.22);
  root.add(key);
  return {
    root, studio: "studio", noOutline: true, intro: 1.9,
    view: { pos: [2.8, 4.4, 9.0], look: [0, 1.15, 0.1], fov: 30, aspect: 1.2 },
    update(t) {
      const k = phase(t, 0.1, 1.0);
      card.position.y = H / 2 + (1 - k) * 2.4;
      card.rotation.y = (1 - k) * Math.PI;
      key.position.set(0.1, top + 0.055 + (1 - phase(t, 0.7, 0.8)) * 1.6, 0.86);
      return t < 1.9;
    },
  };
}
