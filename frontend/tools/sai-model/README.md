# Sai'nin modeli

Gerekenler: Python 3, numpy, Pillow. `frontend` klasöründen:

    mkdir -p /tmp/sai /tmp/sai-ikon
    python3 tools/sai-model/model.py 8 /tmp/sai
    python3 tools/sai-model/aktar.py /tmp/sai public/maskot components/feedback/saiSprites.ts
    python3 tools/sai-model/model.py 14 /tmp/sai-ikon kafa,kulak,boynuz
    python3 tools/sai-model/ikon.py public /tmp/sai-ikon
    python3 tools/sai-model/uygulama.py . /tmp/sai /tmp/sai-ikon   # iOS/Android ikonu ve açılış ekranı (ios, android klasörleri varsa)

Biçim `body`, `head`, `horn` gibi işlevlerde, renk `MAT` tablosunda, ışık `env` içindedir. Eklem yerleri değişirse `components/feedback/saiShape.ts` de güncellenir.
