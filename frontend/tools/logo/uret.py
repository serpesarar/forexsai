"""ForexSAI logosu: tek kaynak. Site, telefon, e-posta ve uygulama simgelerinin hepsini üretir.

Kullanım (frontend klasöründen): python3 tools/logo/uret.py
Gerekenler: Pillow, rsvg-convert.
"""
import glob, io, os, subprocess
from PIL import Image

G=lambda i,a,b,x1=0,y1=0,x2=0,y2=1:f'<linearGradient id="{i}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'
DEF='<defs><radialGradient id="bg" cx=".76" cy=".27" r=".95"><stop offset="0" stop-color="#17577a"/><stop offset=".42" stop-color="#0b1b33"/><stop offset="1" stop-color="#050713"/></radialGradient>'+''.join([
 G('hl','#c9fbff','#4fdcf7'),G('hr','#35cdf0','#0677a8'),G('wk','#ffffff','#a9f5ff'),
 G('f1','#ffffff','#f3f5ff',0,0,1,1),G('f2','#f0f3ff','#cdd5f2',0,0,1,1),G('f3','#c9d0f0','#a5abdf'),G('f4','#b4b7e6','#8886d2'),G('f5','#a7a8de','#7f7acb',1,0,0,1),G('f6','#7a70d0','#4a3fa0'),G('e1','#ffffff','#d5dbf5'),G('sh','#2fc4e8','#0a7fae')])+'</defs>'
P=lambda p,f:f'<path d="M{p}Z" fill="url(#{f})" stroke="url(#{f})" stroke-width="1" stroke-linejoin="round"/>'
def mark(small=False):
    s='<path d="M324 290 C353 250 367 206 369 157 L412 150 C418 206 408 262 388 312Z" fill="url(#hl)"/><path d="M411 150 L455 143 C473 206 472 268 452 332 L386 312 C408 258 417 206 411 150Z" fill="url(#hr)"/><path d="M399 155 C397 112 389 80 374 46 C409 78 428 110 430 150Z" fill="url(#wk)"/>'
    if not small: s+='<path d="M236 214 C254 192 268 164 276 130 C298 168 308 216 304 272Z" fill="url(#sh)"/>'
    s+=P('188 180 L110 216 L94 160 L104 118 L128 104 L158 130','e1')
    if not small: s+='<path d="M124 196 L112 158 L117 136 L130 128 L146 146 L160 180Z" fill="#5a50b4"/>'
    s+=P('184 176 L246 212 L292 260 L338 281 L302 302 L206 292','f1')+P('110 214 L184 176 L206 292','f2')+P('338 281 L440 318 L466 350 L374 358 L302 302','f2')
    s+=P('206 292 L302 302 L374 358 L312 424 L234 394','f3')+P('374 358 L466 350 L458 404 L418 402 L394 431 L312 424','f4')
    s+=P('66 298 L110 214 L206 292 L234 394 L148 376','f5')+P('66 298 L148 376 L234 394 L250 480 L150 486 L62 424','f6')
    s+='<path d="M244 288 L332 305 L308 333 L272 329Z" fill="#070b18"/>'
    if not small: s+='<path d="M290 303 L318 308 L304 323 L288 320Z" fill="#6feaff"/><path d="M440 347 L455 352 L441 362Z" fill="#3f3796"/>'
    return s

def svg(inner, back='', vb='0 0 512 512'):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}">{DEF}{back}{inner}</svg>'

def at(k, small=False, dy=0):
    return f'<g transform="translate(256 {256+dy}) scale({k}) translate(-266 -266)">{mark(small)}</g>'

def png(code, w, h=None):
    out = subprocess.run(['rsvg-convert', '-w', str(w), '-h', str(h or w)], input=code.encode(), stdout=subprocess.PIPE, check=True).stdout
    return Image.open(io.BytesIO(out)).convert('RGBA')

FULL = '<rect width="512" height="512" fill="url(#bg)"/>'
ROUND = '<rect width="512" height="512" rx="114" fill="url(#bg)"/>'
CIRCLE = '<circle cx="256" cy="256" r="256" fill="url(#bg)"/>'
MARK_BOX = '52 36 424 460'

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
            f'<g transform="translate({w/2} {h/2}) scale({k}) translate(-264 -266)">{mark()}</g>')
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
