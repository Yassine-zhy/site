// FinVeille — les objets des en-têtes (étapes 67 et 69) : des photos rendues dans Blender (tools/blender/photo.py).
//
// L'affiche est dans la page dès le départ (scene3d.photo) : l'objet est là tout de suite, sans rien calculer. Ensuite,
// sur un écran avec souris, les autres angles se chargent en arrière-plan, et l'objet se tourne vers le pointeur ; au
// doigt, ils se chargent au premier geste. morph.js dessine les positions entre deux photos : le mouvement est continu.
// Sans carte graphique, l'affiche reste, immobile.
//
// Les points cliquables (une place du globe, un livre du glossaire) sont de vrais boutons, posés à l'endroit donné par
// spots.json pour chaque angle : le clavier et les lecteurs d'écran les trouvent aussi.

import { perform } from "./act.js";
import { Morph } from "./morph.js";

const media = (query) => window.matchMedia(query).matches;
const calm = () => media("(prefers-reduced-motion: reduce)");
const mouse = () => media("(hover: hover) and (pointer: fine)");
const thrifty = () => !!navigator.connection?.saveData || /2g/.test(navigator.connection?.effectiveType || "");
const idle = (run) => (window.requestIdleCallback ? requestIdleCallback(run, { timeout: 2500 }) : setTimeout(run, 600));
const VERSION = new URL(import.meta.url).search;
const between = (low, value, high) => Math.max(low, Math.min(high, value));
const NEAR = 18, FAR = 40;   // le globe : les photos chargées autour de l'angle, et celles que l'on oublie
const lately = new Map();    // l'angle des objets que Streamlit vient de redessiner : ils reprennent d'où ils étaient

class Photo {
  constructor(el) {
    this.el = el;
    this.base = el.dataset.photo;
    try { this.data = JSON.parse(el.dataset.objData || "{}"); } catch { this.data = {}; }
    this.poster = el.querySelector("img.fv-photo-img");
    this.spots = [];
    this.speed = 0;
    this.home = null;
    this.visible = true;
    this.stop = new AbortController();
    const on = (target, type, run, more = {}) => target.addEventListener(type, run, { signal: this.stop.signal, ...more });
    on(el, "pointerdown", (e) => this.press(e));
    on(el, "pointermove", (e) => this.drag(e));
    on(el, "pointerup", (e) => this.release(e));
    on(el, "pointercancel", () => { this.from = null; });
    this.sizes = new ResizeObserver(() => this.fit());
    this.views = new IntersectionObserver(([entry]) => { this.visible = entry.isIntersecting; });
    this.title();
    this.start();
  }
  title() { this.el.title = (this.data.act && !this.keyed() && this.data.act.hint?.replace(/^Cliquer : /, "")) || ""; }
  keyed() { return (this.data.markers || this.data.terms || []).length > 0; }
  async start() {
    try {
      const answer = await fetch(`${this.base}/spots.json${VERSION}`, { signal: this.stop.signal });
      this.info = await answer.json();
    } catch { return; }   // sans ce fichier, l'affiche reste, immobile
    this.middle = this.angle = this.goal = this.info.loop ? 0 : (this.info.frames - 1) / 2;
    this.reach = this.info.loop ? this.info.frames * 0.1 : this.middle;   // le globe : un dixième de tour de chaque côté
    this.place();
    this.sizes.observe(this.el);
    this.views.observe(this.el);
    if (this.info.ready && this.info.move && mouse() && !calm() && !thrifty()) idle(() => this.load());
  }
  refresh(data) {   // de nouveaux cours : les étiquettes changent, l'objet ne bouge pas
    try { this.data = JSON.parse(data || "{}"); } catch { return; }
    for (const { b } of this.spots) b.remove();
    this.spots = [];
    this.title();
    if (this.info) this.place();
  }
  // --- Les photos : d'abord une sur quatre (l'objet peut déjà tourner), puis celles d'entre deux, de plus en plus fines
  load() {
    this.loading ??= (async () => {
      const canvas = Object.assign(document.createElement("canvas"), { className: "fv-photo-canvas" });
      canvas.setAttribute("aria-hidden", "true");
      canvas.addEventListener("webglcontextlost", () => this.still(), { signal: this.stop.signal });
      this.morph = new Morph(canvas, this.info);
      this.canvas = canvas;
      this.busy = new Set();
      const paths = await this.bitmap("motion", { premultiplyAlpha: "none", colorSpaceConversion: "none" });
      this.morph.paths(paths);
      paths.close();
      await this.feed();
    })().catch(() => this.still());
    return this.loading;
  }
  async bitmap(name, how) {
    const answer = await fetch(`${this.base}/${name}.webp${VERSION}`, { signal: this.stop.signal, priority: "low" });
    if (!answer.ok) throw new Error(name);
    return createImageBitmap(await answer.blob(), how);
  }
  missing() {
    const n = this.info.frames, here = Math.round(this.angle), wanted = [];
    for (let k = this.info.loop ? here - NEAR : 0; k <= (this.info.loop ? here + NEAR : n - 1); k++) {
      const own = this.wrap(k);
      if (!this.morph.photos.has(own) && !this.busy.has(own)) wanted.push([own % 4 === 2 ? 1 : own % 4 ? 2 : 0, Math.abs(k - here), own]);
    }
    return wanted.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  }
  async feed() {
    if (this.feeding) return;
    this.feeding = true;
    const one = async () => {
      for (let next = this.missing()[0]; next && this.morph; next = this.missing()[0]) {
        const [fine, , k] = next;
        if (fine && !this.turns) this.ready();
        this.busy.add(k);
        try {
          const shot = await this.bitmap(String(k).padStart(2, "0"));
          this.morph?.add(k, shot);
          shot.close();
        } finally { this.busy.delete(k); }
      }
    };
    try { await Promise.all([one(), one(), one()]); } finally { this.feeding = false; }
    if (this.morph) this.ready();
  }
  ready() {
    if (this.turns || !this.morph || !this.around(this.angle)) return;
    this.poster.after(this.canvas);
    this.fit();
    this.turns = true;
    this.poster.style.visibility = "hidden";
    this.el.classList.add("can-turn");
    const before = lately.get(this.base);
    lately.delete(this.base);
    if (before && performance.now() - before.when < 8000) this.aim(before.angle);
    else if (!calm() && !this.from) this.greet();
  }
  still() {   // plus de carte graphique, ou réseau coupé : l'affiche revient
    this.turns = false;
    this.morph = null;
    this.canvas?.remove();
    this.poster.style.visibility = "";
    this.el.classList.remove("can-turn");
  }
  // --- Le mouvement : un ressort sans rebond, réglé en secondes (le même sur un écran à 60 ou à 144 images par seconde)
  greet() {   // un petit tour à l'arrivée : l'objet montre qu'il est en volume, une seule fois
    this.greeting = performance.now();
    this.run();
  }
  aim(goal, pull = 7) {
    this.goal = this.info.loop ? goal : between(0, goal, this.info.frames - 1);
    this.pull = pull;
    this.run();
  }
  run() {
    if (this.running || !this.turns) return;
    this.running = true;
    this.clock = performance.now();
    requestAnimationFrame((now) => this.step(now));
  }
  step(now) {
    if (this.stop.signal.aborted || !this.turns) { this.running = false; return; }
    const dt = between(0.001, (now - this.clock) / 1000, 0.05);
    this.clock = now;
    if (this.greeting) {
      const k = Math.min(1, (now - this.greeting) / 2600);
      this.goal = this.middle + this.reach * 0.8 * Math.sin(k * Math.PI * 2) * Math.sin(k * Math.PI);   // part et finit sans à-coup
      this.pull = 12;
      if (k === 1) { this.greeting = 0; if (this.x != null) this.look(this.x); }
    }
    const gap = this.angle - this.goal, slow = Math.exp(-this.pull * dt), push = (this.speed + this.pull * gap) * dt;
    this.angle = this.goal + (gap + push) * slow;
    this.speed = (this.speed - this.pull * push) * slow;
    const there = !this.greeting && Math.abs(this.angle - this.goal) < 0.004 && Math.abs(this.speed) < 0.02;
    if (there) { this.angle = this.goal; this.speed = 0; }
    this.draw();
    if (this.info.loop && this.missing().length) this.feed().catch(() => {});
    if (there) this.running = false; else requestAnimationFrame((next) => this.step(next));
  }
  // --- Le geste : la souris oriente l'objet de loin, un glissé le fait tourner
  offset(x) {
    const box = this.el.getBoundingClientRect();
    return this.reach * 0.9 * between(-1, (x - (box.left + box.width / 2)) / (window.innerWidth / 2), 1);
  }
  look(x) {
    this.x = x;
    if (!this.turns || this.greeting || this.from || !this.visible) return;
    this.home ??= this.middle;
    if (!this.info.loop) this.home += (this.middle - this.home) * 0.03;   // après un glissé, l'objet revient de face peu à peu
    this.aim(this.home + this.offset(x));
  }
  press(e) {
    if (e.button !== 0 || e.target.closest(".fv-spot")) return;
    this.from = { x: e.clientX, y: e.clientY, angle: this.angle ?? 0, moved: false };
    if (this.info?.ready && this.info.move && !calm()) this.load();
  }
  drag(e) {
    if (!this.from) return;
    const dx = e.clientX - this.from.x;
    if (Math.abs(dx) > 6 && !this.from.moved) {
      Object.assign(this.from, { moved: true, x: e.clientX, angle: this.angle ?? 0 });   // l'objet part de là où il est
      this.greeting = 0;
      this.el.setPointerCapture?.(e.pointerId);
      return;
    }
    if (this.from.moved && this.turns) this.aim(this.from.angle + (dx / this.el.clientWidth) * this.info.frames * (this.info.loop ? 0.45 : 1.2), 24);
  }
  release(e) {
    const from = this.from;
    this.from = null;
    if (!from) return;
    if (from.moved && this.turns) {   // l'élan : il continue un peu, puis la souris l'oriente à partir de là
      this.aim(this.goal + between(-0.12 * this.info.frames, this.speed * 0.1, 0.12 * this.info.frames), 6);
      this.home = this.goal - this.offset(e.clientX);
      this.x = e.clientX;
    } else if (!from.moved && !e.target.closest(".fv-spot") && this.data.act) perform(this.data.act, this.data.act.key ?? null, this.el);
  }
  // --- Le dessin : une toile de la taille exacte de l'affiche, posée dessus
  fit() {   // la place de l'image dans son cadre (object-fit: contain, posée en bas)
    const [w, h] = this.info.size, width = this.el.clientWidth, height = this.el.clientHeight, scale = Math.min(width / w, height / h);
    this.at = { x: (width - w * scale) / 2, y: height - h * scale, w: w * scale, h: h * scale };
    if (this.canvas?.isConnected && this.at.w) {
      const sharp = Math.min(Math.min(2, window.devicePixelRatio || 1) * this.at.w, 1200) / this.at.w;
      Object.assign(this.canvas, { width: Math.round(this.at.w * sharp), height: Math.round(this.at.h * sharp) });
      Object.assign(this.canvas.style, { left: `${this.at.x}px`, top: `${this.at.y}px`, width: `${this.at.w}px`, height: `${this.at.h}px` });
      this.draw();
    } else this.pin();
  }
  wrap(k) { const n = this.info.frames; return this.info.loop ? ((k % n) + n) % n : k; }
  around(angle) {   // les photos les plus proches, de chaque côté de l'angle
    const has = (k) => this.morph.photos.has(this.wrap(k));
    let low = Math.floor(angle), high = Math.ceil(angle);
    while (!has(low) && angle - low < 9) low--;
    while (!has(high) && high - angle < 9) high++;
    if (!has(low)) low = high;
    if (!has(high)) high = low;
    return has(low) ? [low, high] : null;
  }
  draw() {
    this.pin();
    if (!this.morph) return;
    const pair = this.around(this.angle);
    if (!pair) return;
    const [low, high] = pair;
    this.morph.draw(this.wrap(low), this.wrap(high), this.angle - low, high - this.angle);
    if (!this.info.loop || this.morph.photos.size <= FAR * 2) return;
    const n = this.info.frames, here = this.wrap(this.angle);
    for (const k of this.morph.photos.keys()) if (Math.min(Math.abs(k - here), n - Math.abs(k - here)) > FAR) this.morph.drop(k);
  }
  // --- Les points cliquables
  place() {
    const marks = this.data.markers?.map((m) => ({ id: m.symbol, key: m.name, text: m.name, change: m.c }))
      ?? this.data.terms?.map((term) => ({ id: term, key: term, hidden: true })) ?? [];
    for (const mark of marks) {
      const track = this.info.spots[mark.id];
      if (!track) continue;
      const b = Object.assign(document.createElement("button"), { type: "button", className: "fv-spot is-away" });
      b.dataset.id = mark.id;
      b.dataset.tone = mark.change > 0 ? "up" : mark.change < 0 ? "down" : "";
      if (mark.hidden) b.classList.add("is-zone");
      const change = mark.change == null ? "" : `${mark.change > 0 ? "+" : mark.change < 0 ? "−" : ""}${Math.abs(mark.change).toFixed(2).replace(".", ",")} %`;
      b.innerHTML = mark.hidden ? "" : "<i></i><span><b></b> <em></em></span>";
      if (!mark.hidden) { b.querySelector("b").textContent = mark.text; b.querySelector("em").textContent = change; }
      b.setAttribute("aria-label", `${mark.key}${change ? `, ${change}` : ""} : ${(this.data.act?.hint || "").replace(/^Cliquer : /, "")}`);
      if (mark.hidden) b.title = `Chercher « ${mark.key} »`;
      b.addEventListener("click", (e) => { e.stopPropagation(); perform(this.data.act, mark.key, this.el); }, { signal: this.stop.signal });
      this.el.appendChild(b);
      this.spots.push({ b, track });
    }
    this.placed = null;
    this.pin();
  }
  pin() {
    if (!this.spots.length || !this.at?.w) return;
    const at = this.at, low = this.wrap(Math.floor(this.angle)), high = this.wrap(Math.ceil(this.angle)), t = this.angle - Math.floor(this.angle);
    const k = t < 0.5 ? low : high;
    for (const { b, track } of this.spots) {
      const [x, y] = [0, 1].map((i) => track[low][i] * (1 - t) + track[high][i] * t), seen = track[k][2];
      b.style.transform = `translate(${(at.x + x * at.w).toFixed(2)}px, ${(at.y + y * at.h).toFixed(2)}px)`;
      b.classList.toggle("is-away", !seen);
      b.tabIndex = seen ? 0 : -1;
    }
    const sign = `${k} ${Math.round(at.w)}`;
    if (sign !== this.placed) { this.placed = sign; this.label(at, k); }
  }
  // Chaque étiquette se pose là où elle ne couvre ni une autre étiquette ni un autre point ; sans place libre, le point
  // reste seul et son étiquette attend le survol
  label(at, k) {
    const seen = this.spots.filter(({ b, track }) => track[k][2] && !b.classList.contains("is-zone"));
    const dots = seen.map(({ track }) => ({ x: at.x + track[k][0] * at.w, y: at.y + track[k][1] * at.h }));
    const taken = dots.map(({ x, y }) => [x - 9, y - 9, x + 9, y + 9]);
    const hits = (r) => taken.some((t) => r[0] < t[2] && r[2] > t[0] && r[1] < t[3] && r[3] > t[1]);
    seen.forEach((spot, i) => {
      const tag = spot.b.querySelector("span");
      spot.size ??= [tag.offsetWidth, tag.offsetHeight];
      const [w, h] = spot.size, { x, y } = dots[i];
      const right = 13, left = -13 - w, mid = -h / 2;
      const places = [[right, mid], [left, mid], [right, mid - h * 0.75], [left, mid - h * 0.75], [right, mid + h * 0.75], [left, mid + h * 0.75],
        [-w / 2, -h - 13], [-w / 2, 13]];
      const order = spot.place == null ? places.keys() : [spot.place, ...places.keys()];   // la place d'avant d'abord : rien ne saute
      let found = -1;
      for (const n of order) {
        const [dx, dy] = places[n];
        if (!hits([x + dx - 3, y + dy - 3, x + dx + w + 3, y + dy + h + 3])) { found = n; break; }
      }
      spot.b.classList.toggle("is-quiet", found < 0);
      const [dx, dy] = places[Math.max(found, 0)];
      tag.style.transform = `translate(${dx.toFixed(1)}px, ${dy.toFixed(1)}px)`;
      if (found < 0) return;
      spot.place = found;
      taken.push([x + dx, y + dy, x + dx + w, y + dy + h]);
    });
  }
  close() {
    this.stop.abort();
    this.sizes.disconnect();
    this.views.disconnect();
    if (this.turns) lately.set(this.base, { angle: this.angle, when: performance.now() });
    for (const { b } of this.spots) b.remove();
    const { morph } = this;
    this.still();
    morph?.close();
  }
}

export function installPhotos() {
  if (window.__fvPhotos) return;
  const live = (window.__fvPhotos = new Map());
  const scan = () => {
    for (const [el, photo] of live) {
      if (!el.isConnected || photo.base !== el.dataset.photo) { photo.close(); live.delete(el); }
      else if (photo.sig !== el.dataset.objData) { photo.sig = el.dataset.objData; photo.refresh(photo.sig); }
    }
    for (const el of document.querySelectorAll(".fv-obj[data-photo]")) {
      if (live.has(el) || !el.getClientRects().length) continue;   // caché sur téléphone : rien à charger
      const photo = new Photo(el);
      photo.sig = el.dataset.objData;
      live.set(el, photo);
    }
  };
  let queued = false;
  const later = () => { if (!queued) { queued = true; requestAnimationFrame(() => { queued = false; scan(); }); } };
  new MutationObserver(later).observe(document.body, { childList: true, subtree: true, attributes: true, attributeFilter: ["data-obj-data", "data-photo"] });
  window.addEventListener("resize", later, { passive: true });
  if (mouse()) window.addEventListener("pointermove", (e) => { for (const photo of live.values()) photo.look(e.clientX); }, { passive: true });
  scan();
}
