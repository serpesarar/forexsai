import { describe, expect, it } from "vitest";

import type { ImpactCandle, NewsEvent } from "@/lib/api/newsReactions";
import { candleFor, candleLabel, groupByCandle, visibleLabels } from "@/lib/chart/newsCandleMap";

const at = (iso: string) => Date.parse(iso) / 1000;
const bar = (iso: string): ImpactCandle => ({ time: at(iso), open: 1, high: 1, low: 1, close: 1 });
const event = (id: string, iso: string, extra: Partial<NewsEvent> = {}): NewsEvent => ({
  id, ts: at(iso), headline: id, url: "", event_type: "macro_print", source: "s", n_sources: 1, importance: "high", importance_reason: "", kind: "cpi",
  kind_label: "ABD TÜFE", scheduled: true, also: [], n_headlines: 1, surprise: null, overlap: 0,
  reaction: { status: "measured", verdict: "usual", note: "(olağan tepki)" }, ...extra,
});

describe("candleFor", () => {
  const m15 = [bar("2026-12-10T13:15:00Z"), bar("2026-12-10T13:30:00Z"), bar("2026-12-10T14:30:00Z")];
  it("haber anını içeren mumu bulur", () => {
    expect(candleFor(at("2026-12-10T13:29:59Z"), m15, "15m")).toBe(m15[0].time);
    expect(candleFor(at("2026-12-10T13:30:03Z"), m15, "15m")).toBe(m15[1].time);
  });
  it("mum yoksa komşuya yapıştırmaz", () => {
    expect(candleFor(at("2026-12-10T14:00:00Z"), m15, "15m")).toBeNull();
    expect(candleFor(at("2026-12-10T12:00:00Z"), m15, "15m")).toBeNull();
    expect(candleFor(at("2026-12-10T12:00:00Z"), [], "15m")).toBeNull();
  });
  it("günlük mumda New York 17:00 gün sınırını kullanır", () => {
    const d1 = [bar("2026-12-18T05:00:00Z"), bar("2026-12-21T05:00:00Z"), bar("2026-12-22T05:00:00Z")];
    expect(candleFor(at("2026-12-20T23:30:00Z"), d1, "1d")).toBe(d1[1].time); // Pazar açılışı → Pazartesi
    expect(candleFor(at("2026-12-21T21:59:00Z"), d1, "1d")).toBe(d1[1].time);
    expect(candleFor(at("2026-12-21T22:01:00Z"), d1, "1d")).toBe(d1[2].time);
    expect(candleFor(at("2026-12-19T12:00:00Z"), d1, "1d")).toBeNull(); // Cumartesi
  });
});

describe("işaretler", () => {
  const bars = [bar("2026-12-10T13:30:00Z")];
  it("en önemli haber başa geçer, kapalı piyasa haberi muma bağlanmaz", () => {
    const g = groupByCandle([
      event("orta", "2026-12-10T13:31:00Z", { importance: "medium" }),
      event("kritik", "2026-12-10T13:32:00Z", { importance: "critical", reaction: { status: "measured", verdict: "priced_in", note: "(önceden fiyatlanmış olabilir)" } }),
      event("kapali", "2026-12-10T13:33:00Z", { reaction: { status: "closed" } }),
    ], bars, "15m");
    expect(g.get(bars[0].time)?.map((e) => e.id)).toEqual(["kritik", "orta"]);
    expect(candleLabel(g.get(bars[0].time)!)).toBe("ABD TÜFE +1 (önceden fiyatlanmış olabilir)");
  });
  it("olağan tepkide not, orta önemde yazı koymaz", () => {
    expect(candleLabel([event("a", "2026-12-10T13:31:00Z")])).toBe("ABD TÜFE");
    expect(candleLabel([event("a", "2026-12-10T13:31:00Z", { importance: "medium" })])).toBe("");
  });
  it("binişen etiketlerden önemlisi kalır, yakınlaşınca ikisi de görünür", () => {
    const items = [{ index: 1, text: "ABD TÜFE", priority: 6 }, { index: 3, text: "ADP istihdam", priority: 4 }, { index: 5, text: "", priority: 9 }];
    expect(Array.from(visibleLabels(items, 6))).toEqual([1]);
    expect(visibleLabels(items, 60).size).toBe(2);
  });
});
