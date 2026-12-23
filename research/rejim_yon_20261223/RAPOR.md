# RJ-01 raporu — rejim yönü: yapı mı, DI mı? (2026-12-23, ön kayıt PROTOCOL.md sha f68000b7)

**Hüküm:** Y1 (çelişkide yön kısıtı koyma) önerilir · Y2 (yönü DI'dan al) **X** · blokun kendisi 4 sembol havuzunda **kanıtsız**.
Y1 aynı gün kullanıcı onayıyla uygulandı: `market_regime_service._decide_regime`, `REGIME_DI_AGREEMENT=1` (0 → eski davranış).

188 bin saat (NDX 2017–26, DAX 2020–25, XAU 2018–26, USOIL 2017–25). Δ = engellenen işlemlerin R'si − taban; Δ<0 blok faydalı.

| Küme | n | Δ havuz (TP/SL 1 ATR) | p | ≤2021 / ≥2022 | Δ (4 s zaman) |
|---|---|---|---|---|---|
| UYUM (yapı = DI) | 38.747 | −0,008 | 0,086 | +0,001 / −0,016 | −0,010 |
| ÇELİŞKİ (yapı ≠ DI) | 10.610 | **+0,017** | 0,946 | +0,016 / +0,019 | +0,036 |
| EK (yalnız Y2) | 27.041 | +0,003 | 0,657 | −0,001 / +0,005 | −0,005 |

- Güçlü trend etiketlerinin %19–23'ü DI ile çelişiyor; bu saatlerin yalnız %24–28'inde etiket son 24 saatin gerçek hareketiyle aynı yönde
  (ESKİ'nin tüm etiketlerinde %80–83). Yani çelişkili etiket çoğunlukla eskimiş yapıdır ve bloku işlemi korumuyor.
- Y2 son 24 saati daha iyi TARİF eder (%93–94, tanımı gereği) ama ileriye dönük blok değeri yok. Yalnız DAX p 0,010; NDX/XAU ters.
- UYUM bloku yalnız NDX'te TP/SL ile anlamlı (Δ −0,032, p 0,002; ≥2022 −0,052) ama 4 s zaman çıkışında ≤2021'de ters (+0,052).
- Gerçek sinyaller (06-22→12-23, `results/sinyal.txt`): çelişkide engellenen yön filtresiz modellerde −0,03R (n 34), izin verilen −0,15R (n 72);
  aralıklar çok geniş, ayrım yok. Pulse'ta ESKİ'nin gerçekten blokladığı sinyaller kayıtlı değildir.

**Sınırlar:** kapanmış mumlar kullanıldı (canlı, süren mumu da görür); spread sabit; Y1'in etkisi küçük (saatlerin ~%5,6'sı) ve kâr artışı
beklenmez, kazanım etiketin yanlış yön söylememesidir. Y1 ağırlık/RSI eşiklerini de TRANSITION'a çevirir; bunların ayrı etkisi ölçülmedi.
Çalıştırma: `rejim.py <SEMBOL> <cache>` ×4 → `ozet.py <cache>` → `sinyal.py <cache>`.
