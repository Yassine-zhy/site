"""Reconstruit la carte graphify du dépôt (code seulement, sans les bibliothèques tierces) ; voir CLAUDE.md."""
import json
from collections import Counter
from pathlib import Path

from graphify.analyze import god_nodes, suggest_questions, surprising_connections
from graphify.build import build_from_json
from graphify.cli import _stamped_manifest_files
from graphify.cluster import cluster, score_all
from graphify.detect import detect, save_manifest
from graphify.export import to_json
from graphify.extract import collect_files, extract
from graphify.paths import out_path
from graphify.report import generate
from graphify.watch import _read_build_excludes, _read_build_gitignore

OUT = Path("graphify-out")
ROOT = Path(OUT.joinpath(".graphify_root").read_text().strip())
VENDOR = ("three.module.min.js", "gsap.min.js", "ScrollTrigger.min.js", "/fv3d/addons/")

det = detect(ROOT, extra_excludes=_read_build_excludes(out_path()), gitignore=_read_build_gitignore(out_path()))
code = [f for f in det["files"]["code"] if not any(v in f for v in VENDOR)]
det["files"] = {"code": code, "document": [], "paper": [], "image": [], "video": []}
files = []
for f in code:
    files.extend(collect_files(Path(f)) if Path(f).is_dir() else [Path(f)])
ext = extract(files, cache_root=ROOT, root=ROOT)
ext.update(hyperedges=[], input_tokens=0, output_tokens=0)

G = build_from_json(ext, root=str(ROOT), directed=False)
comm = cluster(G)
coh = score_all(G, comm)
gods, surprises = god_nodes(G), surprising_connections(G, comm)

src = {n: G.nodes[n].get("source_file", "") for n in G.nodes}
NAMES = {  # un nom lisible pour les familles de fichiers les plus courantes
    "finveille/video/": "Vidéo", "src/world/": "Jeu : monde", "src/game/": "Jeu : règles", "src/entities/": "Jeu : personnages",
    "src/ui/": "Jeu : interface", "src/engine/": "Jeu : moteur", "finveille/static/fv3d/": "3D du site",
    "finveille/core/": "Cœur", "finveille/views/": "Page", "finveille/tests/": "Tests", "finveille/tools/": "Outils",
}
labels = {}
for k, members in comm.items():
    top = [f for f, _ in Counter(src.get(i, "") for i in members).most_common(2) if f]
    if not top:
        labels[k] = f"Divers {k}"
        continue
    prefix = next((v for p, v in NAMES.items() if top[0].startswith(p)), "FinVeille" if top[0].startswith("finveille/") else "Projet")
    labels[k] = f"{prefix} : " + " + ".join(Path(f).stem for f in top)
questions = suggest_questions(G, comm, labels)
assert to_json(G, comm, str(OUT / "graph.json"), force=True, community_labels=labels)
OUT.joinpath("GRAPH_REPORT.md").write_text(
    generate(G, comm, coh, labels, gods, surprises, det, {"input": 0, "output": 0}, str(ROOT), suggested_questions=questions),
    encoding="utf-8")
OUT.joinpath(".graphify_labels.json").write_text(json.dumps({str(k): v for k, v in labels.items()}, ensure_ascii=False))
save_manifest(_stamped_manifest_files(det["files"], ext, ROOT, partial_source_files=set()), root=str(ROOT),
              scan_corpus=set(code))
OUT.joinpath("cost.json").write_text(json.dumps({"runs": [{"input_tokens": 0, "output_tokens": 0, "files": len(code)}],
                                                 "total_input_tokens": 0, "total_output_tokens": 0}))
print(f"{len(code)} fichiers de code, {G.number_of_nodes()} nœuds, {G.number_of_edges()} liens, {len(comm)} familles")
