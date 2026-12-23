import { useQuery } from "@tanstack/react-query";
import { fetcher } from "@/lib/api";
import type { AetherBundleResponse, AetherTimeframe } from "./types";
import { TF_MINUTES } from "./chartMath";

export const TIMEFRAMES = Object.keys(TF_MINUTES) as AetherTimeframe[];

// Remembers server-enforced max limit within session so older backends (max 360)
// do not incur a wasted 422 round-trip on every symbol/timeframe switch.
let preferredBundleLimit: 1200 | 360 = 1200;

export function useAetherBundle(symbol: string, timeframe: AetherTimeframe, enabled = true) {
  return useQuery<AetherBundleResponse | null>({
    queryKey: ["aether-bundle", symbol, timeframe],
    enabled,
    queryFn: async () => {
      if (preferredBundleLimit === 1200) {
        try {
          const data = await fetcher<AetherBundleResponse>(
            `/api/aether/bundle/${encodeURIComponent(symbol)}?timeframe=${timeframe}&limit=1200`,
          );
          return data?.timeframe === timeframe ? data : null;
        } catch (err) {
          const msg = err instanceof Error ? err.message : String(err ?? "");
          if (msg.includes("422")) {
            preferredBundleLimit = 360;
          }
        }
      }
      try {
        const fallback = await fetcher<AetherBundleResponse>(
          `/api/aether/bundle/${encodeURIComponent(symbol)}?timeframe=${timeframe}&limit=360`,
        );
        return fallback?.timeframe === timeframe ? fallback : null;
      } catch {
        return null;
      }
    },
    refetchInterval: 45000,
    staleTime: 20000,
  });
}
