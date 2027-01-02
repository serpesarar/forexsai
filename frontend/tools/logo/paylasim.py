"""Bağlantı paylaşılınca çıkan görsel (1200×630). Önce `next build` gerekir: sitenin yazı tipleri oradan alınır.
Kullanım: python3 tools/logo/paylasim.py <cikti.html>  (sonra tarayıcıda 1200×630 ekran görüntüsü alınır)"""
import base64, glob, re, sys
css = ''.join(open(c).read() for c in glob.glob('.next/static/css/*.css'))
faces = [f for f in dict.fromkeys(re.findall(r'@font-face\s*\{[^}]*\}', css)) if 'u+00??' in f and re.search('Gabarito|Figtree', f)]
def inline(f):
    name = re.search(r'media/([^)]+)\)', f).group(1)
    data = base64.b64encode(open('.next/static/media/'+name, 'rb').read()).decode()
    return re.sub(r'url\([^)]+\)', f'url(data:font/woff2;base64,{data})', f)
name = lambda n: re.search(rf'__{n}_[a-z0-9]+', ''.join(faces)).group(0)
mark = open('public/logo/mark.svg').read()
open(sys.argv[1], 'w').write(f'''<!doctype html><meta charset=utf-8><style>{''.join(map(inline, faces))}
*{{margin:0;box-sizing:border-box}}
body{{width:1200px;height:630px;overflow:hidden;display:flex;align-items:center;gap:60px;padding-left:96px;color:#f4f6ff;background:radial-gradient(circle at 25% 46%,#17577a 0,#0b1b33 36%,#04060c 74%)}}
svg{{width:390px;height:423px;flex:none}}
h1{{font:800 122px/1 {name('Gabarito')};letter-spacing:-3px}} b{{font-weight:800;color:#22d3ee}}
p{{font:500 38px/1.35 {name('Figtree')};color:#b4bdd6;margin-top:22px}}
</style>{mark}<div><h1>Forex<b>SAI</b></h1><p>Six models,<br>one calm answer.</p></div>''')
