/**
 * Motorların ham notlarını düz cümleye çevirir. Tanınmayan not için null döner;
 * arayüz onu saklamaz, "Ham notlar" altında olduğu gibi gösterir.
 */
type Pair = [tr: string, en: string];
type Rule = [RegExp, Pair | ((m: RegExpMatchArray) => Pair)];

const RULES: Rule[] = [
  [/^RSI aşırı alım bölgesinde/, ["Fiyat kısa sürede çok yükseldi, soluklanabilir.", "Price rose a lot in a short time and may need a breather."]],
  [/^RSI aşırı satım bölgesinde/, ["Fiyat kısa sürede çok düştü, toparlanabilir.", "Price fell a lot in a short time and may recover."]],
  [/^RSI pozitif momentum/, ["Son hareketlerde alıcılar biraz daha istekli.", "Buyers have been a little keener lately."]],
  [/^RSI negatif momentum/, ["Son hareketlerde satıcılar biraz daha istekli.", "Sellers have been a little keener lately."]],
  [/^Güçlü yükseliş trendi:/, ["Kısa, orta ve uzun vadede yön yukarı.", "The short, medium and long-term direction is up."]],
  [/^Güçlü düşüş trendi:/, ["Kısa, orta ve uzun vadede yön aşağı.", "The short, medium and long-term direction is down."]],
  [/^Fiyat uzun vadeli EMA200 üzerinde/, ["Fiyat uzun vadeli ortalamasının üstünde.", "Price is above its long-term average."]],
  [/^Fiyat uzun vadeli EMA200 altında/, ["Fiyat uzun vadeli ortalamasının altında.", "Price is below its long-term average."]],
  [/^MACD histogram pozitif/, ["Hız yukarı doğru.", "Momentum points up."]],
  [/^MACD histogram negatif/, ["Hız aşağı doğru.", "Momentum points down."]],
  [/^Fiyat Bollinger üst bandının üzerinde/, ["Fiyat her zamanki aralığının üstüne taştı.", "Price has spilled above its usual range."]],
  [/^Fiyat Bollinger alt bandının altında/, ["Fiyat her zamanki aralığının altına taştı.", "Price has spilled below its usual range."]],
  [/^Fiyat Bollinger ortalamasının üzerinde/, ["Fiyat her zamanki aralığının üst yarısında.", "Price is in the upper half of its usual range."]],
  [/^Fiyat Bollinger ortalamasının altında/, ["Fiyat her zamanki aralığının alt yarısında.", "Price is in the lower half of its usual range."]],
  [/^Güçlü pozitif momentum/, ["Son 10 günde belirgin yükseldi.", "It has risen clearly over the last 10 days."]],
  [/^Güçlü negatif momentum/, ["Son 10 günde belirgin düştü.", "It has fallen clearly over the last 10 days."]],
  [/^Yüksek volatilite ortamı/, ["Fiyat bu aralar sert oynuyor.", "Price is swinging hard these days."]],
  [/^Düşük volatilite ortamı/, ["Fiyat bu aralar sakin.", "Price is calm these days."]],
  [/^Chop filter/, ["Fiyat yerinde sayıyor, bu yüzden daha temkinli.", "Price is going nowhere, so it is being more careful."]],
  [/^Seans kapısı:/, ["Bu saatlerde geçmişte az tutturduğu için yeni görüş vermiyor.", "It has done poorly at this hour before, so it is holding back."]],
  [/^ML HOLD → TA analiz yönü: (SELL|BUY)/, (m) => m[1] === "SELL"
    ? ["Öğrenen model kararsız, grafik göstergeleri aşağıyı gösteriyor.", "The learner is undecided; the chart readings point down."]
    : ["Öğrenen model kararsız, grafik göstergeleri yukarıyı gösteriyor.", "The learner is undecided; the chart readings point up."]],
  [/^TA konsensüs ML yerine geçti/, ["Bu yüzden grafik göstergelerini esas aldı.", "So it went with the chart readings."]],
  [/^Düşük hacim$/, ["İşlem az, hareketlere güvenmek zor.", "Trading is thin, so moves are harder to trust."]],
  [/^Timeframes conflicting/, ["Zaman dilimleri birbiriyle çelişiyor.", "The timeframes disagree with each other."]],
  [/not allowed in TRANSITION$/, ["Piyasa yön değiştirme aşamasında, o yüzden bekliyor.", "The market is between directions, so it is waiting."]],
  [/^EMA'lar karışık sinyal veriyor/, ["Ortalamalar farklı yönleri gösteriyor.", "The averages point in different directions."]],
  [/^Trend gücü zayıf/, ["Belirgin bir yön yok, hareket zayıf.", "There is no clear direction and the move is weak."]],
  [/^Ana trend belirsiz/, ["Uzun vadede yön belli değil.", "The longer-term direction is unclear."]],
  [/aktif formasyon yok/, ["Grafikte tanıdık bir şekil yok.", "There is no familiar shape on the chart."]],
  [/^Fiyat destek ve direnç arasında/, ["Fiyat destekle direncin ortasında.", "Price is midway between support and resistance."]],
  [/^Tüm momentum göstergeleri aşağı/, ["Hız göstergelerinin hepsi aşağı bakıyor.", "Every momentum reading points down."]],
  [/^Tüm momentum göstergeleri yukarı/, ["Hız göstergelerinin hepsi yukarı bakıyor.", "Every momentum reading points up."]],
  [/ortalama band içinde/, ["Her zamanki kadar işlem var.", "Trading is about as busy as usual."]],
  [/^Benzer setup'larda %(\d+) başarı \((\d+) örnek\)/, (m) => [`Benzer ${m[2]} durumun %${m[1]} kadarında tuttu.`, `It was right in ${m[1]}% of ${m[2]} similar cases.`]],
  [/^Portföy risk limitleri uygun/, ["Risk sınırlarının içinde.", "Within the risk limits."]],
  [/^Makro nötr/, ["Genel piyasa havası sakin.", "The wider market mood is calm."]],
];

export function plainReason(raw: string, tr: boolean): string | null {
  const text = raw.replace(/^[^\p{L}\p{N}]+/u, "").trim();
  for (const [pattern, out] of RULES) {
    const m = text.match(pattern);
    if (m) return (typeof out === "function" ? out(m) : out)[tr ? 0 : 1];
  }
  return null;
}

/** Notları düz cümleler ve çevrilemeyen ham notlar olarak ayırır. */
export function splitReasons(items: string[], tr: boolean): { plain: string[]; raw: string[] } {
  const plain: string[] = [];
  const raw: string[] = [];
  for (const item of items) {
    const sentence = plainReason(item, tr);
    if (!sentence) raw.push(item);
    else if (!plain.includes(sentence)) plain.push(sentence);
  }
  return { plain, raw };
}

const CHECKS: [RegExp, Pair][] = [
  [/^Trend Analizi/, ["Genel yön", "Overall direction"]],
  [/^Rejim Tespiti/, ["Yönün gücü", "Strength of the direction"]],
  [/^Multi-Timeframe/, ["Zaman dilimleri uyuşuyor mu?", "Do the timeframes agree?"]],
  [/^Formasyon/, ["Grafik şekilleri", "Chart shapes"]],
  [/^Destek\/Direnç/, ["Destek ve direnç", "Support and resistance"]],
  [/^Momentum/, ["Hız", "Momentum"]],
  [/^Hacim/, ["İşlem yoğunluğu", "How busy trading is"]],
  [/^Learning/, ["Geçmişte ne yaptı?", "How did it do before?"]],
  [/^Portföy Risk/, ["Risk sınırları", "Risk limits"]],
  [/^Makro/, ["Genel piyasa havası", "Wider market mood"]],
];

export function checkName(raw: string, tr: boolean): string {
  return CHECKS.find(([p]) => p.test(raw))?.[1][tr ? 0 : 1] ?? raw;
}
