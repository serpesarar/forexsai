"use client";

/** Canlı gemi haritası (Mapbox). Anahtar yoksa ya da aylık bütçe dolduysa hiç görünmez; sayfa harita olmadan da tamdır. */
import { useEffect, useRef, useState } from "react";

import { useNeuralLocale } from "@/components/neural/i18n";
import { buildApiUrl } from "@/lib/api/base";
import { formatNumber } from "@/lib/market/format";

export interface Chokepoint {
  id: string;
  label: string;
  x: number;
  y: number;
  lat?: number;
  lon?: number;
  signal: string;
  bias: "bullish" | "bearish" | "neutral";
  intensity: number;
  narrative: string;
  vessel_count?: number;
  storage_estimate_mm_bbl?: number;
}

export interface Tanker {
  mmsi: number;
  vessel_name?: string | null;
  lat: number;
  lon: number;
  speed_knots?: number | null;
  heading?: number | null;
  region?: string | null;
  status?: string | null;
  idle_days?: number | null;
  last_seen_at?: string | null;
  estimated_barrels?: number | null;
  ship_category?: string | null;
}

export interface MapboxGuard {
  allow_live_map: boolean;
  claimed?: boolean;
  mode?: string;
  reason?: string;
  month_used: number;
  month_limit: number;
  remaining_month?: number;
  day_used: number;
  day_limit: number;
  remaining_day?: number;
  reserve_ratio?: number;
  vendor_free_limit?: number;
  metric?: string;
}

type MapboxRuntime = {
  accessToken: string;
  Map: new (options: Record<string, unknown>) => any;
  Marker: new (options?: Record<string, unknown>) => any;
  Popup: new (options?: Record<string, unknown>) => any;
  NavigationControl: new (options?: Record<string, unknown>) => any;
};

declare global {
  interface Window {
    mapboxgl?: MapboxRuntime;
  }
}

const MAPBOX_CLAIM_ENDPOINT = "/api/panel/oil-baltic-intelligence/mapbox-claim";
export const MAPBOX_TOKEN = process.env.NEXT_PUBLIC_MAPBOX_TOKEN;
const MAPBOX_SCRIPT_ID = "forexsai-mapbox-runtime-js";
const MAPBOX_CSS_ID = "forexsai-mapbox-runtime-css";
const MAPBOX_JS_URL = "https://api.mapbox.com/mapbox-gl-js/v3.5.1/mapbox-gl.js";
const MAPBOX_CSS_URL = "https://api.mapbox.com/mapbox-gl-js/v3.5.1/mapbox-gl.css";

let mapboxLoaderPromise: Promise<MapboxRuntime> | null = null;

function escapeHtml(value: string): string {
  return value.replace(/[&<>"']/g, (char) => {
    if (char === "&") return "&amp;";
    if (char === "<") return "&lt;";
    if (char === ">") return "&gt;";
    if (char === '"') return "&quot;";
    return "&#39;";
  });
}

const MAX_SHIPS = 120;

/** Haritadaki işaretler klavye ile de açılabilsin diye düğme olarak çizilir. */
function pin(className: string, label: string): HTMLElement {
  const el = document.createElement("button");
  el.type = "button";
  el.className = className;
  el.setAttribute("aria-label", label);
  return el;
}

const popupHtml = (title: string, lines: string[]) =>
  `<div style="padding:10px 12px;background:rgb(var(--fx-overlay));color:rgb(var(--fx-ink));border-radius:14px;font-size:15px;line-height:1.5"><strong>${escapeHtml(title)}</strong>${lines.map((l) => `<div>${escapeHtml(l)}</div>`).join("")}</div>`;

function ensureMapboxAssets(): Promise<MapboxRuntime> {
  if (typeof window === "undefined") {
    return Promise.reject(new Error("Map can only initialize in the browser."));
  }

  if (!document.getElementById(MAPBOX_CSS_ID)) {
    const link = document.createElement("link");
    link.id = MAPBOX_CSS_ID;
    link.rel = "stylesheet";
    link.href = MAPBOX_CSS_URL;
    document.head.appendChild(link);
  }

  if (window.mapboxgl) {
    return Promise.resolve(window.mapboxgl);
  }

  if (mapboxLoaderPromise) {
    return mapboxLoaderPromise;
  }

  mapboxLoaderPromise = new Promise<MapboxRuntime>((resolve, reject) => {
    const fail = (message: string) => {
      mapboxLoaderPromise = null;
      reject(new Error(message));
    };

    const existing = document.getElementById(MAPBOX_SCRIPT_ID) as HTMLScriptElement | null;
    if (existing) {
      existing.addEventListener("load", () => {
        if (window.mapboxgl) {
          resolve(window.mapboxgl);
          return;
        }
        fail("Mapbox runtime loaded but window.mapboxgl is unavailable.");
      });
      existing.addEventListener("error", () => fail("Mapbox script failed to load."));
      return;
    }

    const script = document.createElement("script");
    script.id = MAPBOX_SCRIPT_ID;
    script.src = MAPBOX_JS_URL;
    script.async = true;
    script.onload = () => {
      if (window.mapboxgl) {
        resolve(window.mapboxgl);
        return;
      }
      fail("Mapbox runtime loaded but window.mapboxgl is unavailable.");
    };
    script.onerror = () => fail("Mapbox script failed to load.");
    document.body.appendChild(script);
  });

  return mapboxLoaderPromise;
}

export default function OilShipMap({ ports, tankers, guard, portName }: {
  ports: Chokepoint[]; tankers: Tanker[]; guard: MapboxGuard | null | undefined; portName: (p: Chokepoint) => string;
}) {
  const { L } = useNeuralLocale();
  const container = useRef<HTMLDivElement | null>(null);
  const map = useRef<any>(null);
  const markers = useRef<any[]>([]);
  const claimed = useRef(false);
  const claimKey = useRef(`oil-map-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`);
  const [authorized, setAuthorized] = useState(false);
  const [ready, setReady] = useState(false);

  // Her harita açılışı aylık bütçeden düşer; önce sunucudan izin alınır
  useEffect(() => {
    if (!MAPBOX_TOKEN || !guard?.allow_live_map || claimed.current) return;
    claimed.current = true;
    fetch(buildApiUrl(MAPBOX_CLAIM_ENDPOINT), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ session_key: claimKey.current }) })
      .then((r) => (r.ok ? (r.json() as Promise<MapboxGuard>) : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((g) => setAuthorized(Boolean(g.allow_live_map)))
      .catch((err) => { claimed.current = false; console.error("Harita izni alınamadı", err); });
  }, [guard?.allow_live_map]);

  useEffect(() => {
    if (!authorized) return;
    let cancelled = false;
    ensureMapboxAssets().then((mapboxgl) => {
      if (cancelled || !container.current || map.current) return;
      mapboxgl.accessToken = MAPBOX_TOKEN ?? "";
      map.current = new mapboxgl.Map({ container: container.current, style: "mapbox://styles/mapbox/dark-v10", center: [20, 25], zoom: 1.4, attributionControl: true, cooperativeGestures: true });
      map.current.addControl(new mapboxgl.NavigationControl(), "top-right");
      map.current.on("load", () => !cancelled && setReady(true));
    }).catch((err) => { console.error("Harita açılamadı", err); if (!cancelled) setAuthorized(false); });
    return () => {
      cancelled = true;
      map.current?.remove();
      map.current = null;
      setReady(false);
    };
  }, [authorized]);

  useEffect(() => {
    const mapboxgl = window.mapboxgl;
    if (!ready || !mapboxgl) return;
    const add = (el: HTMLElement, lon: number, lat: number, html: string) =>
      markers.current.push(new mapboxgl.Marker({ element: el }).setLngLat([lon, lat]).setPopup(new mapboxgl.Popup({ offset: 14, closeButton: false }).setHTML(html)).addTo(map.current));
    tankers.slice(0, MAX_SHIPS).forEach((t) => {
      const name = t.vessel_name || L("Adı bilinmeyen tanker", "Unnamed tanker");
      const moving = (t.speed_knots ?? 0) > 1;
      add(pin(`h-3 w-3 rounded-full ${moving ? "bg-info" : "bg-warn"}`, name), t.lon, t.lat, popupHtml(name, [moving ? L(`Yolda, ${formatNumber(t.speed_knots ?? 0, 0)} deniz mili/saat`, `Under way at ${formatNumber(t.speed_knots ?? 0, 0)} knots`) : L("Bekliyor", "Waiting")]));
    });
    ports.forEach((p) => {
      if (typeof p.lon !== "number" || typeof p.lat !== "number") return;
      const count = p.vessel_count ?? 0;
      const text = L(`${count} tanker`, `${count} tankers`);
      const el = pin("flex h-11 min-w-[44px] items-center justify-center rounded-full bg-ink px-3 text-[15px] font-bold text-canvas", `${portName(p)}: ${text}`);
      el.textContent = String(count);
      add(el, p.lon, p.lat, popupHtml(portName(p), [text]));
    });
    return () => { markers.current.forEach((x) => x.remove()); markers.current = []; };
  }, [ready, ports, tankers, portName, L]);

  if (!authorized) return null;
  return <div ref={container} role="region" aria-label={L("Tankerlerin haritası", "Map of tankers")} className="h-[420px] overflow-hidden rounded-3xl bg-panel md:h-[520px]" />;
}
