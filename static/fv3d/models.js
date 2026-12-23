// FinVeille — les maquettes principales (guide 33) : le CAC 40, le globe des places, les cryptomonnaies, l'assistant.
//
// Chaque maquette est une fonction (données, palette, scène) qui rend :
//   root     le groupe à poser dans la vitrine (sans transformation propre)
//   view     la caméra : { pos, look, fov, aspect } (aspect : la largeur / hauteur pour laquelle le cadrage est pensé)
//   intro    la durée du montage, en secondes
//   update(t, dt)   avance le montage (t : secondes depuis l'arrivée) ; vrai tant que quelque chose bouge
//   pick(ray)       ce que vise le pointeur : { id, text } ou null      setHover(id)   le mettre en avant
//   labels()        les étiquettes à afficher : [{ id, text, pos (dans root), tone, opacity }]
//   pose(chapitre)  facultatif : la caméra pour un chapitre du récit de l'accueil
// La lumière est ajoutée à la scène par la maquette (kit.lights), le socle fait partie de root.

import {
  THREE, RoundedBoxGeometry, mat, metal, lights, plinth, disc, engraving, changeColor, signed, phase, overshoot,
  isLand, onSphere, random, tag, pickFrom, facadeTexture, facadeBox, cardTexture, atmosphere, lightTube,
} from "./kit.js";
import { ATELIER } from "./atelier.js";
import { globe } from "./globe.js";
import { coins } from "./coins.js";
import { skyline } from "./skyline.js";
import { isPhone } from "./phone.js";

// --- Le CAC 40 en maquette (l'accueil) ---------------------------------------------------------------------------
// Une tour par valeur : sa hauteur suit son poids dans l'indice, son toit la séance. Les plus lourdes au centre, sur
// une dalle de verre où le plan des rues est gravé. De nuit : les fenêtres s'allument une fois la tour montée.
const DARK = new THREE.Color(0, 0, 0);

function streetPlan(pal, W, D, xs, zs) {   // le plan gravé : avenues, lignes pointillées, passages piétons, lampadaires
  const px = 96, c = document.createElement("canvas");
  c.width = Math.round(W * px); c.height = Math.round(D * px);
  const x = c.getContext("2d"), X = (v) => (v + W / 2) * px, Z = (v) => (v + D / 2) * px;
  x.fillStyle = "#000";
  x.fillRect(0, 0, c.width, c.height);
  const line = "rgba(120,150,255,.55)";
  x.strokeStyle = line;
  x.lineWidth = 2;
  for (const v of xs) { x.beginPath(); x.moveTo(X(v), Z(-D / 2 + 0.25)); x.lineTo(X(v), Z(D / 2 - 0.25)); x.stroke(); }
  for (const v of zs) { x.beginPath(); x.moveTo(X(-W / 2 + 0.25), Z(v)); x.lineTo(X(W / 2 - 0.25), Z(v)); x.stroke(); }
  x.setLineDash([10, 12]);
  x.lineWidth = 1;
  x.strokeStyle = "rgba(255,214,160,.35)";
  for (const v of xs) { x.beginPath(); x.moveTo(X(v) + 9, Z(-D / 2 + 0.3)); x.lineTo(X(v) + 9, Z(D / 2 - 0.3)); x.stroke(); }
  x.setLineDash([]);
  x.fillStyle = "rgba(255,226,180,.9)";
  for (const a of xs) for (const b of zs) {   // un passage piéton et deux lampadaires par carrefour
    for (let k = -2; k <= 2; k++) x.fillRect(X(a) + k * 5 - 1.5, Z(b) - 12, 3, 7);
    x.beginPath(); x.arc(X(a) - 14, Z(b) - 14, 2.2, 0, Math.PI * 2); x.arc(X(a) + 14, Z(b) + 14, 2.2, 0, Math.PI * 2); x.fill();
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function skin(pal) {   // la façade : du verre réfléchissant (sombre, ou givré en thème clair), ses fenêtres allumées
  // en thème clair, des fenêtres bleues : une lumière blanche disparaîtrait sur une façade claire
  const m = new THREE.MeshStandardMaterial({ color: pal.dark ? 0x101c40 : 0xd9e1f1, metalness: pal.dark ? 0.65 : 0.3,
    roughness: 0.2, emissive: pal.dark ? 0xffffff : 0x2f5bea, emissiveMap: facadeTexture(), emissiveIntensity: 0,
    transparent: true });
  m.userData.role = "glass";
  m.userData.lit = pal.dark ? 1.3 : 1.0;
  return m;
}

function city(data, pal, scene) {
  // 40 immeubles dans une carte d'ombres de 2048 px : trop lourd pour un téléphone, qui garde la lumière sans l'ombre
  lights(scene, pal, { reach: 8, map: 2048, sun: [-7, 12, 6], shadow: !isPhone() });
  const root = new THREE.Group(), rnd = random(11);
  const cols = 8, rows = 5, cell = 1.22, fw = 0.8, gap = 0.18;
  const W = cols * cell + gap + 1.1, D = rows * cell + 1.1;
  const colX = (i) => (i - (cols - 1) / 2) * cell + (i >= cols / 2 ? gap : -gap);
  const rowZ = (j) => (j - (rows - 1) / 2) * cell;
  root.add(plinth(pal, W, D));
  const slab = new THREE.Mesh(new RoundedBoxGeometry(W, 0.16, D, 3, 0.06).translate(0, -0.08, 0), mat(pal.plinth));
  slab.receiveShadow = true;
  const xs = [...Array(cols - 1).keys()].map((i) => (colX(i) + colX(i + 1)) / 2);
  const zs = [...Array(rows - 1).keys()].map((j) => (rowZ(j) + rowZ(j + 1)) / 2);
  const plan = new THREE.Mesh(new THREE.PlaneGeometry(W, D).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({
    map: streetPlan(pal, W, D, xs, zs), transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
  plan.position.y = 0.003;
  plan.userData.noEdges = true;
  plan.raycast = () => {};
  root.add(slab, plan);
  const cells = [];
  for (let i = 0; i < cols; i++) for (let j = 0; j < rows; j++) cells.push({ x: colX(i), z: rowZ(j) });
  cells.sort((a, b) => (a.x * a.x * 0.55 + a.z * a.z) - (b.x * b.x * 0.55 + b.z * b.z));
  const given = (data.towers || []).slice().sort((a, b) => b.w - a.w).slice(0, cells.length);
  const wmax = given[0]?.w || 1;
  const towers = given.map((t, k) => {
    const h = 0.7 + 4.4 * Math.sqrt(t.w / wmax), g = new THREE.Group(), body = new THREE.Group(), facade = skin(pal);
    const podium = new THREE.Mesh(new RoundedBoxGeometry(fw + 0.18, 0.26, fw + 0.18, 2, 0.03).translate(0, 0.13, 0), mat(pal.relief));
    body.add(podium);
    // le fût, et pour les grandes tours un retrait au sommet, séparé par une corniche
    const setback = h > 2.3, lower = setback ? h * 0.74 : h;
    const shaft = new THREE.Mesh(facadeBox(fw, lower - 0.26, fw, 0.15, rnd()), facade);
    shaft.position.y = 0.26;
    body.add(shaft);
    let top = lower, roofW = fw;
    if (setback) {
      const ledge = new THREE.Mesh(new RoundedBoxGeometry(fw + 0.06, 0.06, fw + 0.06, 2, 0.02), mat(pal.relief));
      ledge.position.y = lower;
      const upper = new THREE.Mesh(facadeBox(fw * 0.68, h - lower, fw * 0.68, 0.15, rnd()), facade);
      upper.position.y = lower + 0.03;
      body.add(ledge, upper);
      top = h + 0.03; roofW = fw * 0.68;
    }
    // le toit : la couleur de la séance ; dessus, une flèche pour les trois plus lourdes, sinon des équipements
    const roofColor = changeColor(pal, t.c);
    const roof = new THREE.Mesh(new RoundedBoxGeometry(roofW + 0.04, 0.09, roofW + 0.04, 2, 0.02).translate(0, 0.045, 0), mat(roofColor));
    roof.position.y = top;
    body.add(roof);
    if (k < 3) {
      const spire = new THREE.Mesh(new THREE.CylinderGeometry(0.01, 0.035, 0.85, 8).translate(0, 0.425, 0), metal(pal));
      spire.position.y = top + 0.09;
      const beacon = new THREE.Mesh(new THREE.SphereGeometry(0.035, 12, 8), mat(pal.down));
      beacon.position.y = top + 0.96;
      body.add(spire, beacon);
    } else {
      for (let u = 0; u < 1 + (k % 3); u++) {
        const unit = new THREE.Mesh(new RoundedBoxGeometry(0.2 + rnd() * 0.12, 0.08, 0.14, 1, 0.01).translate(0, 0.04, 0), mat(pal.shade));
        unit.position.set((rnd() - 0.5) * roofW * 0.5, top + 0.09, (rnd() - 0.5) * roofW * 0.5);
        body.add(unit);
      }
    }
    body.traverse((m) => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
    body.scale.y = 0.001;
    g.add(body);
    g.position.set(cells[k].x, 0, cells[k].z);
    tag(g, k);
    root.add(g);
    return { ...t, h: top, g, body, facade, roof, x: cells[k].x, z: cells[k].z, delay: 0.15 + k * 0.035 };
  });
  const known = towers.filter((t) => t.c != null);
  const ups = [...known].sort((a, b) => b.c - a.c).slice(0, 3), downs = [...known].sort((a, b) => a.c - b.c).slice(0, 3);
  let chapter = "overview", hover = null;
  const view = { pos: [12.8, 10.2, 15.8], look: [0, 1.1, 0], fov: 26, aspect: 1.25 };
  const focus = (t) => ({ pos: [t.x + 7.2, t.h + 6.2, t.z + 11.2], look: [t.x - 0.3, t.h * 0.45, t.z] });
  return {
    root, view, intro: 0.15 + towers.length * 0.035 + 1.4,
    pose(kind) {
      chapter = kind;
      // le film du jour (accueil) : « n:<nom> » vise cette tour ; la caméra tourne lentement autour, comme un plan
      // de drone ; « overview » survole toute la ville
      const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
      const a = still ? 0.6 : performance.now() / 1000 * 0.11;
      // sur grand écran, le sujet se tient à droite (le titre et le bandeau sont à gauche) : la caméra glisse de côté
      const orbit = (x, y, z, r, up, angle, side) => {
        const pan = innerWidth > 760 ? r * side : 0, rx = Math.cos(angle) * pan, rz = -Math.sin(angle) * pan;
        return { pos: [x + Math.sin(angle) * r - rx, y + up, z + Math.cos(angle) * r - rz], look: [x - rx, y, z - rz] };
      };
      if (kind.startsWith("n:")) {
        const t = towers.find((x) => x.n === kind.slice(2));
        if (t) return orbit(t.x, t.h * 0.5, t.z, 8.5 + t.h * 0.8, 6.5 + t.h * 0.35, a, 0.3);
      }
      if (kind === "film") return orbit(0, 0.6, 0, 23, 11, 0.55 + Math.sin(a * 0.5) * 0.35, 0.22);
      if (kind === "up" && ups[0]) return focus(ups[0]);
      if (kind === "down" && downs[0]) return focus(downs[0]);
      if (kind === "news") return { pos: [-10.5, 6.4, 12], look: [0, 1.3, 0] };
      return view;
    },
    update(t, dt) {
      let moving = false;
      const lit = chapter === "up" ? ups[0] : chapter === "down" ? downs[0]
        : chapter.startsWith("n:") ? towers.find((x) => x.n === chapter.slice(2)) || null : null;
      const k = 1 - Math.exp(-dt * 4);
      for (const tw of towers) {
        const s = Math.max(0.001, overshoot(t, tw.delay, 0.75));
        if (tw.body.scale.y !== s) { tw.body.scale.y = s; moving = true; }
        // les fenêtres s'allument une fois la tour montée ; le récit allume la tour du chapitre, éteint les autres
        const m = tw.facade, base = m.userData.lit * phase(t, tw.delay + 0.55, 0.5);
        const glow = lit && tw === lit ? changeColor(pal, tw.c, 1) : WHITE;
        const goal = lit && tw !== lit ? base * 0.25 : base * (tw === hover ? 1.6 : 1);
        if (Math.abs(m.emissiveIntensity - goal) > 0.003) { m.emissiveIntensity += (goal - m.emissiveIntensity) * (t < 99 ? 1 : k); moving = true; }
        const e = m.emissive;
        if (Math.abs(e.r - glow.r) + Math.abs(e.g - glow.g) + Math.abs(e.b - glow.b) > 0.004) { e.lerp(glow, k); moving = true; }
        const fade = lit && tw !== lit ? (pal.dark ? 0.35 : 0.55) : 1;
        if (Math.abs(m.opacity - fade) > 0.004) { m.opacity += (fade - m.opacity) * k; moving = true; }
        const lift = tw === hover ? 0.12 : 0;
        if (Math.abs(tw.g.position.y - lift) > 0.002) { tw.g.position.y += (lift - tw.g.position.y) * k * 2; moving = true; }
      }
      return moving;
    },
    pick: (ray) => pickFrom(ray, towers.map((t) => t.g), (id) => `${towers[id].n}${towers[id].c != null ? `, ${signed(towers[id].c)}` : ""}`,
      (id) => towers[id].n),
    setHover(id) { hover = id == null ? null : towers[id]; },
    labels() {
      if (chapter.startsWith("n:")) {
        const t = towers.find((x) => x.n === chapter.slice(2));
        return t ? [{ id: t.n, text: `${t.n}${t.c != null ? ` ${signed(t.c)}` : ""}`, tone: (t.c ?? 0) >= 0 ? "up" : "down",
          pos: new THREE.Vector3(t.x, t.h + 0.4, t.z), opacity: 1 }] : [];
      }
      const lit = chapter === "up" ? ups : chapter === "down" ? downs : [];
      return lit.map((t, i) => ({ id: t.n, text: `${t.n} ${signed(t.c)}`, tone: t.c >= 0 ? "up" : "down",
        pos: new THREE.Vector3(t.x, t.h + 0.4, t.z), opacity: i === 0 ? 1 : 0.75 }));
    },
  };
}

// --- Le film du jour (accueil, guide 41) ----------------------------------------------------------------------------
// Les seules entreprises du jour, en rang et bien espacées, comme une ligne d'horizon : la hauteur suit la taille de
// l'entreprise, le toit sa séance, son nom flotte au-dessus. La caméra glisse de l'une à l'autre (« n:<nom> »), celle
// qu'on montre s'allume, les autres s'effacent un peu ; « film » montre toute la rangée.
// Le verre des immeubles du film. En thème clair, des tours blanches disparaissaient sur la page blanche : elles sont
// bleu nuit, fenêtres chaudes allumées, comme une maquette sombre posée sur la page (les tours du fond, un ton plus clair)
// --- Le film du jour (accueil, guides 41 et 43) : une maquette d'architecte ----------------------------------------
// Une vraie ville en réduction plutôt qu'un décor de science-fiction : de jour (thème clair), des murs-rideaux de verre
// bleu-gris et des immeubles de pierre, des rues d'asphalte avec leurs passages piétons, des arbres, des voitures,
// l'ombre du soleil ; de nuit (thème sombre), les mêmes rues, les fenêtres et les phares allumés. Pas d'arêtes de
// lumière ni de halo. Les données restent lisibles : la hauteur suit la taille de l'entreprise, le toit sa séance.
const cityTex = {};
function cityCanvas(key, draw) {   // une texture dessinée une fois, partagée par toutes les tours
  if (cityTex[key]) return cityTex[key];
  const c = document.createElement("canvas");
  c.width = 32 * 16; c.height = 64 * 16;
  draw(c.getContext("2d"), random(key.length * 13 + 5));
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return (cityTex[key] = t);
}
// le mur-rideau de jour : des vitrages bleu-gris (le ciel s'y reflète, plus clair en haut), des meneaux d'aluminium,
// une allège plus sombre à chaque étage
const glassFacade = () => cityCanvas("glass", (x, rnd) => {
  x.fillStyle = "#c9ced4";
  x.fillRect(0, 0, 512, 1024);
  for (let j = 0; j < 64; j++) {
    const sky = 1 - j / 64;
    for (let i = 0; i < 32; i++) {
      const k = 0.86 + rnd() * 0.1;
      x.fillStyle = `rgb(${(96 + 60 * sky) * k | 0},${(118 + 58 * sky) * k | 0},${(140 + 52 * sky) * k | 0})`;
      x.fillRect(i * 16 + 1, j * 16 + 1, 14, 11);
    }
    x.fillStyle = "rgba(60,68,80,.55)";
    x.fillRect(0, j * 16 + 12, 512, 3);
  }
});
// la pierre : une façade claire, des fenêtres percées, plus petites
const stoneFacade = () => cityCanvas("stone", (x, rnd) => {
  x.fillStyle = "#d8d2c6";
  x.fillRect(0, 0, 512, 1024);
  for (let j = 0; j < 64; j++) for (let i = 0; i < 32; i++) {
    const k = 0.8 + rnd() * 0.15;
    x.fillStyle = `rgb(${70 * k | 0},${82 * k | 0},${96 * k | 0})`;
    x.fillRect(i * 16 + 4, j * 16 + 3, 8, 10);
  }
});

function cityGround(pal, GW, GD, cross, roads, roadW, crossW) {   // le plan au sol : trottoirs, chaussées, marquages
  const px = 112, c = document.createElement("canvas");
  c.width = Math.round(GW * px); c.height = Math.round(GD * px);
  const x = c.getContext("2d"), X = (v) => (v + GW / 2) * px, Z = (v) => (v + GD / 2) * px;
  const day = !pal.dark;
  x.fillStyle = day ? "#e6e3dc" : "#1c1d20";
  x.fillRect(0, 0, c.width, c.height);
  const asphalt = day ? "#55585d" : "#0f1012", curb = day ? "#c4c0b6" : "#2b2c30", paint = day ? "rgba(255,255,255,.9)" : "rgba(255,255,255,.4)";
  x.fillStyle = curb;   // les bordures de trottoir
  for (const z of roads) x.fillRect(0, Z(z - roadW / 2) - 3, c.width, roadW * px + 6);
  for (const v of cross) x.fillRect(X(v - crossW / 2) - 3, 0, crossW * px + 6, c.height);
  x.fillStyle = asphalt;
  for (const z of roads) x.fillRect(0, Z(z - roadW / 2), c.width, roadW * px);
  for (const v of cross) x.fillRect(X(v - crossW / 2), 0, crossW * px, c.height);
  x.fillStyle = paint;   // la ligne médiane, en tirets
  for (const z of roads) for (let u = 0; u < c.width; u += 34) x.fillRect(u, Z(z) - 1, 18, 2);
  for (const z of roads) for (const v of cross) {   // les passages piétons, de part et d'autre du carrefour
    x.fillStyle = asphalt;
    x.fillRect(X(v - crossW / 2), Z(z - roadW / 2), crossW * px, roadW * px);
    x.fillStyle = paint;
    for (const side of [-1, 1]) {
      const cx = X(v + side * (crossW / 2 + 0.09));
      for (let k = 0; k < 6; k++) x.fillRect(cx - 7, Z(z - roadW / 2) + 4 + k * ((roadW * px - 8) / 6), 14, (roadW * px - 8) / 12);
    }
  }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function cityLight(scene, pal, reach, at = [-8, 13, 7]) {   // le soleil de l'après-midi (ou la lune), le ciel, un léger contre-jour
  const phone = isPhone();
  const sky = new THREE.HemisphereLight(pal.dark ? 0x46536f : 0xeaf0fa, pal.dark ? 0x0b0b0d : 0xa49e92, pal.dark ? 0.5 : 0.75);
  const sun = new THREE.DirectionalLight(pal.dark ? 0xbcc8ee : 0xfff1df, pal.dark ? 0.6 : 3.1);
  sun.position.set(...at);
  sun.castShadow = !phone;
  sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -reach, right: reach, top: reach, bottom: -reach, near: 0.5, far: 60 });
  sun.shadow.bias = -0.0004;
  sun.shadow.normalBias = 0.03;
  sun.shadow.radius = 4;
  const fill = new THREE.DirectionalLight(pal.dark ? 0x7084c8 : 0xdde6f5, pal.dark ? 0.3 : 0.55);
  fill.position.set(9, 5, -7);
  scene.add(sky, sun, fill);
}

const WHITE = new THREE.Color(1, 1, 1);

// --- La sphère de l'assistant (et la main du quiz) ---------------------------------------------------------------
// Une coque de verre ; dedans, un réseau de neurones en lumière autour d'un cœur ; autour, trois orbites portent les
// fiches des dépêches dont l'assistant se sert pour répondre.
function sourceCard(pal, seed, w = 0.66, h = 0.45) {
  const m = new THREE.MeshStandardMaterial({ color: pal.dark ? 0x0f1a3a : 0xe6ecf8, metalness: 0.4, roughness: 0.25,
    emissive: pal.dark ? 0xffffff : 0x2f5bea, emissiveMap: cardTexture(seed), emissiveIntensity: 1.1 });
  m.userData.role = "glass";
  const card = new THREE.Mesh(new RoundedBoxGeometry(w, h, 0.025, 2, 0.02), m);
  card.castShadow = true;
  return card;
}
function orb(data, pal, scene) {
  lights(scene, pal, { reach: 4.2, map: 1024 });
  const root = new THREE.Group();
  root.add(disc(pal, 1.9));
  if (data.variant === "quiz") return hand(root, pal);
  // le socle tourné, avec sa gorge de lumière
  const base = new THREE.Mesh(new THREE.LatheGeometry([[0, 0], [0.95, 0], [0.98, 0.05], [0.9, 0.12], [0.55, 0.16], [0.5, 0.3],
    [0.3, 0.34], [0, 0.34]].map(([x, y]) => new THREE.Vector2(x, y)), 96), metal(pal));
  const groove = new THREE.Mesh(new THREE.TorusGeometry(0.93, 0.012, 8, 128).rotateX(Math.PI / 2),
    new THREE.MeshBasicMaterial({ color: pal.brand.clone().multiplyScalar(2) }));
  groove.position.y = 0.08;
  groove.userData.noEdges = true;
  root.add(base, groove);
  const core = new THREE.Group();
  core.position.y = 2.15;
  root.add(core);
  const shell = new THREE.Mesh(new THREE.SphereGeometry(1.2, 96, 64), mat(pal.porcelain, { opacity: pal.dark ? 0.38 : 0.45 }));
  shell.userData.noEdges = true;
  const net = new THREE.IcosahedronGeometry(0.82, 2);
  const lattice = new THREE.LineSegments(new THREE.EdgesGeometry(net, 1), new THREE.LineBasicMaterial({
    color: pal.brand.clone().multiplyScalar(1.6), transparent: true, opacity: 0, depthWrite: false }));
  const seen = new Map();   // les nœuds : un par sommet du réseau
  const p = net.attributes.position;
  for (let i = 0; i < p.count; i++) seen.set(`${p.getX(i).toFixed(3)},${p.getY(i).toFixed(3)},${p.getZ(i).toFixed(3)}`, [p.getX(i), p.getY(i), p.getZ(i)]);
  const nodes = new THREE.InstancedMesh(new THREE.SphereGeometry(0.028, 10, 8), new THREE.MeshBasicMaterial({ color: pal.ink.clone().multiplyScalar(1.5) }), seen.size);
  [...seen.values()].forEach((v, i) => nodes.setMatrixAt(i, new THREE.Matrix4().setPosition(...v)));
  const heart = new THREE.Mesh(new THREE.SphereGeometry(0.26, 32, 24), new THREE.MeshBasicMaterial({ color: pal.violet.clone().multiplyScalar(2.2) }));
  core.add(lattice, nodes, heart, shell, atmosphere(1.26, pal.brand, pal.dark ? 1.2 : 0.5));
  const orbits = [[2.0, 0.32, 0.1], [1.75, -0.5, 0.6], [2.25, 0.9, -0.4]].map(([r, tx, tz]) => {
    const g = new THREE.Group();
    g.rotation.set(Math.PI / 2 + tx * 0.35, 0, tz * 0.35);
    const ring = new THREE.Mesh(new THREE.TorusGeometry(r, 0.006, 6, 220),
      new THREE.MeshBasicMaterial({ color: pal.brand.clone().multiplyScalar(1.4), transparent: true, opacity: 0.7 }));
    ring.userData.noEdges = true;
    g.add(ring);
    core.add(g);
    return { g, r };
  });
  // chaque fiche porte une des questions suggérées de la page : un clic la pose à l'assistant
  const questions = data.questions || [];
  const cards = [];
  orbits.forEach((o, i) => [0, 1].forEach((j) => {
    const n = i * 2 + j, card = sourceCard(pal, n + 3);
    tag(card, n);
    o.g.add(card);
    cards.push({ card, o, a: j * Math.PI + i * 0.9, delay: 0.6 + n * 0.12, question: questions[n % Math.max(1, questions.length)] });
  }));
  let hover = null;
  return {
    root, view: { pos: [0.6, 3.7, 9.6], look: [0, 1.85, 0], fov: 30, aspect: 1.15 }, intro: 2.4,
    update(t) {
      const k = overshoot(t, 0.05, 0.8);
      shell.scale.setScalar(Math.max(0.001, k));
      heart.scale.setScalar(Math.max(0.001, phase(t, 0.3, 0.6)));
      lattice.material.opacity = phase(t, 0.4, 0.9) * 0.75;
      nodes.scale.setScalar(Math.max(0.001, phase(t, 0.6, 0.6)));
      let moving = t < 2.4;
      for (const c of cards) {   // les fiches rejoignent leur orbite, face au regard ; la fiche visée grandit
        const q = phase(t, c.delay, 0.9), a = c.a + (1 - q) * 1.4;
        c.card.position.set(Math.cos(a) * c.o.r * q, Math.sin(a) * c.o.r * q, 0);
        c.card.rotation.set(-Math.PI / 2, 0, 0);
        const s = Math.max(0.001, q) * (c === hover ? 1.25 : 1);
        if (Math.abs(c.card.scale.x - s) > 0.002) { c.card.scale.setScalar(c.card.scale.x + (s - c.card.scale.x) * 0.3); moving = true; }
      }
      return moving;
    },
    pick: (ray) => (questions.length ? pickFrom(ray, cards.map((c) => c.card), (id) => cards[id].question, (id) => cards[id].question) : null),
    setHover(id) { hover = id == null || id === "all" ? null : cards[id]; },
  };
}
function hand(root, pal) {   // quatre réponses en éventail ; la bonne se lève, et son « ? » s'allume
  const glyph = engraving("?", pal, { scale: 0.7 });
  const cards = [0, 1, 2, 3].map((i) => {
    const right = i === 2;
    const c = sourceCard(pal, 20 + i, 1.1, 1.55);
    if (right) {
      const mark = new THREE.Mesh(new THREE.PlaneGeometry(0.8, 0.8), mat(pal.porcelain, { map: glyph.map, bump: glyph.bump, bumpScale: 2 }));
      mark.position.z = 0.016;
      mark.userData.noEdges = true;
      c.add(mark);
      c.material = c.material.clone();
      c.material.emissiveIntensity = 0.2;
      const frame = new THREE.Mesh(new THREE.TorusGeometry(0.62, 0.012, 6, 4, Math.PI * 2).rotateZ(Math.PI / 4),
        new THREE.MeshBasicMaterial({ color: pal.brand.clone().multiplyScalar(1.8) }));
      frame.scale.set(0.82, 1.15, 1);
      frame.userData.noEdges = true;
      c.add(frame);
    }
    root.add(c);
    return { c, i, right };
  });
  return {
    root, view: { pos: [0.3, 3.2, 9.4], look: [0, 1.35, 0], fov: 30, aspect: 1.15 }, intro: 2,
    update(t) {
      for (const it of cards) {
        const k = phase(t, 0.2 + it.i * 0.15, 0.7);
        const a = (it.i - 1.5) * 0.26 * k;
        it.c.position.set(Math.sin(a) * 2.6, 0.85 + Math.cos(a) * 0.35 - 0.35 + (it.right ? 0.55 * phase(t, 1.2, 0.6) : 0), -Math.abs(it.i - 1.5) * 0.08);
        it.c.rotation.set(-0.08, 0, -a);
        it.c.scale.setScalar(Math.max(0.001, k));
      }
      return t < 2;
    },
  };
}

export const MODELS = { city, skyline, globe, coins, orb, ...ATELIER };
