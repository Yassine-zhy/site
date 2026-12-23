// FinVeille — le globe de bureau (Marchés), refait à l'étape 61.
//
// Une vraie carte (images de la NASA, tools/make_earth_maps.py) vernie sur une sphère, tenue par un demi-méridien de
// laiton gradué et posée sur un pied de noyer tourné. En thème sombre, les lumières des villes s'allument. Une épingle
// par place boursière : sa tête émaillée est verte ou rouge selon la séance, et plus haute si le mouvement est fort.

import { THREE, signed, phase, overshoot, onSphere, random, tag, pickFrom } from "./kit.js";
import { asset, keyLight, ground, metal, enamel, walnut, planar, turned, session, shadows } from "./studio.js";

const PLACES = {
  "^FCHI": ["Paris", 48.86, 2.35], "^GDAXI": ["Francfort", 50.11, 8.68], "^FTSE": ["Londres", 51.51, -0.13],
  "^GSPC": ["New York", 40.71, -74.0], "^N225": ["Tokyo", 35.68, 139.69], "^HSI": ["Hong Kong", 22.32, 114.17],
  "000001.SS": ["Shanghai", 31.23, 121.47],
};
const RAD = Math.PI / 180;

function arm(R, brass, ink) {   // le demi-méridien : une lame de laiton du pôle nord jusque sous le globe, graduée
  const g = new THREE.Group(), r0 = R + 0.13, r1 = R + 0.31, from = 86 * RAD, to = 293.4 * RAD;
  const shape = new THREE.Shape();
  shape.absarc(0, 0, r1, from, to, false);
  shape.absarc(0, 0, r0, to, from, true);
  const blade = new THREE.ExtrudeGeometry(shape, { depth: 0.07, bevelEnabled: true, bevelSize: 0.014, bevelThickness: 0.014,
    bevelSegments: 3, curveSegments: 120 }).translate(0, 0, -0.035);
  g.add(new THREE.Mesh(blade, brass));
  const marks = [];
  for (let d = 90; d <= 270; d += 5) marks.push(d);
  const ticks = new THREE.InstancedMesh(new THREE.BoxGeometry(1, 0.011, 0.004), ink, marks.length), o = new THREE.Object3D();
  marks.forEach((d, i) => {   // les graduations, gravées et noircies : longues tous les 30 degrés
    const len = d % 30 === 0 ? 0.13 : 0.07, a = d * RAD, r = r1 - 0.012 - len / 2;
    o.position.set(Math.cos(a) * r, Math.sin(a) * r, 0.05);
    o.rotation.z = a;
    o.scale.set(len, 1, 1);
    o.updateMatrix();
    ticks.setMatrixAt(i, o.matrix);
  });
  g.add(ticks);
  for (const side of [1, -1]) {   // les pivots des pôles
    const pin = turned([[0, -0.2], [0.035, -0.2], [0.035, 0.1], [0.085, 0.1], [0.095, 0.115], [0.095, 0.15], [0.05, 0.17], [0.05, 0.19],
      [0.07, 0.22], [0.062, 0.265], [0.03, 0.29], [0, 0.295]], brass, 48);
    pin.position.y = side * (R + 0.2);
    if (side < 0) pin.rotation.x = Math.PI;
    g.add(pin);
  }
  return g;
}

export function globe(data, pal, scene) {
  keyLight(scene, pal, { reach: 4.6, at: [-6, 11, 7], power: pal.dark ? 0.8 : 1 });
  const root = new THREE.Group(), R = 2.1;
  const brass = metal("brass", 0.24), ink = new THREE.MeshStandardMaterial({ color: 0x2a2015, roughness: 0.8 });
  root.add(ground(pal, 3, 3));

  // le pied : du noyer tourné, deux bagues et une colonne de laiton
  const wood = turned([[0, 0], [1.2, 0], [1.24, 0.03], [1.24, 0.1], [1.2, 0.14], [1.1, 0.17], [1.02, 0.24], [0.8, 0.3], [0.5, 0.34], [0, 0.34]],
    walnut(pal, random(5)));
  planar(wood.geometry);
  const collar = turned([[0.42, 0.335], [0.42, 0.37], [0.38, 0.39], [0.2, 0.41], [0.12, 0.47], [0.1, 0.56], [0.13, 0.6], [0.13, 0.64], [0.09, 0.67],
    [0.09, 0.78], [0, 0.78]], brass, 96);
  const band = turned([[1.2, 0.028], [1.252, 0.034], [1.252, 0.066], [1.2, 0.072]], brass);
  root.add(wood, collar, band);

  const axis = new THREE.Group();   // l'inclinaison de la Terre : 23,4 degrés
  axis.position.y = 0.76 + R + 0.3;
  axis.rotation.z = -23.4 * RAD;
  root.add(axis);
  axis.add(arm(R, brass, ink));

  const earth = new THREE.Group();
  earth.rotation.y = -0.42;   // l'Europe et l'Afrique face à nous
  axis.add(earth);
  const skin = new THREE.MeshPhysicalMaterial({ color: pal.dark ? 0x173450 : 0x4d86ac, roughness: 0.55, metalness: 0, clearcoat: 0.55,
    clearcoatRoughness: 0.34, envMapIntensity: pal.dark ? 0.7 : 0.8 });
  const ball = new THREE.Mesh(new THREE.SphereGeometry(R, 128, 96), skin);
  ball.rotation.y = -Math.PI / 2;   // l'image a Greenwich au milieu ; onSphere met Greenwich vers +z
  earth.add(ball);
  shadows(root);
  let fresh = false;   // une carte vient d'arriver : l'image est à refaire
  const loader = new THREE.TextureLoader();
  const chart = (file, use, srgb = true) => loader.load(asset(file), (t) => {
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 8;
    use(t);
    skin.needsUpdate = true;
    fresh = true;
  });
  chart("earth-day.jpg", (t) => { skin.map = t; skin.color.set(pal.dark ? 0xb9c6e0 : 0xffffff); });
  chart("earth-relief.jpg", (t) => { skin.bumpMap = t; skin.bumpScale = 5; }, false);
  if (pal.dark) chart("earth-night.jpg", (t) => { skin.emissiveMap = t; skin.emissive.set(0xffffff); });

  const up = new THREE.Vector3(0, 1, 0), steel = metal("steel", 0.2);
  const pins = (data.markers || []).filter((mk) => PLACES[mk.symbol]).map((mk, i) => {
    const [city, lat, lon] = PLACES[mk.symbol], p = onSphere(lat, lon, R);
    const tall = 0.32 + Math.min(1, Math.abs(mk.c ?? 0) / 2) * 0.4, pin = new THREE.Group(), tone = session(pal, mk.c);
    const needle = new THREE.Mesh(new THREE.CylinderGeometry(0.011, 0.007, tall, 10).translate(0, tall / 2, 0), steel);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.075, 32, 24), enamel(tone, { emissive: tone, emissiveIntensity: pal.dark ? 0.25 : 0.05 }));
    head.position.y = tall;
    const grip = new THREE.Mesh(new THREE.SphereGeometry(0.2, 8, 6), new THREE.MeshBasicMaterial({ visible: false }));
    grip.position.y = tall * 0.8;
    needle.castShadow = head.castShadow = true;
    pin.add(needle, head, grip);
    pin.position.copy(p);
    pin.quaternion.setFromUnitVectors(up, p.clone().normalize());
    pin.scale.setScalar(0.001);
    tag(pin, i);
    earth.add(pin);
    return { ...mk, city, pin, head, delay: 1.0 + i * 0.1 };
  });

  let hover = null, lastT = 0;
  const rest = earth.rotation.y;
  return {
    root, studio: "studio", env: pal.dark ? 0.9 : 0.9, noOutline: true, intro: 2.6, stale: () => fresh,
    view: { pos: [0.3, 6.6, 13.4], look: [0, 2.72, 0], fov: 27, aspect: 1.1 },
    update(t, dt) {
      lastT = t;
      let moving = t < 2.6 || fresh;
      fresh = false;
      earth.rotation.y = rest - (1 - phase(t, 0, 2)) * 2.4;   // le globe finit de tourner, puis les épingles se plantent
      skin.emissiveIntensity = pal.dark ? 2.6 * phase(t, 0.8, 1.4) : 0;
      for (const p of pins) {
        const target = Math.max(0.001, overshoot(t, p.delay, 0.6) * (p === hover ? 1.35 : 1)), s = p.pin.scale.x;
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
      const at = root.worldToLocal(p.head.localToWorld(new THREE.Vector3(0, 0.16, 0)));
      return [{ id: "paris", text: `Paris ${signed(p.c)}`, tone: p.c >= 0 ? "up" : "down", pos: at }];
    },
  };
}
