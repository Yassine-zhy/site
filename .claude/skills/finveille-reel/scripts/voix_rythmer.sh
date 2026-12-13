#!/usr/bin/env bash
# Accélère sans changer la hauteur (tempo 1.22 par défaut), coupe le grave sourd, donne du corps, compresse.
# Usage : bash voix_rythmer.sh entree.wav sortie.wav [tempo]   (1.18 si un mot devient flou à 1.22)
set -euo pipefail; T=${3:-1.22}
ffmpeg -nostdin -loglevel error -y -i "$1" -af "rubberband=tempo=$T:pitchq=quality,highpass=f=70,equalizer=f=180:t=q:w=1:g=2,acompressor=threshold=-18dB:ratio=3:attack=5:release=80" -ar 24000 -ac 1 "$2"
