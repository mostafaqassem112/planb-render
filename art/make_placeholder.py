# Generates a placeholder side-view swordsman ("Kian stand-in") as separate limb PNGs
# plus rig.json (joints + pivots). Real character art drops in by replacing this dir.
import json, os
from PIL import Image, ImageDraw, ImageFilter

OUT = os.path.join(os.path.dirname(__file__), 'placeholder')
os.makedirs(OUT, exist_ok=True)

SKIN=(214,170,130,255); SKIN_D=(190,145,105,255)
CLOTH=(60,52,58,255); CLOTH_D=(44,38,43,255)
PANTS=(50,44,52,255); PANTS_D=(38,33,40,255)
BOOT=(35,30,34,255)
STEEL=(180,186,196,255); GOLD=(200,160,60,255)
HAIR=(30,25,28,255)

def save(img, name):
    img.save(os.path.join(OUT, name))

def limb(w, h, draw_fn, blur=1):
    img = Image.new('RGBA', (w, h), (0,0,0,0))
    d = ImageDraw.Draw(img)
    draw_fn(d, w, h)
    if blur: img = img.filter(ImageFilter.GaussianBlur(blur))
    return img

# pivot convention: [px, py] pixel coords of the joint this limb rotates around.

# head (pivot = neck, bottom center)
save(limb(150,190, lambda d,w,h: (
    d.ellipse([15,10,w-15,h-45], fill=SKIN),
    d.pieslice([15,0,w-15,110], 180, 360, fill=HAIR),          # hair cap
    d.rectangle([w//2-22,h-50,w//2+22,h], fill=SKIN),          # neck
    d.ellipse([95,80,110,95], fill=(20,20,25,255)),            # eye (side view, one)
    d.polygon([(w-18,95),(w-2,105),(w-18,112)], fill=SKIN_D),  # nose
)), 'head.png')

# torso (pivot = hips, bottom center)
save(limb(240,320, lambda d,w,h: (
    d.rounded_rectangle([20,0,w-20,h-10], radius=40, fill=CLOTH),
    d.rectangle([20,h-60,w-20,h-10], fill=(90,70,40,255)),     # belt
    d.polygon([(w//2,10),(w//2+30,60),(w//2,110),(w//2-30,60)], fill=(80,40,40,255)),  # sash
)), 'torso.png')

def arm(color, fist=True):
    def f(d,w,h):
        d.rounded_rectangle([10,0,w-10,h-25], radius=25, fill=color)
        if fist: d.ellipse([8,h-45,w-8,h-5], fill=SKIN if color is CLOTH else SKIN_D)
    return f
save(limb(80,200, arm(CLOTH)), 'uarm_near.png')
save(limb(80,200, arm(CLOTH_D)), 'uarm_far.png')
save(limb(70,190, arm(SKIN)), 'farm_near.png')
save(limb(70,190, arm(SKIN_D)), 'farm_far.png')

def leg(color, boot=True):
    def f(d,w,h):
        d.rounded_rectangle([8,0,w-8,h-40], radius=22, fill=color)
        if boot: d.polygon([(4,h-70),(w-4,h-70),(w-4,h-8),(w+18,h-8),(w+18,h),(4,h)], fill=BOOT)
    return f
save(limb(95,230, leg(PANTS)), 'thigh_near.png')
save(limb(95,230, leg(PANTS_D)), 'thigh_far.png')
save(limb(85,240, leg(PANTS)), 'shin_near.png')
save(limb(85,240, leg(PANTS_D)), 'shin_far.png')

# sword (pivot = grip)
save(limb(46,430, lambda d,w,h: (
    d.rectangle([w//2-4,0,w//2+4,h-90], fill=STEEL),           # blade
    d.polygon([(w//2-4,0),(w//2+4,0),(w//2,-14)], fill=STEEL), # tip
    d.rectangle([2,h-92,w-2,h-78], fill=GOLD),                 # guard
    d.rounded_rectangle([w//2-7,h-78,w//2+7,h-12], radius=6, fill=(60,40,30,255)),  # grip
    d.ellipse([w//2-10,h-16,w//2+10,h], fill=GOLD),            # pommel
)), 'sword.png')

# mouth shapes (pivot = mouth center; placed on head)
for name,(ow,oh) in {'mouth_closed':(0,0),'mouth_mid':(20,10),'mouth_open':(22,26)}.items():
    def f(d,w,h,ow=ow,oh=oh):
        if ow==0: d.line([8,h//2,w-8,h//2], fill=(120,60,50,255), width=4)
        else: d.ellipse([w//2-ow//2,h//2-oh//2,w//2+ow//2,h//2+oh//2], fill=(90,30,30,255))
    save(limb(70,50,f,blur=0), name+'.png')

# joints in pixels on the assembled character, origin at character feet center, y up.
# character ~1024px tall. rig.json converts px->units using height_units/char_px.
CHAR_PX = 1024
J = {
  'hips':[0,470],'neck':[0,760],'head':[0,790],
  'shoulder_near':[72,725],'elbow_near':[88,555],
  'shoulder_far':[-72,725],'elbow_far':[-88,555],
  'hip_near':[22,470],'knee_near':[30,260],
  'hip_far':[-22,470],'knee_far':[-30,260],
  'hand_near':[95,395],'hand_far':[-95,395],
  'mouth':[32,812],
}
rig = {
 'char_px': CHAR_PX,
 'height_units': 1.8,
 'joints_px': J,
 'limbs': [
   {'name':'shin_far','file':'shin_far.png','bone':'shin_far','pivot_px':[42,14],'z':-0.05},
   {'name':'thigh_far','file':'thigh_far.png','bone':'thigh_far','pivot_px':[47,16],'z':-0.045},
   {'name':'farm_far','file':'farm_far.png','bone':'farm_far','pivot_px':[35,14],'z':-0.04},
   {'name':'uarm_far','file':'uarm_far.png','bone':'uarm_far','pivot_px':[40,16],'z':-0.035},
   {'name':'sword','file':'sword.png','bone':'sword','pivot_px':[23,352],'z':0.07},
   {'name':'torso','file':'torso.png','bone':'torso','pivot_px':[120,310],'z':0.0},
   {'name':'head','file':'head.png','bone':'head','pivot_px':[75,190],'z':0.02},
   {'name':'mouth_closed','file':'mouth_closed.png','bone':'mouth','pivot_px':[35,25],'z':0.03,'mouth':0},
   {'name':'mouth_mid','file':'mouth_mid.png','bone':'mouth','pivot_px':[35,25],'z':0.031,'mouth':1},
   {'name':'mouth_open','file':'mouth_open.png','bone':'mouth','pivot_px':[35,25],'z':0.032,'mouth':2},
   {'name':'shin_near','file':'shin_near.png','bone':'shin_near','pivot_px':[42,14],'z':0.05},
   {'name':'thigh_near','file':'thigh_near.png','bone':'thigh_near','pivot_px':[47,16],'z':0.055},
   {'name':'farm_near','file':'farm_near.png','bone':'farm_near','pivot_px':[35,14],'z':0.06},
   {'name':'uarm_near','file':'uarm_near.png','bone':'uarm_near','pivot_px':[40,16],'z':0.065},
 ],
 'bones': [
   {'name':'root','tail':'hips','dir':[0,-0.12],'parent':None},
   {'name':'torso','tail':'hips','head':'neck','parent':'root'},
   {'name':'head','tail':'neck','head':'head','parent':'torso'},
   {'name':'mouth','tail':'mouth','dir':[0.08,0.0],'parent':'head'},
   {'name':'uarm_near','tail':'shoulder_near','head':'elbow_near','parent':'torso'},
   {'name':'farm_near','tail':'elbow_near','head':'hand_near','parent':'uarm_near'},
   {'name':'sword','tail':'hand_near','dir':[0.02,-0.25],'parent':'farm_near'},
   {'name':'uarm_far','tail':'shoulder_far','head':'elbow_far','parent':'torso'},
   {'name':'farm_far','tail':'elbow_far','head':'hand_far','parent':'uarm_far'},
   {'name':'thigh_near','tail':'hip_near','head':'knee_near','parent':'root'},
   {'name':'shin_near','tail':'knee_near','dir':[0.0,-0.24],'parent':'thigh_near'},
   {'name':'thigh_far','tail':'hip_far','head':'knee_far','parent':'root'},
   {'name':'shin_far','tail':'knee_far','dir':[0.0,-0.24],'parent':'thigh_far'},
 ],
}
with open(os.path.join(OUT,'rig.json'),'w') as f: json.dump(rig,f,indent=1)
print('placeholder written to', OUT, len(os.listdir(OUT)), 'files')
