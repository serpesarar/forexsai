@echo off
chcp 65001 >nul
title ForexSAI - 25) Dukascopy hacimli 1m indirme (2021-06 sonrasi)
echo Salt veri indirme: emir yok, MT5 yok. Kutu yarisi: 2021-06-01 - 2026-11-27.
echo Aktarim: python veri_merkezi\src\duka_kutu_aktar.py yukle
cd /d "%~dp0.."
set DUKA_START=2021-06-01
set DUKA_END=2026-11-27
set DUKA_PACE_S=4
python veri_merkezi\src\duka_m1_indir.py
echo [BITTI]
