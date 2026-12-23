// FinVeille — les pièces (Crypto), refaites à l'étape 61.
//
// Les trois premières cryptomonnaies, en or, en argent et en bronze, comme un podium. Les faces sont sculptées dans
// Blender (tools/blender/coins.py) et posées ici en cartes de relief ; le corps est tourné et sa tranche cannelée. Un
// anneau d'émail autour de la face dit la séance sur 24 h : vert si elle monte, rouge si elle baisse.

import { THREE, signed, phase, overshoot, random, tag, pickFrom } from "./kit.js";
import { asset, keyLight, ground, metal, enamel, turned, session, shadows, canvas, normalMap } from "./studio.js";

const SCULPTED = ["BTC", "ETH", "SOL", "USDT", "BNB", "XRP", "USDC", "DOGE", "ADA", "TRX"];
const PODIUM = ["gold", "silver", "bronze"];
const THICK = 0.1;   // la demi-épaisseur, bord compris (le rayon vaut 1)

function plainFace(sym) {   // une cryptomonnaie sans face sculptée : ses initiales en relief, dessinées sur place
  const c = canvas(512, 512, (x) => {
    x.fillStyle = "#000";
    x.fillRect(0, 0, 512, 512);
    x.filter = "blur(2px)";
    x.fillStyle = x.strokeStyle = "#fff";
    x.lineWidth = 6;
    x.beginPath(); x.arc(256, 256, 159, 0, Math.PI * 2); x.stroke();
    for (let k = 0; k < 108; k++) { const a = k / 108 * Math.PI * 2; x.beginPath(); x.arc(256 + Math.cos(a) * 226, 256 + Math.sin(a) * 226, 4, 0, 7); x.fill(); }
    x.font = `800 ${sym.length > 3 ? 90 : 120}px Inter, sans-serif`;
    x.textAlign = "center"; x.textBaseline = "middle";
    x.fillText(sym.slice(0, 5), 256, 262);
  });
  return normalMap(c, 2.5);
}

function reeds(n = 132) {   // la tranche : des cannelures arrondies
  const seg = n * 6, g = new THREE.CylinderGeometry(1, 1, THICK * 1.5, seg, 1, true), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const a = Math.atan2(p.getZ(i), p.getX(i)), r = 0.984 + 0.011 * Math.sqrt(Math.abs(Math.cos(a * n / 2)));
    p.setXYZ(i, Math.cos(a) * r, p.getY(i), Math.sin(a) * r);
  }
  g.computeVertexNormals();
  return g;
}

export function coins(data, pal, scene) {
  keyLight(scene, pal, { reach: 4.4, at: [-5, 10, 6] });
  const root = new THREE.Group(), rnd = random(3);
  root.add(ground(pal, 6.4, 6.4));
  // le présentoir : un disque de pierre polie, cerclé de laiton
  const top = 0.2, stone = new THREE.MeshPhysicalMaterial({ color: pal.dark ? 0x232a3a : 0x9aa1ad, roughness: 0.42, clearcoat: 0.6, clearcoatRoughness: 0.18 });
  const tray = new THREE.Group().add(turned([[0, 0], [3.0, 0], [3.05, 0.03], [3.05, top - 0.05], [3.0, top], [0, top]], stone, 192),
    turned([[3.04, 0.07], [3.075, 0.076], [3.075, 0.108], [3.04, 0.114]], metal("brass", 0.22), 192));
  root.add(shadows(tray));
  // sans les cours (CoinGecko limite les requêtes gratuites) : les trois pièces, sans chiffres
  const list = (data.coins?.length ? data.coins : [{ sym: "BTC", name: "Bitcoin" }, { sym: "ETH", name: "Ether" },
    { sym: "SOL", name: "Solana" }]).slice(0, 3);

  let fresh = false;
  const loader = new THREE.TextureLoader();
  const body = new THREE.LatheGeometry([[0.955, 0.052], [0.962, THICK], [0.972, THICK + 0.004], [0.988, THICK - 0.008], [0.99, THICK * 0.72],
    [0.975, THICK * 0.7], [0.975, -THICK * 0.7], [0.99, -THICK * 0.72], [0.988, 0.008 - THICK], [0.972, -THICK - 0.004], [0.962, -THICK], [0.955, -0.052]]
    .map(([x, y]) => new THREE.Vector2(x, y)), 192);
  const edge = reeds(), disc = new THREE.CircleGeometry(0.96, 128).rotateX(-Math.PI / 2);
  // un champ à peine bombé, comme une vraie frappe : la lumière glisse d'un bord à l'autre au lieu d'un aplat
  const at = disc.attributes.position, up = new THREE.Vector3();
  for (let i = 0; i < at.count; i++) disc.attributes.normal.setXYZ(i, ...up.set(at.getX(i) * 0.3, 1, at.getZ(i) * 0.3).normalize());
  const inlay = new THREE.RingGeometry(0.925, 0.962, 160).rotateX(-Math.PI / 2);
  const kits = list.map((c, i) => {   // une matière par cryptomonnaie, partagée par toutes ses pièces
    const name = PODIUM[i], face = metal(name, 0.3), sym = (c.sym || "").toUpperCase();
    if (SCULPTED.includes(sym)) {
      const map = (file, use) => loader.load(asset(file), (t) => { t.anisotropy = 8; use(t); face.needsUpdate = true; fresh = true; });
      map(`coin-${sym.toLowerCase()}-n.jpg`, (t) => { face.normalMap = t; face.normalScale.set(1.15, 1.15); });
      map(`coin-${sym.toLowerCase()}-orm.jpg`, (t) => { face.roughnessMap = face.aoMap = t; face.roughness = 1; face.aoMapIntensity = 1.3; });
    } else face.normalMap = plainFace(sym || "?");
    const tone = session(pal, c.c);
    return { face, side: metal(name, 0.3), rim: metal(name, 0.16),
      tone: c.c == null ? null : enamel(tone, { emissive: tone, emissiveIntensity: pal.dark ? 0.35 : 0.08 }) };
  });
  const coin = (k) => {
    const g = new THREE.Group(), kit = kits[k];
    g.add(new THREE.Mesh(body, kit.rim), new THREE.Mesh(edge, kit.side));
    for (const flip of [0, Math.PI]) {
      const side = new THREE.Group();
      const front = new THREE.Mesh(disc, kit.face);
      front.position.y = 0.055;
      side.add(front);
      if (kit.tone) { const line = new THREE.Mesh(inlay, kit.tone); line.position.y = 0.062; side.add(line); }
      side.rotation.x = flip;
      g.add(side);
    }
    return shadows(g);
  };

  const items = [];
  // debout, une pièce s'appuie en arrière d'un angle `lean` : son centre se place pour que la tranche touche la pierre
  const stand = (id, s, x, z, yaw, lean, delay, turn = 0) => put(id, s, [x, top + s * (0.99 * Math.cos(lean) + THICK * Math.sin(lean)), z],
    [Math.PI / 2 - lean, yaw, 0], turn, delay);
  const flat = (id, s, x, y, z, turn, delay) => put(id, s, [x, top + y + s * THICK, z], [0, 0, 0], turn, delay);
  function put(id, s, pos, rot, turn, delay) {
    const g = new THREE.Group(), spin = coin(id);
    g.rotation.order = "YXZ";
    g.rotation.set(...rot);
    g.scale.setScalar(s);
    g.add(spin);
    tag(g, id);
    root.add(g);
    items.push({ ...list[id], id, g, spin, pos, turn, delay });
  }
  const stack = (id, s, x, z, n, delay) => {
    for (let k = 0; k < n; k++) flat(id, s, x + (rnd() - 0.5) * 0.07, k * s * THICK * 2.06, z + (rnd() - 0.5) * 0.07, rnd() * 6, delay + k * 0.05);
  };
  if (list[0]) { stack(0, 0.66, 1.75, -0.95, 7, 0.1); stand(0, 1.36, 0.55, -0.12, -0.12, 0.2, 0.55); }
  if (list[1]) { stack(1, 0.62, -1.75, -0.95, 5, 0.25); stand(1, 0.98, -1.42, 0.12, 0.3, 0.32, 0.8); }
  if (list[2]) { flat(2, 0.8, 0.02, 0, 1.75, 0.15, 1.0); flat(2, 0.8, 0.14, 0.8 * THICK * 2.06, 1.68, -0.12, 1.15); }

  let hover = null;
  return {
    root, studio: "studio", noOutline: true, intro: 2.4, stale: () => fresh,
    view: { pos: [-0.5, 5.0, 10.6], look: [0, 1.12, 0], fov: 29, aspect: 1.25 },
    update(t) {
      let moving = t < 2.4 || fresh;
      fresh = false;
      for (const it of items) {   // chaque pièce tombe en tournant sur elle-même et se pose
        const fall = 1 - phase(t, it.delay, 0.7), spin = 1 - Math.min(1, overshoot(t, it.delay, 1));
        const goal = it.id === hover ? 0.12 : 0;
        it.lift = (it.lift ?? 0) + (goal - (it.lift ?? 0)) * 0.25;
        if (Math.abs(goal - it.lift) > 0.002) moving = true; else it.lift = goal;
        it.g.visible = t > it.delay;
        it.g.position.set(it.pos[0], it.pos[1] + fall * 4.2 + it.lift, it.pos[2]);
        it.spin.rotation.y = it.turn + spin * Math.PI * 2;
      }
      return moving;
    },
    pick: (ray) => pickFrom(ray, items.map((it) => it.g), (id) => {
      const it = list[id];
      return [it.name, it.price, it.c != null ? `${signed(it.c)} sur 24 h` : ""].filter(Boolean).join(", ");
    }, (id) => list[id].name),
    setHover(id) { hover = id; },
  };
}
