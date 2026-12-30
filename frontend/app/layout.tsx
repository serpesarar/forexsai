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
  title: "ForexsAI | Six models, one calm answer",
  description: "Six models read the Nasdaq 100, DAX, gold and oil with you and explain what they see in plain words.",
  manifest: "/site.webmanifest",
  metadataBase: new URL("https://www.forexsai.com"),
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "any" },
      { url: "/favicon-16x16.png", sizes: "16x16", type: "image/png" },
      { url: "/favicon-32x32.png", sizes: "32x32", type: "image/png" },
    ],
    apple: "/apple-touch-icon.png",
    shortcut: "/favicon.ico",
  },
  openGraph: {
    title: "ForexsAI | Six models, one calm answer",
    description: "Six models read the Nasdaq 100, DAX, gold and oil with you and explain what they see in plain words.",
    url: "https://www.forexsai.com",
    siteName: "ForexsAI",
    images: [
      {
        url: "/android-chrome-512x512.png",
        width: 512,
        height: 512,
        alt: "ForexsAI Logo",
      },
    ],
    locale: "en_US",
    type: "website",
  },
  twitter: {
    card: "summary",
    title: "ForexsAI | Six models, one calm answer",
    description: "Six models read the Nasdaq 100, DAX, gold and oil with you and explain what they see in plain words.",
    images: ["/android-chrome-512x512.png"],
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
