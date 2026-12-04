cd /workspaces/planb-render; . ./scenes.sh
i=0
for uf in "0 -100" "0 100" "-25 -110" "25 110"; do set -- $uf; i=$((i+1))
 timeout 40 blender -b -P blender/build_scene.py -- $(sc 2) --out out/tp$i --samples 1 --width 540 --height 960 --still 150 --kf uarm_near@1=$1,uarm_near@300=$1,farm_near@1=$2,farm_near@300=$2 2>&1 | grep -E "Traceback|Error:|line [0-9]"
done
ls out/tp*/frames
