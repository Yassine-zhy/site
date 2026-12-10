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
import { isPhone } from "./phone.js";
import { cosmos } from "./cosmos.js";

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

function skyline(data, pal, scene) {
  const root = new THREE.Group(), rnd = random(7), given = (data.towers || []).slice(0, 8);
  const n = Math.max(1, given.length), step = 2.6, fw = 1.15;
  const W = n * step + 1.4;
  // le quartier : les entreprises du jour au premier rang, un rang d'autres valeurs de la zone derrière, une avenue
  // devant, une rue entre les deux rangs, une rue transversale entre chaque entreprise du jour
  const GW = W + 0.6, GD = 5.7, cz = -0.6, ROADS = [1.5, -1.25], roadW = 0.56, crossW = 0.4;
  const cross = [...Array(n - 1).keys()].map((k) => (k + 1 - n / 2) * step);
  cityLight(scene, pal, Math.max(10, GW * 0.62));
  const concrete = new THREE.MeshStandardMaterial({ color: pal.dark ? 0x26272b : 0xc8c4bc, roughness: 0.92 });
  const slab = new THREE.Mesh(new RoundedBoxGeometry(GW, 0.22, GD, 3, 0.04).translate(0, -0.11, cz), concrete);
  const plan = new THREE.Mesh(new THREE.PlaneGeometry(GW, GD).rotateX(-Math.PI / 2).translate(0, 0.002, cz),
    new THREE.MeshStandardMaterial({ map: cityGround(pal, GW, GD, cross, ROADS.map((z) => z - cz), roadW, crossW), roughness: 0.95 }));
  slab.receiveShadow = plan.receiveShadow = true;
  plan.raycast = slab.raycast = () => {};
  root.add(slab, plan);

  const wmax = Math.max(...given.map((t) => t.w || 1), ...(data.crowd || []).map((t) => t.w || 1), 1);
  const facadeMat = (kind) => {   // de jour : la matière ; de nuit : du verre sombre, les fenêtres allumées
    if (pal.dark) {
      const m = new THREE.MeshStandardMaterial({ color: kind === "stone" ? 0x2b2d33 : 0x1a2131, metalness: 0.45, roughness: 0.32,
        emissive: 0xffffff, emissiveMap: facadeTexture(), emissiveIntensity: 0 });
      m.userData.lit = kind === "stone" ? 0.55 : 1.2;
      return m;
    }
    const m = new THREE.MeshStandardMaterial({ map: kind === "stone" ? stoneFacade() : glassFacade(),
      metalness: kind === "stone" ? 0 : 0.35, roughness: kind === "stone" ? 0.85 : 0.2 });
    m.userData.lit = 0;
    return m;
  };
  const roofMat = (c) => {   // la séance : une toiture verte ou rouge, mate ; grise sans cours
    const col = c == null ? (pal.dark ? 0x3a3c42 : 0xb3b6bb) : c >= 0 ? (pal.dark ? 0x27a35e : 0x2a8550) : (pal.dark ? 0xd9474f : 0xc0413a);
    return new THREE.MeshStandardMaterial({ color: col, roughness: 0.82, emissive: pal.dark ? col : 0x000000, emissiveIntensity: pal.dark ? 0.16 : 0 });
  };
  const lobby = new THREE.MeshStandardMaterial({ color: pal.dark ? 0x30363f : 0x3c434c, metalness: 0.5, roughness: 0.25,
    emissive: pal.dark ? 0xffd9a0 : 0x000000, emissiveIntensity: pal.dark ? 0.25 : 0 });
  const plant = new THREE.MeshStandardMaterial({ color: pal.dark ? 0x3a3c42 : 0x9a9da3, roughness: 0.6, metalness: 0.3 });
  const shadowed = (body, cast = true) => body.traverse((m) => { if (m.isMesh) { m.castShadow = cast && !isPhone(); m.receiveShadow = true; } });

  const towers = given.map((t, k) => {
    const h = 1.6 + 4.4 * Math.sqrt((t.w || 1) / wmax), x = (k - (n - 1) / 2) * step;
    const g = new THREE.Group(), body = new THREE.Group(), facade = facadeMat(k % 3 === 2 ? "stone" : "glass");
    const base = new THREE.Mesh(new THREE.BoxGeometry(fw + 0.2, 0.26, fw + 0.2).translate(0, 0.13, 0), lobby);
    const canopy = new THREE.Mesh(new THREE.BoxGeometry(fw + 0.32, 0.04, fw + 0.32).translate(0, 0.28, 0), concrete);
    const shaft = new THREE.Mesh(facadeBox(fw, h - 0.3, fw, 0.17, rnd()), facade);
    shaft.position.y = 0.3;
    const roof = new THREE.Mesh(new THREE.BoxGeometry(fw + 0.04, 0.08, fw + 0.04).translate(0, 0.04, 0), roofMat(t.c));
    roof.position.y = h;
    body.add(base, canopy, shaft, roof);
    for (let u = 0; u < 2; u++) {   // les équipements techniques sur le toit
      const box = new THREE.Mesh(new THREE.BoxGeometry(0.22 + rnd() * 0.14, 0.1, 0.18 + rnd() * 0.1).translate(0, 0.05, 0), plant);
      box.position.set((u ? 0.22 : -0.2) + (rnd() - 0.5) * 0.1, h + 0.08, (rnd() - 0.5) * 0.4);
      body.add(box);
    }
    shadowed(body);
    body.scale.y = 0.001;
    g.add(body);
    g.position.set(x, 0, 0);
    tag(g, k);
    root.add(g);
    return { ...t, h: h + 0.12, x, g, body, facade, delay: 0.2 + k * 0.1 };
  });
  // les autres valeurs de la zone, au second rang : plus basses, en pierre ou en verre ; leur toit dit aussi la séance
  const crowdData = (data.crowd || []).slice(0, n * 2);
  const crowd = crowdData.map((t, k) => {
    const col = k % n, side = k < n ? -1 : 1, cw = 0.72;
    const x = (col - (n - 1) / 2) * step + side * 0.62, z = -2.55 - (k < n ? 0 : 0.35);
    const h = 0.7 + 2.4 * Math.sqrt((t.w || 1) / wmax);
    const g = new THREE.Group(), body = new THREE.Group(), facade = facadeMat(k % 2 ? "glass" : "stone");
    facade.userData.lit *= 0.5;
    const shaft = new THREE.Mesh(facadeBox(cw, h, cw, 0.15, rnd()), facade);
    const roof = new THREE.Mesh(new THREE.BoxGeometry(cw + 0.04, 0.06, cw + 0.04).translate(0, 0.03, 0), roofMat(t.c));
    roof.position.y = h;
    body.add(shaft, roof);
    shadowed(body);
    body.scale.y = 0.001;
    g.add(body);
    g.position.set(x, 0, z);
    tag(g, given.length + k);
    root.add(g);
    return { ...t, h, x, z, g, body, facade, delay: 0.5 + k * 0.03 };
  });
  // le repère de l'entreprise montrée : un liseré au sol autour de son socle, comme sur un plan
  const padMat = new THREE.MeshBasicMaterial({ color: pal.dark ? 0xffffff : 0x1d1d1f, transparent: true, opacity: 0 });
  const pad = new THREE.Group(), side = fw + 0.5, bar = 0.035;
  for (const [w, d, x, z] of [[side, bar, 0, side / 2], [side, bar, 0, -side / 2], [bar, side, side / 2, 0], [bar, side, -side / 2, 0]]) {
    const m = new THREE.Mesh(new THREE.BoxGeometry(w, 0.01, d).translate(x, 0.006, z), padMat);
    m.raycast = () => {};
    pad.add(m);
  }
  pad.position.z = 0;
  root.add(pad);

  // les arbres : le long de l'avenue et de la rue du fond, jamais sur un carrefour
  const spots = [];
  const clear = (x) => cross.every((v) => Math.abs(x - v) > crossW / 2 + 0.22);
  for (const z of [ROADS[0] - roadW / 2 - 0.17, ROADS[0] + roadW / 2 + 0.17, ROADS[1] - roadW / 2 - 0.2]) {
    for (let x = -GW / 2 + 0.45; x < GW / 2 - 0.3; x += 0.62) if (clear(x)) spots.push([x + (rnd() - 0.5) * 0.08, z, 0.8 + rnd() * 0.45]);
  }
  const crowns = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(0.15, 1).translate(0, 0.26, 0),
    new THREE.MeshStandardMaterial({ color: pal.dark ? 0x22392a : 0x6f9a5b, roughness: 0.9, flatShading: true }), spots.length);
  const trunks = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.018, 0.024, 0.16, 6).translate(0, 0.08, 0),
    new THREE.MeshStandardMaterial({ color: pal.dark ? 0x2a221c : 0x6b5644, roughness: 0.9 }), spots.length);
  const dummy = new THREE.Object3D();
  spots.forEach(([x, z, sc], i) => {
    dummy.position.set(x, 0, z); dummy.rotation.set(0, rnd() * 6, 0); dummy.scale.setScalar(sc); dummy.updateMatrix();
    crowns.setMatrixAt(i, dummy.matrix); trunks.setMatrixAt(i, dummy.matrix);
  });
  crowns.castShadow = trunks.castShadow = !isPhone();
  crowns.receiveShadow = true;
  crowns.raycast = trunks.raycast = () => {};
  root.add(crowns, trunks);

  // les voitures : une carrosserie, un habitacle vitré ; la nuit, leurs phares et leurs feux
  const CARS = isPhone() ? 12 : 22;
  const bodies = new THREE.InstancedMesh(new THREE.BoxGeometry(0.25, 0.06, 0.12).translate(0, 0.045, 0),
    new THREE.MeshStandardMaterial({ roughness: 0.35, metalness: 0.4 }), CARS);
  const cabins = new THREE.InstancedMesh(new THREE.BoxGeometry(0.13, 0.05, 0.1).translate(-0.01, 0.1, 0),
    new THREE.MeshStandardMaterial({ color: pal.dark ? 0x101216 : 0x2b3038, roughness: 0.15, metalness: 0.6 }), CARS);
  const paints = (pal.dark ? [0x2a2c31, 0x3a3d44, 0x1d1f23, 0x2c3a55, 0x4a2a2a] : [0xf2f2f0, 0xb9bdc3, 0x26282c, 0x2f4f86, 0xa8332e, 0x6c7077]);
  const heads = new THREE.InstancedMesh(new THREE.BoxGeometry(0.02, 0.025, 0.1), new THREE.MeshBasicMaterial({ color: 0xfff1d0 }), CARS);
  const tails = new THREE.InstancedMesh(new THREE.BoxGeometry(0.02, 0.025, 0.1), new THREE.MeshBasicMaterial({ color: 0xff4a4a }), CARS);
  heads.visible = tails.visible = pal.dark;
  for (const m of [bodies, cabins, heads, tails]) m.raycast = () => {};
  bodies.castShadow = !isPhone();
  const cars = [...Array(CARS).keys()].map((i) => {
    bodies.setColorAt(i, new THREE.Color(paints[i % paints.length]));
    return { road: ROADS[i % ROADS.length], dir: i % 4 < 2 ? 1 : -1, u: rnd(), speed: 0.03 + rnd() * 0.025 };
  });
  bodies.instanceColor.needsUpdate = true;
  root.add(bodies, cabins, heads, tails);
  const moveCars = (dt) => {
    for (let i = 0; i < CARS; i++) {
      const c = cars[i];
      c.u = (c.u + c.speed * dt * c.dir + 1) % 1;
      const x = -GW / 2 + 0.3 + c.u * (GW - 0.6), z = c.road + c.dir * 0.12;
      dummy.position.set(x, 0, z); dummy.rotation.set(0, c.dir > 0 ? 0 : Math.PI, 0); dummy.scale.setScalar(1); dummy.updateMatrix();
      bodies.setMatrixAt(i, dummy.matrix); cabins.setMatrixAt(i, dummy.matrix);
      dummy.position.set(x + c.dir * 0.125, 0.05, z); dummy.updateMatrix(); heads.setMatrixAt(i, dummy.matrix);
      dummy.position.set(x - c.dir * 0.125, 0.05, z); dummy.updateMatrix(); tails.setMatrixAt(i, dummy.matrix);
    }
    for (const m of [bodies, cabins, heads, tails]) m.instanceMatrix.needsUpdate = true;
  };
  moveCars(0);

  const everyone = [...towers, ...crowd];
  let chapter = "film", hover = null;
  const view = { pos: [4, 6, 19], look: [0, 2, 0], fov: 28, aspect: 1.6 };
  const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
  const current = () => chapter.startsWith("n:") ? towers.find((x) => x.n === chapter.slice(2)) || null : null;
  // Toute la rangée tient dans la carte ; la caméra se rapproche un peu de l'entreprise montrée et se balance doucement
  let boxAt = 0, box = null;   // la taille de la carte, relue au plus deux fois par seconde (pas à chaque image)
  const shot = (focusX, close) => {
    if (performance.now() - boxAt > 500) { box = document.querySelector(".fv-film-obj")?.getBoundingClientRect(); boxAt = performance.now(); }
    const asp = box && box.height > 0 ? Math.max(0.6, box.width / box.height) : 2;
    const fov = (view.fov * Math.PI) / 180, span = (W + 1.2) / 0.94;
    const top = Math.max(...towers.map((t) => t.h), 2) + 2.7;   // la plus haute tour, son repère et son étiquette
    const fit = Math.max(span / (2 * Math.tan(fov / 2) * Math.min(asp, 3)), top / (2 * Math.tan(fov / 2)) * 1.12);
    const d = fit * (close ? 0.94 : 1);
    const a = 0.2;   // un plan fixe : la scène ne se redessine que quand on choisit une entreprise
    const lx = focusX * (close ? 0.12 : 0), y = top * 0.5;
    return { pos: [lx + Math.sin(a) * d, y + d * 0.24, Math.cos(a) * d + 0.3], look: [lx, y - 0.6, -0.6] };
  };
  return {
    root, view, intro: 0.2 + n * 0.1 + 1.2, noOutline: true, fixed: true,
    pose(kind) {
      chapter = kind;
      const t = current();
      return t ? shot(t.x, true) : shot(0, false);
    },
    update(t, dt) {
      let moving = false;
      const lit = current(), k = 1 - Math.exp(-dt * 4);
      for (const tw of everyone) {   // les tours montent une à une, sans rebond, comme un plan qui se construit
        const s = Math.max(0.001, phase(t, tw.delay, 0.9));
        if (tw.body.scale.y !== s) { tw.body.scale.y = s; moving = true; }
        const m = tw.facade, front = towers.includes(tw), base = m.userData.lit * phase(t, tw.delay + 0.6, 0.5);
        const goal = front ? (lit && tw !== lit ? base * 0.35 : base * (tw === lit || tw === hover ? 1.6 : 1)) : base * (tw === hover ? 1.8 : 1);
        if (Math.abs(m.emissiveIntensity - goal) > 0.003) { m.emissiveIntensity += (goal - m.emissiveIntensity) * (t < 99 ? 1 : k); moving = true; }
      }
      const goalPad = lit ? 0.85 : 0;
      if (lit) { const dx = lit.x - pad.position.x; if (Math.abs(dx) > 0.002) { pad.position.x += dx * k * 1.5; moving = true; } }
      if (Math.abs(padMat.opacity - goalPad) > 0.004) { padMat.opacity += (goalPad - padMat.opacity) * k; moving = true; }
      return moving;
    },
    pick: (ray) => pickFrom(ray, everyone.map((t) => t.g), (id) => `${everyone[id].n}${everyone[id].c != null ? `, ${signed(everyone[id].c)}` : ""}`,
      (id) => everyone[id].n),
    setHover(id) { hover = id == null ? null : everyone[id]; },
    labels() {
      const lit = current(), narrow = innerWidth <= 760;
      // la seule entreprise choisie : les étiquettes voisines se chevauchaient ; les autres noms sont dans les pastilles
      void narrow;
      return towers.filter((t) => !lit || t === lit).map((t) => ({
        id: t.n, text: t === lit && t.c != null ? `${t.n}  ${signed(t.c)}` : t.n, tone: t === lit ? ((t.c ?? 0) >= 0 ? "up" : "down") : "",
        pos: new THREE.Vector3(t.x, t.h + 0.12, 0), opacity: !lit || t === lit ? 1 : 0.55 }));
    },
  };
}

const WHITE = new THREE.Color(1, 1, 1);

// --- Le globe de bureau (Marchés) --------------------------------------------------------------------------------
// Une sphère de porcelaine, les terres en relief, une épingle par place boursière : sa tête prend la couleur de la
// séance. L'axe est incliné comme celui de la Terre ; le méridien bleu tient le globe.
const PLACES = {
  "^FCHI": ["Paris", 48.86, 2.35], "^GDAXI": ["Francfort", 50.11, 8.68], "^FTSE": ["Londres", 51.51, -0.13],
  "^GSPC": ["New York", 40.71, -74.0], "^N225": ["Tokyo", 35.68, 139.69], "^HSI": ["Hong Kong", 22.32, 114.17],
  "000001.SS": ["Shanghai", 31.23, 121.47],
};
// La carte du globe : une projection équirectangulaire peinte (océan, terres, parallèles et méridiens)
function globeMap(pal) {
  const W = 1024, H = 512, c = document.createElement("canvas");
  c.width = W; c.height = H;
  const x = c.getContext("2d");
  x.fillStyle = pal.dark ? "#1b3550" : "#58819f";
  x.fillRect(0, 0, W, H);
  // les terres : un masque d'un pixel par demi-degré, agrandi avec lissage (des côtes douces, pas d'escaliers)
  const mw = 720, mh = 360, m = document.createElement("canvas");
  m.width = mw; m.height = mh;
  const mx = m.getContext("2d"), img = mx.createImageData(mw, mh);
  const DRY = [[15, 33, -17, 35], [14, 31, 35, 58], [-32, -18, 115, 142], [25, 42, 52, 75], [36, 47, 78, 112]];
  for (let py = 0; py < mh; py++) {
    const lat = 90 - (py + 0.5) / mh * 180;
    for (let px = 0; px < mw; px++) {
      const lon = (((px + 0.5) / mw * 360 - 90) + 540) % 360 - 180;   // u = 0 regarde vers −x, comme onSphere à −90°
      if (!isLand(lat, lon)) continue;
      const cold = Math.abs(lat) > 64, dry = DRY.some(([a, b, c0, d]) => lat >= a && lat <= b && lon >= c0 && lon <= d);
      const col = pal.dark ? (cold ? [138, 146, 156] : dry ? [104, 92, 68] : [62, 88, 58]) : (cold ? [238, 240, 242] : dry ? [214, 196, 150] : [146, 176, 112]);
      const k = (py * mw + px) * 4;
      img.data[k] = col[0]; img.data[k + 1] = col[1]; img.data[k + 2] = col[2]; img.data[k + 3] = 255;
    }
  }
  mx.putImageData(img, 0, 0);
  x.imageSmoothingEnabled = true;
  x.imageSmoothingQuality = "high";
  x.filter = "blur(1.2px)";
  x.drawImage(m, 0, 0, W, H);
  x.filter = "none";
  x.strokeStyle = pal.dark ? "rgba(255,255,255,.1)" : "rgba(255,255,255,.28)";
  x.lineWidth = 1;
  for (let lat = -75; lat <= 75; lat += 15) { const y = (90 - lat) / 180 * H; x.beginPath(); x.moveTo(0, y); x.lineTo(W, y); x.stroke(); }
  for (let lon = -180; lon < 180; lon += 15) { const xx = (lon + 180) / 360 * W; x.beginPath(); x.moveTo(xx, 0); x.lineTo(xx, H); x.stroke(); }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function globe(data, pal, scene) {
  // étape 43 : un vrai globe de bureau — océans et continents peints, pied et méridien en laiton, épingles en métal ;
  // ni verre bleuté, ni halo, ni arêtes de lumière
  cityLight(scene, pal, 6.5, [-3, 16, 5]);
  const root = new THREE.Group(), R = 2.15, rnd = random(7);
  const brass = new THREE.MeshStandardMaterial({ color: pal.dark ? 0x9c7c4a : 0xb08d57, metalness: 1, roughness: 0.32 });
  const metal = () => brass;
  root.add(disc(pal, 1.5));
  // le pied : un socle tourné en gradins, une colonne et ses bagues
  const foot = new THREE.Mesh(new THREE.LatheGeometry([[0, 0], [1.05, 0], [1.08, 0.04], [1.02, 0.1], [0.62, 0.14], [0.58, 0.2],
    [0.2, 0.24], [0, 0.24]].map(([x, y]) => new THREE.Vector2(x, y)), 96), metal(pal));
  const column = new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.1, 0.62, 32).translate(0, 0.55, 0), metal(pal));
  root.add(foot, column);
  for (const [y, r] of [[0.3, 0.13], [0.62, 0.1], [0.84, 0.08]]) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(r, 0.018, 12, 48).rotateX(Math.PI / 2), metal(pal, { rough: 0.15 }));
    ring.position.y = y;
    root.add(ring);
  }
  const axis = new THREE.Group();   // l'inclinaison de la Terre
  axis.position.y = 0.86 + R + 0.3;
  axis.rotation.set(THREE.MathUtils.degToRad(16), 0, THREE.MathUtils.degToRad(-17));   // le pôle penche vers nous : l'Europe se montre
  root.add(axis);
  // le méridien gradué qui tient le globe, ses deux pivots aux pôles
  const meridian = new THREE.Group();
  meridian.add(new THREE.Mesh(new THREE.TorusGeometry(R + 0.2, 0.03, 12, 192, Math.PI * 1.25), metal(pal, { rough: 0.18 })));
  for (let d = 0; d <= 225; d += 5) {
    const tick = new THREE.Mesh(new THREE.BoxGeometry(d % 30 === 0 ? 0.11 : 0.06, 0.012, 0.012), mat(pal.ink));
    const a = THREE.MathUtils.degToRad(d);
    tick.position.set(Math.cos(a) * (R + 0.25), Math.sin(a) * (R + 0.25), 0);
    tick.rotation.z = a;
    tick.userData.noEdges = true;
    meridian.add(tick);
  }
  meridian.rotation.z = Math.PI * 0.375 + Math.PI / 2;
  axis.add(meridian);
  for (const y of [R + 0.2, -(R + 0.2)]) {
    const pivot = new THREE.Mesh(new THREE.SphereGeometry(0.06, 16, 12), metal(pal, { rough: 0.15 }));
    pivot.position.y = y;
    axis.add(pivot);
  }
  const earth = new THREE.Group();
  earth.rotation.y = -0.2;   // l'Europe face à nous, l'Amérique sur la gauche
  axis.add(earth);
  const ball = new THREE.Mesh(new THREE.SphereGeometry(R, 96, 64), new THREE.MeshStandardMaterial({ map: globeMap(pal), roughness: 0.55, metalness: 0 }));
  ball.castShadow = ball.receiveShadow = true;
  ball.userData.noEdges = true;
  earth.add(ball);
  // les parallèles et les méridiens, en lignes de lumière très fines
  const grid = [];
  for (let lat = -75; lat <= 75; lat += 15) for (let lon = 0; lon < 360; lon += 4) grid.push(onSphere(lat, lon, R * 1.002), onSphere(lat, lon + 4, R * 1.002));
  for (let lon = 0; lon < 360; lon += 15) for (let lat = -84; lat < 84; lat += 4) grid.push(onSphere(lat, lon, R * 1.002), onSphere(lat + 4, lon, R * 1.002));
  void grid;   // les parallèles et les méridiens sont peints sur la carte (globeMap)
  // les terres : de petites colonnes hexagonales, comme des points de broderie ; la nuit, les villes s'allument
  const spots = [], golden = Math.PI * (3 - Math.sqrt(5)), M = 9000;
  for (let k = 0; k < M; k++) {
    const y = 1 - (k + 0.5) / M * 2, r = Math.sqrt(1 - y * y), th = golden * k;
    const lat = Math.asin(y) * 180 / Math.PI, lon = ((Math.atan2(Math.sin(th) * r, Math.cos(th) * r) * 180 / Math.PI) + 540) % 360 - 180;
    if (isLand(lat, lon)) spots.push([lat, lon, 0.03 + rnd() * 0.05]);
  }
  const dot = new THREE.CylinderGeometry(0.026, 0.03, 1, 6).translate(0, 0.5, 0);
  const land = new THREE.InstancedMesh(dot, mat(pal.relief), spots.length);
  land.castShadow = land.receiveShadow = true;
  const up = new THREE.Vector3(0, 1, 0), m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), sc = new THREE.Vector3();
  const place = (k, grow) => {
    const [lat, lon, h] = spots[k];
    const p = onSphere(lat, lon, R * 0.996);
    q.setFromUnitVectors(up, p.clone().normalize());
    sc.set(1, Math.max(0.001, h * grow), 1);
    land.setMatrixAt(k, m4.compose(p, q, sc));
  };
  spots.forEach((_, k) => place(k, 0.001));
  // les terres sont peintes sur la sphère : les colonnes ne sont plus posées
  const lightsAt = [];
  for (const [lat, lon, h] of spots) if (rnd() < 0.16) lightsAt.push(onSphere(lat, lon, R + h + 0.012));
  const cityLights = new THREE.Points(new THREE.BufferGeometry().setFromPoints(lightsAt), new THREE.PointsMaterial({
    color: 0xffd9a0, size: 0.035, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending }));

  // les places : un faisceau de lumière à la couleur de la séance, haut comme le mouvement ; des arcs depuis Paris
  const markers = (data.markers || []).filter((mk) => PLACES[mk.symbol]);
  const paris = onSphere(PLACES["^FCHI"][1], PLACES["^FCHI"][2], R);
  const pins = markers.map((mk, i) => {
    const [city, lat, lon] = PLACES[mk.symbol];
    const color = changeColor(pal, mk.c, 1.5), p = onSphere(lat, lon, R);
    const tall = 0.35 + Math.min(1, Math.abs(mk.c ?? 0) / 2) * 0.55;
    const pin = new THREE.Group();
    const beam = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, tall, 8).translate(0, tall / 2, 0),
      new THREE.MeshStandardMaterial({ color: 0xc8ccd2, metalness: 1, roughness: 0.25 }));
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.06, 20, 14), new THREE.MeshStandardMaterial({
      color: (mk.c ?? 0) >= 0 ? (pal.dark ? 0x30c06a : 0x22924d) : (pal.dark ? 0xff5a52 : 0xd23b33), roughness: 0.35 }));
    head.castShadow = true;
    head.position.y = tall;
    const base = new THREE.Mesh(new THREE.RingGeometry(0.05, 0.085, 32).rotateX(-Math.PI / 2),
      new THREE.MeshBasicMaterial({ color: color.clone().multiplyScalar(1.5), transparent: true, opacity: 0.9, side: THREE.DoubleSide, depthWrite: false }));
    base.position.y = 0.006;
    const grip = new THREE.Mesh(new THREE.SphereGeometry(0.22, 8, 6), new THREE.MeshBasicMaterial({ visible: false }));
    grip.position.y = tall * 0.7;
    for (const m of [beam, base, grip]) m.userData.noEdges = true;
    pin.add(beam, head, grip);
    pin.position.copy(p);
    pin.quaternion.setFromUnitVectors(up, p.clone().normalize());
    pin.scale.setScalar(0.001);
    tag(pin, i);
    earth.add(pin);
    let arc = null;
    if (mk.symbol !== "^FCHI") {
      const mid = paris.clone().add(p).multiplyScalar(0.5);
      const lift = R + 0.25 + paris.distanceTo(p) * 0.28;
      arc = null && lightTube(new THREE.QuadraticBezierCurve3(paris.clone().multiplyScalar(1.01), mid.normalize().multiplyScalar(lift),
        p.clone().multiplyScalar(1.01)), pal.brand, 0.007);

    }
    return { ...mk, city, pin, head, arc, delay: 1.3 + i * 0.12 };
  });
  let hover = null, lastT = 0;
  return {
    root, view: { pos: [0.4, 7.4, 13.2], look: [0, 2.45, 0], fov: 30, aspect: 1.1 }, intro: 3, noOutline: true,
    update(t, dt) {
      lastT = t;
      let moving = t < 3;
      if (moving) {   // les terres poussent d'ouest en est, les villes s'allument, les épingles se plantent, les arcs partent
        spots.forEach((sp, k) => place(k, phase(t, 0.1 + (sp[1] + 180) / 360 * 1.1, 0.5)));
        land.instanceMatrix.needsUpdate = true;
        for (const p of pins) if (p.arc) p.arc.material.opacity = phase(t, p.delay + 0.3, 0.6) * 0.75;
      }
      for (const p of pins) {
        const target = overshoot(t, p.delay, 0.6) * (p === hover ? 1.3 : 1);
        const s = p.pin.scale.x;
        if (Math.abs(s - target) > 0.002) { p.pin.scale.setScalar(s + (target - s) * Math.min(1, dt * 10)); moving = true; }
      }
      return moving;
    },
    pick: (ray) => pickFrom(ray, pins.map((p) => p.pin), (id) => `${pins[id].name} (${pins[id].city}), ${signed(pins[id].c)}`,
      (id) => pins[id].name),
    setHover(id) { hover = id == null ? null : pins[id]; },
    labels() {   // Paris, toujours nommée : c'est la place de référence du site
      const p = pins.find((x) => x.symbol === "^FCHI");
      if (!p || lastT < p.delay + 0.4) return [];
      const at = root.worldToLocal(p.head.localToWorld(new THREE.Vector3(0, 0.14, 0)));
      return [{ id: "paris", text: `Paris ${signed(p.c)}`, tone: p.c >= 0 ? "up" : "down", pos: at }];
    },
  };
}

// --- Les pièces (Crypto) -----------------------------------------------------------------------------------------
// Des pièces frappées : le symbole au centre, le nom en couronne, un grènetis, la tranche cannelée. Un filet de
// lumière autour de la face dit la séance sur 24 h. La première a sa pile ; la deuxième s'y appuie.
const GLYPHS = { BTC: "₿", ETH: "Ξ", USDT: "₮", BNB: "B", SOL: "S", XRP: "X", USDC: "$", DOGE: "Ð", ADA: "₳", TRX: "T" };

function coinFace(sym, name, relief) {   // la face frappée, dessinée en blanc sur noir (lumière ou relief)
  const n = 1024, c = document.createElement("canvas");
  c.width = c.height = n;
  const x = c.getContext("2d"), mid = n / 2;
  x.fillStyle = "#000";
  x.fillRect(0, 0, n, n);
  if (relief) x.filter = "blur(3px)";
  x.fillStyle = x.strokeStyle = "#fff";
  for (let k = 0; k < 120; k++) {   // le grènetis
    const a = k / 120 * Math.PI * 2;
    x.beginPath(); x.arc(mid + Math.cos(a) * n * 0.465, mid + Math.sin(a) * n * 0.465, n * 0.0055, 0, Math.PI * 2); x.fill();
  }
  x.lineWidth = n * 0.004;
  x.beginPath(); x.arc(mid, mid, n * 0.34, 0, Math.PI * 2); x.stroke();
  const ring = (text, radius, start, dir) => {   // un texte qui suit le cercle
    x.font = `700 ${n * 0.052}px "Schibsted Grotesk", "IBM Plex Sans", sans-serif`;
    const step = (n * 0.052 * 0.82) / radius;
    let a = start - dir * step * (text.length - 1) / 2;
    for (const ch of text) {
      x.save();
      x.translate(mid + Math.cos(a) * radius, mid + Math.sin(a) * radius);
      x.rotate(a + dir * Math.PI / 2);
      x.textAlign = "center"; x.textBaseline = "middle";
      x.fillText(ch, 0, 0);
      x.restore();
      a += dir * step;
    }
  };
  ring(name.toUpperCase(), n * 0.405, -Math.PI / 2, 1);
  ring(sym, n * 0.405, Math.PI / 2, -1);
  x.font = `800 ${n * 0.42}px "Schibsted Grotesk", "IBM Plex Sans", sans-serif`;
  x.textAlign = "center"; x.textBaseline = "middle";
  x.fillText(GLYPHS[sym] || sym.slice(0, 1), mid, mid + n * 0.025);
  const t = new THREE.CanvasTexture(c);
  t.anisotropy = 8;
  return t;
}

function coin(pal, c, face, fine = true) {   // face(relief) : la gravure, partagée par les pièces d'un même nom
  const g = new THREE.Group(), n = fine ? 1 : 0.5;   // les petites pièces de la pile : deux fois moins de facettes
  // le corps : un bord relevé autour d'un champ en creux (profil tourné), puis la tranche cannelée
  const profile = [[0, 0.055], [0.84, 0.055], [0.87, 0.085], [0.95, 0.092], [0.985, 0.075], [0.985, -0.075], [0.95, -0.092],
    [0.87, -0.085], [0.84, -0.055], [0, -0.055]].map(([x, y]) => new THREE.Vector2(x, y));
  const body = new THREE.Mesh(new THREE.LatheGeometry(profile, 160 * n), metal(pal, { rough: 0.32 }));
  const sides = 240 * n, edge = new THREE.CylinderGeometry(1, 1, 0.15, sides, 1, true);
  const pos = edge.attributes.position;
  for (let i = 0; i < pos.count; i++) {   // les cannelures : un rayon sur deux est en retrait
    const a = Math.atan2(pos.getZ(i), pos.getX(i)), r = 0.993 + 0.009 * Math.sign(Math.cos(a * sides / 2));
    pos.setXYZ(i, Math.cos(a) * r, pos.getY(i), Math.sin(a) * r);
  }
  edge.computeVertexNormals();
  const reed = new THREE.Mesh(edge, metal(pal, { rough: 0.4 }));
  reed.userData.noEdges = true;
  const glow = face(false), bump = face(true);
  const faceMat = metal(pal, { rough: 0.42, emissive: pal.ink, emissiveMap: glow, glow: pal.dark ? 0.8 : 0.5, bump, bumpScale: 4 });
  const front = new THREE.Mesh(new THREE.CircleGeometry(0.84, 128 * n).rotateX(-Math.PI / 2), faceMat);
  front.position.y = 0.056;
  const back = front.clone();
  back.rotation.x = Math.PI;
  back.position.y = -0.056;
  const tone = changeColor(pal, c.c, 3);
  const line = new THREE.Mesh(new THREE.TorusGeometry(0.91, 0.012, 6, 160 * n).rotateX(Math.PI / 2),
    new THREE.MeshBasicMaterial({ color: tone.clone().multiplyScalar(1.7) }));
  line.position.y = 0.093;
  const line2 = line.clone();
  line2.position.y = -0.093;
  for (const m of [front, back, line, line2]) m.userData.noEdges = true;
  g.add(body, reed, front, back, line, line2);
  g.traverse((m) => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
  return g;
}

function coins(data, pal, scene) {
  lights(scene, pal, { reach: 4.4, map: 1024, sun: [-5, 10, 7] });
  const root = new THREE.Group();
  root.add(disc(pal, 2.8));
  // sans les cours (CoinGecko limite les requêtes gratuites) : les trois pièces, sans chiffres
  const list = (data.coins?.length ? data.coins : [{ sym: "BTC", name: "Bitcoin" }, { sym: "ETH", name: "Ether" },
    { sym: "SOL", name: "Solana" }]).slice(0, 3);
  const items = [];
  const faces = new Map();   // une gravure par nom, partagée (la pile : six fois la même)
  const face = (c) => (relief) => {
    const key = `${c.sym}|${relief}`;
    if (!faces.has(key)) faces.set(key, coinFace(c.sym, c.name || c.sym, relief));
    return faces.get(key);
  };
  const add = (c, id, s, pos, rot, delay) => {
    const g = coin(pal, c, face(c), s > 0.7);
    g.scale.setScalar(s);
    tag(g, id);
    root.add(g);
    items.push({ ...c, g, id, pos, rot, delay });
  };
  // la première : debout, et sa pile de six pièces à côté ; la deuxième appuyée sur la pile ; la troisième couchée
  if (list[0]) {
    add(list[0], 0, 1.25, [0.55, 1.33, -0.35], [Math.PI / 2, 0, 0.32], 0.2);
    for (let k = 0; k < 6; k++) add(list[0], 0, 0.62, [-1.1 + (k % 2) * 0.03, 0.06 + k * 0.118, 0.55 - (k % 3) * 0.02], [0, k * 0.4, 0], 0.5 + k * 0.08);
  }
  if (list[1]) add(list[1], 1, 0.9, [-1.55, 0.95, -0.55], [Math.PI / 2 - 0.35, 0.5, -0.25], 1.1);
  if (list[2]) add(list[2], 2, 0.78, [1.55, 0.075, 1.15], [0, 0.6, 0], 1.3);
  let hover = null;
  return {
    root, view: { pos: [1.4, 3.9, 9.8], look: [-0.1, 0.9, 0], fov: 30, aspect: 1.2 }, intro: 2.4,
    update(t) {
      let moving = t < 2.4;
      for (const it of items) {   // chaque pièce tombe en tournant, rebondit un peu et se pose
        const fall = 1 - phase(t, it.delay, 0.75), spin = 1 - Math.min(1, overshoot(t, it.delay, 1));
        const lift = it.id === hover ? 0.16 : 0;
        it.g.position.set(it.pos[0], it.pos[1] + fall * 4.2 + lift, it.pos[2]);
        it.g.rotation.set(it.rot[0], it.rot[1] + spin * Math.PI * 2.5, it.rot[2]);
        if (lift && Math.abs(it.g.position.y - it.pos[1] - lift) > 0.002) moving = true;
      }
      return moving;
    },
    pick: (ray) => pickFrom(ray, items.map((it) => it.g), (id) => {
      const it = items.find((x) => x.id === id);
      return [it.name, it.price, it.c != null ? `${signed(it.c)} sur 24 h` : ""].filter(Boolean).join(", ");
    }, (id) => items.find((x) => x.id === id).name),
    setHover(id) { hover = id; },
  };
}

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

export const MODELS = { city, skyline, globe, coins, orb, cosmos, ...ATELIER };
