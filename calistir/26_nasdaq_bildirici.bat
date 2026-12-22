@echo off
chcp 65001 >nul
title ForexSAI - 26) NAS100 Anlik Bildirici (SALT-OKUMA)
echo ============================================================
echo  Pepperstone MT5'teki TUM NAS100 islemlerini anlik izler.
echo  Emir gondermez, bot akisina dokunmaz (salt-okuma).
echo  Kanallar: ntfy + Telegram (config.py / ortam degiskenleri)
echo  Veri/Log: %%LOCALAPPDATA%%\nasdaq_bildirici
echo  Durdurma: calistir\nasdaq_bildirici\NASDAQ_BILDIRICI_DURDUR
echo ============================================================
cd /d "%~dp0nasdaq_bildirici"
python nasdaq_bildirici.py
echo.
echo [DURDU] Bir hata olduysa yukarida gorunur.
pause
