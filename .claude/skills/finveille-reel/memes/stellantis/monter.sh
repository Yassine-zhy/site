#!/bin/bash
# Montage du mème « asso Stellantis » (12 s, muet). Usage : C=dossier_des_clips bash monter.sh   (après python build.py)
set -e; cd "$(dirname "$0")"; mkdir -p seg; ff(){ ffmpeg -loglevel error -y "$@"; }
band169(){ echo "[0]$1scale=1080:608,setsar=1[v];color=c=black:s=1080x1920:r=30:d=$2[bg];[bg][v]overlay=0:560:shortest=1[b];[b][1]overlay=0:0$3,format=yuv420p"; }
F=",fade=in:st=0:d=0.1:color=white"
ff -ss 0.3 -t 2.2 -i $C/loup-03-poitrine-duo.mp4 -i ov/hook.png -filter_complex "$(band169 '' 2.2 '')" -r 30 -t 2.2 -c:v libx264 -crf 17 seg/a.mp4
ff -t 2.5 -i $C/loup-28-grimace-cave.mp4 -i ov/hook.png -filter_complex "[0]crop=1080:760:0:140,setsar=1[v];color=c=black:s=1080x1920:r=30:d=2.5[bg];[bg][v]overlay=0:540[b];[b][1]overlay=0:0$F,format=yuv420p" -r 30 -t 2.5 -c:v libx264 -crf 17 seg/b.mp4
ff -framerate 30 -i card/%04d.png -vf "${F#,},format=yuv420p" -c:v libx264 -crf 17 seg/c.mp4
ff -i $C/loup-20-tete-dans-les-mains.mp4 -i ov/tete.png -filter_complex "$(band169 'setpts=2*PTS,' 1.0 "$F")" -r 30 -t 1.0 -c:v libx264 -crf 17 seg/d.mp4
ff -i $C/loup-19-billets-jetes.mp4 -i ov/billets.png -filter_complex "$(band169 '' 0.93 "$F")" -r 30 -c:v libx264 -crf 17 seg/e.mp4
ff -framerate 30 -i poll/%04d.png -vf "${F#,},format=yuv420p" -c:v libx264 -crf 17 seg/f.mp4
printf "file 'seg/%s.mp4'\n" a b c d e f > list.txt
ff -f concat -safe 0 -i list.txt -f lavfi -i anullsrc=r=48000:cl=stereo -shortest -c:v libx264 -crf 17 -pix_fmt yuv420p -c:a aac -movflags +faststart meme.mp4
