import type { Metadata, Viewport } from "next";
import { Figtree, Gabarito } from "next/font/google";
import "./theme.tokens.css";
import "./globals.css";
import "./motion.css";
import Providers from "./providers";

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  minimumScale: 1,
  maximumScale: 5,
  viewportFit: "cover",
  themeColor: "#04060C",
};

// latin-ext şart: ğ, ş, ı ve İ bu alt kümede. Yoksa Türkçe harfler başka bir yazı tipine düşer.
const body = Figtree({ subsets: ["latin", "latin-ext"], variable: "--font-body", display: "swap" });
const display = Gabarito({ subsets: ["latin", "latin-ext"], variable: "--font-display", display: "swap" });

export const metadata: Metadata = {
  title: "ForexSAI | Six models, one calm answer",
  description: "Six models read the Nasdaq 100, DAX, gold and oil with you and explain what they see in plain words.",
  manifest: "/site.webmanifest",
  metadataBase: new URL("https://www.forexsai.com"),
  icons: {
    icon: [
      // Yeni adresler: tarayıcıların sakladığı eski simge yerine yenisi istensin
      { url: "/logo/icon-32.png", sizes: "32x32", type: "image/png" },
      { url: "/logo/icon-16.png", sizes: "16x16", type: "image/png" },
      { url: "/logo/icon.svg", sizes: "any", type: "image/svg+xml" },
    ],
    apple: "/logo/apple-touch-icon.png",
    shortcut: "/logo/icon-48.png",
  },
  openGraph: {
    title: "ForexSAI | Six models, one calm answer",
    description: "Six models read the Nasdaq 100, DAX, gold and oil with you and explain what they see in plain words.",
    url: "https://www.forexsai.com",
    siteName: "ForexSAI",
    images: [
      {
        url: "/logo/paylasim.png",
        width: 1200,
        height: 630,
        alt: "ForexSAI",
      },
    ],
    locale: "en_US",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "ForexSAI | Six models, one calm answer",
    description: "Six models read the Nasdaq 100, DAX, gold and oil with you and explain what they see in plain words.",
    images: ["/logo/paylasim.png"],
  },
};

/** Türkçe ziyaretçi, sunucunun İngilizce çizimini görmeden kendi dilini görsün; betik çalışmazsa sayfa gizlenmez. */
const LOCALE_SCRIPT = `try{var l=localStorage.getItem("locale")||(/^tr/i.test(navigator.language)?"tr":"en");if(l==="tr"){var d=document.documentElement;d.dataset.localePending="";setTimeout(function(){delete d.dataset.localePending},2500)}}catch(e){}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning data-theme="premium" className={`${body.variable} ${display.variable}`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: LOCALE_SCRIPT }} />
      </head>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
