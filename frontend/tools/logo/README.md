# ForexSAI logosu

Gergedan başı; büyük boynuzu yükselen bir mum (gövde + fitil). Tek kaynak `uret.py`:

    python3 tools/logo/uret.py

Site simgelerini `public/logo` içine, iOS/Android simgelerini ve açılış ekranını da klasörler varsa yerlerine yazar.
48 piksel ve altında sade çizim (ikinci boynuz ve ayrıntılar yok) kullanılır.

- `mark.svg`: zeminsiz logo (üst menü)
- `icon*.{svg,png}`, `apple-touch-icon.png`, `maskable-512.png`: sekme ve ana ekran simgeleri
- `eposta.png`: e-postaların başındaki logo
- `paylasim.png`: bağlantı paylaşılınca çıkan görsel (1200×630); `paylasim.py` ile üretilir
