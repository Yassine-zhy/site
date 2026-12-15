#!/bin/bash
# Mème TikTok « luxe 2026 » : 4 plans, une histoire (assurance → chute → STMicro → question).
# Plein écran, légendes en bulles blanches. Usage : C=dossier_clips bash monter.sh (après build.py et chart.py)
# Seule l'image fait un fondu de 0,2 s ; la légende change d'un coup au milieu du fondu.
set -e; cd "$(dirname "$0")"; rm -f v/*.mp4; mkdir -p v; ff(){ ffmpeg -loglevel error -y "$@"; }
T=0.2; SH="unsharp=5:5:0.6"; Z="setsar=1,fps=30,tpad=stop_mode=clone:stop_duration=4"
# 1. L'assurance : les deux personnages tiennent dans le cadre, fond flouté du même plan
ff -i $C/loup-03-poitrine-duo.mp4 -filter_complex "[0]split[a][b];[a]scale=-2:1440,crop=1080:1440:740:0,gblur=sigma=30,eq=brightness=-0.25[bg];[b]scale=-2:1000:flags=lanczos,crop=1080:1000:376:0,$SH[fg];[bg][fg]overlay=0:390,$Z" -t 3.5 -an -c:v libx264 -crf 16 -pix_fmt yuv420p v/1.mp4
# 2. La chute : vraie courbe LVMH qui crève le plancher, le mec pas content en incrustation pendant la descente
ff -i chart.mp4 -i $C/loup-20-tete-dans-les-mains.mp4 -filter_complex "[1]setpts=4*PTS+1.2/TB,scale=840:-2:flags=lanczos,$SH,pad=iw+12:ih+12:6:6:white,fps=30,tpad=start_mode=clone:stop_mode=clone:stop_duration=4[p];[0][p]overlay=114:330:enable='gte(t,1.2)',setsar=1" -t 4.0 -c:v libx264 -crf 16 -pix_fmt yuv420p v/2.mp4
# 3. Le coup de grâce
ff -i $C/loup-28-grimace-cave.mp4 -vf "scale=-2:1440:flags=lanczos,crop=1080:1440:100:0,$SH,$Z" -t 3.1 -an -c:v libx264 -crf 16 -pix_fmt yuv420p v/3.mp4
# 4. La question
ff -i $C/loup-24-sourire-camera.mp4 -vf "setpts=1.4*PTS,scale=-2:1440:flags=lanczos,crop=1080:1440:640:0,$SH,$Z" -t 2.8 -an -c:v libx264 -crf 16 -pix_fmt yuv420p v/4.mp4
DUR=(3.5 4.0 3.1 2.8); N=${#DUR[@]}; IN=""; FC=""; prev="[0]"; acc=0; SW=(0)
for i in $(seq 0 $((N-1))); do IN="$IN -i v/$((i+1)).mp4"; done
for i in $(seq 1 $((N-1))); do acc=$(echo "$acc+${DUR[$((i-1))]}-$T" | bc); SW+=($(echo "$acc+$T/2" | bc -l)); FC="$FC$prev[$i]xfade=transition=fade:duration=$T:offset=$acc[x$i];"; prev="[x$i]"; done
TOT=$(echo "$acc+${DUR[$((N-1))]}" | bc); SW+=($TOT)
ff $IN -filter_complex "${FC%;}" -map "$prev" -c:v libx264 -crf 15 -pix_fmt yuv420p v/track.mp4
OVI=""; OF="color=c=black:s=1080x1920:r=30:d=$TOT[bg];[bg][0]overlay=0:240[b0];"; last="[b0]"
for k in $(seq 1 $N); do OVI="$OVI -i ov_$k.png"; OF="$OF$last[$k]overlay=0:0:enable='gte(t,${SW[$((k-1))]})*lt(t,${SW[$k]})'[b$k];"; last="[b$k]"; done
ff -i v/track.mp4 $OVI -f lavfi -i anullsrc=r=48000:cl=stereo -filter_complex "${OF}${last}format=yuv420p[o]" -map "[o]" -map $((N+1)):a -t $TOT -c:v libx264 -preset slow -crf 17 -c:a aac -movflags +faststart meme.mp4
echo "durée $TOT s"
