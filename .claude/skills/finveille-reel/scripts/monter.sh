#!/usr/bin/env bash
# Monte le Reel : plans (plans.json) zoomés + calques (ov/%05d.png) + voix (voice.wav), sans musique.
# Usage : REEL_DIR=dossier CLIPS=dossier_videos bash monter.sh
set -euo pipefail; cd "$REEL_DIR"; mkdir -p seg; rm -f seg/* list.txt
python3 -c "import json;[print(i,a,b,c) for i,(a,b,c) in enumerate(json.load(open('plans.json')))]" | while read i id ss d; do
  ffmpeg -nostdin -loglevel error -y -ss $ss -t $d -i "$CLIPS/$id.mp4" -an \
   -vf "crop=ih*9/16:ih,scale=1080:1920:flags=lanczos,setsar=1,fps=30,zoompan=z='1+0.004*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,eq=saturation=1.15:contrast=1.05" \
   -c:v libx264 -preset fast -crf 17 -pix_fmt yuv420p seg/$i.mp4
  echo "file 'seg/$i.mp4'" >> list.txt; done
ffmpeg -nostdin -loglevel error -y -f concat -safe 0 -i list.txt -c copy base.mp4
ffmpeg -nostdin -loglevel error -y -i base.mp4 -framerate 30 -i ov/%05d.png -i voice.wav \
 -filter_complex "[0:v][1:v]overlay=0:0:shortest=1,format=yuv420p[v];[2:a]aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=7[a]" \
 -map "[v]" -map "[a]" -c:v libx264 -preset slow -crf 19 -c:a aac -b:a 192k -shortest -movflags +faststart reel.mp4
echo "OK $REEL_DIR/reel.mp4"
