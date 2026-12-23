"""Le démarrage du site en ligne (étape 67, deploy/entrypoint.sh) : la même application, avec des fichiers gardés en mémoire.

Streamlit envoie les fichiers de static/ (images, polices, code) sans dire au navigateur combien de temps les garder : à
chaque page, il redemandait chacun d'eux au serveur. Ici, un fichier dont l'adresse porte une version (« ?v=… ») est gardé
un an, car son adresse change avec son contenu ; une image ou une police sans version, un jour ; du code sans version est
toujours vérifié.

    streamlit run serve.py        # comme en ligne ; `streamlit run app.py` marche toujours pour développer
"""

import streamlit as st
from starlette.middleware import Middleware

FOLDER = "/app/static/"


def keep(path: str, query: bytes) -> bytes | None:
    """La consigne de cache d'une adresse, ou None pour laisser Streamlit décider."""
    if FOLDER not in path:
        return None
    if any(part.startswith(b"v=") and len(part) > 2 for part in query.split(b"&")):
        return b"public, max-age=31536000, immutable"
    if path.endswith(".woff2"):   # une police ne change jamais sous le même nom
        return b"public, max-age=31536000, immutable"
    if path.endswith((".js", ".json")):
        return b"no-cache"
    return b"public, max-age=86400"


class KeepStatic:
    """Ajoute la consigne aux réponses réussies (une erreur n'est jamais gardée)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        rule = keep(scope["path"], scope.get("query_string", b"")) if scope["type"] == "http" else None
        if rule is None:
            await self.app(scope, receive, send)
            return

        async def answer(message):
            if message["type"] == "http.response.start" and message["status"] in (200, 304):
                headers = [(k, v) for k, v in message["headers"] if k.lower() != b"cache-control"]
                message = {**message, "headers": [*headers, (b"cache-control", rule)]}
            await send(message)

        await self.app(scope, receive, answer)


app = st.App("app.py", middleware=[Middleware(KeepStatic)])
