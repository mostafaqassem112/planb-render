cd /workspaces/planb-render; . ./scenes.sh
for n in 1 2 3 4; do rm -rf out/full$n; blender -b -P blender/build_scene.py -- $(sc $n) --out out/full$n --samples 1 --width 1440 --height 2560 > out/full$n.log 2>&1; echo done $n >> out/progress.txt; done
