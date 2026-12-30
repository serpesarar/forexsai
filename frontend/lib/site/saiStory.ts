/**
 * Sai'nin anlamı: boğa ve ayı baştan taraf tutar, gergedan kanıta bakar. Her bölüm trader'ın yaşadığı bir an,
 * dayandığı gerçek ve ForexSAI'deki karşılığıdır. Kazanç vaadi yoktur ve olmamalı.
 */
export const SAI_STORY = {
  tr: {
    kicker: "Neden gergedan?",
    title: ["Boğa emin.", "Ayı emin.", "Sai soruyor."],
    lead: "Piyasanın iki hayvanı var, ikisi de tarafını baştan seçmiş. Sai üçüncüsü: önce kanıt ister, kanıt yoksa bekler.",
    name: "Japoncada 犀 (sai) gergedan demek. 犀利 (sairi) ise keskin, isabetli.",
    animals: ["Boğa", "Ayı", "Sai"],
    momentsTitle: "Aynı an, üç tepki",
    moments: [
      { when: "Fiyat sert düştü", says: ["Ucuzladı, alayım.", "Daha yeni başladı.", "Destek tuttu mu?"] },
      { when: "Akşam faiz kararı var", says: ["İyi gelir.", "Kötü gelir.", "Saat kaçta?"] },
      { when: "İşlem ters gitti", says: ["Döner.", "Döner.", "Stop neredeydi?"] },
    ],
    inApp: "ForexSAI'de",
    chapters: [
      {
        title: "Kanıt yoksa taraf yok",
        text: "Yönü seçtikten sonra grafiğe bakarsan her mum seni haklı çıkarır. Sai yönü en sona bırakır.",
        factLabel: "Gergedanda", fact: "Uzağı iyi göremez. Bunu bilir gibi kulağına ve burnuna güvenir.",
        app: "Altı model ayrı ayrı oy verir. Bölündüklerinde saklamaz, kaçının ne dediğini yazar.",
      },
      {
        title: "Saati belli olan risk",
        text: "Faiz kararının günü de saati de önceden bellidir. Yine de o dakikaya plansız girmek çok kolaydır.",
        factLabel: "Finansta", fact: "Adı gri gergedan: olasılığı yüksek, etkisi büyük, ama görmezden gelinen risk. Terim Michele Wucker'ın.",
        app: "Yüksek etkili bir açıklama yaklaşınca Sai adını ve kalan süreyi söyler.",
      },
      {
        title: "Kırılan desteğin altında durulmaz",
        text: "Stopu bir adım daha aşağı çekmek, düşen mumu elle tutmaktır. Bazen döner, o yüzden alışkanlık olur. Dönmediği gün pahalıya patlar.",
        factLabel: "Ana sayfada", fact: "Sai her mumu kaldırmaz. Bazen destek kırılır, o zaman kenara çekilir.",
        app: "Her sinyalin stopu, girişiyle birlikte baştan bellidir.",
      },
      {
        title: "Kaybeden de kayda geçer",
        text: "Kazandığın işlemi anlatmak kolaydır. Seni geliştiren, kaybettiğine dönüp bakmaktır.",
        factLabel: "Gergedanda", fact: "Boynuz tırnakla aynı maddedendir. Ömür boyu uzar, kırılırsa yeniden çıkabilir.",
        app: "Hedefe varan da stopa takılan da sonucuyla birlikte görünür.",
      },
    ],
    noteTitle: "Sai'nin yapmadığı",
    note: "Gerçek fiyat grafiğinde mum itmez. Al ya da sat demez, kazanç sözü vermez. Karar da risk de senin.",
    more: "Neden gergedan?",
    closing: "Taraf seçmeden önce bak",
    closingText: "Ücretsiz hesap aç, altı modelin ne dediğini gör.",
  },
  en: {
    kicker: "Why a rhino?",
    title: ["The bull is sure.", "The bear is sure.", "Sai asks."],
    lead: "The market has two animals, and both picked a side from the start. Sai is the third: evidence first, and if there is none, it waits.",
    name: "In Japanese, 犀 (sai) means rhinoceros. 犀利 (sairi) means sharp and incisive.",
    animals: ["Bull", "Bear", "Sai"],
    momentsTitle: "Same moment, three reactions",
    moments: [
      { when: "Price just dropped hard", says: ["Cheap, I'll buy.", "It's only starting.", "Did support hold?"] },
      { when: "Rate decision tonight", says: ["It'll be good.", "It'll be bad.", "What time?"] },
      { when: "The trade went wrong", says: ["It'll come back.", "It'll come back.", "Where was the stop?"] },
    ],
    inApp: "In ForexSAI",
    chapters: [
      {
        title: "No evidence, no side",
        text: "Pick a direction before you open the chart and every candle will agree with you. Sai leaves direction for last.",
        factLabel: "In rhinos", fact: "They see poorly at a distance, so they rely on hearing and smell.",
        app: "Six models vote separately. When they split, it isn't hidden: you see how many said what.",
      },
      {
        title: "The risk with a known time",
        text: "The day and hour of a rate decision are known in advance. Walking into that minute without a plan is still easy.",
        factLabel: "In finance", fact: "It's called a gray rhino: likely, high impact, and still ignored. The term is Michele Wucker's.",
        app: "When a high-impact release is close, Sai tells you its name and how long is left.",
      },
      {
        title: "Don't stand under broken support",
        text: "Moving your stop one step lower is trying to catch the candle by hand. Sometimes it comes back, which is how it becomes a habit. The day it doesn't is expensive.",
        factLabel: "On the home page", fact: "Sai doesn't lift every candle. Sometimes support breaks, and it steps aside.",
        app: "Every signal has its stop set together with its entry.",
      },
      {
        title: "Losers go on record too",
        text: "Talking about a winning trade is easy. Looking back at the losing one is what makes you better.",
        factLabel: "In rhinos", fact: "The horn is made of the same material as our nails. It grows for life and can grow back after a break.",
        app: "Trades that hit the target and trades that hit the stop are both shown with their result.",
      },
    ],
    noteTitle: "What Sai won't do",
    note: "It doesn't push candles on the real price chart. It never says buy or sell, and it promises no profit. The decision and the risk are yours.",
    more: "Why a rhino?",
    closing: "Look before you pick a side",
    closingText: "Open a free account and see what the six models say.",
  },
} as const;
