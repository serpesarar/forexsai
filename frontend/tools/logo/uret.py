"""ForexSAI logosu: tek kaynak. Site, telefon, e-posta ve uygulama simgelerinin hepsini üretir.

Kullanım (frontend klasöründen): python3 tools/logo/uret.py
Gerekenler: Pillow, rsvg-convert.
"""
import glob, io, os, subprocess
from PIL import Image

G=lambda i,a,b,x1=0,y1=0,x2=0,y2=1:f'<linearGradient id="{i}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'
DEF='<defs><radialGradient id="bg" cx=".76" cy=".27" r=".95"><stop offset="0" stop-color="#17577a"/><stop offset=".42" stop-color="#0b1b33"/><stop offset="1" stop-color="#050713"/></radialGradient>'+''.join([
 G('hc','#d6fcff','#45d6f5',0,0,.2,1),G('hd','#37cff1','#0677a8'),G('wk','#ffffff','#a9f5ff'),G('sh','#2fc4e8','#0a7fae'),
 G('sf','#ffffff','#b9bfe6'),G('sm','#ffffff','#8f88d8',.35,0,.6,1),G('sn','#8d85d6','#4c419f')])+'</defs>'
HEAD='M58 410 C44 314 70 220 146 184 C204 158 252 186 288 230 C316 262 352 270 398 284 C450 300 482 330 478 372 C473 418 430 440 374 440 C330 440 298 428 264 434 C250 452 250 472 258 492 C186 508 88 488 58 410Z'
def mark(small=False):
    """small: 48 piksel ve altı; ikinci boynuz, kulak içi ve ağız yok, göz daha büyük"""
    full=lambda x: '' if small else x
    k=1.35 if small else 1.12
    return ('<path d="M320 300 C356 262 372 212 372 168 Q372 156 384 155 L426 149 C428 212 416 270 392 322Z" fill="url(#hc)"/><path d="M412 151 L446 146 Q457 145 460 156 C474 214 472 278 452 338 L384 318 C408 262 418 208 412 151Z" fill="url(#hd)"/>'
     '<path d="M401 158 C400 122 392 94 380 68 Q379 59 387 64 C413 88 428 116 430 153Z" fill="url(#wk)"/>'
     +full('<path d="M238 220 C256 196 266 172 272 146 Q277 136 284 147 C304 184 312 228 304 276Z" fill="url(#sh)"/>')
     +'<path d="M112 222 C74 170 80 114 110 98 C148 88 184 128 196 186Z" fill="url(#sf)"/>'
     +full('<path d="M130 194 C104 158 106 130 121 121 C143 119 161 150 168 180Z" fill="#7a70d0"/>')
     +f'<clipPath id="ch"><path d="{HEAD}"/></clipPath><path d="{HEAD}" fill="url(#sm)"/>'
     '<g clip-path="url(#ch)"><path d="M40 250 C90 262 104 330 150 378 C184 412 222 430 264 434 L264 520 L30 520Z" fill="url(#sn)" opacity=".9"/><path d="M500 344 C440 330 398 352 384 396 C378 420 384 436 392 450 L500 450Z" fill="#fff" opacity=".22"/></g>'
     +f'<g transform="translate(290 318) scale({k})"><ellipse rx="17" ry="21" fill="#0b1020"/><ellipse cy="9" rx="10" ry="8" fill="#22b8dc" opacity=".75"/><circle cx="6" cy="-8" r="6" fill="#fff"/></g>'
     +full('<ellipse cx="448" cy="348" rx="8" ry="6.5" transform="rotate(25 448 348)" fill="#4a3fa0"/><path d="M392 400 Q426 410 452 386" stroke="#4a3fa0" stroke-width="8" stroke-linecap="round" fill="none"/>'))

def svg(inner, back='', vb='0 0 512 512'):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{DEF}{back}{inner}</svg>'

def at(k, small=False, dy=0):
    return f'<g transform="translate(256 {256+dy}) scale({k}) translate(-266 -272)">{mark(small)}</g>'

def png(code, w, h=None):
    out = subprocess.run(['rsvg-convert', '-w', str(w), '-h', str(h or w)], input=code.encode(), stdout=subprocess.PIPE, check=True).stdout
    return Image.open(io.BytesIO(out)).convert('RGBA')

FULL = '<rect width="512" height="512" fill="url(#bg)"/>'
ROUND = '<rect width="512" height="512" rx="114" fill="url(#bg)"/>'
CIRCLE = '<circle cx="256" cy="256" r="256" fill="url(#bg)"/>'
MARK_BOX = '46 58 440 440'

def save(im, path, alpha=True):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    (im if alpha else im.convert('RGB')).save(path, optimize=True)

def site(pub='public'):
    open(pub+'/logo/mark.svg', 'w').write(svg(mark(), '', MARK_BOX))
    open(pub+'/logo/icon.svg', 'w').write(svg(at(1.1, True), ROUND))
    for n in (16, 32, 48):
        save(png(svg(at(1.1, True), ROUND), n), f'{pub}/logo/icon-{n}.png')
    for n in (192, 512):
        save(png(svg(at(.94), ROUND), n), f'{pub}/logo/icon-{n}.png')
    save(png(svg(at(.72), FULL), 512), pub+'/logo/maskable-512.png', False)
    save(png(svg(at(.94), FULL), 180), pub+'/logo/apple-touch-icon.png', False)
    save(png(svg(at(.94), ROUND), 256), pub+'/logo/eposta.png')
    # Adresi sabit bilinen eski yollar: tarayıcılar ve gönderilmiş e-postalar bunları ister
    save(png(svg(at(.94), FULL), 1024), pub+'/logo.png', False)
    save(png(svg(at(.94), FULL), 180), pub+'/apple-touch-icon.png', False)
    for n in (16, 32):
        save(png(svg(at(1.1, True), ROUND), n), f'{pub}/favicon-{n}x{n}.png')
    for n in (192, 512):
        save(png(svg(at(.94), ROUND), n), f'{pub}/android-chrome-{n}x{n}.png')
    ico = [png(svg(at(1.1, True), ROUND), n) for n in (48, 32, 16)]
    ico[0].save(pub+'/favicon.ico', sizes=[(48, 48), (32, 32), (16, 16)], append_images=ico[1:])

def splash(w, h, size):
    """Koyu zemin, ortada hafif ışık ve logo. size: logonun genişliği (piksel)"""
    k = size/424; g = size*1.5
    body = (f'<defs><radialGradient id="g"><stop offset="0" stop-color="#17688c" stop-opacity=".55"/><stop offset=".5" stop-color="#123a63" stop-opacity=".2"/><stop offset="1" stop-color="#04060c" stop-opacity="0"/></radialGradient></defs>'
            f'<rect width="{w}" height="{h}" fill="#04060c"/><circle cx="{w/2}" cy="{h/2}" r="{g}" fill="url(#g)"/>'
            f'<g transform="translate({w/2} {h/2}) scale({k}) translate(-266 -272)">{mark()}</g>')
    return png(svg(body, '', f'0 0 {w} {h}'), w, h)

def apps(root='.'):
    ios, res = root+'/ios/App/App/Assets.xcassets/', root+'/android/app/src/main/res/'
    if os.path.isdir(ios):
        save(png(svg(at(.94), FULL), 1024), ios+'AppIcon.appiconset/AppIcon-512@2x.png', False)
        s = splash(2732, 2732, 400)
        for n in ('', '-1', '-2'): save(s, f'{ios}Splash.imageset/splash-2732x2732{n}.png', False)
    if os.path.isdir(res):
        for f in glob.glob(res+'drawable*/splash.png'):
            w, h = Image.open(f).size; save(splash(w, h, min(w, h)*.31), f, False)
        for f in glob.glob(res+'mipmap-*/ic_launcher.png'):
            d = os.path.dirname(f); n = Image.open(f).width; small = n < 72
            save(png(svg(at(1.0 if small else .94, small), ROUND), n), f)
            save(png(svg(at(.8, small), CIRCLE), n), d+'/ic_launcher_round.png')
            q = Image.open(d+'/ic_launcher_foreground.png').width
            save(png(svg(at(.56)), q), d+'/ic_launcher_foreground.png')

if __name__ == '__main__':
    site(); apps()
