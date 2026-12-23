// FinVeille — les maquettes (guide 33) : des objets 3D posés dans la page, et non plus seulement derrière elle.
//
// Chaque objet occupe un emplacement de la page, `<div class="fv-obj" data-obj="globe" data-obj-data="{…}">`, écrit
// par Python (scene3d.vitrine). Il y est dessiné dans sa propre toile, transparente, avec un halo lumineux (bloom) sur
// ce qui brille : fenêtres, arêtes, données. Les bords de la toile se fondent dans la page (CSS) : l'objet défile avec
// elle, passe sous les menus, et semble posé dans l'interface.
//
// Sur téléphone (phone.js), le rendu est allégé : pas de halo (donc pas de composeur ni de cible multi-échantillonnée,
// l'objet est dessiné directement), une résolution plus basse, des ombres simples, 30 images par seconde au plus, et
// une seule maquette animée à la fois (la plus visible) ; les autres ne se redessinent que si quelque chose change.
//
// Les objets répondent : au survol, leur nom et leur chiffre ; on les fait tourner du doigt ou à la souris ; ils se
// tournent un peu vers le pointeur. Au repos, rien n'est redessiné. « Moins d'animations » : ni montage, ni parallaxe.

import * as THREE from "./three.module.min.js";
import { RoomEnvironment } from "./addons/RoomEnvironment.js";
import { EffectComposer } from "./addons/postprocessing/EffectComposer.js";
import { RenderPass } from "./addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./addons/postprocessing/OutputPass.js";
import { MODELS } from "./models.js";
import { outline, palette } from "./kit.js";
import { environment, Mirror } from "./studio.js";
import { isPhone } from "./phone.js";

const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
const finePointer = () => window.matchMedia("(hover: hover) and (pointer: fine)").matches;
const coarse = () => window.matchMedia("(pointer: coarse)").matches;
const ease = (k) => 1 - Math.pow(1 - Math.min(1, Math.max(0, k)), 3);

function darkMode() {   // le thème de Streamlit, d'après la couleur du fond
  const app = document.querySelector(".stApp");
  const m = (app ? getComputedStyle(app).backgroundColor : "").match(/\d+(\.\d+)?/g);
  if (!m) return true;
  const [r, g, b] = m.map(Number);
  return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255 < 0.4;
}

function pageColor() {   // la couleur du fond de la page : elle change avec le thème
  const app = document.querySelector(".stApp");
  return new THREE.Color(app ? getComputedStyle(app).backgroundColor : "rgb(6, 9, 18)");
}

// --- Le rendu d'une vitrine : sa toile, la lumière d'une pièce (reflets), le halo de ce qui brille --------------------
class Lens {
  constructor(canvas, dark) {
    // une toile transparente : la page (ses dégradés, ses particules) se voit derrière l'objet ; le halo s'y ajoute
    // comme une lumière (alpha nul, couleur prémultipliée)
    this.phone = isPhone();   // décidé une fois : le rendu direct et le composeur ne se mélangent pas
    const r = (this.renderer = new THREE.WebGLRenderer({ canvas, antialias: this.phone, alpha: true, premultipliedAlpha: true,
      powerPreference: "high-performance" }));
    r.outputColorSpace = THREE.SRGBColorSpace;
    r.toneMapping = THREE.NoToneMapping;   // les couleurs d'information restent exactes ; le halo adoucit les lumières
    r.shadowMap.enabled = true;
    r.shadowMap.type = this.phone ? THREE.PCFShadowMap : THREE.PCFSoftShadowMap;   // l'ombre douce coûte cher en pixels
    const pmrem = new THREE.PMREMGenerator(r);
    this.env = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;   // une pièce claire : des reflets doux dans le verre
    pmrem.dispose();
    r.setClearColor(0x000000, 0);
    this.dark = dark;
    this.rooms = new Map();
  }
  // Le rendu d'une maquette (guide 61) : « studio » ou « sky » (studio.js), avec une courbe de tons qui garde les
  // couleurs des données et retient les reflets trop vifs ; sans réglage, le rendu d'origine.
  look(kind, dark) {
    const r = this.renderer;
    r.toneMapping = kind ? THREE.NeutralToneMapping : THREE.NoToneMapping;
    if (kind) r.shadowMap.type = THREE.PCFShadowMap;   // le seul filtre qui suit light.shadow.radius
    if (!kind) return this.env;
    const key = `${kind}|${dark}`;
    if (!this.rooms.has(key)) this.rooms.set(key, environment(r, kind, dark));
    return this.rooms.get(key);
  }
  setup(scene, camera, w, h, dpr) {
    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(w, h, false);
    this.scene = scene; this.camera = camera;
    if (this.phone) return;   // téléphone : ni halo ni composeur, draw() rend la scène directement
    if (!this.composer) {   // l'image passe par trois étapes : la scène, le halo, puis les couleurs de l'écran
      const target = new THREE.WebGLRenderTarget(w * dpr, h * dpr, { type: THREE.HalfFloatType, samples: coarse() ? 2 : 4 });
      this.composer = new EffectComposer(this.renderer, target);
      this.pass = new RenderPass(scene, camera);
      this.composer.addPass(this.pass);
      const bloom = (this.bloom = new UnrealBloomPass(new THREE.Vector2(w, h), 0, 0.32, 0));
      // le halo s'ajoute à la couleur sans toucher à la transparence : autour de l'objet, il éclaire la page
      Object.assign(bloom.blendMaterial, { blending: THREE.CustomBlending, blendEquation: THREE.AddEquation,
        blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor });
      // un pixel invalide (NaN, infini) n'entre pas dans le halo : le flou l'étalerait en tache noire ou blanche
      const pass = bloom.materialHighPassFilter, read = "vec4 texel = texture2D( tDiffuse, vUv );";
      pass.fragmentShader = pass.fragmentShader.replace(read, `${read}
        if (any(isnan(texel)) || any(isinf(texel))) texel = vec4(0.0);
        texel = min(texel, vec4(64.0));`);
      this.composer.addPass(bloom);
      const out = new OutputPass();
      // les couleurs arrivent multipliées par leur transparence : on les en libère le temps des tons et du passage à
      // l'écran, sinon tout ce qui est à demi effacé (bords, lointain voilé) sort trop clair
      out.material.fragmentShader = out.material.fragmentShader
        .replace("gl_FragColor = texture2D( tDiffuse, vUv );", "gl_FragColor = texture2D( tDiffuse, vUv ); float cover = gl_FragColor.a; if (cover > 0.0) gl_FragColor.rgb /= cover;")
        .replace(/}\s*$/, "  gl_FragColor.rgb *= cover;\n}");
      this.composer.addPass(out);
      this.retheme(this.dark);
    }
    this.pass.scene = scene;   // la scène a pu être refaite (changement de thème)
    this.composer.setPixelRatio(dpr);
    this.composer.setSize(w, h);
  }
  retheme(dark) {   // le halo suit le thème ; le contexte WebGL, lui, reste le même
    this.dark = dark;
    if (!this.bloom) return;
    Object.assign(this.bloom, { strength: dark ? 0.5 : 0.22, threshold: dark ? 0.72 : 0.9 });
    this.bloom.enabled = false;   // étape 42 : plus de halo autour des maquettes, en clair comme en sombre
  }
  draw() {
    this.mirror?.draw(this.renderer, this.camera);
    if (this.composer) this.composer.render();
    else this.renderer.render(this.scene, this.camera);
  }
  dispose() {
    this.mirror?.dispose();
    this.composer?.dispose();
    this.env.dispose();
    for (const room of this.rooms.values()) room.dispose();
    this.renderer.dispose();
    this.renderer.forceContextLoss();   // le navigateur limite le nombre de contextes WebGL : on rend le sien
  }
}

// --- Une vitrine : un emplacement de la page et son objet --------------------------------------------------------
const recent = new Map();   // un objet redessiné juste après une mise à jour de la page ne rejoue pas son montage

class Vitrine {
  constructor(el, dark, sig) {
    this.el = el; this.sig = sig;
    this.kind = el.dataset.obj;
    let data = {};
    try { data = JSON.parse(el.dataset.objData || "{}"); } catch { /* données illisibles : l'objet par défaut */ }
    // toujours une toile neuve : une toile dont le contexte a été perdu le reste (Chrome y dessine une icône triste)
    el.querySelectorAll("canvas.fv-obj-canvas").forEach((old) => old.remove());
    this.canvas = el.insertBefore(Object.assign(document.createElement("canvas"), { className: "fv-obj-canvas" }), el.firstChild);
    this.canvas.setAttribute("aria-hidden", "true");
    // Le téléphone peut retirer le contexte de lui-même (mémoire graphique pleine…) : la toile est cachée aussitôt, et
    // le moteur (installVitrines) recrée la maquette sur une toile neuve
    this.canvas.addEventListener("webglcontextlost", (e) => {
      e.preventDefault();
      if (this.disposed) return;   // perte voulue (dispose) : rien à réparer
      this.lost = true;
      this.canvas.style.visibility = "hidden";
      el.dispatchEvent(new CustomEvent("fv-obj-lost", { bubbles: true }));   // jusqu'au moteur (document)
    });
    // Une maquette « en scène » (étape 63) : la toile couvre tout le bloc qui l'entoure (l'en-tête, la carte de l'accueil),
    // pas seulement son emplacement. Le sol, l'ombre et la ville continuent sous le texte ; l'objet, lui, reste à sa place.
    this.stage = el.closest("[data-fv-stage]");
    this.canvas.classList.toggle("is-stage", !!this.stage);
    this.lens = new Lens(this.canvas, dark);
    this.data = data;
    this.build(dark);
    const view = this.model.view;
    this.camera = new THREE.PerspectiveCamera(view.fov || 28, 1, 0.1, 400);
    this.cam = { pos: new THREE.Vector3(...view.pos), look: new THREE.Vector3(...view.look) };
    this.goal = { pos: this.cam.pos.clone(), look: this.cam.look.clone() };
    const last = recent.get(this.kind);
    // le temps du montage, en secondes ; un objet que la page vient de redessiner (nouveaux cours) ne le rejoue pas
    this.t = reduced() || (last && performance.now() - last < 30_000) ? 99 : 0;
    this.yaw = 0; this.yawGoal = 0; this.spin = 0; this.tiltX = 0; this.tiltY = 0;
    this.hover = null; this.touched = null; this.visible = false; this.dirty = true; this.bump = 0;
    this.labels = new Map();
    this.ray = new THREE.Raycaster();
    this.tip = el.querySelector(".fv-obj-tip") || el.appendChild(Object.assign(document.createElement("span"), { className: "fv-obj-tip" }));
    this.tip.setAttribute("aria-hidden", "true");
    this.resize();
    this.listen();
  }
  // contexte perdu : l'évènement « webglcontextlost » arrive un peu après la perte, d'où la question posée au contexte
  get dead() { return this.lost || this.lens.renderer.getContext().isContextLost(); }
  build(dark) {   // la scène, aux couleurs du thème
    this.scene = new THREE.Scene();
    this.pal = palette(dark);
    this.model = (MODELS[this.kind] || MODELS.paper)(this.data, this.pal, this.scene);
    this.scene.environment = this.lens.look(this.model.studio, dark);
    // étape 49 : en clair, moins de reflets (le gris sortait blanc) ; en studio, la pièce est réglée par thème
    this.scene.environmentIntensity = this.model.studio ? this.model.env ?? 1 : dark ? 0.9 : 0.42;
    if (!this.model.noOutline) outline(this.model.root, this.pal);   // les arêtes de lumière (pas sur la maquette d'architecte)
    this.pivot = new THREE.Group();   // l'objet tourne dans la lumière, qui reste fixe
    this.pivot.add(this.model.root);
    this.scene.add(this.pivot);
    // en scène, sur ordinateur : le sol reflète l'objet (la ville, elle, n'est pas posée sur un sol poli)
    this.lens.mirror?.dispose();
    this.lens.mirror = this.stage && !this.lens.phone && this.model.studio === "studio" ? new Mirror(this.scene, this.pivot, dark) : null;
  }
  // Le visiteur change de thème : même toile, même contexte WebGL, la scène est refaite aux nouvelles couleurs. Avant,
  // la vitrine était détruite (contexte rendu au navigateur) puis recréée sur la même toile : sur téléphone, le
  // contexte rendu restait perdu, et les immeubles laissaient place à l'icône d'image cassée.
  retheme(dark) {
    this.clearScene();
    this.build(dark);
    this.lens.retheme(dark);
    this.hover = null;
    this.t = 99;   // pas de nouveau montage : seules les couleurs changent
    this.resize();
  }
  clearScene() {   // libère la mémoire de la carte graphique : formes, matières, textures, cartes d'ombre
    this.scene.traverse((o) => {
      o.geometry?.dispose();
      for (const m of [].concat(o.material || [])) {
        for (const value of Object.values(m)) if (value?.isTexture) value.dispose();
        m.dispose();
      }
      if (o.isLight) o.shadow?.dispose?.();
    });
  }
  resize() {
    const slotW = Math.max(1, this.el.clientWidth), slotH = Math.max(1, this.el.clientHeight);
    let w = slotW, h = slotH, ox = 0, oy = 0;
    if (this.stage) {   // la toile déborde de l'emplacement, jusqu'aux bords du bloc
      const a = this.el.getBoundingClientRect(), b = this.stage.getBoundingClientRect();
      ox = b.left + this.stage.clientLeft - a.left; oy = b.top + this.stage.clientTop - a.top;
      w = Math.max(1, this.stage.clientWidth); h = Math.max(1, this.stage.clientHeight);
      this.canvas.style.setProperty("--fv-slot", `${((slotH - oy) / h * 100).toFixed(1)}%`);   // le bas de l'emplacement : le sol s'y efface
      Object.assign(this.canvas.style, { left: `${ox}px`, top: `${oy}px`, width: `${w}px`, height: `${h}px` });
    }
    // un téléphone dessine moins de pixels : l'objet reste net, la batterie tient
    // un écran ordinaire (1 pixel par point) en dessine 1,5 fois plus : les bords ne sont plus en escalier
    const dpr = isPhone() ? Math.min(window.devicePixelRatio || 1, this.model.studio ? 1.5 : 1.25)
      : Math.min(Math.max(window.devicePixelRatio || 1, 1.5), coarse() || w * h > 400_000 ? 1.5 : 2);
    this.css = [slotW, slotH];
    this.full = { w, h, ox, oy };
    this.model.frame?.(slotW / slotH);
    this.lens.setup(this.scene, this.camera, w, h, dpr);
    this.camera.aspect = slotW / slotH;
    // un emplacement plus étroit que prévu : la caméra recule pour que l'objet tienne en largeur
    this.reach = Math.max(1, (this.model.view.aspect || 1.25) / this.camera.aspect);
    if (this.stage) this.camera.setViewOffset(slotW, slotH, ox, oy, w, h);   // même cadrage, vu plus large
    this.camera.updateProjectionMatrix();
    this.dirty = true;
  }
  listen() {
    const el = this.el;
    let drag = null;
    this.onMove = (e) => {
      const box = el.getBoundingClientRect();
      if (drag) {
        const dx = e.clientX - drag.x;
        if (drag.touch && !drag.horizontal) {   // au doigt : un geste vertical fait défiler la page
          if (Math.abs(e.clientY - drag.y) > 10 && Math.abs(dx) < 10) { drag = null; return; }
          if (Math.abs(dx) > 10) drag.horizontal = true; else return;
        }
        this.yawGoal = drag.yaw + dx * 0.012;
        this.spin = (e.clientX - drag.lastX) * 0.012 * 60;
        drag.lastX = e.clientX;
        this.dirty = true;
      }
      if (e.pointerType === "mouse") this.pick((e.clientX - box.left) / box.width, (e.clientY - box.top) / box.height, e);
    };
    this.onDown = (e) => {
      clearTimeout(this.forget);
      drag = { x: e.clientX, y: e.clientY, lastX: e.clientX, yaw: this.yawGoal, touch: e.pointerType !== "mouse", moved: 0 };
      this.spin = 0;
      if (!drag.touch) el.setPointerCapture?.(e.pointerId);
      el.classList.add("is-grabbing");
    };
    this.onUp = (e) => {
      const click = drag && Math.abs(e.clientX - drag.x) < 6 && Math.abs(e.clientY - drag.y) < 6;
      drag = null;
      el.classList.remove("is-grabbing");
      const box = el.getBoundingClientRect();
      const hit = this.pick((e.clientX - box.left) / box.width, (e.clientY - box.top) / box.height, e);
      if (click && hit && e.type === "pointerup") {   // un clic sans glisser : l'action
        // au doigt, pas de survol : un premier toucher montre l'étiquette, un second sur la même pièce agit
        if (e.pointerType !== "mouse" && this.touched !== hit.id) this.touched = hit.id;
        else { this.touched = null; this.activate(hit); }
      }
    };
    this.onLeave = (e) => {
      if (e.pointerType === "mouse") { this.pick(null); return; }
      // au doigt, le navigateur « quitte » l'objet après chaque toucher : l'étiquette reste quelques secondes
      clearTimeout(this.forget);
      this.forget = setTimeout(() => { this.touched = null; this.pick(null); }, 4000);
    };
    el.addEventListener("pointermove", this.onMove);
    el.addEventListener("pointerdown", this.onDown);
    el.addEventListener("pointerup", this.onUp);
    el.addEventListener("pointercancel", this.onUp);
    el.addEventListener("pointerleave", this.onLeave);
    this.resizer = new ResizeObserver(() => this.resize());
    this.resizer.observe(el);
    if (this.stage) this.resizer.observe(this.stage);
  }
  pick(x, y, e) {   // ce qu'il y a sous le pointeur : son nom, son chiffre, et ce que fait un clic
    let hit = null;
    if (x != null) {
      const { w, h, ox, oy } = this.full, px = (x * this.css[0] - ox) / w, py = (y * this.css[1] - oy) / h;
      this.ray.setFromCamera(new THREE.Vector2(px * 2 - 1, -(py * 2 - 1)), this.camera);
      hit = this.model.pick ? this.model.pick(this.ray) : null;
      // l'objet tout entier se vise quand il n'a pas de parties nommées (ou entre elles)
      if (!hit && this.data.act && this.ray.intersectObject(this.model.root, true).some((h) => h.object.isMesh && h.object.visible)) {
        hit = { id: "all", text: this.data.act.label || "", key: null };
      }
    }
    const id = hit ? hit.id : null;
    if (id !== this.hover) {
      this.hover = id;
      this.model.setHover?.(id);
      this.dirty = true;
    }
    const act = this.data.act;
    const own = act?.type === "open" ? !!this.data.links?.[hit?.key] : hit?.key != null;   // la pièce visée a sa propre action
    let hint = hit && act ? (own || !act.keyed ? act.hint : act.hintAll) : "";
    if (e && e.pointerType !== "mouse") hint = hint.replace(/^Cliquer/, "Toucher encore");   // au doigt : deux touchers
    this.tip.replaceChildren();
    if (hit?.text) this.tip.append(Object.assign(document.createElement("b"), { textContent: hit.text }));
    if (hint) this.tip.append(Object.assign(document.createElement("small"), { textContent: hint }));
    this.tip.classList.toggle("is-on", !!(hit && (hit.text || hint)));
    this.el.classList.toggle("is-pointing", !!(hit && act));
    if (hit && e) {
      const box = this.el.getBoundingClientRect();
      this.tip.style.left = `${e.clientX - box.left}px`;
      this.tip.style.top = `${e.clientY - box.top}px`;
    }
    return hit;
  }
  activate(hit) {   // le clic : l'objet rebondit, et la page fait ce que l'objet annonce
    if (!reduced()) { this.bump = 1; this.model.poke?.(hit.id); }   // la réaction propre à l'objet (la cloche sonne)
    this.dirty = true;
    const url = hit.key != null && this.data.links?.[hit.key];   // une voisine de la ville d'une fiche : sa page
    if (url) { location.href = url; return; }
    if (this.data.act) perform(this.data.act, hit.key, this.el);
  }
  step(dt, pointer, story) {   // avance d'une image ; vrai s'il faut redessiner
    let busy = this.dirty;
    this.dirty = false;
    if (this.t < 99) {
      this.t += dt;
      busy = true;
      if (this.t > (this.model.intro || 2.4)) this.t = 99;
    }
    story ??= this.data.pose ? { kinds: [this.data.pose], chapter: 0 } : null;   // une pose fixe, donnée par la page (fiche)
    // le récit de l'accueil choisit la pose de la caméra (maquette du CAC 40)
    if (story && this.model.pose) {
      const pose = this.model.pose(story.kinds[story.chapter] || "overview", story.picked);
      this.goal.pos.set(...pose.pos).applyEuler(this.pivot.rotation);   // la pose suit l'objet s'il a tourné
      this.goal.look.set(...pose.look).applyEuler(this.pivot.rotation);
      if (!this.placed) { this.placed = true; this.cam.pos.copy(this.goal.pos); this.cam.look.copy(this.goal.look); }   // déjà en place
    }
    const follow = 1 - Math.exp(-dt * 3);
    const gap = this.cam.pos.distanceTo(this.goal.pos) + this.cam.look.distanceTo(this.goal.look);
    if (gap > 0.002) { this.cam.pos.lerp(this.goal.pos, follow); this.cam.look.lerp(this.goal.look, follow); busy = true; }
    // la rotation : le geste, puis son élan qui s'éteint
    if (Math.abs(this.spin) > 0.001 && !reduced()) { this.yawGoal += this.spin * dt; this.spin *= Math.exp(-dt * 3); busy = true; }
    // l'objet se tourne un peu vers le pointeur (souris seulement)
    let tx = 0, ty = 0;
    if (pointer && !reduced() && !this.model.fixed) {   // une maquette « fixe » ne suit pas la souris
      const box = this.el.getBoundingClientRect();
      tx = Math.max(-1, Math.min(1, (pointer.x - (box.left + box.width / 2)) / window.innerWidth * 2)) * 0.16;
      ty = Math.max(-1, Math.min(1, (pointer.y - (box.top + box.height / 2)) / window.innerHeight * 2)) * 0.05;
    }
    const k = 1 - Math.exp(-dt * 4);
    const dy = (this.yawGoal + tx) - this.yaw, dx = ty - this.tiltX;
    if (Math.abs(dy) > 0.0005 || Math.abs(dx) > 0.0005) { this.yaw += dy * k; this.tiltX += dx * k; busy = true; }
    if (this.model.update && this.model.update(this.t, dt)) busy = true;
    if (this.bump > 0.001) { this.bump *= Math.exp(-dt * 7); busy = true; } else this.bump = 0;
    if (!busy) return false;
    this.pivot.rotation.set(this.tiltX, this.yaw, 0);
    this.pivot.scale.setScalar(1 + Math.sin(this.bump * Math.PI) * 0.035);
    const back = this.reach;
    this.camera.position.copy(this.cam.look).addScaledVector(this.cam.pos.clone().sub(this.cam.look), back);
    this.camera.lookAt(this.cam.look);
    this.camera.updateMatrixWorld();
    this.placeLabels();
    if (this.stage) {   // où l'objet touche le sol : la page y pose sa flaque de lumière (theme.py)
      const p = new THREE.Vector3(0, 0, 0).project(this.camera);
      this.stage.style.setProperty("--fv-px", `${((p.x + 1) * 50).toFixed(1)}%`);
      this.stage.style.setProperty("--fv-py", `${((1 - p.y) * 50).toFixed(1)}%`);
    }
    return true;
  }
  placeLabels() {   // les étiquettes sont du texte de la page, posé au-dessus du point 3D qu'elles nomment
    const wanted = this.model.labels ? this.model.labels() : [];
    const seen = new Set(), reach = this.el.closest(".fv-film") ? 48 : 30;   // la hauteur d'une étiquette (et de son trait, à l'accueil)
    for (const item of wanted) {
      let node = this.labels.get(item.id);
      if (!node) {
        node = document.createElement("span");
        node.className = "fv-obj-label";
        node.setAttribute("aria-hidden", "true");
        this.el.appendChild(node);
        this.labels.set(item.id, node);
      }
      seen.add(item.id);
      if (node.textContent !== item.text) node.textContent = item.text;
      node.dataset.tone = item.tone || "";
      const p = this.model.root.localToWorld(item.pos.clone());
      p.project(this.camera);
      const x = (p.x + 1) / 2 * this.full.w + this.full.ox, y = (1 - p.y) / 2 * this.full.h + this.full.oy;
      node.style.left = `${x}px`;
      node.style.top = `${Math.max(y, reach)}px`;   // le sommet frôle le bord : l'étiquette reste dans la vitrine
      // une étiquette dont le point sort de la vitrine s'efface : elle ne doit jamais couvrir le texte voisin
      const inside = x > 40 && x < this.css[0] - 40 && y > 0 && y < this.css[1];
      node.style.opacity = inside ? (item.opacity ?? 1).toFixed(3) : "0";
    }
    for (const [id, node] of this.labels) if (!seen.has(id)) { node.remove(); this.labels.delete(id); }
  }
  dispose() {
    this.disposed = true;
    recent.set(this.kind, performance.now());
    this.resizer.disconnect();
    clearTimeout(this.forget);
    this.el.removeEventListener("pointermove", this.onMove);
    this.el.removeEventListener("pointerdown", this.onDown);
    this.el.removeEventListener("pointerup", this.onUp);
    this.el.removeEventListener("pointercancel", this.onUp);
    this.el.removeEventListener("pointerleave", this.onLeave);
    for (const node of this.labels.values()) node.remove();
    this.clearScene();
    this.lens.dispose();
    this.canvas.remove();   // son contexte est rendu (perdu pour de bon) : une prochaine vitrine prendra une toile neuve
  }
}

// --- Ce que fait un clic sur une maquette (l'action est donnée par la page : scene3d.OBJECTS) -----------------------
//   search  écrire le nom visé dans un champ de recherche de la page, puis aller aux résultats (la ville : ses dépêches)
//   reveal  aller à l'élément de la page qui porte le nom visé, et le faire briller (une tuile, une ligne de tableau)
//   ask     poser à l'assistant la question portée par la fiche visée
//   next    aller au contenu qui suit l'en-tête (le formulaire, le tableau…)
function perform(act, key, el) {
  // la page défile dans stMain, pas dans window : scrollIntoView en douceur y reste parfois sans effet
  // et un défilement en cours s'arrête si la page bouge (Streamlit redessine) : on vérifie, puis on termine
  const show = (node, block = "center", tries = 2) => {
    const main = node.closest('[data-testid="stMain"]');
    if (!main) { node.scrollIntoView({ block }); return; }
    const goal = () => {
      const r = node.getBoundingClientRect(), m = main.getBoundingClientRect();
      const gap = block === "center" ? Math.max(90, (m.height - r.height) / 2) : 90;   // sous la barre de Streamlit
      return Math.min(main.scrollHeight - main.clientHeight, Math.max(0, main.scrollTop + r.top - m.top - gap));
    };
    // le tournage de la bande-annonce (tools/footage.py) mène lui-même le défilement, image par image
    if (window.__fvObjs?.scroller) { window.__fvObjs.scroller(main, goal()); return; }
    const smooth = tries > 0 && !reduced();
    main.scrollTo({ top: goal(), behavior: smooth ? "smooth" : "auto" });
    if (smooth) setTimeout(() => { if (node.isConnected && Math.abs(goal() - main.scrollTop) > 40) show(node, block, tries - 1); }, 1200);
  };
  const flash = (node) => {
    node.classList.remove("fv-flash");
    void node.offsetWidth;   // relance l'animation si l'élément brillait déjà
    node.classList.add("fv-flash");
    setTimeout(() => node.classList.remove("fv-flash"), 2000);
  };
  const next = () => {   // le premier bloc de la page après celui de la maquette
    let block = el.closest('[data-testid="stElementContainer"]');
    while (block && !block.nextElementSibling) block = block.parentElement?.closest('[data-testid="stElementContainer"], [data-testid="stVerticalBlock"]');
    let target = block?.nextElementSibling;
    while (target && target.offsetHeight < 8) target = target.nextElementSibling;   // les blocs invisibles (le moteur 3D)
    if (target) show(target, "start");
  };
  const type = (field, value, Proto) => {   // comme au clavier : React voit la saisie, puis la touche Entrée
    Object.getOwnPropertyDescriptor(Proto.prototype, "value").set.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    field.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", keyCode: 13, bubbles: true }));
  };
  if (act.type === "film") {   // le film du jour : l'immeuble cliqué devient la scène (motion.js, installFilm)
    if (key) el.dispatchEvent(new CustomEvent("fv-film-pick", { bubbles: true, detail: key }));
    return;
  }
  if (act.type === "search" && key) {
    const field = [...document.querySelectorAll('[data-testid="stTextInput"] input')]
      .find((input) => (input.placeholder || "").startsWith(act.input || ""));
    if (field) {
      type(field, key, HTMLInputElement);
      // le temps que Streamlit redessine le fil filtré ; show() rattrape un redessin plus lent
      setTimeout(() => { const target = document.querySelector(act.then || "#fv-fil"); if (target) show(target, "start"); }, 1000);
      return;
    }
  }
  if (act.type === "reveal" && key) {
    const nodes = [...document.querySelectorAll(act.in)].filter((node) => node.textContent.includes(key));
    const node = nodes.sort((a, b) => a.textContent.length - b.textContent.length)[0];   // le plus précis
    if (node) { show(node); flash(node); return; }
  }
  if (act.type === "ask") {
    const box = document.querySelector('[data-testid="stChatInputTextArea"]');
    if (box && key) { type(box, key, HTMLTextAreaElement); return; }
    if (box) { show(box); box.focus({ preventScroll: true }); return; }
  }
  next();
}

// --- Le chef d'orchestre ------------------------------------------------------------------------------------------
export function installVitrines() {
  if (window.__fvObjs) return;
  window.__fvObjs = { list: [] };
  const state = { dark: darkMode(), page: pageColor().getHexString() };
  document.documentElement.classList.add("fv-obj-on");   // les illustrations de secours s'effacent
  const live = new Map();
  window.__fvObjs.live = live;
  // visible ou non : mesuré à chaque image (un emplacement dans une scène collée au défilement trompe l'observateur
  // d'intersection du navigateur) ; une vitrine qui réapparaît est redessinée
  const seen = { observe() {}, unobserve() {} };
  const inView = (v) => {
    const r = v.el.getBoundingClientRect();
    const now = r.width > 0 && r.bottom > -160 && r.top < window.innerHeight + 160;
    if (now && !v.visible) v.dirty = true;
    v.visible = now;
    // la surface réellement à l'écran : la maquette la plus visible est la seule à s'animer sur téléphone
    v.area = now ? Math.max(0, Math.min(r.bottom, window.innerHeight) - Math.max(r.top, 0)) * r.width : 0;
    return now;
  };
  const scan = () => {
    const dark = darkMode(), page = pageColor().getHexString();
    if (dark !== state.dark || page !== state.page) {   // le thème a changé : les objets changent de matière
      Object.assign(state, { dark, page });
      for (const v of live.values()) if (!v.dead) v.retheme(dark);
    }
    for (const el of document.querySelectorAll(".fv-obj[data-obj]")) {
      if (Number(el.dataset.fvLost || 0) > 3) continue;   // perdue trop souvent : elle reste cachée
      // une maquette cachée par la page (en-tête sur téléphone, étape 45) : aucun contexte WebGL, aucun rendu
      if (!el.getClientRects().length) { const gone = live.get(el); if (gone) { gone.dispose(); live.delete(el); } continue; }
      const sig = `${el.dataset.obj}|${el.dataset.objData || ""}`;
      const old = live.get(el);
      if (old && old.sig === sig) continue;
      if (old) old.dispose();
      try {
        live.set(el, new Vitrine(el, state.dark, sig));
        seen.observe(el);
        el.classList.remove("is-fallback");
      } catch (error) {   // pas de contexte WebGL de plus : l'illustration de secours reste
        el.classList.add("is-fallback");
        console.warn("FinVeille : maquette impossible", el.dataset.obj, error);
      }
    }
    for (const [el, v] of live) if (!el.isConnected) { v.dispose(); live.delete(el); seen.unobserve(el); }
  };
  document.addEventListener("fv-obj-lost", (e) => {
    const el = e.target, v = live.get(el);
    if (v) { v.dispose(); live.delete(el); seen.unobserve(el); }
    el.dataset.fvLost = String(Number(el.dataset.fvLost || 0) + 1);
    if (Number(el.dataset.fvLost) > 3) { el.classList.add("is-fallback"); return; }
    setTimeout(rescan, 400);   // on laisse le navigateur souffler, puis la maquette revient sur une toile neuve
  });
  let queued = false;
  const rescan = () => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; scan(); }); } };
  new MutationObserver(rescan).observe(document.body, { childList: true, subtree: true });
  // Streamlit change de thème en changeant la classe de .stApp, sans ajouter d'élément : sans cette veille, les
  // maquettes gardaient les couleurs de l'ancien thème (immeubles sombres sur une page claire)
  const app = document.querySelector(".stApp");
  if (app) new MutationObserver(rescan).observe(app, { attributes: true, attributeFilter: ["class"] });
  scan();

  let pointer = null;
  if (finePointer()) window.addEventListener("pointermove", (e) => { pointer = { x: e.clientX, y: e.clientY }; }, { passive: true });
  let last = performance.now();
  const frame = (now) => {
    requestAnimationFrame(frame);
    const phone = isPhone();
    if (phone && now - last < 30) return;   // téléphone : 30 images par seconde au plus (dt s'accumule)
    const dt = Math.min(0.1, Math.max(0, (now - last) / 1000));
    last = now;
    if (!document.hidden && !window.__fvObjs.manual) {
      const story = window.__fvStory?.el ? window.__fvStory : null;
      const shown = [];
      for (const v of live.values()) if (!v.dead && inView(v)) shown.push(v);   // contexte perdu : rien à dessiner
      // téléphone : la maquette la plus visible joue son montage et ses mouvements ; les autres sautent le montage
      // (elles s'affichent finies) et ne se redessinent que si quelque chose change (toucher, taille, retour à l'écran)
      const lead = phone ? shown.reduce((a, b) => (b.area > (a?.area ?? -1) ? b : a), null) : null;
      for (const v of shown) {
        if (phone && v !== lead) {
          if (v.t < 99) { v.t = 99; v.dirty = true; }
          if (!v.dirty && !v.moving && !v.model.stale?.()) continue;   // stale : une image vient d'arriver
        }
        v.moving = v.step(dt, pointer, v.el.closest(".fv-story") ? story : v.el.closest(".fv-film") ? window.__fvFilm : null);
        if (v.moving) v.lens.draw();
      }
    }
  };
  requestAnimationFrame(frame);
  // pour le tournage de la bande-annonce (tools/footage.py) : avancer le temps image par image
  window.__fvObjs.tick = (ms) => {
    window.__fvObjs.manual = true;
    const story = window.__fvStory?.el ? window.__fvStory : null;
    for (const v of live.values()) {
      if (!inView(v)) continue;
      v.dirty = true;
      if (v.step(ms / 1000, pointer, v.el.closest(".fv-story") ? story : v.el.closest(".fv-film") ? window.__fvFilm : null)) v.lens.draw();
    }
  };
}
