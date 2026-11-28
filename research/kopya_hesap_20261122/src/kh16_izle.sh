#!/bin/bash
# KH-16/17 izleyici: data/raw'a YENİ hesap dosyası (<sayısal id>_*.csv) düşünce otomatik test hattını, yeni/değişen aday_*.csv düşünce
# ön süzgeci koşar ve çıkar (bildirim için).
cd "$(dirname "$0")/.."
hesaplar() { ls data/raw/ 2>/dev/null | grep -E '^[0-9]+_.*\.(csv|htm|html)$' | cut -d_ -f1 | sort -u; }
adaylar() { ls -l data/raw/aday_*.csv 2>/dev/null | grep -v sablon | md5; }
bilinen=$(hesaplar); aday0=$(adaylar)
echo "$(date -u '+%F %H:%M') izleyici başladı; bilinen hesaplar: $(echo $bilinen | tr '\n' ' ')"
while true; do
  yeni=$(comm -13 <(echo "$bilinen") <(hesaplar))
  if [ -n "$yeni" ]; then
    sleep 60
    echo "$(date -u '+%F %H:%M') yeni hesap(lar): $yeni"
    python3 src/kh16_otomatik.py $yeni 2>&1 | grep -v -i warn
    exit 0
  fi
  if [ "$(adaylar)" != "$aday0" ]; then
    sleep 30
    echo "$(date -u '+%F %H:%M') aday listesi değişti"
    python3 src/kh17_aday_puan.py 2>&1 | grep -v -i warn
    exit 0
  fi
  sleep 300
done
