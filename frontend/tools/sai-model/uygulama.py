"""iOS ve Android ikonları ile açılış ekranı. Kullanım: uygulama.py <frontend> <8'lik katmanlar> <14'lük katmanlar>"""
import glob, math, sys
from PIL import Image, ImageDraw
root, tam, kafa = sys.argv[1:4]
BG = (4, 6, 12)
FULL = ['kuyruk', 'uzak', 'uzak2', 'govde', 'yakin', 'yakin2', 'kafa', 'kulak', 'boynuz']

def sai(src, names, U):
    L = [Image.open(f'{src}/{k}.png').convert('RGBA') for k in names]
    c = Image.new('RGBA', L[0].size)
    for i in L: c.alpha_composite(i)
    S = 3; f = Image.new('RGBA', (c.width*S, c.height*S)); d = ImageDraw.Draw(f)
    P = lambda x, y: ((x+3)*U*S, (y+2)*U*S)
    def e(x, y, rx, ry, col): d.ellipse([*P(x-rx, y-ry), *P(x+rx, y+ry)], fill=col)
    e(49.6, 41, 3.7, 4.9, (11, 16, 32, 255))
    for i in range(24):
        r = 3-.11*i; e(49.6, 43.3, r*.9, r*.7, (11+int(.95*i), 16+int(6.2*i), 32+int(6.7*i), 255))
    e(50.7, 39, 1.25, 1.5, (255, 255, 255, 255)); e(48.3, 43, .5, .5, (255, 255, 255, 210))
    for i in range(241):
        t = i/240; e((1-t)**2*57+2*t*(1-t)*64+t*t*71.4, (1-t)**2*57+2*t*(1-t)*62.4+t*t*56.7, 1, 1, (11, 16, 32, 235))
    c.alpha_composite(f.resize(c.size, Image.LANCZOS))
    return c.crop(c.getbbox())

def fit(im, w):
    return im.resize((round(w), round(im.height*w/im.width)), Image.LANCZOS)

def glow(w, h, r, k):
    """Ortada yumuşak camgöbeği ışık; bant izi olmasın diye küçük çizip büyütmez."""
    bg = Image.new('RGB', (w, h), BG); R = int(r); cx, cy = w//2, h//2
    m = Image.radial_gradient('L').resize((2*R, 2*R), Image.BICUBIC)
    m = m.point(lambda v: int(255*k*max(0, 1-v/180)**1.8))
    bg.paste((20, 110, 138), (cx-R, cy-R), m)
    return bg

def center(bg, im):
    p = ((bg.width-im.width)//2, (bg.height-im.height)//2)
    bg.paste(im, p, im) if bg.mode == 'RGB' else bg.alpha_composite(im, p)
    return bg

body, head = sai(tam, FULL, 8), sai(kafa, ['kafa', 'kulak', 'boynuz'], 14)
ios, res = root+'/ios/App/App/Assets.xcassets/', root+'/android/app/src/main/res/'
icon = Image.open(root+'/public/logo.png').convert('RGB')
assert icon.size == (1024, 1024)
icon.save(ios+'AppIcon.appiconset/AppIcon-512@2x.png', optimize=True)
s = center(glow(2732, 2732, 520, .5), fit(body, 430))
for n in ('', '-1', '-2'): s.save(f'{ios}Splash.imageset/splash-2732x2732{n}.png', optimize=True)
for f in glob.glob(res+'drawable*/splash.png'):
    w, h = Image.open(f).size; m = min(w, h)
    center(glow(w, h, m*.42, .5), fit(body, m*.33)).save(f, optimize=True)
for f in glob.glob(res+'mipmap-*/ic_launcher.png'):
    d = f.rsplit('/', 1)[0]; n = Image.open(f).width
    icon.resize((n, n), Image.LANCZOS).save(f, optimize=True)
    # yuvarlak: köşegeni dairenin içinde kalacak boy
    N = 768; k = N*.86/math.hypot(head.width, head.height)
    r = center(glow(N, N, N*.6, .4), fit(head, head.width*k)).convert('RGBA')
    a = Image.new('L', (N*2, N*2)); ImageDraw.Draw(a).ellipse([0, 0, 2*N-1, 2*N-1], fill=255); r.putalpha(a.resize((N, N), Image.LANCZOS))
    r.resize((n, n), Image.LANCZOS).save(d+'/ic_launcher_round.png', optimize=True)
    # uyarlanır ikon: güvenli alan 66/108
    q = Image.open(d+'/ic_launcher_foreground.png').width; k = q*.605/math.hypot(head.width, head.height)
    center(Image.new('RGBA', (q, q)), fit(head, head.width*k)).save(d+'/ic_launcher_foreground.png', optimize=True)
