// FinVeille — la boîte de vitesses de la 3D (étape 67) : le rendu s'adapte à la machine, jamais l'inverse.
//
// La page doit répondre tout de suite, même sans carte graphique. Le moteur mesure le temps entre deux images quand une
// maquette bouge ; s'il est trop long, il passe à la vitesse d'après, pour toute la visite (sessionStorage) :
//   0  tout : netteté maximale, reflet au sol, l'objet suit la souris
//   1  un pixel par point, sans reflet
//   2  comme 1, et l'objet ne suit plus la souris ; 30 images par seconde au plus
//   3  une image fixe, sans montage : redessinée seulement si le visiteur la touche ou si la page change
// Un rendu logiciel (aucune carte graphique : machine virtuelle, pilote en panne) commence directement à 3.

// À pleine vitesse, un mouvement à moins de 38 images par seconde se voit : le moteur s'allège tout de suite (étape 69). À 2,
// il est déjà limité à 30 : il ne passe à l'image fixe que s'il ne les tient pas.
const KEY = "fv-power", SLOW = [26, 26, 48], WINDOW = 20;
const clampLevel = (n) => Math.min(3, Math.max(0, Math.round(Number(n) || 0)));

export function software(name) {   // le nom de la carte graphique, tel que le navigateur le donne
  return /swiftshader|llvmpipe|softpipe|software|basic render/i.test(name || "");
}

function firstLevel() {
  try {
    const saved = sessionStorage.getItem(KEY);
    if (saved !== null) return clampLevel(saved);
  } catch { /* stockage refusé */ }
  try {
    const gl = document.createElement("canvas").getContext("webgl2");
    const info = gl?.getExtension("WEBGL_debug_renderer_info");
    const name = gl ? gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER) : "";
    gl?.getExtension("WEBGL_lose_context")?.loseContext();
    if (software(name)) return 3;
  } catch { /* pas de WebGL : le moteur ne démarre pas */ }
  return (navigator.hardwareConcurrency || 4) <= 2 ? 1 : 0;
}

export class Power {
  constructor(level) { this.level = level; this.times = []; this.skip = 12; }
  // Le temps (ms) depuis l'image précédente, les deux ayant dessiné. Rend vrai si la vitesse vient de changer. Les
  // premières images ne comptent pas (compilation des matières), ni un trou de plus d'une seconde (onglet endormi).
  feel(ms) {
    if (this.level >= 3 || ms > 1000) return false;
    if (this.skip > 0) { this.skip -= 1; return false; }
    this.times.push(ms);
    if (this.times.length < WINDOW) return false;
    const middle = this.times.sort((a, b) => a - b)[WINDOW >> 1];   // la médiane : un accroc isolé ne compte pas
    this.times = [];
    if (middle <= SLOW[this.level]) return false;
    this.level = middle > 140 ? 3 : this.level + 1;   // très lent : l'image fixe tout de suite
    this.skip = 12;
    try { sessionStorage.setItem(KEY, String(this.level)); } catch { /* stockage refusé */ }
    return true;
  }
}

let shared = null;
export const power = () => (shared ??= new Power(typeof window === "undefined" ? 0 : firstLevel()));
