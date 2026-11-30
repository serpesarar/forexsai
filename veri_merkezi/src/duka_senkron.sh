#!/bin/zsh
# Kutunun indirdiği Dukascopy bi5'leri her 3 saatte bir Mac'e çeker (2026-11-29). En fazla 6 gün; Mac uyanıkken çalışır.
cd "$(dirname "$0")/../.."
for i in $(seq 1 48); do
  date '+%F %T senkron başladı'
  python3 scripts/remote.py sh "set DUKA_OUT_DIR=C:\\forexsai_veri\\duka&& python veri_merkezi\\src\\duka_kutu_aktar.py yukle" 2>&1 | grep -E "dosya|FAIL" | tail -3
  .venv/bin/python veri_merkezi/src/duka_kutu_aktar.py al 2>&1 | grep -v "trailing slash" | tail -3
  sleep 10800
done
