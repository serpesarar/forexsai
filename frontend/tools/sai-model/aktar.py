import sys,base64,io,json
from PIL import Image
src,pub,ts=sys.argv[1:4]; PPU=8; X0,Y0=-3,-2
names={'kuyruk':'tail','uzak':'farBack','uzak2':'farFront','govde':'body','yakin':'nearBack','yakin2':'nearFront','kafa':'head','kulak':'ear','boynuz':'horn'}
rows=[];tot=[0,0]
for k,n in names.items():
    im=Image.open(f'{src}/{k}.png'); x0,y0,x1,y1=im.getbbox()
    x0,y0=x0//8*8,y0//8*8; x1,y1=-(-x1//8)*8,-(-y1//8)*8
    c=im.crop((x0,y0,min(x1,im.width),min(y1,im.height)))
    if c.size!=(x1-x0,y1-y0):
        d=Image.new('RGBA',(x1-x0,y1-y0)); d.paste(c,(0,0)); c=d
    c.save(f'{pub}/{n}.webp',quality=88,method=6,alpha_quality=95); import os; tot[0]+=os.path.getsize(f'{pub}/{n}.webp')
    b=io.BytesIO(); c.resize((max(1,c.width*2//PPU),max(1,c.height*2//PPU)),Image.LANCZOS).save(b,'WEBP',quality=80,method=6); tot[1]+=len(b.getvalue())
    rows.append(f'  {n}: {{ box: [{x0//PPU+X0}, {y0//PPU+Y0}, {(x1-x0)//PPU}, {(y1-y0)//PPU}], small: "data:image/webp;base64,{base64.b64encode(b.getvalue()).decode()}" }},')
open(ts,'w').write('/**\n * Üretilmiş dosya, elle düzenlenmez. Sai\'nin üç boyutlu modelinden çıkan parçalar: çizim birimindeki yeri [x, y, en, boy]\n * ve küçük boylar için gömülü resmi. Büyük resimler public/maskot içindedir.\n */\nexport const SAI_SPRITES = {\n'+'\n'.join(rows)+'\n} as const;\n')
print(tot)
