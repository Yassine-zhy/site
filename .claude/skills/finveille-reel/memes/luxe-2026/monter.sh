#!/bin/bash
# Mème TikTok « luxe vs gagnants 2026 » (brut, muet). Usage : C=dossier_clips bash monter.sh  (après python build.py)
set -e; cd "$(dirname "$0")"; mkdir -p seg; ff(){ ffmpeg -loglevel error -y "$@"; }
# $1 clip, $2 filtre vidéo (avant placement), $3 durée, $4 y, $5 calque, $6 sortie
put(){ ff -i "$1" -i "$5" -filter_complex "[0]$2,setsar=1[v];color=c=black:s=1080x1920:r=30:d=$3[bg];[bg][v]overlay=0:$4:eof_action=repeat[b];[b][1]overlay=0:0,format=yuv420p" -r 30 -t $3 -c:v libx264 -crf 17 "$6"; }
put $C/loup-25-poing-foule.mp4 "crop=1080:760:0:120" 1.7 720 ov_a.png seg/1.mp4
put $C/loup-15-fete-danse.mp4 "scale=1080:608" 0.83 760 ov_a.png seg/2.mp4
put $C/loup-20-tete-dans-les-mains.mp4 "setpts=3*PTS,scale=1080:608" 1.5 760 ov_b.png seg/3.mp4
put $C/loup-17-grimace-courte.mp4 "setpts=1.5*PTS,scale=1080:608" 0.7 760 ov_b.png seg/4.mp4
put $C/loup-28-grimace-cave.mp4 "crop=1080:900:0:100" 2.5 590 ov_c.png seg/5.mp4
put $C/loup-24-sourire-camera.mp4 "setpts=1.4*PTS,scale=1080:608,tpad=stop_mode=clone:stop_duration=1" 2.4 760 ov_d.png seg/6.mp4
printf "file 'seg/%s.mp4'\n" 1 2 3 4 5 6 > list.txt
ff -f concat -safe 0 -i list.txt -f lavfi -i anullsrc=r=48000:cl=stereo -shortest -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac -movflags +faststart meme.mp4
