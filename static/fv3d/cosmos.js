// FinVeille — le cosmos des marchés (page Terminal) : chaque marché est une étoile, ses entreprises des planètes.
//
// Données : { systems: [{ id, name, members: [{ n: nom, s: symbole, w: poids, c: variation du jour en %, k: lien de la
// fiche }] }], act: { type: "link", … } }. Un système = une étoile (ambre pour le monde, bleue pour le CAC 40, or pour
// l'Afrique, violette pour la crypto) et, sur des orbites fines, ses plus grosses entreprises : la taille d'une planète suit
// la racine de son poids, sa couleur la séance du jour (vert, gris à 0, rouge ; pleine intensité à 3 %).
//
// Pas de halo global (bloom) : les étoiles ont leur propre halo (un sprite additif), le fond reste transparent (le panneau
// du Terminal est noir). Tout ce qui est dessiné est accroché à `root` : la vitrine libère ainsi géométries, matières et
// textures en changeant de scène (clearScene).

import { THREE, signed, phase, random } from "./kit.js";
import { isPhone } from "./phone.js";

const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Chaque système : sa couleur, sa place dans le losange (x, y, z), l'inclinaison de ses orbites
const STYLES = {
  monde: { color: 0xffb347, at: [-7.2, 0.5, 0.6], tilt: [0.2, 0, 0.07] },
  cac40: { color: 0x6f95ff, at: [-1.0, -0.4, -7.4], tilt: [0.16, 0, -0.1] },
  afrique: { color: 0xe8c15a, at: [1.4, 0.3, 7.4], tilt: [0.12, 0, -0.06] },
  crypto: { color: 0xb48cff, at: [7.2, 0.7, -0.8], tilt: [0.14, 0, 0.12] },
};
const SPARE = [[-8, 0, 0], [8, 0, 0], [0, 0, -6], [0, 0, 6]];   // un système inconnu : une place libre du losange

const GREY = new THREE.Color(0x8a8f98), UP = new THREE.Color(0x3ddc84), DOWN = new THREE.Color(0xff4d4d);
function tone(change) {   // la couleur de la séance : gris à 0, vert ou rouge d'autant plus franc que le mouvement est fort
  if (change == null || Number.isNaN(change)) return GREY.clone().multiplyScalar(0.7);
  return GREY.clone().lerp(change >= 0 ? UP : DOWN, Math.min(1, Math.abs(change) / 3));
}

let discTexture = null;   // un disque à dégradé radial (halo des étoiles), partagé
function glowTexture() {
  if (discTexture) return discTexture;
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const x = c.getContext("2d"), grad = x.createRadialGradient(64, 64, 0, 64, 64, 64);
  grad.addColorStop(0, "rgba(255,255,255,1)");
  grad.addColorStop(0.18, "rgba(255,255,255,.55)");
  grad.addColorStop(0.5, "rgba(255,255,255,.13)");
  grad.addColorStop(1, "rgba(255,255,255,0)");
  x.fillStyle = grad;
  x.fillRect(0, 0, 128, 128);
  return (discTexture = new THREE.CanvasTexture(c));
}
function ringTexture() {   // l'anneau de sélection : un cercle fin
  const c = document.createElement("canvas");
  c.width = c.height = 128;
  const x = c.getContext("2d");
  x.strokeStyle = "#fff";
  x.lineWidth = 5;
  x.beginPath();
  x.arc(64, 64, 58, 0, Math.PI * 2);
  x.stroke();
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

// Le champ d'étoiles : de petits points blanc bleuté de tailles variées, loin derrière les systèmes, qui scintillent à peine
const STAR_VERTEX = `
  attribute float aSize; attribute float aPhase; attribute vec3 aTint;
  uniform float uTime; uniform float uPx;
  varying vec3 vTint; varying float vAlpha;
  void main() {
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    gl_PointSize = aSize * uPx;
    float twinkle = 0.86 + 0.14 * sin(uTime * (0.5 + aPhase * 0.9) + aPhase * 60.0);
    vTint = aTint;
    vAlpha = twinkle * (0.35 + 0.65 * fract(aPhase * 13.7));
  }`;
const STAR_FRAGMENT = `
  varying vec3 vTint; varying float vAlpha;
  void main() {
    float d = length(gl_PointCoord - 0.5) * 2.0;
    float a = 1.0 - smoothstep(0.0, 1.0, d);
    gl_FragColor = vec4(vTint, a * a * vAlpha);
    #include <colorspace_fragment>
  }`;

function starField(count, uniforms) {
  const rnd = random(2025), pos = new Float32Array(count * 3), size = new Float32Array(count),
    phi = new Float32Array(count), tint = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) {
    pos.set([(rnd() - 0.5) * 190, (rnd() - 0.5) * 110, -12 - rnd() * 100], i * 3);   // une dalle loin derrière la scène
    size[i] = 1.5 + Math.pow(rnd(), 3) * 2.2;   // surtout de très petits points, quelques-uns plus gros
    phi[i] = rnd();
    const warm = rnd() < 0.08, k = 0.78 + rnd() * 0.22;
    tint.set(warm ? [k, k * 0.93, k * 0.8] : [k * 0.82, k * 0.9, k], i * 3);   // blanc bleuté, de rares étoiles chaudes
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  geometry.setAttribute("aSize", new THREE.BufferAttribute(size, 1));
  geometry.setAttribute("aPhase", new THREE.BufferAttribute(phi, 1));
  geometry.setAttribute("aTint", new THREE.BufferAttribute(tint, 3));
  const points = new THREE.Points(geometry, new THREE.ShaderMaterial({ uniforms, vertexShader: STAR_VERTEX,
    fragmentShader: STAR_FRAGMENT, transparent: true, depthWrite: false }));
  points.frustumCulled = false;
  points.raycast = () => {};
  return points;
}

function glow(color, scale, opacity) {   // un halo : un sprite à dégradé radial, additif
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTexture(), color, transparent: true, opacity,
    depthWrite: false, blending: THREE.AdditiveBlending }));
  sprite.scale.setScalar(scale);
  sprite.raycast = () => {};
  return sprite;
}

export function cosmos(data, pal, scene) {
  const phone = isPhone(), still = reduced();
  const maxPlanets = phone ? 10 : 14, segments = phone ? [12, 8] : [32, 20];
  scene.environmentIntensity = 0.3;   // le décor reste de l'espace : l'étoile éclaire, la salle d'atelier à peine
  scene.add(new THREE.HemisphereLight(0x9fb4ff, 0x05060a, 0.35));
  const root = new THREE.Group();
  const uniforms = { uTime: { value: 0 }, uPx: { value: Math.min(window.devicePixelRatio || 1, phone ? 1.25 : 1.5) } };
  root.add(starField(phone ? 500 : 1800, uniforms));

  const unit = new THREE.SphereGeometry(1, segments[0], segments[1]);   // toutes les planètes : la même sphère, mise à l'échelle
  const ringMaterial = new THREE.SpriteMaterial({ map: ringTexture(), color: 0xffffff, transparent: true, depthTest: false,
    opacity: 0.9 });
  const planets = [], stars = [], systems = [], allLanes = [];
  const spare = [...SPARE];
  (data.systems || []).slice(0, 4).forEach((sys, si) => {
    const style = STYLES[sys.id] || { color: 0xffb347, at: spare.shift() || [0, 0, 0], tilt: [0.1, 0, 0] };
    const members = (sys.members || []).slice().sort((a, b) => (b.w || 0) - (a.w || 0)).slice(0, maxPlanets);
    if (!members.length) return;
    const wmax = Math.max(...members.map((m) => m.w || 0), 1e-9);
    const color = new THREE.Color(style.color);
    const group = new THREE.Group();   // le système : sa place dans le losange
    group.position.set(style.at[0] * (phone ? 0.6 : 1), style.at[1], style.at[2] * (phone ? 0.82 : 1));   // téléphone : un losange plus serré, il tient dans un carré
    group.updateMatrix();
    const plane = new THREE.Group();   // le plan des orbites, légèrement incliné
    plane.rotation.set(...style.tilt);
    plane.updateMatrix();
    group.add(plane);
    root.add(group);

    // l'étoile : une sphère chaude, son noyau et son halo
    const star = new THREE.Mesh(new THREE.SphereGeometry(0.62, segments[0], segments[1]),
      new THREE.MeshBasicMaterial({ color: color.clone().lerp(new THREE.Color(0xffffff), 0.3) }));
    star.userData.id = `s${si}`;
    group.add(star, glow(color, 5.2, 0.42), glow(color.clone().lerp(new THREE.Color(0xffffff), 0.5), 2.4, 0.75));
    const light = new THREE.PointLight(color, 15, 0, 2);
    group.add(light);
    stars.push({ id: `s${si}`, text: sys.name, mesh: star });

    // les planètes vont par deux sur chaque orbite, aux deux bouts d'un diamètre : moitié moins d'anneaux (la scène reste
    // claire), et deux planètes d'une même orbite ne se rencontrent jamais
    const rnd = random(31 + si * 7), step = phone ? 0.27 : 0.34, first = phone ? 1.25 : 1.5;
    const ring = (radius, count) => {   // une orbite : un anneau très fin
      const points = [];
      for (let k = 0; k < count; k++) points.push(new THREE.Vector3(Math.cos(k / count * Math.PI * 2) * radius, 0, Math.sin(k / count * Math.PI * 2) * radius));
      const line = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints(points),
        new THREE.LineBasicMaterial({ color: color.clone().lerp(new THREE.Color(0xffffff), 0.2), transparent: true, opacity: 0.18,
          depthWrite: false }));
      line.raycast = () => {};
      return line;
    };
    const mine = [], lanes = [];
    members.forEach((m, k) => {
      const lane = k >> 1, share = Math.sqrt((m.w || 0) / wmax), size = Math.min(0.55, Math.max(0.16, 0.55 * share));
      const orbit = first + lane * step, shade = tone(m.c);
      if (!lanes[lane]) {   // l'orbite, sa vitesse (la plus proche est la plus rapide) et la phase de sa première planète
        plane.add(ring(orbit, phone ? 72 : 144));
        lanes[lane] = { speed: 0.3 / Math.pow(orbit, 1.1), angle: rnd() * Math.PI * 2 };
        allLanes.push(lanes[lane]);
      }
      const mesh = new THREE.Mesh(unit, new THREE.MeshStandardMaterial({ color: shade, roughness: 0.62, metalness: 0.05,
        emissive: shade, emissiveIntensity: 0.22 }));
      // une zone de visée plus large que la planète : une petite sphère reste facile à viser (matière invisible)
      const hit = new THREE.Mesh(new THREE.SphereGeometry(Math.max(1, 0.3 / size), 8, 6), new THREE.MeshBasicMaterial({ visible: false }));
      hit.userData.id = `p${planets.length}`;
      mesh.userData.id = hit.userData.id;
      const selection = new THREE.Sprite(ringMaterial);
      selection.scale.setScalar(2.9);
      selection.visible = false;
      selection.raycast = () => {};
      mesh.add(hit, selection);
      plane.add(mesh);
      const item = { id: hit.userData.id, m, mesh, selection, size, orbit, lane: lanes[lane], offset: (k & 1) * Math.PI, grow: 1, plane, group, si, k };
      planets.push(item);
      mine.push(item);
    });
    systems.push({ id: sys.id, name: sys.name, group, plane, star, planets: mine, outer: first + (lanes.length - 1) * step });
  });
  const angleOf = (p) => p.lane.angle + p.offset;
  const place = (p) => p.mesh.position.set(Math.cos(angleOf(p)) * p.orbit, 0, Math.sin(angleOf(p)) * p.orbit);
  planets.forEach((p) => place(p));

  // la vue d'ensemble : en légère plongée, centrée sur le milieu du losange
  const mid = systems.length ? systems.reduce((s, y) => s.add(y.group.position), new THREE.Vector3()).divideScalar(systems.length)
    : new THREE.Vector3();
  const view = phone ? { pos: [mid.x, mid.y + 19, mid.z + 24.5], look: [mid.x, mid.y - 0.3, mid.z], fov: 30, aspect: 1 }
    : { pos: [mid.x, mid.y + 18.5, mid.z + 26], look: [mid.x, mid.y - 0.3, mid.z], fov: 30, aspect: 1.4 };

  let hover = null, clock = 0;
  const byId = (id) => planets.find((p) => p.id === id);
  const where = (p) => {   // la place d'une planète dans `root` (ses matrices ne sont à jour qu'au dessin : on les compose)
    return new THREE.Vector3(Math.cos(angleOf(p)) * p.orbit, 0, Math.sin(angleOf(p)) * p.orbit).applyMatrix4(p.plane.matrix).applyMatrix4(p.group.matrix);
  };
  return {
    root, view, intro: 1.9, noOutline: true, fixed: true,
    update(t, dt) {
      let moving = false;
      if (!still) {   // les planètes tournent, les étoiles scintillent ; « moins d'animations » : tout reste à sa place
        clock += dt;
        uniforms.uTime.value = clock;
        moving = true;
      }
      const k = 1 - Math.exp(-dt * 12);
      if (!still) for (const lane of allLanes) lane.angle += lane.speed * dt;
      for (const p of planets) {
        if (!still) place(p);
        const goal = p.id === hover ? 1.32 : 1;
        if (Math.abs(p.grow - goal) > 0.002) { p.grow += (goal - p.grow) * k; moving = true; }
        const born = Math.max(0.001, phase(t, 0.25 + p.si * 0.18 + p.k * 0.03, 0.8));   // le montage : les planètes apparaissent
        p.mesh.scale.setScalar(p.size * p.grow * born);
        if (born < 1) moving = true;
        p.selection.visible = p.id === hover;
      }
      return moving;
    },
    pick(ray) {
      const hit = ray.intersectObjects([...planets.map((p) => p.mesh), ...stars.map((s) => s.mesh)], true)
        .find((h) => h.object.userData.id != null);
      if (!hit) return null;
      const id = hit.object.userData.id, p = byId(id);
      if (!p) return { id, text: stars.find((s) => s.id === id)?.text || "", key: null };   // une étoile : son nom, pas de lien
      const c = p.m.c;
      return { id, text: `${p.m.n}${c != null ? `  ${signed(c)}` : ""}`, key: p.m.k || null };
    },
    setHover(id) { hover = id; },
    labels() {   // le nom des systèmes, toujours ; celui de leur plus grosse planète, plus discret
      const out = [];
      for (const s of systems) {
        out.push({ id: `sys:${s.id}`, text: s.name.toUpperCase(), tone: "system", opacity: 1,
          pos: new THREE.Vector3(0, 0, s.outer + 1.0).applyMatrix4(s.plane.matrix).add(s.group.position) });   // sous l'anneau le plus large
        const big = s.planets[0];
        if (big) out.push({ id: `big:${s.id}`, text: big.m.n, tone: "planet", opacity: 0.7,
          pos: where(big).add(new THREE.Vector3(0, big.size + 0.3, 0)) });
      }
      return out;
    },
  };
}
