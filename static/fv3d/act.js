// FinVeille — ce que fait un clic sur l'objet d'une page (étape 33), pour les photos (photos.js) comme pour les villes en
// direct (vitrines.js) : l'objet n'est pas un décor, il mène quelque part.

const reduced = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// --- Ce que fait un clic sur une maquette (l'action est donnée par la page : scene3d.OBJECTS) -----------------------
//   search  écrire le nom visé dans un champ de recherche de la page, puis aller aux résultats (la ville : ses dépêches)
//   reveal  aller à l'élément de la page qui porte le nom visé, et le faire briller (une tuile, une ligne de tableau)
//   ask     poser à l'assistant la question portée par la fiche visée
//   next    aller au contenu qui suit l'en-tête (le formulaire, le tableau…)
export function perform(act, key, el) {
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
