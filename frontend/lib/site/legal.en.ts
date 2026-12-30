import type { LegalDocument, LegalKey } from "./legal.tr";

const UPDATED = "23 December 2026";

export const legalEn: Record<LegalKey, LegalDocument> = {
  privacy: {
    title: "Privacy policy",
    lead: "What data we keep and why, who we share it with, and how to use your rights.",
    updated: UPDATED,
    contact: "privacy",
    sections: [
      {
        id: "veriler",
        title: "Data we collect",
        items: [
          { term: "Account details", text: "Your email address, and a name if you choose to give one. We never store your password itself, only a one-way hash of it." },
          { term: "Security records", text: "Your IP address, browser details and an identifier derived from the two when you sign up or log in. We use them to prevent fake accounts and unauthorised access." },
          { term: "Notification token", text: "Your device's notification token, if you turn on notifications in the mobile app." },
          { term: "What you write to us", text: "Problem reports and support messages, with your email address if you add it for a reply." },
        ],
      },
      {
        id: "toplamadiklarimiz",
        title: "Data we never ask for",
        paragraphs: [
          "We do not ask for your broker password, bank details or card details. Do not reply to anyone who asks for them in our name.",
          "We do not use advertising trackers or third-party analytics on the site.",
        ],
      },
      {
        id: "amac",
        title: "Why we use it",
        items: [
          { term: "To provide the service", text: "To open your account, keep you logged in and send the notifications you ask for. The legal basis is our contract with you." },
          { term: "To keep it secure", text: "To prevent abuse and unauthorised access. The legal basis is our legitimate interest." },
          { term: "To answer you", text: "To handle support requests and the problems you report." },
          { term: "To meet legal duties", text: "To respond to lawful requests from competent authorities." },
        ],
      },
      {
        id: "paylasim",
        title: "Our service providers",
        paragraphs: [
          "We do not sell or rent your personal data. We rely on the providers below to run the service. Their servers may be outside Türkiye.",
        ],
        items: [
          { term: "Supabase", text: "Database." },
          { term: "Railway and Netlify", text: "Server and website hosting." },
          { term: "Cloudflare Turnstile", text: "A check during sign-up that prevents automated accounts." },
          { term: "Resend", text: "Verification and password reset emails." },
          { term: "Apple and Google", text: "Delivery of mobile notifications." },
          { term: "AI providers", text: "Written commentary based on market data. Your account details are not sent to them." },
        ],
      },
      {
        id: "tarayici",
        title: "What stays in your browser",
        paragraphs: [
          "Your session key, language, chart settings and sound settings are kept in your browser's local storage. The session key is removed when you log out. Clear the site data in your browser to remove the rest.",
        ],
      },
      {
        id: "sure",
        title: "How long we keep it",
        paragraphs: [
          "Account data is kept while your account is open. Sessions expire after 7 days.",
          "When you delete your account, your profile, sessions, notification tokens and the reports linked to your account are permanently deleted. Copies in backups go when the backup expires. Records we are legally required to keep are the exception.",
        ],
      },
      {
        id: "haklar",
        title: "Your rights",
        paragraphs: [
          "Under Article 11 of the Turkish data protection law (KVKK), and the GDPR where it applies, you can access your data, have it corrected or deleted, object to its processing and ask for a copy.",
          "You can delete your account from your account settings. For other requests, send us an email. We reply within 30 days. If our answer does not satisfy you, you can complain to the data protection authority.",
        ],
      },
      {
        id: "guvenlik",
        title: "Security",
        paragraphs: [
          "Traffic between you and the site is encrypted, and access to the database is restricted. No system is completely secure. If a breach affects your data, we will inform you and the authority within the legal deadline.",
        ],
      },
      {
        id: "cocuklar",
        title: "Age limit",
        paragraphs: ["ForexSAI is not intended for anyone under 18. If we learn that a minor has opened an account, we delete it."],
      },
      {
        id: "degisiklik",
        title: "Changes",
        paragraphs: ["If we change this text we update the date above. We announce important changes that affect your rights separately."],
      },
    ],
  },
  terms: {
    title: "Terms of use",
    lead: "The rules that apply when you use ForexSAI. You accept them when you create an account.",
    updated: UPDATED,
    contact: "support",
    sections: [
      {
        id: "hizmet",
        title: "What the service covers",
        paragraphs: [
          "ForexSAI is an analysis panel that provides market data, charts, model signals and news. It does not transmit orders, hold money or assets, or act as a broker.",
          "The service is in early access. Features may change, pause or be removed.",
        ],
      },
      {
        id: "tavsiye",
        title: "Not investment advice",
        paragraphs: [
          "ForexSAI is not an investment firm authorised by the Capital Markets Board of Türkiye. Nothing in the panel is investment advice, a personal recommendation or an offer to buy or sell.",
          "The content is prepared without knowledge of your finances, risk tolerance or goals. You are responsible for your trading decisions. Read the risk disclosure for details.",
        ],
      },
      {
        id: "hesap",
        title: "Your account",
        items: [
          { term: "Age", text: "You must be at least 18 to open an account." },
          { term: "Accurate details", text: "Use an email address that belongs to you and that you can open." },
          { term: "Security", text: "Do not share your password. Tell us if you notice unauthorised access." },
          { term: "One person", text: "Your account is personal. It cannot be transferred or shared." },
        ],
      },
      {
        id: "yasaklar",
        title: "Uses that are not allowed",
        items: [
          { term: "Bulk data collection", text: "Collecting data with bots or similar tools without our written permission." },
          { term: "Resale", text: "Selling, publishing or presenting signals or analysis as your own without permission." },
          { term: "Causing harm", text: "Trying to get around security measures, slowing the service down or accessing other users' accounts." },
        ],
      },
      {
        id: "ucret",
        title: "Fees",
        paragraphs: [
          "Early access is free. If a paid plan opens, its price, term, and cancellation and withdrawal conditions are shown before you buy. You will not be moved to a paid plan without your explicit consent.",
        ],
      },
      {
        id: "veri",
        title: "Accuracy of data",
        paragraphs: [
          "Prices and news come from third parties. They can be late, incomplete or wrong, and can differ from your broker's prices. Check the price on your own platform before you trade.",
        ],
      },
      {
        id: "sorumluluk",
        title: "Limits of liability",
        paragraphs: [
          "We provide the service as it is. To the extent the law allows, we are not liable for trading losses, lost profit, or indirect losses caused by late data or outages.",
          "This clause does not remove liability for intent or gross negligence, or the consumer rights you cannot waive.",
        ],
      },
      {
        id: "fikri",
        title: "Intellectual property",
        paragraphs: [
          "The software, design, models and text belong to ForexSAI or its licensors. You receive a non-transferable permission to use the panel for personal purposes. We may use suggestions you send us to improve the service.",
        ],
      },
      {
        id: "sona-erme",
        title: "Closing an account",
        paragraphs: [
          "You can delete your account from settings at any time. We may suspend or close an account that breaks these terms or creates a security risk. We give the reason where we can.",
        ],
      },
      {
        id: "hukuk",
        title: "Governing law",
        paragraphs: [
          "These terms are governed by the law of the Republic of Türkiye. The courts and enforcement offices of Istanbul have jurisdiction. Consumers keep the right to apply to the consumer arbitration committee and court where they live.",
        ],
      },
      {
        id: "degisiklik",
        title: "Changes to these terms",
        paragraphs: ["If we update the terms we change the date above. We announce important changes before they take effect."],
      },
    ],
  },
  risk: {
    title: "Risk disclosure",
    lead: "Leveraged trading carries a high level of risk and you can lose all the money you put in. Read this page before you trade.",
    updated: UPDATED,
    contact: "support",
    sections: [
      {
        id: "tavsiye",
        title: "This is not investment advice",
        paragraphs: [
          "The information, comments and assessments here are not part of an investment advisory service. Investment advice is given individually by authorised firms, taking each person's risk and return preferences into account.",
          "The comments here are general and may not suit your financial situation. Decisions based only on this information may not produce the result you expect.",
        ],
      },
      {
        id: "kaldirac",
        title: "Leverage risk",
        paragraphs: [
          "Leverage lets you open a large position with a small deposit. It magnifies losses as well as gains. A small move against you can wipe out your whole deposit.",
          "Do not trade with money you cannot afford to lose, borrowed money or money you need to live on.",
        ],
      },
      {
        id: "modeller",
        title: "Limits of the models",
        items: [
          { term: "The past is not the future", text: "Models learn from past data. Earlier success may not continue when market conditions change." },
          { term: "Probability is not certainty", text: "Even a high confidence score does not mean the signal cannot lose." },
          { term: "A calculated result is not a real trade", text: "Results on the performance screen are calculated from the signal price. Spread, slippage, commission and delay lower your real result." },
          { term: "AI can be wrong", text: "Written commentary may contain wrong or missing information." },
        ],
      },
      {
        id: "piyasa",
        title: "Market risks",
        items: [
          { term: "Sudden moves", text: "Price can jump within seconds around news and data releases. Your stop may not be filled at the price you set." },
          { term: "Gaps", text: "A gap that forms while the market is closed can cause a larger loss than expected at the open." },
          { term: "Liquidity", text: "Spreads widen and costs rise in quiet hours." },
        ],
      },
      {
        id: "teknik",
        title: "Technical risks",
        paragraphs: [
          "Data can be late, connections can drop and the panel can become unavailable. Do not rely on ForexSAI alone to manage open positions.",
        ],
      },
      {
        id: "oneri",
        title: "Before you trade",
        items: [
          { term: "Set your loss first", text: "Work out how much you are willing to lose on each trade before you enter." },
          { term: "Test on a demo account", text: "Use a new method on a demo account before you use real money." },
          { term: "Ask a professional", text: "If you are unsure, get help from an authorised investment firm." },
        ],
      },
    ],
  },
};
