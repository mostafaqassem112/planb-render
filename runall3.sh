cd /workspaces/planb-render; . ./scenes.sh
blender -b -P blender/build_scene.py -- $(sc 3) --out out/full3 --samples 1 --width 1440 --height 2560 --fstart 28 > out/full3b.log 2>&1; echo done 3 >> out/progress.txt
rm -rf out/full4; blender -b -P blender/build_scene.py -- $(sc 4) --out out/full4 --samples 1 --width 1440 --height 2560 > out/full4.log 2>&1; echo done 4 >> out/progress.txt
