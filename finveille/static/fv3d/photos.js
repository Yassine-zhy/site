// FinVeille — les objets des en-têtes (étape 67) : des photos rendues dans Blender (tools/blender/photo.py).
//
// L'affiche est dans la page dès le départ (scene3d.photo) : l'objet est là tout de suite, sans carte graphique et sans
// rien calculer. Ensuite, sur un écran avec souris, les autres angles se chargent en arrière-plan, et l'objet se tourne vers
// le pointeur ; au doigt, ils se chargent au premier geste. Une image ne se dessine que si l'angle change.
//
// Les points cliquables (une place du globe, un livre du glossaire) sont de vrais boutons, posés à l'endroit donné par
// spots.json pour chaque angle : le clavier et les lecteurs d'écran les trouvent aussi.

import { perform } from "./act.js";

const media = (query) => window.matchMedia(query).matches;
const calm = () => media("(prefers-reduced-motion: reduce)");
const mouse = () => media("(hover: hover) and (pointer: fine)");
const thrifty = () => !!navigator.connection?.saveData || /2g/.test(navigator.connection?.effectiveType || "");
const idle = (run) => (window.requestIdleCallback ? requestIdleCallback(run, { timeout: 2500 }) : setTimeout(run, 600));
const VERSION = new URL(import.meta.url).search;

class Photo {
  constructor(el) {
    this.el = el;
    this.base = el.dataset.photo;
    try { this.data = JSON.parse(el.dataset.objData || "{}"); } catch { this.data = {}; }
    this.poster = el.querySelector("img.fv-photo-img");
    this.shots = new Map();   // angle → image décodée
    this.spots = [];
    this.stop = new AbortController();
    const on = (target, type, run, more = {}) => target.addEventListener(type, run, { signal: this.stop.signal, ...more });
    on(el, "pointerdown", (e) => this.press(e));
    on(el, "pointermove", (e) => this.drag(e));
    on(el, "pointerup", (e) => this.release(e));
    on(el, "pointercancel", () => { this.from = null; });
    on(window, "resize", () => this.fit(), { passive: true });
    if (this.data.act && !this.keyed()) el.title = this.data.act.hint?.replace(/^Cliquer : /, "") || "";
    this.start();
  }
  keyed() { return (this.data.markers || this.data.terms || []).length > 0; }
  async start() {
    try {
      const answer = await fetch(`${this.base}/spots.json${VERSION}`, { signal: this.stop.signal });
      this.info = await answer.json();
    } catch { return; }   // sans ce fichier, l'affiche reste, immobile
    this.middle = this.angle = this.goal = this.info.loop ? 0 : (this.info.frames - 1) / 2;
    this.reach = this.info.loop ? this.info.frames * 0.1 : this.middle;   // le globe : un dixième de tour de chaque côté
    this.place();
    if (this.info.ready && mouse() && !calm() && !thrifty()) idle(() => this.load());
  }
  // --- Les angles : du milieu vers les bords, pour que l'objet puisse bouger dès les premières images
  load() {
    this.loading ??= (async () => {
      const n = this.info.frames, away = (k) => (this.info.loop ? Math.min(k, n - k) : Math.abs(k - this.middle));
      const order = [...Array(n).keys()].sort((a, b) => away(a) - away(b));
      const fetchOne = async (k) => {
        const answer = await fetch(`${this.base}/${String(k).padStart(2, "0")}.webp${VERSION}`, { signal: this.stop.signal, priority: "low" });
        if (answer.ok) this.shots.set(k, await createImageBitmap(await answer.blob()));
      };
      for (let i = 0; i < order.length; i += 4) await Promise.all(order.slice(i, i + 4).map(fetchOne));
      this.turns = true;
      this.el.classList.add("can-turn");
      if (!calm() && !this.greeted) this.greet();
    })().catch(() => { /* page fermée ou réseau coupé : l'affiche reste */ });
    return this.loading;
  }
  greet() {   // un petit tour à l'arrivée : l'objet montre qu'il est en volume, une seule fois
    this.greeted = true;
    const begin = performance.now(), reach = this.reach * 0.75;
    const step = (now) => {
      if (this.stop.signal.aborted || this.held) return;
      const k = Math.min(1, (now - begin) / 1900);
      this.angle = this.goal = this.middle + reach * Math.sin(k * Math.PI * 2) * (1 - k);
      this.draw();
      if (k < 1) requestAnimationFrame(step); else this.greeting = false;
    };
    this.greeting = true;
    requestAnimationFrame(step);
  }
  // --- Le geste : la souris oriente l'objet de loin, un glissé le fait tourner
  look(x) {
    if (!this.turns || this.greeting || this.from) return;
    const box = this.el.getBoundingClientRect();
    if (box.bottom < 0 || box.top > window.innerHeight) return;
    const away = (x - (box.left + box.width / 2)) / (window.innerWidth / 2);
    const n = this.info.frames, home = this.info.loop ? Math.round(this.angle / n) * n : this.middle;   // le tour le plus proche
    this.aim(home + this.reach * Math.max(-1, Math.min(1, away)) * 0.9);
  }
  aim(goal) {
    this.goal = this.info.loop ? goal : Math.max(0, Math.min(this.info.frames - 1, goal));
    if (!this.running) { this.running = true; requestAnimationFrame(() => this.glide()); }
  }
  glide() {
    if (this.stop.signal.aborted) return;
    this.angle += (this.goal - this.angle) * 0.14;
    const near = Math.abs(this.goal - this.angle) < 0.05;
    if (near) this.angle = this.goal;
    this.draw();
    this.running = !near;
    if (this.running) requestAnimationFrame(() => this.glide());
  }
  press(e) {
    if (e.button !== 0 || e.target.closest(".fv-spot")) return;
    this.from = { x: e.clientX, y: e.clientY, angle: this.goal ?? 0, moved: false };
    if (this.info?.ready && !calm()) this.load();
  }
  drag(e) {
    if (!this.from) return;
    const dx = e.clientX - this.from.x;
    if (Math.abs(dx) > 6 && !this.from.moved) { this.from.moved = this.held = true; this.greeting = false; this.el.setPointerCapture?.(e.pointerId); }
    if (this.from.moved && this.turns) this.aim(this.from.angle + (dx / this.el.clientWidth) * this.info.frames * (this.info.loop ? 0.6 : 1.4));
  }
  release(e) {
    const from = this.from;
    this.from = null;
    this.held = false;
    if (from && !from.moved && !e.target.closest(".fv-spot") && this.data.act) perform(this.data.act, this.data.act.key ?? null, this.el);
  }
  // --- Le dessin : une toile de la taille exacte de l'affiche, posée dessus
  fit() { this.last = null; if (this.canvas) this.draw(); this.pin(); }
  frame() {   // la place de l'image dans son cadre (object-fit: contain, posée en bas)
    const box = this.poster.getBoundingClientRect(), own = this.el.getBoundingClientRect(), [w, h] = this.info.size;
    const scale = Math.min(box.width / w, box.height / h);
    return { x: box.left - own.left + (box.width - w * scale) / 2, y: box.top - own.top + box.height - h * scale, w: w * scale, h: h * scale };
  }
  wrap(k) { const n = this.info.frames; return this.info.loop ? ((k % n) + n) % n : k; }
  draw() {
    let k = this.wrap(Math.round(this.angle));
    if (!this.shots.has(k)) {
      const known = [...this.shots.keys()];
      if (!known.length) return;
      const at = this.wrap(this.angle);
      k = known.reduce((a, b) => (Math.abs(b - at) < Math.abs(a - at) ? b : a));
    }
    this.pin();
    if (k === this.last) return;
    this.last = k;
    if (!this.canvas) {
      this.canvas = Object.assign(document.createElement("canvas"), { className: "fv-photo-canvas" });
      this.canvas.setAttribute("aria-hidden", "true");
      this.poster.after(this.canvas);
    }
    const at = this.frame(), dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = Math.round(at.w * dpr), h = Math.round(at.h * dpr);
    if (this.canvas.width !== w || this.canvas.height !== h) Object.assign(this.canvas, { width: w, height: h });
    Object.assign(this.canvas.style, { left: `${at.x}px`, top: `${at.y}px`, width: `${at.w}px`, height: `${at.h}px` });
    const pen = this.canvas.getContext("2d");
    pen.imageSmoothingQuality = "high";
    pen.clearRect(0, 0, w, h);
    pen.drawImage(this.shots.get(k), 0, 0, w, h);
    this.poster.style.visibility = "hidden";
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
    this.pin();
  }
  pin() {
    if (!this.spots.length || !this.info) return;
    const at = this.frame();
    if (!at.w) return;
    const k = this.wrap(Math.round(this.angle));
    for (const { b, track } of this.spots) {
      const [x, y, seen] = track[k];
      b.style.transform = `translate(${(at.x + x * at.w).toFixed(1)}px, ${(at.y + y * at.h).toFixed(1)}px)`;
      b.classList.toggle("is-away", !seen);
      b.tabIndex = seen ? 0 : -1;
    }
    this.label(at, k);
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
    for (const shot of this.shots.values()) shot.close?.();
    for (const { b } of this.spots) b.remove();
    this.canvas?.remove();
    this.poster.style.visibility = "";
  }
}

export function installPhotos() {
  if (window.__fvPhotos) return;
  const live = (window.__fvPhotos = new Map());
  const scan = () => {
    for (const [el, photo] of live) if (!el.isConnected || photo.sig !== el.dataset.objData + el.dataset.photo) { photo.close(); live.delete(el); }
    for (const el of document.querySelectorAll(".fv-obj[data-photo]")) {
      if (live.has(el) || !el.getClientRects().length) continue;   // caché sur téléphone : rien à charger
      const photo = new Photo(el);
      photo.sig = el.dataset.objData + el.dataset.photo;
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
