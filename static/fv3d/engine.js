// FinVeille — ce que chaque page charge (guides 30, 33 et 67) : un petit fichier, sans moteur 3D.
//
// Chargé par scene3d.py (un composant Streamlit) : show(data) installe les gestes du site (liens, raccourcis, dialogues),
// le mouvement (motion.js) et les objets photographiés des en-têtes (photos.js). Three.js (700 Ko) n'arrive que sur une
// page qui montre une ville en direct (vitrines.js) : l'accueil, une fiche d'entreprise.

import { installPhotos } from "./photos.js";

// motion.js arrive avec la version de ce fichier (?v=…, scene3d.py) : un correctif y est pris tout de suite, au lieu
// d'attendre que le navigateur oublie l'ancienne copie (le serveur ne dit pas combien de temps la garder)
const VERSION = new URL(import.meta.url).search;
const installMotion = () => import(`./motion.js${VERSION}`).then((m) => m.installMotion())
  .catch((error) => console.warn("FinVeille : animations indisponibles", error));

// WebGL est-il là ? Testé une seule fois, et le contexte du test est rendu aussitôt. Avant, chaque affichage (un
// changement de thème, une mise à jour de la page) créait un contexte de test jamais rendu : un téléphone n'en garde
// que quelques-uns d'actifs et coupe alors le plus ancien, celui des immeubles, remplacé par l'icône d'image cassée.
let hasWebGL = null;
function webgl() {
  if (hasWebGL !== null) return hasWebGL;
  try {
    const gl = window.WebGL2RenderingContext && document.createElement("canvas").getContext("webgl2");
    hasWebGL = !!gl;
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
  } catch { hasWebGL = false; }
  return hasWebGL;
}

// --- Les villes en direct : Three.js, seulement si la page en montre une, et une fois le reste de la page affiché -----
let cities = null;
function installCities() {
  if (window.__fvCities) return;
  window.__fvCities = true;
  const wanted = () => [...document.querySelectorAll(".fv-obj[data-obj]:not([data-photo])")].some((el) => el.getClientRects().length);
  let queued = false;
  const check = () => {
    queued = false;
    if (cities || !wanted()) return;
    watch.disconnect();
    if (!webgl()) return;   // pas de WebGL : les illustrations de l'étape 29 restent en place
    cities = import("./vitrines.js").then((m) => m.installVitrines())
      .catch((error) => { cities = null; console.warn("FinVeille : maquettes indisponibles", error); });
  };
  const later = () => { if (!queued) { queued = true; requestAnimationFrame(check); } };
  const watch = new MutationObserver(later);
  watch.observe(document.body, { childList: true, subtree: true });
  window.addEventListener("resize", later, { passive: true });   // un téléphone tourné : la ville cachée apparaît
  check();
}

// --- Les liens du pied de page : changer de page sans recharger le site (comme le menu du haut) ------------------
// Un lien HTML ordinaire recharge tout (intro rejouée, décor 3D reconstruit). Streamlit suit l'historique du
// navigateur : on y inscrit la nouvelle adresse et on le prévient, comme le ferait le bouton « Précédent ».
function installLinks() {
  if (window.__fvLinks) return;
  window.__fvLinks = true;
  document.addEventListener("click", (e) => {
    const a = e.target instanceof Element ? e.target.closest(".fv-footer a, a.fv-credit") : null;
    if (!a || e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (a.classList.contains("fv-footer-top-link")) {   // « Haut de page » : la zone qui défile remonte en douceur
      e.preventDefault();
      const smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      document.querySelector('[data-testid="stMain"], [data-testid="stAppScrollToBottomContainer"]')
        ?.scrollTo({ top: 0, behavior: smooth ? "smooth" : "auto" });
      return;
    }
    if (!a.getAttribute("href")?.startsWith("./")) return;   // seulement les pages du site
    const url = new URL(a.getAttribute("href"), window.location.href);
    if (url.origin !== window.location.origin) return;
    e.preventDefault();
    window.history.pushState({}, "", url.pathname + url.search);
    window.dispatchEvent(new PopStateEvent("popstate", { state: {} }));
  });
}

// --- La page Assistant : la question qu'on vient de poser remonte en haut de l'écran, la réponse s'écrit dessous -----
function installChat() {
  if (window.__fvChat) return;
  window.__fvChat = true;
  let known = -1, queued = false;
  const check = () => {
    queued = false;
    const log = document.querySelector(".st-key-fvchatlog");
    if (!log) { known = -1; return; }
    // les questions : les messages à l'icône « personne » (les réponses portent le logo du site)
    const asked = log.querySelectorAll('[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarCustom"])');
    if (known >= 0 && asked.length > known) {
      const smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
      asked[asked.length - 1].scrollIntoView({ block: "start", behavior: smooth ? "smooth" : "auto" });
    }
    known = asked.length;
  };
  new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(check); } })
    .observe(document.body, { childList: true, subtree: true });
}

// --- Les dialogues de Streamlit (« Rechercher ») : le thème de la page ------------------------------------------------
// Streamlit ne donne le thème (color-scheme) qu'à .stApp, et ses dialogues sont posés à côté : sans lui, les couleurs
// light-dark() de theme.py y restaient claires en mode sombre (un champ blanc, un texte presque invisible).
function installDialogTheme() {
  if (window.__fvDialogTheme) return;
  window.__fvDialogTheme = true;
  let queued = false;
  const sync = () => {
    queued = false;
    const app = document.querySelector(".stApp");
    if (!app) return;
    const scheme = getComputedStyle(app).colorScheme;
    for (const dialog of document.querySelectorAll('[data-testid="stDialog"]')) {
      if (dialog.style.colorScheme !== scheme) dialog.style.colorScheme = scheme;
    }
  };
  new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(sync); } })
    .observe(document.body, { childList: true, subtree: true });
}

// --- La recherche du site : la touche « / » ou Ctrl+K (Cmd+K) ouvre le dialogue « Rechercher » (search.py) ---------
function installShortcut() {
  if (window.__fvShortcut) return;
  window.__fvShortcut = true;
  const typing = (el) => el instanceof Element && !!el.closest('input, textarea, select, [contenteditable=""], [contenteditable="true"]');
  document.addEventListener("keydown", (e) => {
    if (e.defaultPrevented || e.altKey || e.isComposing) return;
    const slash = e.key === "/" && !e.ctrlKey && !e.metaKey && !typing(e.target);
    const palette = (e.key === "k" || e.key === "K") && (e.ctrlKey || e.metaKey) && !e.shiftKey;
    if (!slash && !palette) return;
    const button = document.querySelector(".st-key-fvsearch_open button");
    if (!button || document.querySelector('[role="dialog"]')) return;   // déjà ouvert : la touche reste à la page
    e.preventDefault();
    button.click();
  });
  // Dans le dialogue, les flèches passent du champ aux résultats, puis de l'un à l'autre ; Entrée ouvre celui qui a le focus
  document.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    const dialog = e.target instanceof Element && e.target.closest('[role="dialog"]'), field = dialog?.querySelector(".st-key-fvsearch_q input");
    if (!field) return;
    const stops = [field, ...dialog.querySelectorAll("a.fvs-hit")], at = stops.indexOf(document.activeElement);
    const next = stops[at + (e.key === "ArrowDown" ? 1 : -1)];
    if (at < 0 || !next) return;
    e.preventDefault();
    next.focus();
    next.scrollIntoView({ block: "nearest" });
  });
  // Quand le dialogue s'ouvre, le curseur va dans son champ (sur téléphone, le navigateur peut refuser : tant pis)
  let queued = false;
  const focusField = () => {
    queued = false;
    const field = document.querySelector('[role="dialog"] .st-key-fvsearch_q input');
    if (field && !field.dataset.fvFocused) {
      field.dataset.fvFocused = "1";
      if (!typing(document.activeElement)) field.focus();   // Streamlit met le focus sur le dialogue lui-même
    }
  };
  new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(focusField); } })
    .observe(document.body, { childList: true, subtree: true });
}

// --- « Partager » (theme.share_button) : la feuille de partage sur un téléphone, le lien copié sur un ordinateur -------
function installShare() {
  if (window.__fvShare) return;
  window.__fvShare = true;
  document.addEventListener("click", async (e) => {
    const button = e.target instanceof Element ? e.target.closest(".fv-share") : null;
    if (!button) return;
    const label = button.querySelector("span") || button;
    const url = window.location.href, text = button.dataset.shareText || "";
    let said = "";
    try {
      if (navigator.share && window.matchMedia("(pointer: coarse)").matches) {
        await navigator.share({ title: button.dataset.shareTitle || document.title, text, url });
      } else {
        await navigator.clipboard.writeText(text ? `${text} ${url}` : url);
        said = "Lien copié";
      }
    } catch (error) {
      if (error?.name === "AbortError") return;   // partage annulé par la personne : rien à dire
      said = "Copie impossible";
    }
    if (!said) return;
    label.textContent = said;
    button.classList.toggle("is-done", said === "Lien copié");
    setTimeout(() => { label.textContent = "Partager"; button.classList.remove("is-done"); }, 1800);
  });
}

// --- « Depuis ta dernière visite » : un repère dans le fil de l'accueil ---------------------------------------------
// L'heure de la visite reste dans le navigateur de la personne (rien n'est envoyé au site). Une nouvelle visite commence
// après une demi-heure sans rien faire ; tant qu'elle dure, le repère ne bouge pas.
function installVisit() {
  if (window.__fvVisit) return;
  window.__fvVisit = true;
  const KEY = "fv-visite", PAUSE = 30 * 60e3;
  let since = 0;
  try {
    const old = JSON.parse(localStorage.getItem(KEY) || "{}"), now = Date.now();
    since = now - (old.last || 0) > PAUSE ? old.last || 0 : old.since || 0;
    const save = () => localStorage.setItem(KEY, JSON.stringify({ last: Date.now(), since }));
    save();
    document.addEventListener("visibilitychange", save);
    setInterval(() => { if (!document.hidden) save(); }, 60e3);
  } catch { return; }   // stockage refusé (navigation privée) : pas de repère
  if (!since) return;
  const date = new Date(since), day = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((day(new Date()) - day(date)) / 864e5);
  const hour = date.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
  const when = days === 0 ? `à ${hour}` : days === 1 ? `hier à ${hour}` : `le ${date.toLocaleDateString("fr-FR", { day: "numeric", month: "long" })}`;
  let queued = false;
  const mark = () => {
    queued = false;
    const panel = document.querySelector(".st-key-fvpanel_feed");
    if (!panel) return;
    const rows = [...panel.querySelectorAll('[class*="st-key-fvcard_"], [class*="st-key-fvcompact_"]')];
    const known = rows.findIndex((row) => Date.parse(row.querySelector("time")?.dateTime) <= since);
    const fresh = known < 0 ? rows.length : known;
    const text = !fresh ? "" : `${known < 0 ? "Plus de " : ""}${fresh} ${fresh > 1 ? "nouvelles dépêches" : "nouvelle dépêche"} depuis ta dernière visite, ${when}`;
    if ((panel.dataset.fresh || "") !== text) { if (text) panel.dataset.fresh = text; else delete panel.dataset.fresh; }
    rows.forEach((row, i) => {
      const here = known > 0 && i === known;
      if (here !== ("known" in row.dataset)) { if (here) row.dataset.known = ""; else delete row.dataset.known; }
    });
  };
  new MutationObserver(() => { if (!queued) { queued = true; requestAnimationFrame(mark); } })
    .observe(document.body, { childList: true, subtree: true });
  mark();
}

// --- « Tu débutes ? » : montré pendant les trois premières visites, ou jusqu'à « Ne plus afficher » ---------------------
function installStart() {
  if (window.__fvStart) return;
  window.__fvStart = true;
  const KEY = "fv-debut", root = document.documentElement;
  try {
    let seen = +(localStorage.getItem(KEY) || 0);
    if (!sessionStorage.getItem(KEY)) { sessionStorage.setItem(KEY, "1"); localStorage.setItem(KEY, ++seen); }
    if (seen > 3) return;
  } catch { return; }   // stockage refusé : on ne montre rien plutôt que de le montrer toujours
  root.dataset.fvStart = "";
  document.addEventListener("click", (e) => {
    if (!e.target.closest?.(".fv-start-hide")) return;
    delete root.dataset.fvStart;
    try { localStorage.setItem(KEY, 99); } catch { /* il reviendra à la prochaine visite */ }
  });
}

// --- Les mots que Streamlit écrit en anglais : fenêtres, listes, champs, boutons des graphiques -------------------------
function installFrench() {
  if (window.__fvFrench) return;
  window.__fvFrench = true;
  const words = { "Page not found": "Cette page n'existe pas",
    "The page that you have requested does not seem to exist. Running the app's main page.": "L'adresse est fausse, ou la page a changé de nom. Voici l'accueil : tout le site est dans le menu du haut.",
    "Press Enter to submit form": "Entrée pour valider", "Press Enter to apply": "Entrée pour valider",
    "No results": "Aucun résultat", "No options": "Aucun choix", "Select all": "Tout choisir", "Loading...": "Chargement…",
    "Fullscreen": "Plein écran", "Enter fullscreen": "Plein écran", "Exit fullscreen": "Quitter le plein écran", "Close fullscreen": "Quitter le plein écran",
    "Show data": "Voir les données", "Show chart": "Voir le graphique", "Download as CSV": "Télécharger (CSV)", "Download as PNG": "Télécharger l'image",
    "Copy as PNG": "Copier l'image", "Copy to clipboard": "Copier", "Search": "Chercher", "Close": "Fermer", "Clear all": "Tout effacer", "Clear value": "Effacer",
    "Show password": "Voir le mot de passe", "Hide password": "Cacher le mot de passe",
    "Copy Vega-Lite spec": "Copier le code du graphique", "Record screen": "Filmer l'écran",
    "Theme": "Couleurs", "Light": "Clair", "Dark": "Sombre", "System": "Comme l'appareil", "Print": "Imprimer", "Rerun": "Recharger", "Settings": "Réglages",
    "About": "À propos", "Main menu": "Menu" };
  const say = (text) => words[text.trim()] || (/^Help for /.test(text) ? text.replace("Help for ", "Aide : ") : "")
    || text.match(/^You can only select up to (\d+) options?\. Remove an option first\.$/)?.[1].replace(/.+/, (n) => `${n} choix au plus : enlèves-en un d'abord.`);
  const places = '[role="dialog"], [role="listbox"], [role="menu"], [role="tooltip"], .react-aria-Popover, [data-testid="InputInstructions"], '
    + '[data-testid="stElementToolbar"], [data-testid="stMainMenuPopover"], [data-testid="stTextInputRootElement"], .stMultiSelect, .stSelectbox';
  let queued = false;
  const translate = () => {
    queued = false;
    for (const place of document.querySelectorAll(places)) {
      const walker = document.createTreeWalker(place, NodeFilter.SHOW_TEXT);
      while (walker.nextNode()) { const french = say(walker.currentNode.data); if (french) walker.currentNode.data = french; }
      for (const node of place.querySelectorAll("[aria-label], [title], [placeholder]"))
        for (const name of ["aria-label", "title", "placeholder"]) { const french = say(node.getAttribute(name) || ""); if (french) node.setAttribute(name, french); }
    }
  };
  new MutationObserver((changes) => {
    if (!queued && changes.some((c) => c.addedNodes.length)) { queued = true; requestAnimationFrame(translate); }
  }).observe(document.body, { childList: true, subtree: true });
  translate();
}

// --- Une recherche dans l'adresse (« /?q=inflation ») : la page s'ouvre sur les résultats, pas sur l'affiche ------------
function installAsked() {
  if (window.__fvAsked) return;
  window.__fvAsked = true;
  if (!new URLSearchParams(window.location.search).get("q")) return;
  let tries = 0;
  const go = () => {
    const bar = document.querySelector(".st-key-fvtoolbar"), page = document.querySelector('[data-testid="stMain"]');
    if (bar && page && bar.getBoundingClientRect().top > 100 && document.querySelector(".st-key-fvpanel_feed, .fv-empty")) {
      page.scrollBy({ top: bar.getBoundingClientRect().top - 90, behavior: "instant" });
      return;
    }
    if (tries++ < 60) setTimeout(go, 150);
  };
  go();
}

// --- Les définitions : une bulle sur tout élément `data-tip` (indicateurs des fiches) ---------------------------------
// Au survol, au clavier (Tab) et au toucher : l'attribut `title` du navigateur ne marche ni au doigt ni au clavier.
function installTips() {
  if (window.__fvTips) return;
  window.__fvTips = true;
  const bubble = document.createElement("div");
  bubble.className = "fv-tip";
  bubble.id = "fv-tip";
  bubble.setAttribute("role", "tooltip");
  document.body.appendChild(bubble);
  let owner = null, timer = 0;
  const hide = () => { clearTimeout(timer); owner?.removeAttribute("aria-describedby"); owner = null; bubble.classList.remove("is-on"); };
  const show = (el) => {
    if (owner === el) return;
    hide();
    owner = el;
    bubble.textContent = el.dataset.tip;
    el.setAttribute("aria-describedby", "fv-tip");
    const box = el.getBoundingClientRect(), width = bubble.offsetWidth, height = bubble.offsetHeight, edge = 12;
    const above = box.top - height - 8 > 72;   // sous la barre du haut, sinon la bulle passe dessous
    bubble.style.left = `${Math.max(edge, Math.min(window.innerWidth - width - edge, box.left + 12))}px`;
    bubble.style.top = `${above ? box.top - height - 8 : box.bottom + 8}px`;
    bubble.classList.add("is-on");
  };
  const target = (e) => (e.target instanceof Element ? e.target.closest("[data-tip]") : null);
  document.addEventListener("pointerover", (e) => {
    if (e.pointerType !== "mouse") return;
    const el = target(e);
    clearTimeout(timer);
    if (el) timer = setTimeout(() => show(el), 120); else if (owner) hide();
  });
  document.addEventListener("click", (e) => { const el = target(e); if (el && el !== owner) { clearTimeout(timer); show(el); } else hide(); });
  document.addEventListener("focusin", (e) => { const el = target(e); if (el && el.matches(":focus-visible")) show(el); });
  document.addEventListener("focusout", hide);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") hide(); });
  document.addEventListener("scroll", hide, { capture: true, passive: true });
}

// --- Le quiz au clavier : A à D (ou 1 à 4) choisit une carte, Entrée passe à la suite ---------------------------------
function installQuizKeys() {
  if (window.__fvQuizKeys) return;
  window.__fvQuizKeys = true;
  document.addEventListener("keydown", (e) => {
    if (e.defaultPrevented || e.repeat || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('[role="dialog"]')) return;
    const at = e.target instanceof Element ? e.target : null;
    if (at?.closest('input, textarea, select, [contenteditable="true"]')) return;
    const place = Math.max("abcd".indexOf(e.key.toLowerCase()), "1234".indexOf(e.key));
    if (place >= 0 && e.key.length === 1) document.querySelectorAll(".st-key-fvcards button")[place]?.click();
    else if (e.key === "Enter" && !at?.closest("button, a")) document.querySelector(".st-key-fvquizbar button")?.click();
  });
}

// Après une mise en ligne, une page restée ouverte se reconnecte et charge la nouvelle version de ce fichier (VERSION,
// « ?v=… ») par-dessus l'ancienne, toujours active (deux décors, les maquettes de l'ancienne) : la page est alors
// rechargée une fois, proprement. `__fvObjs` sans `__fvVersion` : une version d'avant ce contrôle.
let world = null, loading = null;
export function show(data) {
  if (window.__fvVersion ? window.__fvVersion !== VERSION : !!window.__fvObjs) {
    location.reload();
    return () => {};
  }
  window.__fvVersion = VERSION;
  installMotion();
  installLinks();
  installChat();
  installShortcut();
  installDialogTheme();
  installQuizKeys();
  installShare();
  installVisit();
  installStart();
  installFrench();
  installTips();
  installAsked();
  installPhotos();
  installCities();
  if (data?.scene === "none" || !webgl()) { world?.release(); return () => {}; }   // pas de décor derrière la page (étape 42)
  loading ??= import("./world.js").then((m) => {
    world = new m.World();
    window.__fv3d = world;   // pour les tests et la vidéo de démonstration (tools/ux_audit.py, guide 30)
  }).catch(() => {});
  loading.then(() => { if (world && !world.broken) world.retain(data); });
  return () => world?.release();
}
