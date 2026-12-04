cd /workspaces/planb-render; . ./scenes.sh
rm -f out/progress.txt
for n in 2 3 4; do rm -rf out/full$n; blender -b -P blender/build_scene.py -- $(sc $n) --out out/full$n --samples 1 --width 1440 --height 2560 > out/full$n.log 2>&1; echo done $n >> out/progress.txt; ffmpeg -y -loglevel error -framerate 24 -i out/full$n/frames/f_%04d.png -vf scale=1080:1920:flags=lanczos -c:v libx264 -crf 14 -preset veryfast -pix_fmt yuv420p out/w$n.mp4; echo enc $n >> out/progress.txt; done
