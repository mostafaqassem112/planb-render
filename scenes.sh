# usage: scene N [extra args]
cd /workspaces/planb-render
sc() { n=$1; shift
case $n in
1) A="--duration 11.875 --talk0 73 --seed 11 --cam -0.07,0.97,3.75,-0.07,1.0,3.5 --tint 1,1,1";;
2) A="--duration 14.375 --talk0 37 --seed 22 --cam 0,1.12,1.7,0,1.2,1.35 --tint 1,0.97,0.95 --kf uarm_near@1=0,uarm_near@50=0,uarm_near@80=-25,uarm_near@150=-27,uarm_near@220=-23,uarm_near@300=-25,uarm_near@335=0,farm_near@1=0,farm_near@50=0,farm_near@80=-110,farm_near@150=-114,farm_near@220=-106,farm_near@300=-110,farm_near@335=0";;
3) A="--duration 12.6 --talk0 37 --seed 33 --cam 0.1,0.98,2.9,0.1,1.0,2.7 --tint 0.5,0.6,0.92 --headroll 1:0,40:0,95:-7,200:-7,262:-3,302:-3 --shadowfile art/painted_ibn/shadow_long.png --shade 0.30,0.58,0.5,1.0,0.0,0.01,0.03";;
4) A="--duration 10.5 --talk0 29 --seed 44 --cam 0.03,1.4,1.1,-0.03,1.42,0.85 --tint 0.98,0.9,0.95 --blinkx 200 --headroll 1:0,60:2.5,100:-4,160:-4,205:2,252:0 --sad 105,155";;
esac
echo "--character art/painted_ibn --engine EEVEE --mouth data/mouth_s$n.json --bg art/painted_ibn/bg$n.png $A"
}
