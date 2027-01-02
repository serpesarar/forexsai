# Sai'nin modeli

Gerekenler: Python 3, numpy, Pillow. `frontend` klasöründen:

    mkdir -p /tmp/sai
    python3 tools/sai-model/model.py 8 /tmp/sai
    python3 tools/sai-model/aktar.py /tmp/sai public/maskot components/feedback/saiSprites.ts

Biçim `body`, `head`, `horn` gibi işlevlerde, renk `MAT` tablosunda, ışık `env` içindedir. Eklem yerleri değişirse `components/feedback/saiShape.ts` de güncellenir.

Uygulama ve sekme simgeleri buradan değil, `tools/logo` klasöründen üretilir.
