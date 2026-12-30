#!/bin/sh
# Démarrage du conteneur (Dockerfile).
# Les hébergeurs transmettent les secrets en variables d'environnement : ui.get_secret les lit directement
# (DATABASE_URL, GEMINI_API_KEY, SMTP_…). La connexion Auth0 (sections [auth] de st.login) exige un
# vrai fichier secrets.toml : s'il est fourni dans la variable SECRETS_TOML, on l'écrit au démarrage.
set -e
if [ -n "$SECRETS_TOML" ]; then
    mkdir -p .streamlit
    printf '%s\n' "$SECRETS_TOML" > .streamlit/secrets.toml
fi
# Connexion Google : deux variables suffisent (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET), le reste est écrit ici
python deploy/google_login.py
# Une première visite faite par le serveur lui-même : elle lance la collecte, le premier vrai visiteur n'attend pas
python deploy/warmup.py &
# PORT : imposé par certains hébergeurs (Render…) ; 8501 sinon
exec streamlit run serve.py --server.port="${PORT:-8501}" --server.address=0.0.0.0
