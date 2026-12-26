"""Compose docs/screenshots/hero.png from the captured screenshots."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont
D="docs/screenshots/"
def card(p, r=12):
    im=Image.open(D+p).convert("RGBA"); m=Image.new("L",im.size,0)
    ImageDraw.Draw(m).rounded_rectangle((0,0,*im.size),r,fill=255); im.putalpha(m); return im
def paste(bg, im, xy, blur=28, off=18):
    sh=Image.new("RGBA",(im.width+blur*4,im.height+blur*4),(0,0,0,0))
    ImageDraw.Draw(sh).rounded_rectangle((blur*2,blur*2,blur*2+im.width,blur*2+im.height),14,fill=(0,0,0,150))
    sh=sh.filter(ImageFilter.GaussianBlur(blur)); bg.alpha_composite(sh,(xy[0]-blur*2,xy[1]-blur*2+off)); bg.alpha_composite(im,xy)
W,H=1600,1000
bg=Image.new("RGBA",(W,H)); d=ImageDraw.Draw(bg)
a,b=(28,32,58),(124,72,110)
for y in range(H):
    t=y/H; d.line([(0,y),(W,y)],fill=tuple(int(a[i]+(b[i]-a[i])*t) for i in range(3))+(255,))
glow=Image.new("RGBA",(W,H),(0,0,0,0)); ImageDraw.Draw(glow).ellipse((900,-300,1900,600),fill=(255,140,120,90))
bg.alpha_composite(glow.filter(ImageFilter.GaussianBlur(160)))
main=card("main.png"); prefs=card("preferences.png").resize((624,448),Image.LANCZOS)
paste(bg,main,((W-main.width)//2-90,150)); paste(bg,prefs,(W-624-60,H-448-50))
f=lambda s:ImageFont.truetype("/System/Library/Fonts/SFNS.ttf",s)
d=ImageDraw.Draw(bg); d.text((W//2,62),"DART Recording Stitcher",font=f(48),fill="white",anchor="mm")
d.text((W//2,110),"Rebuild segmented court recordings locally. Nothing leaves your machine.",font=f(22),fill=(230,225,240),anchor="mm")
bg.convert("RGB").save(D+"hero.png",optimize=True)
