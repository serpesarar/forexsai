import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "com.forexsai.app",
  appName: "ForexSAI",
  webDir: "out",
  backgroundColor: "#0E1015",
  server: {
    // Serve bundled static assets natively (required for offline resilience & Apple Guideline 4.2)
    androidScheme: "https",
    iosScheme: "capacitor",
    allowNavigation: [
      "www.forexsai.com",
      "forexsai.com",
      "upbeat-flow-production.up.railway.app",
      "forexsai-production.up.railway.app",
    ],
  },
  ios: {
    scheme: "ForexSAI",
    contentInset: "never",
    backgroundColor: "#0E1015",
    preferredContentMode: "mobile",
    allowsLinkPreview: false,
    limitsNavigationsToAppBoundDomains: false,
  },
  android: {
    backgroundColor: "#0E1015",
    allowMixedContent: false,
    captureInput: true,
    webContentsDebuggingEnabled: false,
  },
  plugins: {
    CapacitorHttp: {
      enabled: true,
    },
    SplashScreen: {
      launchShowDuration: 1800,
      launchAutoHide: false,
      backgroundColor: "#0E1015",
      androidSplashResourceName: "splash",
      androidScaleType: "CENTER_CROP",
      showSpinner: false,
      splashFullScreen: true,
      splashImmersive: true,
    },
    StatusBar: {
      style: "DARK",
      backgroundColor: "#0E1015",
      overlaysWebView: true,
    },
    PushNotifications: {
      presentationOptions: ["badge", "sound", "alert"],
    },
  },
};

export default config;
