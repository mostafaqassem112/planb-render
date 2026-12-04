cd /workspaces/planb-render; . ./scenes.sh
for t in "2 150" "3 150" "4 130" "4 60"; do set -- $t
 timeout 40 blender -b -P blender/build_scene.py -- $(sc $1) --out out/q$1_$2 --samples 1 --width 540 --height 960 --still $2 2>&1 | grep -E "Traceback|Error:|line [0-9]|BLINKS"
done
