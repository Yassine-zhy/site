#!/bin/bash
# Mème TikTok « luxe vs gagnants 2026 », format bandeau blanc FinVeille. Usage : C=dossier_clips bash monter.sh (après python build.py)
set -e; cd "$(dirname "$0")"; mkdir -p seg; ff(){ ffmpeg -loglevel error -y "$@"; }
T=0.2   # fondu enchaîné court entre les plans
# $1 clip, $2 filtre (doit sortir 1080x608), $3 durée, $4 calque, $5 sortie
put(){ ff -i "$1" -i "$4" -filter_complex "[0]$2,setsar=1,tpad=stop_mode=clone:stop_duration=3[v];color=c=black:s=1080x1920:r=30:d=$3[bg];[bg][v]overlay=0:660[b];[b][1]overlay=0:0,format=yuv420p" -r 30 -t $3 -c:v libx264 -crf 16 "$5"; }
put $C/loup-23-entree-applaudie.mp4 "scale=1080:608" 3.0 ov_1.png seg/1.mp4
put $C/loup-25-poing-foule.mp4 "setpts=1.3*PTS,crop=1080:608:0:${Y25:-200}" 2.2 ov_2.png seg/2.mp4
put $C/loup-01-regard-sceptique.mp4 "setpts=1.6*PTS,scale=1080:608" 2.3 ov_3.png seg/3.mp4
put $C/loup-20-tete-dans-les-mains.mp4 "setpts=4*PTS,scale=1080:608" 2.0 ov_4.png seg/4.mp4
put $C/loup-28-grimace-cave.mp4 "crop=1080:608:0:${Y28:-180}" 3.0 ov_5.png seg/5.mp4
put $C/loup-02-mentor-explique.mp4 "scale=1080:608" 3.3 ov_6.png seg/6.mp4
put $C/loup-24-sourire-camera.mp4 "setpts=1.4*PTS,scale=1080:608" 2.8 ov_7.png seg/7.mp4
DUR=(3.0 2.2 2.3 2.0 3.0 3.3 2.8); IN=""; FC=""; prev="[0]"; acc=0
for i in 0 1 2 3 4 5 6; do IN="$IN -i seg/$((i+1)).mp4"; done
for i in 1 2 3 4 5 6; do acc=$(echo "$acc+${DUR[$((i-1))]}-$T" | bc); FC="$FC$prev[$i]xfade=transition=fade:duration=$T:offset=$acc[x$i];"; prev="[x$i]"; done
ff $IN -f lavfi -i anullsrc=r=48000:cl=stereo -filter_complex "${FC%;}" -map "[x6]" -map 7:a -shortest -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -movflags +faststart meme.mp4
