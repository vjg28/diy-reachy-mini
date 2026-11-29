#!/usr/bin/env bash
# Makes the README GIFs in media/gif/ from the phone originals (not in the repo).
#   ORIG=~/Downloads bash tools/readme_art/make_gifs.sh
# 2:3 frames, 560 px wide, 10 fps, light denoise and ordered dither, ~6 MB each.
# The three README GIFs are framed alike: the robot (head top to base) fills ~64% of the height,
# centred, with its base at ~90% from the top. Crop boxes are in source pixels (after rotation).
set -euo pipefail
ORIG=${ORIG:-$HOME/Downloads}
OUT=media/gif

gif() { # source start seconds output crop(x:y:w, height = w*3/2) [extra filters]
  IFS=: read -r cx cy cw <<<"$5"
  ffmpeg -v error -y -ss "$2" -t "$3" -i "$ORIG/$1" -vf \
    "crop=$cw:$((cw*3/2)):$cx:$cy,${6:+$6,}hqdn3d=3:3:6:6,fps=10,scale=560:840:flags=lanczos,split[a][b];[a]palettegen=max_colors=192:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle" \
    -loop 0 "$OUT/$4"
  echo "$4 $(( $(stat -f %z "$OUT/$4") / 1024 )) KB"
}

# The README row: emotions, face tracking, wakes up. All three are framed alike.
# Emotions: the first 7 s of the owner's emotions post on X. Warm room light, cooled a little to match the wake-up clip.
gif reachy_emotions_tweet.mp4 0 7 emotions.gif 5:224:1130 "colorbalance=rs=-0.04:bs=0.04:rm=-0.04:bm=0.08:rh=-0.02:bh=0.04"
# Face tracking: the phone moves around the robot and its head keeps turning to face it.
# The camera is handheld, so the crop follows the robot: x and y are piecewise-linear in t (measured from the green body).
# Same colour fix as the emotions clip plus a little brightening; extra denoise keeps the moving background near 7 MB.
gif IMG_4238.MOV 91.2 5.6 face-tracking.gif "'199+80*clip((t-0.5)/0.5,0,1)+89*clip((t-1)/0.3,0,1)+12*clip((t-1.3)/2.5,0,1)-121*clip((t-3.8)/0.3,0,1)-138*clip((t-4.1)/0.5,0,1)+51*clip((t-4.6)/0.4,0,1)-31*clip((t-5)/2,0,1)':'263-45*clip((t-0.6)/0.7,0,1)-60*clip((t-1.3)/2.3,0,1)+110*clip((t-3.6)/0.6,0,1)-110*clip((t-4.2)/0.4,0,1)+30*clip((t-4.6)/0.7,0,1)-30*clip((t-5.3)/1,0,1)':1050" "eq=gamma=1.12,colorbalance=rs=-0.04:bs=0.04:rm=-0.04:bm=0.08:rh=-0.02:bh=0.04,hqdn3d=6:6:12:12"
# Wake-up: the owner's wake-up post on X.
gif reachy_wake_tweet.mp4 0 7.6 sleep-wake.gif 3:149:1061

# Not in the README: nod-and-look.gif is used by media/gallery.json.
# this clip came out bright, cool and washed out: bring it in line with the other robot GIFs
gif IMG_4231.MOV 26.7 4 nod-and-look.gif 0:207:1080 "eq=gamma=0.8:contrast=1.08:saturation=1.35,colorbalance=rs=0.04:bs=-0.04:rm=0.06:bm=-0.06:rh=0.04:bh=-0.04"
