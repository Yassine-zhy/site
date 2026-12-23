// FinVeille — la carte des marchés du Terminal (guide 56) : une carte de chaleur rectangulaire (« treemap »).
//
// Chaque valeur est un rectangle : sa surface suit son poids (la capitalisation compressée, puissance 0,6, calculée par
// Python), sa couleur la variation du jour
// (une échelle divergente rouge, gris, vert). Les rectangles sont placés par l'algorithme « squarified treemap »
// (Bruls, Huijing et van Wijk, 2000), écrit ici en JavaScript pur : des rectangles aussi proches du carré que possible,
// donc lisibles. Des groupes (un secteur, un pays) ont chacun un en-tête et une gouttière plus large.
//
// Python (terminal_panels.market_map_html) n'envoie qu'un conteneur `<div class="fv-mm" data-mm="{…}">` ; ce fichier,
// chargé une fois par un petit composant (views/terminal.py), y dessine les onglets, la carte et la légende. Les
// conteneurs sont surveillés : quand Streamlit remplace celui d'un fragment (chaque minute), la carte se redessine dans
// le nouveau, sur le même onglet, et les couleurs changent en douceur au lieu de clignoter.
//
// Le dessin est du DOM (des div positionnés) : le texte est celui du navigateur, net sur tous les écrans. Le texte d'une
// tuile s'adapte à sa taille et ne déborde jamais : il est mesuré (canvas measureText, la largeur réelle de la police)
// avant d'être posé, puis vérifié une fois posé. Toute tuile affichée porte au moins son libellé court : celles qui sont
// trop petites même pour 9 px sont réunies dans la tuile « +N » de leur groupe.
//
// Le fichier tient aussi à jour les horloges de la barre des places (`.tm-places`) : l'heure et la pastille Ouvert / Fermé.
(() => {
  "use strict";

  // --- L'algorithme : squarified treemap ----------------------------------------------------------------------------
  // Les poids (positifs) à poser dans le rectangle (x, y, w, h) ; rend un rectangle {x, y, w, h} par poids, dans le
  // même ordre. La somme des aires est celle du rectangle ; les rectangles ne se chevauchent pas.
  function squarify(weights, x, y, w, h) {
    const n = weights.length;
    const out = weights.map(() => ({ x, y, w: 0, h: 0 }));
    const total = weights.reduce((sum, v) => sum + (v > 0 ? v : 0), 0);
    if (!n || !(total > 0) || !(w > 0) || !(h > 0)) return out;
    const order = weights.map((_, i) => i).filter((i) => weights[i] > 0).sort((a, b) => weights[b] - weights[a]);
    const areas = order.map((i) => (weights[i] * w * h) / total);
    // le pire rapport d'aspect d'une rangée dont la somme des aires est s, la plus grande aire max, la plus petite min
    const worst = (s, max, min, side) => Math.max((side * side * max) / (s * s), (s * s) / (side * side * min));
    let rx = x, ry = y, rw = w, rh = h, i = 0;
    while (i < order.length) {
      const side = Math.min(rw, rh);
      let sum = areas[i], max = areas[i], min = areas[i], j = i + 1;
      let score = worst(sum, max, min, side);
      while (j < order.length) {   // la rangée s'allonge tant que ses rectangles se rapprochent du carré
        const a = areas[j], s2 = sum + a, mx = Math.max(max, a), mn = Math.min(min, a);
        const next = worst(s2, mx, mn, side);
        if (next > score) break;
        sum = s2; max = mx; min = mn; score = next; j++;
      }
      const last = j >= order.length;
      if (rw >= rh) {   // le côté court est la hauteur : la rangée est une colonne, à gauche
        const cw = last ? rw : sum / rh;
        let cy = ry;
        for (let k = i; k < j; k++) {
          const ch = k === j - 1 ? ry + rh - cy : areas[k] / cw;
          out[order[k]] = { x: rx, y: cy, w: cw, h: ch };
          cy += ch;
        }
        rx += cw; rw -= cw;
      } else {   // sinon une bande, en haut
        const bh = last ? rh : sum / rw;
        let cx = rx;
        for (let k = i; k < j; k++) {
          const cw = k === j - 1 ? rx + rw - cx : areas[k] / bh;
          out[order[k]] = { x: cx, y: ry, w: cw, h: bh };
          cx += cw;
        }
        ry += bh; rh -= bh;
      }
      i = j;
    }
    return out;
  }

  // --- La couleur : une échelle divergente, interpolée en OKLab (sans bande ni teinte sale entre deux couleurs) ----------
  // -borne, -borne/2, 0, +borne/2, +borne : les deux bouts sont assez sombres pour que le texte blanc garde 4,5:1
  const STOPS = ["#c62828", "#8e2424", "#2b2f36", "#1d6b40", "#187f44"];
  const hexRgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const toLinear = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const fromLinear = (v) => 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * Math.pow(v, 1 / 2.4) - 0.055);
  function oklab([r, g, b]) {
    const [lr, lg, lb] = [r, g, b].map(toLinear);
    const l = Math.cbrt(0.4122214708 * lr + 0.5363325363 * lg + 0.0514459929 * lb);
    const m = Math.cbrt(0.2119034982 * lr + 0.6806995451 * lg + 0.1073969566 * lb);
    const s = Math.cbrt(0.0883024619 * lr + 0.2817188376 * lg + 0.6299787005 * lb);
    return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s,
      1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s,
      0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s];
  }
  function srgb([L, a, b]) {
    const l = Math.pow(L + 0.3963377774 * a + 0.2158037573 * b, 3);
    const m = Math.pow(L - 0.1055613458 * a - 0.0638541728 * b, 3);
    const s = Math.pow(L - 0.0894841775 * a - 1.291485548 * b, 3);
    const lin = [4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
      -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s];
    return lin.map((v) => Math.min(255, Math.max(0, Math.round(fromLinear(Math.min(1, Math.max(0, v)))))));
  }
  const LABS = STOPS.map((hex) => oklab(hexRgb(hex)));
  // La couleur [r, g, b] d'une variation `change` (en %), l'échelle allant de -bound à +bound
  function tileColor(change, bound) {
    const t = Math.min(1, Math.max(-1, change / bound));
    const pos = (t + 1) * 2, k = Math.min(3, Math.floor(pos)), f = pos - k;   // quatre segments de la même largeur
    return srgb(LABS[k].map((v, n) => v + (LABS[k + 1][n] - v) * f));
  }
  const luminance = ([r, g, b]) => 0.2126 * toLinear(r) + 0.7152 * toLinear(g) + 0.0722 * toLinear(b);
  // Le texte d'une tuile est toujours blanc à 92 % : l'échelle est assez sombre à ses deux bouts pour garder au moins
  // 4,5:1 de contraste partout (`ratio`, vérifié par les tests).
  const TEXT = "rgba(255,255,255,.92)";
  function textOn(rgb) {
    const bg = luminance(rgb), white = luminance(rgb.map((v) => 255 * 0.92 + v * 0.08));
    return { color: TEXT, ratio: (white + 0.05) / (bg + 0.05) };
  }
  const css = ([r, g, b]) => `rgb(${r},${g},${b})`;

  // --- Les nombres et les noms, à la française ------------------------------------------------------------------------
  const NBSP = " ";
  function percent(value, decimals = 2) {
    const text = Math.abs(value).toFixed(decimals).replace(".", ",");
    return `${value > 0.004 ? "+" : value < -0.004 ? "−" : ""}${text}${NBSP}%`;
  }
  // « MC.PA » → « MC », « NGX:MTNN » → « MTNN », « BTC » reste « BTC »
  const ticker = (item) => String(item.s || item.n).split(":").pop().replace(/\.[A-Z]{1,3}$/, "");
  // Le libellé court d'une tuile moyenne ou petite : celui que Python a calculé (`a`), jamais un code purement
  // numérique (« 005930 », « 7203 ») : à défaut, le nom
  const label = (item) => {
    const short = String(item.a || (item.agg ? item.s : ticker(item)));
    return !item.agg && /^[\d\s.,]+$/.test(short) ? String(item.n) : short;
  };

  // --- Mesurer le texte avant de le poser ---------------------------------------------------------------------------
  // La largeur réelle d'un texte dans la police de la tuile : canvas measureText (la même police que le CSS), gardée en
  // mémoire. Une marge couvre le crénage ; la vérification finale (`verify`) rattrape le reste.
  const FONT = 'Inter, system-ui, -apple-system, "Segoe UI", sans-serif';
  const widths = new Map();
  let context = null;
  function measure(text, size, weight) {
    const key = `${weight}|${size}|${text}`;
    let width = widths.get(key);
    if (width === undefined) {
      if (!context) context = document.createElement("canvas").getContext("2d");
      context.font = `${weight} ${size}px ${FONT}`;
      width = context.measureText(text).width;
      if (widths.size > 6000) widths.clear();
      widths.set(key, width);
    }
    return width;
  }

  // Le texte d'une tuile de w × h px : des lignes {text, size, weight, kind}, ou null si rien n'y tient. Du plus riche au
  // plus sobre, la police descendant jusqu'à 9 px : nom, variation et cours ; nom et variation ; libellé court, variation
  // et cours ; libellé court et variation ; libellé court seul. La tuile « +N » montre toujours « +N ». `margin`
  // élargit la marge de sécurité quand la vérification a trouvé que le texte débordait.
  const FORMS = [
    { keys: ["n", "c", "p"], min: 11 }, { keys: ["n", "c"], min: 11 }, { keys: ["a", "c", "p"], min: 10 },
    { keys: ["a", "c"], min: 9 }, { keys: ["a"], min: 9 },
  ];
  const AGG_FORMS = [{ keys: ["a", "c"], min: 9 }, { keys: ["a"], min: 9 }];
  const KINDS = { n: ["n", 700, 1], a: ["n", 700, 1], c: ["c", 600, 0.92], p: ["p", 500, 0.8] };
  function chooseText(item, w, h, margin) {
    const pad = Math.max(2, Math.min(7, Math.round(Math.min(w, h) * 0.07)));
    const innerW = w - 2 * pad, innerH = h - 2 * pad;
    if (innerW < 9 || innerH < 9) return null;
    const texts = { n: String(item.n), a: label(item), c: percent(item.c), p: item.p };
    const base = Math.min(24, Math.max(11, Math.round(Math.sqrt(w * h) / 6)));
    for (const form of item.agg ? AGG_FORMS : FORMS) {
      if (form.keys.some((key) => !texts[key])) continue;   // pas de cours connu : on passe à la forme suivante
      for (let f = base; f >= form.min; f--) {
        const lines = form.keys.map((key, k) => {
          const [kind, weight, ratio] = KINDS[key];
          const size = Math.max(9, Math.round(f * ratio));
          return { text: texts[key], size, weight, kind: k === 0 ? "n" : kind };
        });
        const gap = Math.round(f * 0.12);
        const height = lines.reduce((sum, line) => sum + Math.ceil(line.size * 1.2), 0) + gap * (lines.length - 1);
        const widest = Math.max(...lines.map((line) => measure(line.text, line.size, line.weight)));
        if (widest * margin + 1 <= innerW && height <= innerH) return { lines, gap, pad };
      }
    }
    return null;
  }

  // Un libellé (en-tête de groupe) qui tient dans `room` px : entier, ou coupé net avec « … » ; null si rien ne tient
  function fitLabel(text, room, size) {
    const wide = (t) => measure(t, size, 600) + t.length * size * 0.04;
    if (wide(text) <= room) return text;
    for (let n = text.length - 1; n >= 3; n--) {
      const cut = `${text.slice(0, n).trimEnd()}…`;
      if (wide(cut) <= room) return cut;
    }
    return null;
  }

  // --- Le calcul de la carte : des groupes, des tuiles, les petites valeurs réunies --------------------------------------
  const GROUP_HEAD = 15;   // l'en-tête d'un groupe, en px
  const MIN_W = 30, MIN_H = 16;   // en dessous, une tuile ne porte pas même 9 px de texte
  const round = (rect) => {   // des bords entiers, partagés entre voisins : aucune ligne floue, aucun trou
    const x0 = Math.round(rect.x), y0 = Math.round(rect.y);
    return { x: x0, y: y0, w: Math.round(rect.x + rect.w) - x0, h: Math.round(rect.y + rect.h) - y0 };
  };
  const inset = (r, d) => ({ x: r.x + d, y: r.y + d, w: Math.max(0, r.w - 2 * d), h: Math.max(0, r.h - 2 * d) });

  // La tuile « +N » : les valeurs trop petites d'un groupe, réunies (poids : leur somme, variation : leur moyenne pondérée)
  function aggregate(members) {
    const weight = members.reduce((sum, item) => sum + item.w, 0);
    const change = members.reduce((sum, item) => sum + item.w * item.c, 0) / weight;
    return { agg: true, n: `+${members.length}`, f: `${members.length} autres valeurs`, s: `+${members.length}`,
      a: `+${members.length}`, g: members[0].g, w: weight, c: change, members };
  }

  // Place les valeurs d'un groupe dans `rect` : celles qui ne portent pas un texte (`fits(item, rect)`, mesuré) sont
  // réunies dans une tuile « +N », jusqu'à ce que plus rien ne déborde. Rend [{item, x, y, w, h, ok}] ; `ok` est faux
  // pour une tuile qui ne tient pas même seule (rien à y afficher : la tuile n'est pas dessinée).
  function layTiles(items, rect, fits) {
    let list = items.slice();
    for (let pass = 0; pass < 24; pass++) {
      const cells = squarify(list.map((item) => item.w), rect.x, rect.y, rect.w, rect.h).map(round);
      const bad = list.filter((item, i) => !fits(item, inset(cells[i], 1)));
      if (!bad.length) break;
      const old = list.find((item) => item.agg);
      const fresh = bad.filter((item) => !item.agg);
      const members = [...(old ? old.members : []), ...fresh];
      const rest = list.filter((item) => !item.agg && !fresh.includes(item));
      if (members.length < 2 || !fresh.length) {   // une seule valeur à réunir, ou la tuile « +N » trop petite : la plus petite des autres s'y ajoute
        if (!rest.length) break;   // plus rien à réunir
        const smallest = rest.reduce((a, b) => (a.w <= b.w ? a : b));
        rest.splice(rest.indexOf(smallest), 1);
        members.push(smallest);
      }
      list = [...rest, aggregate(members)];
    }
    const cells = squarify(list.map((item) => item.w), rect.x, rect.y, rect.w, rect.h).map(round);
    return list.map((item, i) => ({ item, ...cells[i], ok: fits(item, inset(cells[i], 1)) }));
  }

  // Les groupes d'un onglet : leur nom (en capitales à l'écran) et leurs valeurs, les plus lourds d'abord. Python donne
  // à chaque valeur un groupe nommé (secteur, région, pays) : aucun groupe fourre-tout « Autres ».
  function groupsOf(items) {
    const by = new Map();
    for (const item of items) by.set(item.g || "", [...(by.get(item.g || "") || []), item]);
    const sum = (list) => list.reduce((total, item) => total + item.w, 0);
    return [...by].map(([name, list]) => ({ name, items: list })).sort((a, b) => sum(b.items) - sum(a.items));
  }

  // --- La page : l'adresse de l'appli, et le style -------------------------------------------------------------------
  function appBase() {   // la même que dans le chargeur de scene3d.py : fonctionne aussi dans un sous-dossier
    const script = document.querySelector('script[src*="static/js/index"]');
    return script ? script.src.split("static/js/")[0] : `${location.origin}/`;
  }
  const host = typeof window !== "undefined" ? window : globalThis;
  const state = (host.__fvMap = host.__fvMap || { tab: null, colors: new Map() });
  const stored = () => { try { return sessionStorage.getItem("fvmm-tab"); } catch { return null; } };
  const remember = (id) => { state.tab = id; try { sessionStorage.setItem("fvmm-tab", id); } catch { /* ignoré */ } };
  const el = (tag, className, text) => {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  };

  // --- Une carte : son conteneur, ses onglets, sa légende ------------------------------------------------------------
  function attach(root) {
    if (root.__mm) return;
    let data;
    try { data = JSON.parse(root.getAttribute("data-mm") || ""); } catch { data = null; }
    const tabs = (data && data.tabs || []).filter((tab) => tab.items && tab.items.length);
    if (!tabs.length) return;
    root.__mm = true;
    root.textContent = "";
    const choose = (id) => tabs.find((tab) => tab.id === id);
    let tab = choose(state.tab) || choose(stored()) || tabs[0];
    let shown = null;   // l'onglet déjà dessiné (les couleurs ne s'animent que d'une minute à l'autre, pas d'un onglet à l'autre)
    let armed = null;   // sur écran tactile : la tuile dont l'info-bulle est affichée (un second appui l'ouvre)

    const bar = el("div", "mm-tabs");
    bar.setAttribute("role", "group");   // pas « tablist » : le thème du site restyle tous les [role="tab"]
    bar.setAttribute("aria-label", "Marchés");
    const buttons = tabs.map((t) => {
      const b = el("button", "mm-tab", t.name);
      b.type = "button";
      b.addEventListener("click", () => { armed = null; select(t); });
      bar.appendChild(b);
      return b;
    });
    const count = el("span", "mm-count");
    bar.appendChild(count);
    const stage = el("div", "mm-stage");
    const legend = el("div", "mm-legend");
    const tip = el("div", "mm-tip");
    tip.setAttribute("aria-hidden", "true");
    root.append(bar, stage, legend, tip);

    function select(next) {
      tab = next;
      remember(next.id);
      buttons.forEach((b, i) => {
        const on = tabs[i] === tab;
        b.setAttribute("aria-pressed", on ? "true" : "false");
      });
      drawLegend();
      draw();
    }

    function drawLegend() {
      legend.textContent = "";
      legend.appendChild(el("span", "mm-key-title", "Variation du jour"));
      const row = el("span", "mm-key");
      const step = tab.bound / 3;
      for (let k = -3; k <= 3; k++) {
        const value = k * step, rgb = tileColor(value, tab.bound);
        const cell = el("i", "", k === 0 ? "0" : `${k < 0 ? "−" : "+"}${Math.abs(value).toLocaleString("fr-FR")}${NBSP}%`);
        cell.style.background = css(rgb);
        cell.style.color = textOn(rgb).color;
        row.appendChild(cell);
      }
      legend.appendChild(row);
      legend.appendChild(el("span", "mm-key-note", "Surface : capitalisation (compressée)"));
    }

    // Le dessin de la carte : on repart de zéro à chaque changement d'onglet ou de taille (quelques centaines de tuiles)
    function draw() {
      hide();
      const W = Math.floor(stage.clientWidth), H = Math.floor(stage.clientHeight);
      if (W < 40 || H < 40) return;
      const items = tab.items.filter((item) => item.w > 0 && Number.isFinite(item.c));
      count.textContent = `${items.length} valeurs`;
      // une tuile qui ne porte pas même son libellé court à 9 px (ou moins de 30 × 16 px) est réunie à ses voisines
      const fits = (item, rect) => rect.w >= (item.agg ? 22 : MIN_W) && rect.h >= (item.agg ? 14 : MIN_H)
        && chooseText(item, rect.w, rect.h, 1.04) !== null;
      const groups = groupsOf(items);
      const flat = groups.length === 1 && groups[0].name === "";
      const frames = squarify(groups.map((g) => g.items.reduce((sum, item) => sum + item.w, 0)), 0, 0, W, H).map(round);
      const fragment = document.createDocumentFragment();
      const fresh = [];   // les tuiles dont la couleur change : elles partent de l'ancienne
      const sameTab = shown === tab;
      groups.forEach((group, gi) => {
        let box = flat ? frames[gi] : inset(frames[gi], 1);
        let label = null;
        if (!flat && box.w >= 56 && box.h >= 44) label = fitLabel(group.name.toUpperCase(), box.w - 6, 11);
        if (label) {
          const head = el("div", "mm-g", label);
          Object.assign(head.style, { left: `${box.x + 1}px`, top: `${box.y}px`, width: `${box.w - 2}px` });
          head.title = group.name;
          fragment.appendChild(head);
          box = { x: box.x, y: box.y + GROUP_HEAD, w: box.w, h: box.h - GROUP_HEAD };
        }
        for (const cell of layTiles(group.items, box, fits)) {
          const tile = cell.item;
          const rect = inset(cell, 1);
          if (!cell.ok || rect.w < 2 || rect.h < 2) continue;   // rien à écrire dans cette tuile : elle n'est pas dessinée
          fragment.appendChild(tileNode(tile, rect, fresh, sameTab));
        }
      });
      stage.textContent = "";
      stage.appendChild(fragment);
      verify();
      if (fresh.length) {   // l'ancienne couleur est en place : la nouvelle s'y fond en 400 ms (transition CSS)
        void stage.offsetWidth;
        for (const [node, color] of fresh) node.style.backgroundColor = color;
      }
      shown = tab;
    }

    function tileNode(tile, rect, fresh, sameTab) {
      const node = el("div", "mm-t");
      Object.assign(node.style, { left: `${rect.x}px`, top: `${rect.y}px`, width: `${rect.w}px`, height: `${rect.h}px` });
      const rgb = tileColor(tile.c, tab.bound), color = css(rgb), key = `${tab.id}|${tile.s}`;
      const before = state.colors.get(key);
      node.style.backgroundColor = sameTab && before && before !== color ? before : color;
      if (sameTab && before && before !== color) fresh.push([node, color]);
      state.colors.set(key, color);
      node.style.color = textOn(rgb).color;
      node.__tile = tile;
      node.setAttribute("aria-label", `${tile.f || tile.n}, ${percent(tile.c)}`);
      if (tile.agg) {
        node.setAttribute("role", "img");
      } else {
        node.setAttribute("role", "link");
        node.tabIndex = 0;
      }
      node.__w = rect.w; node.__h = rect.h;
      fillText(node, tile, rect, 1.04);
      return node;
    }

    function fillText(node, tile, rect, margin) {
      node.textContent = "";
      // sans forme qui tienne avec cette marge : le libellé court à 9 px, coupé net (jamais une tuile vide)
      const text = chooseText(tile, rect.w, rect.h, margin) || chooseText(tile, rect.w, rect.h, 1)
        || { lines: [{ text: label(tile), size: 9, weight: 700, kind: "n" }], gap: 0, pad: 2 };
      const inner = el("div", "mm-x");
      inner.style.gap = `${text.gap}px`;
      inner.style.padding = `${text.pad}px`;
      for (const line of text.lines) {
        const span = el("span", `mm-${line.kind}`, line.text);
        span.style.fontSize = `${line.size}px`;
        span.style.fontWeight = String(line.weight);
        span.style.lineHeight = `${Math.ceil(line.size * 1.2)}px`;
        inner.appendChild(span);
      }
      node.appendChild(inner);
      return true;
    }

    // Une fois posé, tout texte est comparé à sa tuile ; ce qui déborde passe à une forme plus petite (en dernier recours,
    // le libellé court coupé net : une tuile n'est jamais vide)
    function verify() {
      for (const node of stage.querySelectorAll(".mm-t")) {
        for (let margin = 1.04, tries = 0; tries < 6; margin += 0.1, tries++) {
          const inner = node.firstChild;
          if (!inner) break;
          const room = inner.getBoundingClientRect(), box = node.getBoundingClientRect();
          const pad = parseFloat(inner.style.padding) * 2, spans = [...inner.children];
          const tall = spans[spans.length - 1].getBoundingClientRect().bottom - spans[0].getBoundingClientRect().top;
          const over = spans.some((span) => span.scrollWidth > span.clientWidth + 0.5)
            || tall > box.height - pad + 0.5 || room.width > box.width + 0.5;
          if (!over) break;
          fillText(node, node.__tile, { w: node.__w, h: node.__h }, margin + 0.1);
        }
      }
    }

    // --- Info-bulle, clic, clavier -------------------------------------------------------------------------------------
    function describe(tile) {
      tip.textContent = "";
      tip.appendChild(el("b", "", tile.f || tile.n));
      if (tile.agg) {   // les valeurs réunies, une par ligne, les plus lourdes d'abord
        const members = tile.members.slice().sort((a, b) => b.w - a.w);
        for (const m of members.slice(0, 10)) {
          const row = el("span", "mm-tip-row");
          row.append(el("span", "", m.n), el("span", m.c > 0.004 ? "mm-up" : m.c < -0.004 ? "mm-down" : "mm-flat", percent(m.c)));
          tip.appendChild(row);
        }
        if (members.length > 10) tip.appendChild(el("span", "mm-tip-sub", `… et ${members.length - 10} autres`));
      } else {
        tip.appendChild(el("span", "mm-tip-sub", [tile.x, tile.s].filter(Boolean).join(" · ")));
        if (tile.g && tile.g !== tile.x) tip.appendChild(el("span", "mm-tip-sub", tile.g));
        if (tile.p) tip.appendChild(el("span", "mm-tip-price", tile.p));
      }
      if (!tile.agg) tip.appendChild(el("span", tile.c > 0.004 ? "mm-up" : tile.c < -0.004 ? "mm-down" : "mm-flat", percent(tile.c)));
      else tip.appendChild(el("span", "mm-tip-sub", `ensemble : ${percent(tile.c)}`));
      if (!tile.agg) {
        const when = tile.t ? ` · ${tile.t}` : "";
        tip.appendChild(el("span", "mm-tip-sub", `${tile.l ? "temps réel" : "différé"}${when}`));
        if (armed) tip.appendChild(el("span", "mm-tip-open", "Appuyer encore : ouvrir la fiche ›"));
      }
    }
    function showTip(node, x, y) {
      describe(node.__tile);
      tip.style.display = "block";
      const box = root.getBoundingClientRect();
      const px = Math.min(Math.max(4, x - box.left + 14), Math.max(4, box.width - tip.offsetWidth - 4));
      let py = y - box.top + 16;
      if (py + tip.offsetHeight > box.height - 4) py = Math.max(4, y - box.top - tip.offsetHeight - 12);
      tip.style.left = `${px}px`;
      tip.style.top = `${py}px`;
    }
    function hide() { tip.style.display = "none"; }
    const tileOf = (event) => event.target.closest && event.target.closest(".mm-t");
    const open = (node) => {
      const tile = node.__tile;
      if (tile && tile.k) location.assign(new URL(tile.k, appBase()));
    };
    const touch = () => window.matchMedia("(hover: none)").matches;

    stage.addEventListener("pointermove", (event) => {
      if (event.pointerType === "touch") return;
      const node = tileOf(event);
      if (node) showTip(node, event.clientX, event.clientY); else hide();
    });
    stage.addEventListener("pointerleave", hide);
    stage.addEventListener("focusin", (event) => {
      const node = tileOf(event);
      if (!node) return;
      const r = node.getBoundingClientRect();
      showTip(node, r.left + r.width / 2, r.top + r.height / 2);
    });
    stage.addEventListener("focusout", hide);
    stage.addEventListener("click", (event) => {
      const node = tileOf(event);
      if (!node || !node.__tile.k) return;
      if (touch() && armed !== node) {   // un doigt n'a pas de survol : un premier appui montre l'info-bulle
        armed = node;
        showTip(node, event.clientX, event.clientY);
        return;
      }
      open(node);
    });
    stage.addEventListener("keydown", (event) => {
      const node = tileOf(event);
      if (node && event.key === "Enter" && node.__tile.k) { event.preventDefault(); open(node); }
    });

    // La carte suit la taille de son panneau ; elle s'arrête quand Streamlit a remplacé son conteneur
    let last = "";
    const watcher = new ResizeObserver(() => {
      if (!root.isConnected) { watcher.disconnect(); return; }
      const size = `${stage.clientWidth}x${stage.clientHeight}`;
      if (size !== last) { last = size; draw(); }
    });
    watcher.observe(stage);
    if (document.fonts && document.fonts.load) {   // Inter n'est peut-être pas encore là : on redessine quand elle arrive
      const redraw = () => { if (root.isConnected) { widths.clear(); draw(); } };
      Promise.all([document.fonts.load("700 12px Inter"), document.fonts.load("500 12px Inter")]).then(redraw, () => {});
    }
    select(tab);
    last = `${stage.clientWidth}x${stage.clientHeight}`;
  }

  // --- La veille des conteneurs : un nouveau `.fv-mm` dans la page (premier affichage, fragment rafraîchi) ---------------
  function scan() {
    document.querySelectorAll(".fv-mm:not([data-mm-ready])").forEach((root) => {
      root.setAttribute("data-mm-ready", "1");
      try { attach(root); } catch (error) { console.warn("FinVeille : carte des marchés indisponible", error); }
    });
  }
  if (typeof document !== "undefined" && !host.__fvMapWatch) {
    host.__fvMapWatch = new MutationObserver(() => {
      if (host.__fvMapPending) return;
      host.__fvMapPending = true;
      queueMicrotask(() => { host.__fvMapPending = false; scan(); });   // avant le prochain dessin : pas de page vide
    });
    host.__fvMapWatch.observe(document.body, { childList: true, subtree: true });
    scan();
  }

  // --- Les horloges de la barre des places ------------------------------------------------------------------------
  // Chaque `.tm-place` porte son fuseau (data-tz) et les minutes d'ouverture et de clôture (data-open, data-close) : l'heure
  // et la pastille Ouvert / Fermé sont recalculées toutes les 15 s (jours ouvrés ; data-holiday : place fermée ce jour-là), entre
  // deux rafraîchissements du fragment par le serveur.
  function tickClocks() {
    for (const place of document.querySelectorAll(".tm-place[data-tz]")) {
      try {
        const parts = new Intl.DateTimeFormat("fr-FR", { timeZone: place.dataset.tz, hour: "2-digit", minute: "2-digit",
          weekday: "short", hour12: false }).formatToParts(new Date());
        const get = (type) => (parts.find((p) => p.type === type) || {}).value || "";
        const hour = `${get("hour") === "24" ? "00" : get("hour")}:${get("minute")}`;
        const minutes = (Number(get("hour")) % 24) * 60 + Number(get("minute"));
        const holiday = "holiday" in place.dataset
          && new Intl.DateTimeFormat("en-CA", { timeZone: place.dataset.tz }).format(new Date()) === place.dataset.day;
        const open = !holiday && !/^(sam|dim)/i.test(get("weekday")) && minutes >= Number(place.dataset.open)
          && minutes < Number(place.dataset.close);
        const time = place.querySelector("time"), pill = place.querySelector(".tm-pill");
        if (time && time.textContent !== hour) time.textContent = hour;
        if (pill) pill.textContent = open ? "Ouvert" : holiday ? "Férié" : "Fermé";
        place.classList.toggle("is-open", open);
      } catch { /* un fuseau inconnu : l'heure du serveur reste */ }
    }
  }
  if (typeof document !== "undefined" && !host.__fvClocks) {
    host.__fvClocks = setInterval(tickClocks, 15000);
    tickClocks();
  }

  // Pour les tests (node) : l'algorithme et l'échelle de couleurs
  const api = { squarify, tileColor, textOn, percent, ticker, label, groupsOf, layTiles };
  globalThis.fvSquarify = squarify;
  globalThis.fvMarketMap = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})();
