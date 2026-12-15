#!/bin/bash
# Mème TikTok « luxe vs gagnants 2026 », bandeau blanc FinVeille.
# Usage : C=dossier_clips bash monter.sh  (après python build.py et python chart.py)
# Seule la vidéo fait un fondu court ; le texte du bandeau change d'un coup au milieu du fondu.
set -e; cd "$(dirname "$0")"; mkdir -p v; ff(){ ffmpeg -loglevel error -y "$@"; }
T=0.2
clip(){ ff -i "$1" -vf "$2,setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=4" -t $3 -an -c:v libx264 -crf 16 -pix_fmt yuv420p "$4"; }
clip $C/loup-23-entree-applaudie.mp4 "scale=1080:608" 3.0 v/1.mp4
clip $C/loup-25-poing-foule.mp4 "setpts=1.3*PTS,crop=1080:608:0:200" 2.2 v/2.mp4
clip $C/loup-01-regard-sceptique.mp4 "setpts=1.6*PTS,scale=1080:608" 2.3 v/3.mp4
# courbe LVMH qui s'écrase + le mec pas content en incrustation pendant la descente
ff -i chart.mp4 -i $C/loup-20-tete-dans-les-mains.mp4 -filter_complex "[1]setpts=4*PTS+1.0/TB,scale=400:225,pad=408:233:4:4:white,fps=30,tpad=start_mode=clone:stop_mode=clone:stop_duration=4[p];[0][p]overlay=640:22:enable='gte(t,1.0)',setsar=1" -t 3.4 -c:v libx264 -crf 16 -pix_fmt yuv420p v/4.mp4
clip $C/loup-28-grimace-cave.mp4 "crop=1080:608:0:180" 3.0 v/5.mp4
clip $C/loup-02-mentor-explique.mp4 "scale=1080:608" 3.3 v/6.mp4
clip $C/loup-24-sourire-camera.mp4 "setpts=1.4*PTS,scale=1080:608" 2.8 v/7.mp4
DUR=(3.0 2.2 2.3 3.4 3.0 3.3 2.8); IN=""; FC=""; prev="[0]"; acc=0; SW=(0)
for i in 0 1 2 3 4 5 6; do IN="$IN -i v/$((i+1)).mp4"; done
for i in 1 2 3 4 5 6; do acc=$(echo "$acc+${DUR[$((i-1))]}-$T" | bc); SW+=($(echo "$acc+$T/2" | bc -l)); FC="$FC$prev[$i]xfade=transition=fade:duration=$T:offset=$acc[x$i];"; prev="[x$i]"; done
TOT=$(echo "$acc+${DUR[6]}" | bc); SW+=($TOT)
ff $IN -filter_complex "${FC%;}" -map "[x6]" -c:v libx264 -crf 15 -pix_fmt yuv420p v/track.mp4
OVI=""; OF="color=c=black:s=1080x1920:r=30:d=$TOT[bg];[bg][0]overlay=0:660[b0];"; last="[b0]"
for k in 1 2 3 4 5 6 7; do OVI="$OVI -i ov_$k.png"; OF="$OF$last[$k]overlay=0:0:enable='between(t,${SW[$((k-1))]},${SW[$k]})'[b$k];"; last="[b$k]"; done
ff -i v/track.mp4 $OVI -f lavfi -i anullsrc=r=48000:cl=stereo -filter_complex "${OF}${last}format=yuv420p[o]" -map "[o]" -map 8:a -t $TOT -c:v libx264 -preset slow -crf 17 -c:a aac -movflags +faststart meme.mp4
echo "durée $TOT s"
