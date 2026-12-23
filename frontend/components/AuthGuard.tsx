"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore, useIsAuthenticated } from "../lib/auth/store";
import { isNativePlatform } from "../lib/mobile/nativeBridge";
import { Activity, Loader2 } from "lucide-react";

// Demo mode: only on localhost + env flag
const isDemoMode = (): boolean => {
  if (typeof window === "undefined") return false;
  const host = window.location.hostname;
  const isLocalhost = host === "localhost" || host === "127.0.0.1";
  // iOS/Android uygulamasının adresi de "localhost"tur; mağaza sürümü demo oturumu açmamalı
  return isLocalhost && !isNativePlatform() && process.env.NEXT_PUBLIC_DEMO_MODE === "true";
};

const waitForHydration = (): Promise<void> => {
  return new Promise((resolve) => {
    const check = () => {
      if (useAuthStore.getState()._hasHydrated) {
        resolve();
      } else {
        setTimeout(check, 50);
      }
    };
    check();
  });
};

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const isAuthenticated = useIsAuthenticated();
  const { checkAuth } = useAuthStore();
  const [isChecking, setIsChecking] = useState(true);

  useEffect(() => {
    const check = async () => {
      await waitForHydration();

      // Demo mode bypass for localhost agent testing
      if (isDemoMode()) {
        const { isAuthenticated, user, token, setUser, setToken } = useAuthStore.getState();
        if (!isAuthenticated && user && token) {
          // Persist'ten gelen GERÇEK oturumu demo kullanıcıyla EZME —
          // isAuthenticated partialize dışı olduğundan her yüklemede false
          // başlar; localde token'lı kullanıcıyı oturumlu say.
          useAuthStore.setState({ isAuthenticated: true });
        } else if (!isAuthenticated) {
          console.log("%c🟢 DEMO MODE ACTIVE", "color: var(--accent-positive); font-size: 16px; font-weight: bold;");
          // Inject demo user into zustand store
          const demoUser = {
            id: "999",
            email: "demo@forexsai.com",
            full_name: "Demo Trader",
            membership_tier: "pro" as const,
            tier_expires_at: null,
            referral_code: "DEMO999",
            referral_count: 0,
            email_verified: true,
            is_pro: true,
            can_use_claude: true,
          };
          setUser(demoUser);
          setToken("demo-token-localhost-only");
        }
        setIsChecking(false);
        return;
      }

      await checkAuth();
      setIsChecking(false);
    };
    check();
  }, []);

  useEffect(() => {
    if (!isChecking && !isAuthenticated) router.replace("/welcome");
  }, [isChecking, isAuthenticated, router]);

  if (isChecking) {
    return (
      <div className="min-h-screen bg-gray-900 flex items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="relative">
            <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-[#00E0C6] via-purple-500 to-cyan-500 flex items-center justify-center animate-pulse">
              <Activity className="w-8 h-8 text-white" />
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Loader2 className="w-5 h-5 animate-spin text-[#00E0C6]" />
            <span className="text-gray-400">Yükleniyor...</span>
          </div>
        </div>
      </div>
    );
  }

  if (!isAuthenticated) {
    return null;
  }

  return <>{children}</>;
}
