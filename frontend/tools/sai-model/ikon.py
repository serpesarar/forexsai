import sys
from PIL import Image, ImageDraw
pub,src=sys.argv[1:3]; U=14
L=[Image.open(f'{src}/{k}.png') for k in ('kafa','kulak','boynuz')]; c=Image.new('RGBA',L[0].size)
for i in L: c.alpha_composite(i)
S=3; f=Image.new('RGBA',(c.width*S,c.height*S)); d=ImageDraw.Draw(f); P=lambda x,y:((x+3)*U*S,(y+2)*U*S)
def e(x,y,rx,ry,col): a=P(x-rx,y-ry);b=P(x+rx,y+ry); d.ellipse([*a,*b],fill=col)
e(49.6,41,3.7,4.9,(11,16,32,255))
for i in range(24): r=3-.11*i; e(49.6,43.3,r*.9,r*.7,(11+int(.95*i),16+int(6.2*i),32+int(6.7*i),255))
e(50.7,39,1.25,1.5,(255,255,255,255)); e(48.3,43,.5,.5,(255,255,255,210))
for i in range(241):
    t=i/240; x,y=P((1-t)**2*57+2*t*(1-t)*64+t*t*71.4,(1-t)**2*57+2*t*(1-t)*62.4+t*t*56.7); r=1*U*S; d.ellipse([x-r,y-r,x+r,y+r],fill=(11,16,32,235))
c.alpha_composite(f.resize(c.size,Image.LANCZOS)); c=c.crop(c.getbbox())
N=1024; bg=Image.new('RGB',(N,N)); px=bg.load()
import math
for y in range(N):
    for x in range(N):
        k=max(0,1-math.hypot(x-560,y-460)/560)**1.6; px[x,y]=(4+int(8*k),6+int(38*k),12+int(48*k))
h=830; c=c.resize((int(c.width*h/c.height),h),Image.LANCZOS)
if c.width>850: c=c.resize((850,int(c.height*850/c.width)),Image.LANCZOS)
bg.paste(c,((N-c.width)//2,(N-c.height)//2),c)
bg.save(pub+'/logo.png',optimize=True)
bg.resize((180,180),Image.LANCZOS).save(pub+'/apple-touch-icon.png',optimize=True)
for n in(16,32): bg.resize((n,n),Image.LANCZOS).save(f'{pub}/favicon-{n}x{n}.png')
bg.resize((48,48),Image.LANCZOS).save(pub+'/favicon.ico',sizes=[(16,16),(32,32),(48,48)])
bg.resize((420,420)).save(src+'/ikon.png')
