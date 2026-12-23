#!/usr/bin/env bash
# film.sh lock|auto MODEL   Records show.py on a real (virtual) 4K screen: the letter top left, the two companies' screens on the right, the terminal below.
set -euo pipefail; cd "$(dirname "$0")/.."
sudo apt-get install -y -qq --no-install-recommends xvfb xterm ffmpeg xdotool x11-xserver-utils fonts-inter fonts-jetbrains-mono adwaita-icon-theme dmz-cursor-theme >/dev/null
out/venv/bin/pip -q install playwright
Xvfb :7 -screen 0 3840x2160x24 >/dev/null 2>&1 & export DISPLAY=:7 XCURSOR_THEME=DMZ-Black XCURSOR_SIZE=48; sleep 2; xsetroot -solid '#0d0d0d'
export FILM=1 FILM_T0=$(date +%s.%N)
ffmpeg -y -loglevel error -stats_period 20 -progress out/ffmpeg.log -f x11grab -framerate 30 -video_size 3840x2160 -i :7 -c:v libx264 -preset ultrafast -crf 12 -pix_fmt yuv420p "out/film-$1.mp4" < /dev/null & F=$!
[ "$1" = lock ] && { G=156x20+0+1440 S=20; export WRAP=104; } || { G=128x33+0+0 S=24; export WRAP=118; }
xterm -geometry $G -fa 'JetBrains Mono' -fs $S -bg '#0d0d0d' -fg '#ececec' -b 24 -bw 0 +sb -xrm 'XTerm*color1:#ff7a66' -xrm 'XTerm*color9:#ff7a66' -xrm 'XTerm*color2:#5fd39a' -xrm 'XTerm*color10:#5fd39a' -xrm 'XTerm*color3:#f0c060' -xrm 'XTerm*color11:#f0c060' -xrm 'XTerm*cursorColor:#0d0d0d' \
  -e bash -c "printf '\033[?25l'; out/venv/bin/python demo/show.py $1 $2 2> out/film-$1.err; echo \$? > out/film-$1.exit; sleep 2" || true
kill -INT $F; wait $F || true; tail -n 12 out/ffmpeg.log; tail -n 30 "out/film-$1.err"; exit "$(cat "out/film-$1.exit")"
