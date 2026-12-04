cd /workspaces/planb-render; . ./scenes.sh
while pgrep -f "out/full1" > /dev/null; do sleep 5; done
echo done 1 >> out/progress.txt
for n in 2 3 4; do rm -rf out/full$n; blender -b -P blender/build_scene.py -- $(sc $n) --out out/full$n --samples 1 --width 1440 --height 2560 > out/full$n.log 2>&1; echo done $n >> out/progress.txt; done
