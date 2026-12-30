export interface LegalSection {
  id: string;
  title: string;
  paragraphs?: string[];
  items?: { term: string; text: string }[];
}

export interface LegalDocument {
  title: string;
  lead: string;
  updated: string;
  contact: "privacy" | "support";
  sections: LegalSection[];
}

const UPDATED = "23 Aralık 2026";

export const legalTr = {
  privacy: {
    title: "Gizlilik politikası",
    lead: "Hangi verinizi neden tuttuğumuzu, kimlerle paylaştığımızı ve haklarınızı nasıl kullanacağınızı anlatır.",
    updated: UPDATED,
    contact: "privacy",
    sections: [
      {
        id: "veriler",
        title: "Topladığımız veriler",
        items: [
          { term: "Hesap bilgileri", text: "E-posta adresiniz ve isterseniz yazdığınız ad. Şifrenizin kendisi saklanmaz, geri çevrilemeyen bir özeti saklanır." },
          { term: "Güvenlik kayıtları", text: "Kayıt ve oturum açma sırasında IP adresi, tarayıcı bilgisi ve bu ikisinden üretilen bir tanımlayıcı. Sahte hesapları ve yetkisiz girişleri önlemek için kullanılır." },
          { term: "Bildirim bilgisi", text: "Mobil uygulamada bildirimleri açarsanız cihazınızın bildirim anahtarı." },
          { term: "Bize yazdıklarınız", text: "Sorun bildirimi ve destek mesajlarınız, eklediyseniz yanıt için e-posta adresiniz." },
        ],
      },
      {
        id: "toplamadiklarimiz",
        title: "İstemediğimiz veriler",
        paragraphs: [
          "Aracı kurum şifrenizi, banka veya kart bilgilerinizi istemeyiz. Bu bilgileri bizim adımıza isteyen birine yanıt vermeyin.",
          "Sitede reklam veya üçüncü taraf analiz izleyicisi kullanmayız.",
        ],
      },
      {
        id: "amac",
        title: "Neden kullanıyoruz",
        items: [
          { term: "Hizmeti sunmak", text: "Hesabınızı açmak, oturumunuzu sürdürmek ve istediğiniz bildirimleri göndermek. Hukuki dayanağı aramızdaki sözleşmedir." },
          { term: "Güvenliği sağlamak", text: "Kötüye kullanımı ve yetkisiz girişi önlemek. Hukuki dayanağı meşru menfaatimizdir." },
          { term: "Size yanıt vermek", text: "Destek isteklerinizi ve bildirdiğiniz sorunları çözmek." },
          { term: "Yasal yükümlülükler", text: "Yetkili makamların hukuka uygun taleplerini karşılamak." },
        ],
      },
      {
        id: "paylasim",
        title: "Hizmet sağlayıcılarımız",
        paragraphs: [
          "Kişisel verilerinizi satmayız ve kiralamayız. Hizmeti çalıştırmak için aşağıdaki sağlayıcılardan yararlanırız. Bu şirketlerin sunucuları Türkiye dışında olabilir.",
        ],
        items: [
          { term: "Supabase", text: "Veritabanı." },
          { term: "Railway ve Netlify", text: "Sunucu ve web sitesi barındırma." },
          { term: "Cloudflare Turnstile", text: "Kayıt sırasında otomatik hesap açılmasını önleyen doğrulama." },
          { term: "Resend", text: "Doğrulama ve şifre yenileme e-postaları." },
          { term: "Apple ve Google", text: "Mobil bildirimlerin iletilmesi." },
          { term: "Yapay zekâ sağlayıcıları", text: "Piyasa verisinden yazılı yorum üretmek. Hesap bilgileriniz bu sağlayıcılara gönderilmez." },
        ],
      },
      {
        id: "tarayici",
        title: "Tarayıcınızda tutulanlar",
        paragraphs: [
          "Oturum anahtarınız, dil seçiminiz, grafik ve ses ayarlarınız tarayıcınızın yerel deposunda tutulur. Çıkış yaptığınızda oturum anahtarı silinir. Kalan ayarları tarayıcınızın site verilerini temizleyerek kaldırabilirsiniz.",
        ],
      },
      {
        id: "sure",
        title: "Ne kadar saklıyoruz",
        paragraphs: [
          "Hesap verileriniz hesabınız açık olduğu sürece saklanır. Oturumlar 7 gün sonra geçersiz olur.",
          "Hesabınızı sildiğinizde profiliniz, oturumlarınız, bildirim anahtarlarınız ve hesabınıza bağlı bildirimler kalıcı olarak silinir. Yedeklerdeki kopyalar yedekleme süresi dolunca kalkar. Yasaların saklamamızı zorunlu kıldığı kayıtlar bunun dışındadır.",
        ],
      },
      {
        id: "haklar",
        title: "Haklarınız",
        paragraphs: [
          "KVKK'nın 11. maddesi ve uygulandığı ölçüde GDPR uyarınca verilerinize erişebilir, düzeltilmesini veya silinmesini isteyebilir, işlenmesine itiraz edebilir ve verilerinizin bir kopyasını talep edebilirsiniz.",
          "Hesabınızı hesap ayarlarından silebilirsiniz. Diğer talepler için bize e-posta gönderin. En geç 30 gün içinde yanıt veririz. Yanıtımızı yeterli bulmazsanız Kişisel Verileri Koruma Kurulu'na şikâyette bulunabilirsiniz.",
        ],
      },
      {
        id: "guvenlik",
        title: "Güvenlik",
        paragraphs: [
          "Siteyle aranızdaki trafik şifrelenir ve veritabanına erişim yetkiyle sınırlanır. Hiçbir sistem tamamen güvenli değildir. Verilerinizi etkileyen bir ihlal olursa sizi ve yetkili kurumu yasal süresi içinde bilgilendiririz.",
        ],
      },
      {
        id: "cocuklar",
        title: "Yaş sınırı",
        paragraphs: ["ForexSAI 18 yaşından küçüklere yönelik değildir. 18 yaşından küçük birinin hesap açtığını öğrenirsek hesabı sileriz."],
      },
      {
        id: "degisiklik",
        title: "Değişiklikler",
        paragraphs: ["Bu metni değiştirirsek yukarıdaki tarihi güncelleriz. Haklarınızı etkileyen önemli değişiklikleri ayrıca duyururuz."],
      },
    ],
  },
  terms: {
    title: "Kullanım koşulları",
    lead: "ForexSAI'yi kullanırken geçerli olan kurallar. Hesap açtığınızda bu koşulları kabul etmiş olursunuz.",
    updated: UPDATED,
    contact: "support",
    sections: [
      {
        id: "hizmet",
        title: "Hizmetin kapsamı",
        paragraphs: [
          "ForexSAI; piyasa verisi, grafik, model sinyali ve haber sunan bir analiz panelidir. Emir iletmez, para veya varlık saklamaz, aracılık yapmaz.",
          "Hizmet erken erişim dönemindedir. Özellikler değişebilir, ara verilebilir veya kaldırılabilir.",
        ],
      },
      {
        id: "tavsiye",
        title: "Yatırım tavsiyesi değildir",
        paragraphs: [
          "ForexSAI, Sermaye Piyasası Kurulu tarafından yetkilendirilmiş bir yatırım kuruluşu değildir. Paneldeki hiçbir içerik yatırım danışmanlığı, kişiye özel tavsiye veya alım satım teklifi sayılmaz.",
          "İçerik; mali durumunuzu, risk tercihinizi ve hedeflerinizi bilmeden hazırlanır. İşlem kararlarınızdan siz sorumlusunuz. Ayrıntılar için risk bildirimini okuyun.",
        ],
      },
      {
        id: "hesap",
        title: "Hesabınız",
        items: [
          { term: "Yaş", text: "Hesap açmak için en az 18 yaşında olmalısınız." },
          { term: "Doğru bilgi", text: "Size ait, erişebildiğiniz bir e-posta adresi kullanın." },
          { term: "Güvenlik", text: "Şifrenizi paylaşmayın. Yetkisiz bir giriş fark ederseniz bize haber verin." },
          { term: "Tek kişi", text: "Hesap size özeldir, devredilemez ve ortak kullanılamaz." },
        ],
      },
      {
        id: "yasaklar",
        title: "İzin verilmeyen kullanım",
        items: [
          { term: "Toplu veri çekme", text: "Yazılı iznimiz olmadan bot veya benzeri araçlarla veri toplamak." },
          { term: "Yeniden satış", text: "Sinyalleri veya analizleri izinsiz satmak, yayımlamak ya da kendi ürününüz gibi sunmak." },
          { term: "Zarar verme", text: "Güvenlik önlemlerini aşmaya çalışmak, hizmeti yavaşlatmak veya başka kullanıcıların hesabına erişmek." },
        ],
      },
      {
        id: "ucret",
        title: "Ücretler",
        paragraphs: [
          "Erken erişim ücretsizdir. Ücretli bir plan açılırsa fiyatı, süresi, iptal ve cayma koşulları satın almadan önce gösterilir. Açık onayınız olmadan ücretli plana geçirilmezsiniz.",
        ],
      },
      {
        id: "veri",
        title: "Verinin doğruluğu",
        paragraphs: [
          "Fiyatlar ve haberler üçüncü taraf kaynaklardan gelir. Gecikebilir, eksik veya hatalı olabilir ve aracı kurumunuzun fiyatından farklı olabilir. İşlem yapmadan önce fiyatı kendi platformunuzda doğrulayın.",
        ],
      },
      {
        id: "sorumluluk",
        title: "Sorumluluğun sınırı",
        paragraphs: [
          "Hizmeti olduğu gibi sunarız. Yasaların izin verdiği ölçüde; işlem zararlarından, kâr kaybından, veri gecikmesinden veya kesintiden doğan dolaylı zararlardan sorumlu değiliz.",
          "Bu madde, kasıt veya ağır kusurdan doğan sorumluluğu ve tüketici olarak vazgeçilemeyen haklarınızı ortadan kaldırmaz.",
        ],
      },
      {
        id: "fikri",
        title: "Fikri haklar",
        paragraphs: [
          "Yazılım, tasarım, modeller ve metinler ForexSAI'ye veya lisans verenlerine aittir. Size, paneli kişisel amaçla kullanmanız için devredilemez bir kullanım izni verilir. Gönderdiğiniz önerileri hizmeti geliştirmek için kullanabiliriz.",
        ],
      },
      {
        id: "sona-erme",
        title: "Hesabın kapatılması",
        paragraphs: [
          "Hesabınızı istediğiniz zaman ayarlardan silebilirsiniz. Bu koşulların ihlali veya güvenlik riski hâlinde hesabı askıya alabilir ya da kapatabiliriz. Mümkün olduğunda gerekçesini bildiririz.",
        ],
      },
      {
        id: "hukuk",
        title: "Uygulanacak hukuk",
        paragraphs: [
          "Bu koşullara Türkiye Cumhuriyeti hukuku uygulanır. Uyuşmazlıklarda İstanbul mahkemeleri ve icra daireleri yetkilidir. Tüketicilerin kendi yerleşim yerindeki tüketici hakem heyetine ve mahkemesine başvurma hakkı saklıdır.",
        ],
      },
      {
        id: "degisiklik",
        title: "Koşullardaki değişiklikler",
        paragraphs: ["Koşulları güncellersek yukarıdaki tarihi değiştiririz. Önemli değişiklikleri yürürlüğe girmeden önce duyururuz."],
      },
    ],
  },
  risk: {
    title: "Risk bildirimi",
    lead: "Kaldıraçlı işlemler yüksek risk taşır ve yatırdığınız paranın tamamını kaybetmenize yol açabilir. İşlem yapmadan önce bu sayfayı okuyun.",
    updated: UPDATED,
    contact: "support",
    sections: [
      {
        id: "tavsiye",
        title: "Bu bir yatırım tavsiyesi değildir",
        paragraphs: [
          "Burada yer alan yatırım bilgi, yorum ve değerlendirmeleri yatırım danışmanlığı kapsamında değildir. Yatırım danışmanlığı hizmeti, yetkili kuruluşlar tarafından kişilerin risk ve getiri tercihleri dikkate alınarak kişiye özel sunulur.",
          "Buradaki yorumlar genel niteliktedir ve mali durumunuza uygun olmayabilir. Yalnızca bu bilgilere dayanarak yatırım kararı verilmesi beklentilerinize uygun sonuç doğurmayabilir.",
        ],
      },
      {
        id: "kaldirac",
        title: "Kaldıraç riski",
        paragraphs: [
          "Kaldıraç, küçük bir teminatla büyük bir pozisyon açmanızı sağlar. Kazancı olduğu gibi kaybı da büyütür. Fiyatın aleyhinize küçük bir hareketi teminatınızın tamamını silebilir.",
          "Kaybetmeyi göze alamayacağınız parayla, borçla veya geçiminiz için gereken parayla işlem yapmayın.",
        ],
      },
      {
        id: "modeller",
        title: "Modellerin sınırı",
        items: [
          { term: "Geçmiş, gelecek değildir", text: "Modeller geçmiş veriden öğrenir. Piyasa koşulları değiştiğinde önceki başarı sürmeyebilir." },
          { term: "Olasılık, kesinlik değildir", text: "Yüksek güven puanı bile sinyalin kaybetmeyeceği anlamına gelmez." },
          { term: "Hesaplanan sonuç, gerçek işlem değildir", text: "Performans ekranındaki sonuçlar sinyal fiyatından hesaplanır. Makas, kayma, komisyon ve gecikme gerçek sonucunuzu düşürür." },
          { term: "Yapay zekâ hata yapabilir", text: "Yazılı yorumlar yanlış veya eksik bilgi içerebilir." },
        ],
      },
      {
        id: "piyasa",
        title: "Piyasa riskleri",
        items: [
          { term: "Ani hareket", text: "Haber ve veri açıklamalarında fiyat saniyeler içinde sıçrayabilir. Zarar kes emriniz istediğiniz fiyattan gerçekleşmeyebilir." },
          { term: "Boşluk", text: "Piyasa kapalıyken oluşan fark, açılışta beklenenden büyük kayba yol açabilir." },
          { term: "Likidite", text: "Az işlem olan saatlerde makas açılır ve maliyet artar." },
        ],
      },
      {
        id: "teknik",
        title: "Teknik riskler",
        paragraphs: [
          "Veri gecikebilir, bağlantı kesilebilir veya panel erişilemez olabilir. Açık pozisyonlarınızı yönetmek için yalnızca ForexSAI'ye güvenmeyin.",
        ],
      },
      {
        id: "oneri",
        title: "İşlem yapmadan önce",
        items: [
          { term: "Zararınızı baştan belirleyin", text: "Her işlemde kaybetmeyi göze aldığınız tutarı girmeden önce hesaplayın." },
          { term: "Deneme hesabında sınayın", text: "Yeni bir yöntemi gerçek paradan önce deneme hesabında kullanın." },
          { term: "Uzmana danışın", text: "Emin değilseniz yetkili bir yatırım kuruluşundan destek alın." },
        ],
      },
    ],
  },
} satisfies Record<string, LegalDocument>;

export type LegalKey = keyof typeof legalTr;
