# Consignes pour Claude

## Répartir le travail entre les modèles

La session principale garde ce qui demande du jugement : direction artistique, architecture, moteur 3D, décisions de
design, relecture finale. Le reste part à un sous-agent moins cher (skill `agent-routing`, consignes prêtes à l'emploi
avec `down-skilling`) :

| Travail | Sous-agent |
| --- | --- |
| Lancer les tests ou `tools/ux_audit.py` et rapporter le résultat, décrire des captures d'écran, chercher dans le code | `haiku` |
| Corriger un défaut précis, appliquer un changement décrit, rédiger une section de guide à partir de notes | `sonnet-low` |
| Écrire un module à partir d'une spécification, relire un diff pour y trouver des bugs | `sonnet-high` |

- Donner au sous-agent tout ce qu'il lui faut dans la consigne : chemins, commandes exactes (interpréteur compris),
  format de réponse. Il n'hérite de rien.
- Vérifier soi-même ce qu'il rend (tests, captures) : un sous-agent dit toujours avoir fini.
- Sur un échec : même modèle avec le résultat de l'échec, puis un cran au-dessus.

## Le projet

- L'application est dans `finveille/` ; chaque étape a son guide dans `finveille/guide/` et un commit.
- Les clés d'API vont seulement dans `finveille/.streamlit/secrets.toml` (ignoré par Git) ; ne jamais en committer.
- La branche en ligne `finveille-app` se met à jour par `git subtree split --prefix finveille` puis une fusion
  (jamais de `push --force` : elle contient un commit de l'auteur).

## Se repérer avec peu de jetons : la carte du code (graphify)

- Avant de fouiller le code, lire `graphify-out/GRAPH_REPORT.md` : les familles de fichiers, les fonctions centrales,
  les liens entre modules. Pour une question précise, `graphify query "…"` sur `graphify-out/graph.json`.
- La carte ne couvre que le code (pas les guides, images, vidéos ni les bibliothèques minifiées). Elle se reconstruit
  sans modèle ni jetons, en une minute : `pip install graphifyy`, puis depuis la racine
  `mkdir -p graphify-out && pwd > graphify-out/.graphify_root && python tools/graph_build.py`.
- Après de gros changements de code, la reconstruire et committer le nouveau `GRAPH_REPORT.md`.

## Visuels pour les réseaux (préférences de l'auteur)

- Carrousels de **4 pages**, format 1080×1350, modèle visé : le compte pea.fr, avec l'identité FinVeille (bleu nuit,
  bleu `#3b6cff`, menthe `#6ee7a8`, Inter), jamais le vert citron ni le serif de pea.fr.
- **Une vraie photo sur chaque page**, en fond plein cadre assombri, et des montages un peu drôles (personnes détourées,
  lunettes, emojis). Pas de pages « classiques » sur fond uni : ça fait IA.
- Page type : titre avec un mot surligné, encadré blanc qui explique avec les mots clés en couleur, graphique posé sur la
  photo, source en bas et logo centré sur une ligne.
- **Simple et efficace** : pas de listes d'appels à l'action (« like si… », « partage à un pote… »). Dernière page :
  « Abonne-toi à FinVeille », une phrase, les 4 icônes, finveille.com, un téléphone qui montre le profil.
- **Finition sans défaut** : aucun mot coupé ni retour à la ligne bizarre (`white-space:nowrap`, espaces insécables),
  rien de rogné, pas de bloc blanc qui casse le fond sombre (une maquette de téléphone reste entièrement sombre).
  Logo : toujours `logo-dark.svg` (fond transparent), jamais le PNG à fond opaque qui fait un rectangle sur la photo ;
  la ligne s'arrête de part et d'autre du logo, sans cache derrière. Regarder chaque rendu avant de l'envoyer.
- Photos libres seulement (Wikimedia Commons, photos officielles, Unsplash/Pexels), créditées sur l'image ; pas de
  célébrité qui aurait l'air de recommander FinVeille.

## Publication sur les réseaux (Buffer)

- Instagram `finveille` est relié par le connecteur Buffer (espace « My organization », fuseau America/Toronto).
- **L'auteur autorise la publication sans lui redemander** : quand un carrousel est prêt et vérifié, le programmer ou
  le publier directement, puis lui envoyer les images, la légende et l'heure de passage.
- Garde-fous qui restent : ne jamais publier deux fois le même sujet (vérifier `list_posts` et demander ce qui est
  déjà en ligne), données du jour tirées de finveille.com, aucun chiffre inventé, toutes les règles « Visuels » ci-dessus.
  Supprimer un post déjà en ligne ou répondre à quelqu'un : toujours demander avant.
- Musique : style French touch, nu-disco, psyché (Daft Punk, Justice, Tame Impala, Kavinsky, Polo & Pan, Theodora).
  Buffer ne peut pas ajouter de son Instagram : pour un carrousel, proposer un titre de ce style que l'auteur ajoute
  dans l'appli (compte Créateur). Dans les Reels que l'on fabrique, seulement des musiques libres de droits de ce style
  (Pixabay Music, bibliothèque audio YouTube), jamais les vrais morceaux.
- Reels : **plus de voix off IA** (l'auteur l'a jugée mauvaise). Format validé : la « course de courbes »
  (`.claude/skills/finveille-reel/course/`), vraies données, sans voix ni musique, puis brouillon Buffer en mode
  rappel : l'auteur choisit le son dans l'appli.
- **Interaction sur chaque vidéo** (demande de l'auteur) : une seule question en fin de vidéo, au choix un sondage
  (« Demain, le CAC 40 finit 🟢 ou 🔴 ? », verdict en story) ou « Écris MOT en commentaire 👇 » avec une vraie
  récompense prête à envoyer en message (vraies données). Le « Devine ! » n'est plus imposé : changer de format d'une
  vidéo à l'autre. Pas de volets de transition (jugés moches et lents) : coupes franches avec un léger éclair.
- **Bruitages autorisés, jamais de musique** dans la vidéo : de vrais bruitages CC0 via la compétence `real-sfx`
  (API Openverse), ou synthétisés soi-même (numpy, `.claude/skills/finveille-reel/ticket/`) ; pics sous −1 dBFS.

## Montage vidéo : compétences à utiliser

- Pour chaque vidéo (Reel, TikTok, mème), passer par les compétences de montage disponibles, chacune pour ce qu'elle
  fait le mieux : `prompt-master` (plan de la vidéo avant de fabriquer), `finveille-reel` (modèles maison : course,
  ticket, naissance, mèmes), `ffmpeg` (découpe, recadrage, assemblage), `beat-sync-editing` (rythme des coupes),
  `shot-composition` (cadrage 9:16), `motion-art-direction` et `animation-principles` (style et mouvements),
  `hyperframes-motion-graphics` / `remotion-video` (chiffres et graphiques animés), `logo-animation` (logo FinVeille).
- Extensions demandées par l'auteur (à installer de son côté depuis claude.ai) : IT Reelsmaker, Social Media Skills,
  VideoDB, BlitzReels. Installées le 15 déc. 2026 ; à utiliser à chaque vidéo : `it-reelsmaker:it-reelsmaker`
  (montage vertical, scènes chiffres/accroche), et dans `social-media-skills:` `tiktok-script` / `reels-script`,
  `hook-writer`, `meme-and-culture`, `trend-jacking`, `tiktok-growth`, `viral-reverse-engineering`, `caption-writer`.
- Son : `real-sfx` (vrais bruitages CC0 via Openverse), `real-sound` (sound design à l'image avec de vrais
  enregistrements) et `earshot` (bruitages rendus depuis des enregistrements du domaine public, écoute et contrôle),
  ces deux dernières copiées du dépôt MIT Leonxlnx/earshot ; l'outil `earshot` s'installe avec pip (voir SOURCE.md). Jamais d'extrait de film envoyé
  sur un service en ligne (VideoDB, BlitzReels) : ces clips restent sur la machine et le Drive de l'auteur.
