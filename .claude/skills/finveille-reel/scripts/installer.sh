#!/usr/bin/env bash
# Installe les outils (une fois par conteneur) dans /home/user/ext : Chatterbox (voix) et WhisperX + librosa (calage).
set -euo pipefail; mkdir -p /home/user/ext && cd /home/user/ext
[ -d chatterbox ] || git clone -q --depth 1 https://github.com/resemble-ai/chatterbox.git
if [ ! -x cbvenv/bin/python ]; then python3 -m venv cbvenv; cbvenv/bin/pip install -q --upgrade pip
  cbvenv/bin/pip install -q torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu; cbvenv/bin/pip install -q -e ./chatterbox; fi
if [ ! -x wxvenv/bin/python ]; then python3 -m venv wxvenv; wxvenv/bin/pip install -q --upgrade pip
  wxvenv/bin/pip install -q torch==2.8.0 torchaudio==2.8.0 torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cpu
  wxvenv/bin/pip install -q whisperx librosa soundfile
  wxvenv/bin/pip install -q --force-reinstall --no-deps torchvision==0.23.0 --index-url https://download.pytorch.org/whl/cpu
  NLTK_ALLOW_PROXIED_URLOPEN=1 wxvenv/bin/python -c "import nltk;nltk.download('punkt_tab',quiet=True)"; fi
echo "outils prêts"
