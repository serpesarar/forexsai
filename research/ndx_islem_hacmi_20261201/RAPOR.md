# HV-01 — NASDAQ: işlem içi hacmin toplamı / ortalaması TP'yi SL'den ayırır mı? (2026-12-01)

Ön kayıt `PROTOCOL.md`. Kod `src/hv_build.py`, `hv_analiz.py`, `hv_oynaklik.py`. Tablolar `results/hv_A_geriye.csv`
(girişten çıkışa), `hv_B_ilk_k.csv` (ilk k dk), `hv_model.csv`.
Veri: DAYCOMBO + REENTRY BUY 9,5 yıl MT5 NAS100 M1 (3.345 işlem; karne ρ 0,78–0,88) · aynı işlemler CME NQ 5m gerçek borsa
hacmiyle (1.554 işlem, 2019–24) · canlı NDX 420 işlem (broker 1m). Hacim, o dakikanın önceki 20 gündeki olağan hacmine bölündü
(×1 = normal).

## Kısa hüküm
1. **Geriye bakınca evet, ayırıyor:** SL olan işlemler süreleri boyunca olağandan biraz daha fazla hacim görüyor. Dakika başı
   ortalama hacim SL'de ×1,018, TP'de ×0,967; süre eşli AUC 0,58 (TRAIN 0,58 / VAL 0,59 / OOS 0,58), CME NQ gerçek hacmiyle 0,57.
   Hacim işlemin sonuna doğru artıyor (son üçte bir / ilk üçte bir AUC 0,66; NQ 0,60). İşlem içi oynaklıktan arındırınca da AUC 0,57 kalıyor.
2. **Ama bu fark işlem SL'ye giderken oluşuyor, önceden değil.** İşlemin ilk 5 / 10 / 15 / 30 dakikasındaki hacim toplamı,
   ortalaması ve 12 başka hacim ölçüsü SL'yi fiyatın o anki derinliğinden fazla ayırmıyor:
   - 56 hücrenin (14 ölçü × 4 süre) **hiçbiri** üç dönemde aynı yönde değil; Holm ile anlamlı olan yok.
   - Kaynaklar birbiriyle çelişiyor: 30. dakikada düşük hacim MT5'te −3 puan, NQ'da yüksek hacim +5 puan daha fazla SL.
   - Hacim + derinlik modeli, yalnız derinliğe göre kör dönemde iyileşmiyor: AUC 0,600 / 0,639 vs 0,607 / 0,638 (5. dk, VAL / OOS),
     0,682 / 0,688 vs 0,678 / 0,695 (15. dk).
   - "Kötü" hacim diliminde kesmek her ölçüde ve her sürede eksi (−0,02…−0,05R).
3. Hacim yön oranı, OBV, CLV akışı, VWAP farkı, kârdayken/zarardayken hacim gibi ölçüler geriye bakınca neredeyse kusursuz
   ayırıyor (AUC 0,05–0,10 ya da 0,99). Bu tanım gereği: fiyat aleyhte gittiyse aleyhte barlardaki hacim de fazladır (IO-03 uyarısı).
   Bu ölçüler ilk k dakikada ölçülünce ayırma gücü kayboluyor.
4. Canlı NDX'te (420 işlem) geriye bakan hacim ayrımı daha zayıf (AUC 0,53). VIXREG SELL'de yok (0,49–0,51), DAYCOMBO'da güçlü
   (0,79, n 49).

## Kurnazlık listesi ve sonuçları (ilk k dk, kullanılabilir hâl)
| Ölçü | Fikir | Sonuç |
|---|---|---|
| Ortalama / toplam hacim | SL'ye giden işlem kalabalık mı? | tutarsız; MT5 ↔ NQ ters işaret |
| Lehte bar hacim payı, CLV akışı, OBV | alıcı mı satıcı mı baskın? | üç dönemde tutarlı değil; kesmek eksi |
| Emilim (puan başına hacim) | hacim var ama fiyat ilerlemiyor mu? | 5. dk MT5 −3,7 puan, VAL'de ters; NQ ters |
| Hacim eğilimi (son / ilk) | hacim artarak mı gidiyor? | geriye bakınca güçlü, ilk k dk'da yok |
| Sıçrama sayısı | ani hacim patlamaları? | etkisiz |
| Hacim ağırlıklı konum, VWAP farkı | hacim girişin altında mı birikti? | geriye bakınca mekanik; ileride tutarsız |
| Kârda / zararda hacim oranı | kâr bölgesi ilgi görmedi mi? | tutarsız |
| Giriş öncesi 30 dk, ilk dakika / öncesi | giriş anının kalabalığı | AUC 0,47–0,53 |
| Hacim kuruması (en düşük 5 dk) | ilgi kayboldu mu? | tutarsız |
| 14 ölçünün hepsi + derinlik (model) | birlikte | kör dönemde derinliğe katkı yok |

## Ne demek
Hacim SL'yi önceden haber vermiyor; fiyat SL'ye doğru giderken hacim artıyor. Bu, IO-03 (canlı, 12 ölçü) ve IO-17 (−0,5R'de hacim
dinamiği AUC 0,50) bulgularını 9,5 yıl ve iki bağımsız hacim kaynağıyla teyit ediyor. Kanıtlı ya da gölgeye alınabilir aday yok.

---

# EK-2 — DAX, XAU, USOIL (2026-12-01)
Kod `src/hv_diger.py`, tablolar `results/hv2_*.csv`. Bu sembollerde canlı stratejinin uzun geçmiş kopyası olmadığı için uzun
geçmiş, canlı geometriyle (SL/ATR5 ve RR medyanı) saat başı iki yönde açılan sentetik işlemlerle sınandı. Örneklem:
- DAX: MT5 GER40 24.688 + Dukascopy 39.550 sentetik, canlı 113.
- XAU: Dukascopy 88.559 sentetik, canlı 366 (hepsi DECIDER BUY).
- USOIL: MT5 SpotCrude 30.600 sentetik, canlı 143.

## Hüküm: üç sembolde de X — NASDAQ'tan daha da zayıf
- **Geriye bakınca bile hacim neredeyse ayırmıyor.** Dakika başı ortalama hacmin süre eşli AUC'si DAX 0,516 / 0,512 (iki kaynak),
  XAU 0,518, USOIL 0,508. NASDAQ bot işlemlerinde 0,58'di. Toplam hacim SL'de büyük ama yalnız SL'li işlem uzun sürdüğü için (eşli AUC 0,51–0,53).
- **İlk 5/10/15/30 dakika:** 3 × 56 hücrenin **hiçbiri** üç dönemde aynı yönde değil. Holm'u geçen tek hücre (USOIL 5. dk CLV
  akışı) dönemler arasında işaret değiştiriyor (TRAIN 0,0 / OOS −8,4 puan).
- **Model:** hacim eklemek, yalnız derinliğe göre AUC'yi hiç artırmıyor (fark −0,002…+0,002, üç sembol × 4 süre × 3 dönem).
  Kes politikası kör dönemlerde çoğunlukla eksi (USOIL 15–30 dk −38…−62R).
- **"Kes" üç dönemde artı görünen 31 hücre:** etki +0,005…+0,03R, sentetik işlemlerde spread yok. DAX'ta spread ≈ 0,03–0,05R,
  bu yüzden hepsi maliyetin altında. Hiçbirinde fazla SL üç dönemde tutarlı değil.
- **Canlı:** GDAXI 113, USOIL 143, XAU 366 işlemde geriye bakan AUC'ler 0,38–0,65 arasında dağınık; n küçük ve stratejiler
  arasında yönler ters (ör. USOIL MOMSR SELL'de hacim eğilimi 0,31, BUY'da 0,50).
