# MQL5 bot hesapları — KH-01 mekanik parmak izi ve sıralama (2026-11-22)

Veri: 30 MQL5 MT5 sinyalinin `export/positions` + `export/history` CSV'leri. Kullanıcı kendi hesabıyla giriş yaptı;
Claude dosyaları diske indirmeden sayfa içinde okudu ve hesap başına özet çıkardı (`results/kh01_web_ham.txt`).
Sınıflama `src/kh01_web_sirala.py`, tablo `results/kh01_web_siralama.csv`. Seçim ve eşikler: PROTOCOL.md.

**Ölçüm notları**
- Export'ta SL/TP kolonu yok. Kapanış tipi, history'deki `[sl …]` / `[tp …]` yorumlarından ve pozisyonla
  (sembol + kapanış zamanı + fiyat) eşleştirilerek okundu. Eşleşme 28 hesapta ≥ %99; Release the Kraken %17, My Darwin %69,
  Bfs trade robo %78 → bu üçünde stop tipi "ölçülemedi".
- `kayip_sl_payi` (zararlı pozisyonların SL işaretiyle kapanan payı) ön kayıttaki `sl_payi`nin vekilidir: ilki
  "zarar stopla mı kesiliyor"u, ikincisi "SL konmuş mu"yu ölçer.
- `kuyruk_orani` = en kötü sepet zararı / medyan kârlı sepet. `kurtarma` = toplam net / |en kötü sepet|.
- Rakamlar sağlayıcının kendi hesabıdır (komisyon/swap dahil). Kopyalayan tarafın kayması dahil DEĞİL.

## H1 — tepe seçimi kuyruk seçimi mi? → **B**
| Grup | Kuyruk sınıfı (ızgara/martingale/gizli kuyruk) | medyan DD | medyan PF | medyan ızgara payı | medyan kuyruk oranı |
|---|---|---|---|---|---|
| T (büyümede ilk 20) | **16/20** | %52,5 | 1,75 | 0,37 | 77 |
| O (ortadan 10) | 4/10 | %31,5 | 1,25 | 0,16 | 31 |

Fisher tek yönlü p = 0,039 (< 0,10). Liderlik tablosunun tepesi ağırlıkla ızgara/martingale: aynı yönde zarardaki pozisyona
daha kötü fiyattan ekleme yapıyor ve zararı stopla kesmiyor. Yüksek PF'nin bedeli kuyruk; DBG (RH-04/06) ile aynı mekanizma.

## Sıralama (betimleyici — kopyalama önerisi DEĞİL; giriş kenarı KH-03'te ölçülecek)
Sıra mantığı: önce mekanizma (yönlü + gerçek stop > yönlü stopsuz > ızgara), sonra `kurtarma`.

### Katman 1 — yönlü, zararı gerçek SL kesiyor
| # | Hesap (id) | Grup | Semboller | İşlem | İsabet | Kazanç/kayıp | PF | DD | SL / TP medyan (bp) | Tutuş | Kurtarma | Not |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | BreakZone Scalper HFM (2269966) | T | XAUUSD | 456 | %74 | 0,49 | 1,40 | %52 | 10 / 18 | 2 dk | 15,4 | 2 dk'lık altın scalper'ı, kayıpların %99'u SL. DD yüksek, ızgara yok |
| 2 | Soma PureGold Indexes and Oil (2268766) | T | USTEC, XAU, BTC | 7.392 | %52 | 1,21 | 1,32 | %29 | 26 / 59 | 45 dk | 9,9 | Klasik R:R ≈ 2,3 geometrisi. Lot oranı 2.500× (bileşik büyüme ya da lot değişimi) |
| 3 | TirolRisk Der Swinger (2111391) | O | EURUSD, XAU, EURNZD | 1.030 | %69 | 0,53 | 1,18 | %33 | 13 / 84 | 28 sa | 4,7 | Swing, sabit lot; PF zayıf |
| 4 | AI Wall Street EA (2361794) | O | USTEC, US30 | 605 | %66 | 0,61 | 1,21 | %16 | 2 / 23 | 5 dk | 4,3 | Endeks scalper'ı; SL'lerin %67'si kârda (iz süren stop). En düşük DD |
| 5 | CWDT BAXP (2347514) | O | XAU, SP500, NDX | 6.149 | %65 | 0,63 | 1,20 | %28 | 20 / 12 | 40 dk | 2,6 | SL var ama 54 derinlik ve 6.632× lot farkı; en kötü sepet −32.926. Sınırda ızgara |
| 6 | Bitcoin Scalp Pro (2103795) | O | BTCUSD | 1.317 | %41 | 1,49 | 1,03 | %71 | 30 / 64 | 14 dk | 2,9 | PF ≈ 1, kenar yok gibi |

### Katman 2 — yönlü ama zararda stopsuz (zararı bot ya da elle kapatıyor)
| # | Hesap (id) | Grup | Semboller | İşlem | İsabet | Kazanç/kayıp | PF | DD | Kurtarma | Not |
|---|---|---|---|---|---|---|---|---|---|---|
| 7 | Chiroptera Global Prime (2339732) | T | 27 FX çifti | 3.216 | %69 | 0,68 | 1,55 | %57 | 24,6 | Izgara yok (%0,3), çıkışların %94'ü TP; zararlar stopsuz kapanıyor, kuyruk oranı 62 |
| 8 | Crypto Trading Pepper (1521998) | T | BTC, ETH | 2.144 | %47 | 1,35 | 1,18 | %47 | 13,9 | Trend, 19 sa tutuş, lot 2.466× değişiyor |
| 9 | Market Anomalies EA (2342700) | O | USDJPY | 762 | %50 | 1,27 | 1,24 | %25 | 11,6 | Kayıpların %27'si SL'li, gerisi bot kapatıyor; 1 yıllık |
| 10 | My Darwin (2400405) | O | XAUUSD | 228 | %27 | 3,46 | 1,29 | %31 | 9,9 | Az işlem, büyük kazanç / küçük kayıp (trend takibi); eşleşme %69 |

### Katman 3 — ızgara / martingale / gizli kuyruk (DBG tipi)
| Hesap (id) | Grup | Semboller | PF | DD | Izgara payı | Maks. derinlik | Kuyruk oranı | Stop |
|---|---|---|---|---|---|---|---|---|
| Imperial Dominator (2378552) | T | GBPUSD | 2,15 | %75 | 0,10 | 35 | 121 | **Gizli kuyruk:** %94 isabet, kazanç/kayıp 0,13. SL'lerin %99'u kârda (kâr kilidi); zararlar stopsuz |
| MSC Gold Stable Pro (2231030) | T | XAUUSD | 3,42 | %34 | 0,34 | 10 | 27 | Yalnız kâr kilidi |
| MSC SuperGold Pro (2304847) | T | XAUUSD | 1,82 | %53 | 0,32 | 21 | 214 | Yalnız kâr kilidi ("no sl, dca" yorumu doğrulandı) |
| Star Ribbean (2242816) | T | AUDCAD | 3,30 | %69 | 0,56 | 13 | — | Stopsuz, lot ×2 |
| Bfs trade robo mt5 (1754340) | T | AUDCAD | 2,87 | %77 | 0,66 | 28 | 7 | ölçülemedi |
| Harmonizer High Risk (2394758) | T | AUDCAD, NZDCAD | 1,92 | %18 | 0,39 | 9 | 5 | Stopsuz, lot ×2 |
| Harmonizer Extreme (2360068) | T | AUDCAD, NZDCAD | 1,97 | %22 | 0,40 | 9 | 5 | Stopsuz, lot ×2 |
| RSI Gridmaster (2368945) | T | NZDCAD, CHFJPY… | 2,27 | %78 | 0,53 | 14 | — | Stopsuz |
| RAZOR EA (2300694) | T | NZDCAD, AUDCAD, AUDNZD | 2,00 | %22 | 0,43 | 48 | 129 | Stopsuz |
| Deux ex machina (2271402) | T | AUDCAD… | 1,91 | %26 | 0,38 | 21 | 142 | Stopsuz |
| TTM Stable Swing 864 (2313754) | T | EURUSD, AUDNZD, NZDCAD | 1,67 | %80 | 0,37 | 26 | 703 | Stopsuz, lot ×2 |
| Tharos II (1059619) | T | NZDCAD, AUDCAD, AUDNZD | 1,55 | %47 | 0,53 | 43 | 133 | Stopsuz |
| SMCRecovery (2395832) | T | XAUUSD | 1,41 | %71 | 0,37 | **220** | 159 | Stopsuz; en kötü sepet −33.677 |
| Firefly MT5 (2272654) | T | EURUSD, AUDCAD, NZDCAD | 1,39 | %69 | 0,47 | 31 | 1.113 | Stopsuz |
| Multi EA Trading (2375343) | T | XAU, GBPUSD, EURUSD | 1,39 | %33 | 0,32 | 6 | 46 | Stopsuz |
| Release the Kraken (1544821) | T | WIN (B3 mini endeks) | 1,03 | %77 | 0,37 | 13 | 157 | ölçülemedi |
| Haka HK (2361877) | O | AUDCAD, NZDCAD, AUDNZD | 1,57 | %32 | 0,29 | 7 | 9 | Stopsuz, lot ×2 |
| Darwin Swing Evo 4K RECO (2020754) | O | JPY çaprazları | 1,37 | %81 | 0,25 | 13 | 268 | Yalnız kâr kilidi, lot ×2 |
| Lightyear Project 4 (2280124) | O | XAU, EURUSD, OIL | 1,26 | %30 | 0,43 | 38 | 2.998 | Stopsuz |
| Copy RangelFX (2326342) | O | NZDCAD, AUDCAD | 1,48 | %32 | 0,30 | 29 | 56 | Stopsuz |

## Okuma
- "En çok kazandıran" listesi büyük ölçüde AUDCAD/NZDCAD/AUDNZD dar aralık ızgaraları ve altın DCA'larından oluşuyor.
  Kâr, zarardaki pozisyona ekleyip ortalamayı düzeltmekten geliyor. Kuyruk oranı 100'ü aşan hesaplarda tek kötü sepet
  ~100+ tipik kârlı sepeti siliyor.
- Gerçek SL'li yönlü hesaplar (Katman 1) daha düşük PF'li (1,03–1,40) ve çoğu ortadaki grupta.
  Bizim enstrümanlarımızda işlem yapanlar KH-03'e aday: BreakZone (XAU), Soma (USTEC/XAU), AI Wall Street (USTEC/US30),
  CWDT (XAU/NDX), TirolRisk (FX/XAU), Market Anomalies (USDJPY), My Darwin (XAU).
- KH-02 (seçim kenarı) ve KH-03 (giriş kenarı) için ham işlem dosyaları diskte gerekli; bu turda indirilmedi.

---

# KH-02 + KH-03 — seçim kenarı ve kopyalanabilir giriş kenarı (2026-11-22)

## KH-02 — geçmiş sıralama geleceği taşıyor mu? → **B (koşullu)**
Kaynak: 30 hesabın positions export'u sayfa içinde okundu (`results/kh02_web_ham.txt`, `src/kh02_secim_kenari.py`).
Her hesap kronolojik %60 KEŞİF / %40 İLERİ; ölçü işlem başı net / KEŞİF medyan |net|.
- Spearman ρ = **0,518**, permütasyon p = **0,0017** → ön kayıt ölçütüyle **B**. İLERİ'de 30 hesabın 28'i artıda.
- **Ama:** kalıcılığı ızgara/kuyruk sınıfı taşıyor. Kuyruk sınıfında (20 hesap) ρ 0,38; yönlü 10 hesapta ρ **−0,12**.
  Bu da "üslup kalıcı" demek: sık ve küçük kâr profili hesap patlayana kadar sürüyor.
- **Hayatta kalma yanlılığı:** liste yalnız hâlâ yayında olan hesapları gösteriyor. Patlayıp silinen ya da eksiye düşen ızgaralar örnekte yok.
  B, "patlamayan hesap patlamadıkça kazanmayı sürdürür" düzeyinde bir bulgu; patlama riskini ölçmüyor.

## KH-03 — girişleri 1 bar gecikmeyle kopyalasaydık? → **5/5 X**
`src/kh03_giris_kenari.py`, `results/kh03_sonuc.json`. Bitcoin Scalp Pro kapsam dışı (BTC bizim enstrümanımız değil).
Saat ekseni: 5 hesabın hepsinde en iyi model "New York + 7" sunucu saati çıktı. Hizalaması %90'ın altında kalan hücreler
dışarıda bırakıldı: Soma NDX %87,6, CWDT NDX/DAX %77,9. Petrolde bar örtüşmesi yetersiz kaldı. N_test = 5, eşik P ≥ 0,98.

| Hesap | n | Sağlayıcının kendi bp'si | Kopya (sonraki bar + spread) | Plasebo (aynı hafta/saat/yön) | Fark | P | Yarılar | Kopya, spread ×1,5 | Ters | Hüküm |
|---|---|---|---|---|---|---|---|---|---|---|
| BreakZone Scalper (XAU) | 452 | +1,7 | **−0,5** | −1,1 | +0,7 | 0,88 | +0,7 / +0,7 | −1,3 | −2,8 | X |
| AI Wall Street (NDX) | 340 | +0,7 | **−0,3** | −0,4 | +0,1 | 0,57 | +1,0 / −0,7 | −0,8 | −2,0 | X |
| Soma PureGold (XAU+DAX) | 2.443 | +9,6 | +9,7 | +8,1 | +1,7 | 0,72 | +5,5 / −2,1 | +9,0 | −12,7 | X |
| CWDT BAXP (XAU+FX) | 2.951 | +5,6 | +5,1 | +3,1 | +2,1 | 0,74 | +3,3 / +0,8 | +4,5 | −7,7 | X |
| TirolRisk (FX+XAU) | 385 | +6,6 | +16,7 | **+28,9** | −12,2 | 0,00 | −16,7 / −7,8 | +16,3 | −18,2 | X |

**Okuma**
- **Scalper'lar kopyalanamıyor.** BreakZone (2 dk) ve AI Wall Street (5 dk) sağlayıcının kendi hesabında artıda. Bir bar gecikme
  ve spread eklenince kopya eksiye düşüyor. Bu, kullanıcı yorumundaki "kayma kârın %60'ını yiyor" şikâyetiyle tutarlı.
- **Soma ve CWDT kopyada da artıda,** ama kazancın çoğu altının yönünden geliyor, giriş anından değil. Aynı hafta ve saatte, aynı yönde
  rastgele bir girişin getirisi de +8,1 / +3,1 bp. Fark (+1,7 / +2,1 bp) gürültüden ayrılmıyor (P 0,72–0,74) ve Soma'nın ikinci yarısında
  eksiye dönüyor. Ters yönün getirisi −12,7 / −7,7 bp. Demek ki değer haftalık yön seçiminde (2024–26 altın boğası), dakika seçiminde değil.
- **TirolRisk** rastgele zamanlamadan kötü: −12,2 bp, iki yarıda da eksi.
- **Tek hücre:** CWDT EURUSD n 128, fark +4,0 bp, P 0,987, iki yarı da artı. Ancak 14 enstrüman hücresinden biri ve çoklu sınama düzeltmesi
  yok → **C**, gözlem.
- Ön kayıtta olmayan, ileride sınanabilecek soru: Soma/CWDT altın getirisi "hep altın uzun" tabanını geçiyor mu? Yeni ön kayıt ister.

## Sonuç
"En çok kazananı bul, eş zamanlı kopyala" yolunda bu 30 hesaplık örnekte **kopyalanabilir giriş kenarı yok.**
- Tepe hesaplar kuyruk riski taşıyan ızgaralar (KH-01 B).
- Sıralamanın kalıcılığı bu ızgaraların üslubundan geliyor (KH-02 koşullu B).
- Gerçek SL'li yönlü hesaplarda kopya ya gecikmeyle eksiye düşüyor ya da kazancı piyasanın yönü taşıyor (KH-03 5/5 X).

2. KURAL'a göre canlıya alma kartı çıkarılacak bir aday yok.

---

# KH-05/06 — enstrümanlar, giriş yeri ve hesaplar arası ortak giriş (betimleyici, 2026-11-22)
Örnek işlemler ve enstrüman tabloları: `results/kh05_ornek_islemler.md` (`src/kh05_ornek_islemler.py`).
Ortak giriş: `results/kh06_ortak_giris.csv` (`src/kh06_ortak_giris.py`).

**Giriş yeri:** 5 hesabın hepsi kırılım/momentum girişi yapıyor. Konum, girişten önceki 60 dk aralıktaki yer (0 = dip, 1 = tepe), yalnız girişten önce kapanmış barlarla ölçüldü.
| Hesap | Alışta medyan konum | Alışların aralığın üst %10'unda olma payı | Satışların alt %10'da olma payı | 4 sa trendle aynı yön | Son 15 dk hareketine ters |
|---|---|---|---|---|---|
| BreakZone (XAU) | 0,95 | %73 | %74 | %98 | %6 |
| Soma (XAU+DAX) | 0,96 | %83 | %76 | %99 | %4 |
| TirolRisk (FX+XAU) | 0,94 | %64 | %70 | %94 | %13 |
| AI Wall Street (NDX) | 0,96 | %76 | %76 | %99 | %7 |
| CWDT (XAU+FX) | 0,96 | %75 | %75 | %92 | %12 |
| Rastgele dakika (taban) | 0,51–0,55 | %13–15 | %10–12 | — | — |

**Ortak giriş:** altında ±30 sn içinde aynı yönde açılan giriş olaylarının payı. Plasebo, aynı olayların 1 saat–7 gün kaydırılmış hâli.
- **Soma × CWDT: Soma'nın altın girişlerinin %82'si** (532/648) CWDT'de de var; plasebo 0,3 olay. Medyan fark 3 sn, fiyat farkı 0,09 $.
  Bu iki hesap büyük olasılıkla aynı EA'yı ya da aynı sinyal kaynağını kullanıyor; bağımsız iki kanıt sayılmamalı.
- Diğer çiftlerde pay %10–15 (plasebo ≈ 0). Kırılım sistemleri büyük hareketlerde aynı anda tetiklenir; kaydırma plasebosu bunu ayıklamıyor.
  Bu yüzden bu düzey ortak bir tetik olabilir, ortak sistem kanıtı değil.

---

# KH-08/09 — yeniden doğrulama ve hata düzeltmeli kopya testi (2026-11-22)
Kullanıcı sorusu: "Profilde kârlı görünen işlemler bizde de kârlı olmalı; bir yerde hata olmalı."
Denetim `src/kh08_dogrulama.py` (`results/kh08_dogrulama.md`), düzeltmeli koşu `src/kh09_kopya_duzeltilmis.py` (`results/kh09_sonuc.json`).

## Bulunan uygulama hataları (KH-03'te)
1. **Yaz/kış saati:** yalnız "New York + 7" (ABD tarihleri) sınanmıştı. BreakZone ve TirolRisk brokerları **AB tarihlerinde** (EET/EEST) geçiyor.
   Mart ve Ekim'deki 2–4 hafta 1 saat kaymıştı. Düzeltince giriş ve çıkış hizalaması BreakZone %100, TirolRisk %98–99.
   Soma, CWDT ve AI Wall Street gerçekten ABD tarihli (ny7).
2. **Tutuş süresi:** çıkış bar SAYISIYLA bulunuyordu. Hafta sonu ya da seans boşluğuna denk gelen uzun işlemlerde çıkış geç bir zamana kaymıştı.
   TirolRisk kopyası +16,7 bp diye şişmişti, düzeltilmiş hâli +6,7 bp.
3. **Kırılım ölçüsü** (KH-08 ilk sürüm): broker ask fiyatı bid barlarla kıyaslanmıştı. Düzeltildi.
4. **Yöntem sınırı (hata değil):** 1 dakikalık bar, 20 sn–2 dk tutulan scalper işlemlerini taklit edemiyor.
   BreakZone, bizim barlarda aynı dakikada ve spread'siz bile +0,9 bp (sağlayıcıda +1,7). Kesin sınama tick verisi ister.

## Düzeltilmiş sonuç (ölçütler aynı, N_test 5, P ≥ 0,98)
| Hesap | n | Sağlayıcı | Kopya (+1 dk, spread) | Kopya / sağlayıcı | Plasebo (aynı hafta/saat/yön) | Fark P | Ters | Hüküm |
|---|---|---|---|---|---|---|---|---|
| BreakZone (XAU) | 452 | +1,7 | −0,7 | — | −1,2 | 0,79 | −2,5 | X |
| AI Wall Street (NDX) | 340 | +0,7 | −0,4 | — | −0,5 | 0,56 | −1,9 | X |
| Soma (XAU+DAX) | 2.443 | +9,6 | **+7,8** | %81 | +7,1 | 0,61 | −10,8 | X |
| CWDT (XAU+FX) | 2.953 | +5,3 | **+4,3** | %81 | +2,4 | 0,71 | −6,8 | X |
| TirolRisk (FX+XAU) | 506 | +7,1 | **+6,7** | %94 | +19,8 | 0,00 | −8,8 | X |

**Okuma:** veri eşleşmesi artık doğru. Soma, CWDT ve TirolRisk'te 1 dk gecikmeli kopya sağlayıcı kârının %81–94'ünü yeniden üretiyor;
"profildeki kâr bizde yok" durumu bu üç hesapta geçerli değil. Hüküm yine X, çünkü KH-03'ün sorusu zamanlama becerisiydi.
Aynı yönde, aynı hafta ve saatte rastgele giriş de benzer kazanıyor.

## Kâr nereden geliyor? Aynı anlarda basit trend kuralıyla kıyas
Trend kuralı: girişten önceki barın kapanışı 240 barlık (≈4 sa) EMA'nın üstündeyse AL, altındaysa SAT.
| Hesap × enstrüman | Hesabın yönü | Trend kuralı | Hep AL | Hesap yönü = trend yönü |
|---|---|---|---|---|
| Soma XAU | +9,26 | +9,18 | +2,86 | %100 |
| CWDT XAU | +4,61 | +4,71 | +0,63 | %100 |
| TirolRisk XAU | +7,63 | +6,80 | +2,42 | %98 |
| TirolRisk EURUSD | +19,75 | +17,77 | +8,92 | %94 |
| CWDT EURUSD | +2,81 | −2,21 | −6,96 | **%8** (trende karşı, kırılım yok) |
| BreakZone XAU | −0,69 | −0,45 | −1,76 | %100 |
| AI Wall Street NDX | −0,41 | −0,46 | −1,85 | %98 |

- Altında Soma, CWDT ve TirolRisk'in yön seçimi **4 saatlik trend yönüyle birebir aynı.** Kopya getirisi, aynı anlarda basit trend kuralının getirisine eşit.
  Bu hesapların altın kârı genel bir **"trend yönünde kırılım"** kuralından geliyor; hesaba özgü bilgi görünmüyor.
  Kırılım oranı (girişten önceki kapanış önceki N bar tepesinin/dibinin ötesinde): hesaplarda %24–57, rastgele dakikada %1–13.
- Bu kural ailesi defterde var. **MK-04:** XAU 1h yeni tepe AL, 2008–2026, stopsuz kart 6/6 ama icra ölçütü ✗ → SHADOW.
  **MK-07:** 48 bar kırılım + D1/H4 trend, TP/SL'li geometrilerin hepsi taban düzeyinde ya da altında.
  2024–26 altın boğası bu ailenin en iyi dönemi. Hesapların 1–2 yıllık profili bu dönemi yakalıyor.
- CWDT'nin FX kolu ayrı bir strateji: trende karşı, kırılımsız (geri dönüş). EURUSD hücresi +2,8 bp, plasebo −2,4 (P 0,984) ama tek hücre → C.

---

# KH-10 — scalper'lar tick verisiyle (2026-11-22)
Dukascopy saatlik tick, yalnız işlem saatleri (XAU 481 saat / 32 MB, USATECH 358 saat / 29 MB). `src/kh10_tick.py`, `results/kh10_tick.json`.
| Gecikme | BreakZone (XAU) bp | P | AI Wall Street (NDX) bp | P |
|---|---|---|---|---|
| sağlayıcının kendisi | +1,73 | — | +0,80 | — |
| 0 sn (aynı saniye; en fazla 1 sn iyimser) | +2,67 | 1,00 | +2,46 | 1,00 |
| **1 sn** | **−0,40** | 0,21 | **+0,77** | 0,87 |
| 2 sn | −0,21 | 0,34 | +0,77 | 0,87 |
| 5 sn | −0,42 | 0,18 | +0,71 | 0,85 |
| 10 sn | −0,61 | 0,10 | +0,46 | 0,75 |
| 30 sn | −1,32 | 0,00 | +0,03 | 0,52 |
| 60 sn | −1,43 | 0,00 | −0,10 | 0,46 |
- Veri uyumu: işlem bazında korelasyon 0,91 / 0,97. Tick verisi işlemleri birebir yeniden üretiyor; 1m'deki sapma çözünürlük kaynaklıydı.
- **BreakZone:** kâr saniyenin altındaki icrada. 1 sn gecikme kârı siliyor; kopyalanamaz → **X**.
- **AI Wall Street:** 1–5 sn gecikmede sağlayıcının kendi sonucunu (+0,7–0,8 bp) yakalıyor, ama P 0,85–0,87 < 0,975 ve 30 sn'de sıfır → **X**.
  Ortalama işlem başına <1 bp; komisyonlu hesapta zaten sıfırın altı.

# KH-11 — tersine mühendislik (2026-11-22)
`src/kh11_tersine.py`, `results/kh11_tersine.json`. Karar ağacı (derinlik 4) KEŞİF %60 → TEST %40.
| Hesap × enstrüman | Olay | TEST AUC | Hüküm | Belirleyici özellikler |
|---|---|---|---|---|
| BreakZone XAU | 449 | 0,93 | çözüldü | 60 dk aralığın ucu (yöne göre) + günlük trend + Asya/erken Londra |
| Soma XAU | 750 | 0,95 | çözüldü | 60 dk ucu + günlük trend + yüksek oynaklık |
| CWDT XAU | 421 | 0,92 | çözüldü | aynı (Soma ile %82 ortak giriş) |
| TirolRisk XAU | 120 | 0,96 | çözüldü | aynı |
| TirolRisk EURUSD / AUDUSD | 142 / 86 | 0,87 / 0,90 | çözüldü | günlük trend + 60 dk ucu |
| Soma DAX | 235 | 0,89 | çözüldü | yalnız 05–09 UTC açılış + 60 dk ucu |
| AI Wall Street NDX | 257 | 0,83 | kısmen | 60 dk ucu + 13–15 UTC (NY açılışı) |
| CWDT AUDUSD | 42 | 0,92 | çözüldü | **20–22 UTC + 60 dk dibi tarafı (trende karşı, kırılım YOK)** |
| CWDT EURUSD | 130 | 0,70 | kısmen | 00–04 UTC, geri dönüş |
| Bitcoin Scalp Pro | — | — | ölçülemedi | Binance ↔ broker hizalaması %57 |

**Ortak altın sistemi (4 hesap):** giriş = fiyat son 60 dakikalık aralığın yöne göre üst %15–20'sinde ∧ günlük (1440 dk EMA) trend aynı yönde
(olayların %100'ü), çoğunlukla oynaklık ortalamanın üstünde. 240 dk kırılımında kaldıraç 21–24×.
**Çıkış:** stop/TP sabit DOLAR mesafesi ($ CV'si ATR CV'sinden düşük).
| Hesap | Zarar-SL medyan | TP medyan | Medyan tutuş |
|---|---|---|---|
| BreakZone | 4,0 $ (p25–p75 4,00–4,15: sabit) | 8,1 $ | 1,9 dk |
| Soma | 9,3 $ | 17,5 $ | 51 dk |
| CWDT | 13,2 $ | 13,7 $ | 20 dk |
| TirolRisk | 3,8 $ | 17,0 $ (p25–p75 16,8–17,0: sabit) | 79 dk |

Kârda kapanan SL payı %42–73 → iz süren stop / başabaşa çekme. Soma ve CWDT tek sinyalde birden çok pozisyon açıyor (medyan 2–3, en fazla 25–28)
ve lot zamanla büyüyor (korelasyon +0,27…+0,59; bileşik büyüme). TirolRisk sabit 0,01 lot.

# KH-12/13/14 — hesaplardan türetilen strateji (2026-11-22)
**KH-12 AKK klonu** (60 dk kırılım ∧ EMA240, çıkış Soma+CWDT medyanı SL 11,6 $ / TP 14,8 $ / 30 dk; 2018–2026 Duka 1m, spread dahil):
| Geometri | KEŞİF 2018–21 | TEST 2022–23 | KASA 2024–26 (hesapların dönemi) | Hüküm |
|---|---|---|---|---|
| G1 SL+TP | −4,35 bp (n 1.870) | −2,71 (n 1.030, P 0,08) | −1,41 (n 6.745) | X |
| G2 zaman | −4,32 | −3,36 | −2,04 | X |
| G3 SL+zaman | −4,33 | −3,33 | −2,03 | X |
Duyarlılık (bp ölçekli mesafe, EMA1440) da her dönemde eksi. Kural, hesapların kendi döneminde bile para kaybediyor.

**KH-13 seçim mi yönetim mi** (KASA, her sinyal bağımsız, G1): AKK sinyallerinin yalnız %0,3–1,9'u hesap girişiyle eşleşiyor.
| Hesap | Eşleşen sinyal | Eşleşen G1 | Eşleşmeyen G1 |
|---|---|---|---|
| Soma | 779 | **+9,5 bp** | −0,7 |
| CWDT | 481 | **+6,0** | −1,2 |
| TirolRisk | 186 | **+11,2** | −0,8 |
| BreakZone | 726 | **+4,4** | −0,7 |
Hesapların kârı "hangi kırılımı aldıkları"nda. (±120 sn penceresi giriş sonrası sinyalleri de kapsar; tanımlayıcıdır.)

**KH-14 AKK-S** (seçimi öğrenen model, eğitim 2024-01→2025-06): seçim tahmin EDİLEBİLİYOR (ileri AUC 0,885, seçilende eşleşme %8,2 vs taban %0,7),
ama seçilen işlemler kâr ETMİYOR. İleri 2025–26: −0,89 bp. **Bağımsız 2018–23: −4,49 bp, altı yılın altısı eksi → X.**

## Sonuç ve strateji hükmü
1. Hesapların **giriş tarzı** çözüldü ve taklit edilebiliyor (AUC 0,89–0,96): 60 dk aralığın ucunda, günlük trend yönünde kırılım, sabit $ stop/TP, iz süren stop.
2. Ama bu tarzın **kendisi kâr üretmiyor:** 2018–2026'nın her döneminde, hesapların kendi döneminde bile eksi.
3. Hesapların kârı, gözlenebilir özelliklerle yeniden üretilemeyen bir seçimden ya da icra/yönetimden geliyor. Öğrenilebilen kısmı kârsız.
   BreakZone'da kâr saniye altı icrada (KH-10). Soma ve CWDT'de kâr 2024–26 altın boğasında trend yönünde durmaktan geliyor (KH-09).
4. **Kopya:** Soma/CWDT'yi 1 dk gecikmeyle kopyalamak 2024–26'da kârlarının %81'ini taşıdı. Bu, hesabın yön seçimine (altın boğası) güvenmek demek;
   bağımsız dönemde sınanabilir bir kural değil. 2. KURAL'a göre canlıya alma kartı çıkacak aday yok.

---

# KH-15 — "Sayfada çok başarılı, bizde neden eksi?" (2026-11-25, betimleyici)
`src/kh15_sayfa_vs_gercek.py` → `results/kh15_sayfa_vs_gercek.json`; simülatör doğrulaması `research/tirol_20261125` (TR-03).

| Hesap | Sayfa büyüme | Eşit lot ort. bp (P>0) | En iyi %5 işlemin net payı | 1 dk kopya | Aynı hafta/saat/yön rastgele | Zamanlama payı |
|---|---|---|---|---|---|---|
| Soma | %1.138 | +4,25 (0,9995) | %212 | +7,78 | +7,07 | +0,71 (P 0,60) |
| CWDT | %86 | +2,38 (0,91) | %304 · en kötü −5.660 $ | +4,26 | +2,42 | +1,84 (P 0,71) |
| TirolRisk | %83* | +4,61 (0,92) · 2026 −6,8 | %195 | +6,70 | **+19,79** | **−13,1 (P 0,00)** |
| BreakZone | %1.992 | +1,73 (0,9998) | %86 · büyük lotlar kârın %83'ü | **−0,69** | −1,18 | +0,49 |
| AI Wall Street | %83* | +0,82 (0,95) | %169 | **−0,41** | −0,55 | +0,14 |
| Bitcoin Scalp Pro | %83* | +1,30 (0,81) | %871 | — | — | — |
(*) üç hesapta aynı değer → manifest kaydı şüpheli.

**Neden sayfa başarılı görünüyor:** (1) büyüme %'si lot büyütmeyle bileşiklenir (BreakZone işlem başına +1,7 bp → %1.992; Soma'nın $ kârının
%79'u 2026'da büyük lotla); (2) kâr birkaç işlemde toplanır (en iyi %5 işlem net kârın %195–871'i → geri kalanı toplamda eksi);
(3) liste büyümeye göre sıralı, 330 hesaptan tepedekiler seçildi (hayatta kalma + seçim yanlılığı, KH-01/02); (4) dönemin yönü
(2024–26 altın / trend yılları); (5) eşit lotta 6 hesabın 4'ünde P < 0,95 — istatistiksel olarak şanstan ayrılmıyor.
**Neden bizde eksi:** veri ve simülatör DOĞRU (kopya sağlayıcı bp'sinin %81–94'ünü üretiyor; TirolRisk'in gerçek girişleri bizim
simülatörde XAU +0,43…+1,25 R, EURUSD +0,10…+0,57 R). Ama kâr bir **kuralda** değil: çözülen kural hesap girişlerinin %82–88'ini kapsıyor,
yine de ~1.600× sık tetikleniyor (kural ateşlemelerinin %0,06'sı hesabın işlemi) ve fazlası kaybediyor. Hesabın seçtiği alt küme kârlı,
çünkü o haftalarda yön doğru gitmiş — aynı haftada rastgele dakika daha iyi (+19,8 bp). Bu seçim gözlenen özelliklerden öğrenilemiyor
(KH-14: öğrenilen seçim ileri dönemde −0,89 bp). Scalper'larda kâr 1–2 bp; 1 dk gecikme + spread siliyor.
İstisna: Soma — eşit lotta anlamlı (P 0,9995) ve SC-08/19'da bağımsız 2018–26'da çalışan, aktarılabilir bir kural (E2X3) çıktı (canlıda).

---

# Sonradan düzeltme notu — E151 (2026-11-28)
KH-03 ve KH-09'daki "aynı ISO hafta, rastgele gün, sağlayıcının yönü" plasebosu **sızıntılı** (defter E151, SC-04).
Plasebo, girişten ÖNCEKİ günlere haftanın sonradan gerçekleşen yönünü veriyor: Soma'da giriş öncesi plasebo günleri +14,9 bp, sonrası −5,9 bp.
Bu yüzden KH-03/09'daki "fark (kopya − plasebo) anlamsız → zamanlama becerisi yok" cümleleri plaseboyu şişirmiş olabilir.
Düzeltilmiş ölçüm SC-01'de (§2.112): Soma kopya +6,16 bp (P 0,99); rastgele anda trend izleme +0,08 bp, 2018–21'de eksi.
KH-09'un "kopya sağlayıcı kârının %81–94'ünü taşıyor" sonucu plaseboya bağlı değil; aynen geçerli.
KH-10 (tick gecikme eğrisi), KH-12 (AKK, nedensel trend tabanı) ve KH-14 (bağımsız 2018–23) bu plaseboyu kullanmıyor; etkilenmez.
