"""La connexion Google avec deux variables chez l'hébergeur (étape 75), appelé par entrypoint.sh au démarrage.

Streamlit exige un fichier secrets.toml avec une section [auth] : adresse de retour, secret de cookie, adresse de Google…
Seuls l'identifiant et le code secret changent d'un site à l'autre. On les donne dans deux variables, GOOGLE_CLIENT_ID et
GOOGLE_CLIENT_SECRET ; ce programme écrit le reste. Une section [auth] déjà présente n'est jamais modifiée.
"""

import hashlib
import json
import os
import sys
import tomllib
from pathlib import Path

METADATA = "https://accounts.google.com/.well-known/openid-configuration"


def section(env) -> str:
    """Le texte TOML de la section [auth], ou "" si les deux variables ne sont pas renseignées."""
    client, secret = (env.get("GOOGLE_CLIENT_ID") or "").strip(), (env.get("GOOGLE_CLIENT_SECRET") or "").strip()
    if not client or not secret:
        return ""
    site = (env.get("SITE_URL") or "https://finveille.com").strip().rstrip("/")
    # Le secret de cookie doit rester le même d'un démarrage à l'autre, sinon tout le monde est déconnecté : sans variable
    # dédiée, il est tiré du code secret de Google (une empreinte : on ne peut pas remonter à l'original).
    cookie = env.get("AUTH_COOKIE_SECRET") or hashlib.sha256(f"finveille-cookie|{secret}".encode()).hexdigest()
    values = {"redirect_uri": f"{site}/oauth2callback", "cookie_secret": cookie}
    google = {"client_id": client, "client_secret": secret, "server_metadata_url": METADATA}
    # une chaîne JSON sans caractère spécial est aussi une chaîne TOML valide, guillemets échappés compris
    lines = ["[auth]", *(f"{k} = {json.dumps(v)}" for k, v in values.items()),
             "", "[auth.google]", *(f"{k} = {json.dumps(v)}" for k, v in google.items())]
    return "\n".join(lines) + "\n"


def write(path: Path, env) -> bool:
    """Ajoute la section au fichier de secrets ; vrai si elle a été ajoutée."""
    text = section(env)
    if not text:
        return False
    current = path.read_text(encoding="utf-8") if path.exists() else ""
    if "auth" in tomllib.loads(current):  # réglage fait à la main : on n'y touche pas
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((current.rstrip("\n") + "\n\n" if current.strip() else "") + text, encoding="utf-8")
    path.chmod(0o600)
    return True


if __name__ == "__main__":
    try:
        write(Path(".streamlit/secrets.toml"), os.environ)
    except Exception as error:  # la connexion Google ne doit jamais empêcher le site de démarrer
        print(f"connexion Google non réglée ({type(error).__name__})", file=sys.stderr)
