// @ts-nocheck
/**
 * NOM "Olasılık Motoru" paneli render testi. Fixture'lar canlı API'den alınmış GERÇEK yanıtlardır
 * (2026-11-16, /api/probability/nasdaq 1h 1.5x1.0 ve /calibration). Hook'lar sahte; ağ yok.
 */
import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, within } from "@testing-library/react";

import prob from "./fixtures/nom_probability_1h.json";
import cal from "./fixtures/nom_calibration_1h.json";

const calls: { h: string; g: string }[] = [];
let probState: any = { data: prob, isLoading: false, error: null };

vi.mock("@/lib/api/nom", async (orig) => {
  const real: any = await orig();
  return {
    ...real,
    useNomProbability: (h: string, g: string) => {
      calls.push({ h, g });
      return probState;
    },
    useNomCalibration: () => ({ data: cal, isLoading: false, error: null }),
  };
});

import { I18nProvider } from "@/lib/i18n";
import { useI18nStore } from "@/lib/i18n/store";
import ProbabilityEnginePanel from "../components/nom/ProbabilityEnginePanel";

const show = () => render(<I18nProvider><ProbabilityEnginePanel /></I18nProvider>);
const tr = (x: number, d: number) => x.toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d });

beforeEach(() => {
  localStorage.setItem("locale", "tr");
  useI18nStore.setState({ locale: "tr" });
  calls.length = 0;
  probState = { data: prob, isLoading: false, error: null };
});

describe("ProbabilityEnginePanel", () => {
  it("iki planın olasılıklarını, geçmiş aralığını, nötr durumu ve yön uyarısını gösterir", () => {
    show();
    expect(screen.getByText("Öne çıkan bir taraf yok")).toBeInTheDocument();
    expect(screen.getByText(/yön sinyali değildir/)).toBeInTheDocument();
    const pct = (x: number) => `%${tr(100 * x, 1)}`;
    for (const side of ["long", "short"] as const) {
      const s = prob.tahmin[side];
      expect(screen.getAllByText(pct(s.p_tp_once)).length).toBeGreaterThan(0);
      expect(screen.getAllByText(pct(s.p_sl_once)).length).toBeGreaterThan(0);
    }
    expect(screen.getAllByText(/olası aralık/).length).toBeGreaterThanOrEqual(2);
  });

  it("Neden? bölümünde 5 etkeni, yakındaki seviyeleri, RSI/rejim/VIX bağlamını gösterir", () => {
    show();
    expect(screen.getAllByText(/En çok etkileyen 5 şey/).length).toBe(2);
    for (const r of prob.tahmin.long.neden) expect(screen.getAllByText(r.ad).length).toBeGreaterThan(0);
    expect(screen.getByText(/Yakındaki dönüş noktaları/)).toBeInTheDocument();
    for (const lv of [...prob.baglam.destekler, ...prob.baglam.direncler])
      expect(screen.getAllByText(lv.price.toLocaleString("tr-TR", { maximumFractionDigits: 1 })).length).toBeGreaterThan(0);
    expect(screen.getByText(/Piyasanın hâli/)).toBeInTheDocument();
    expect(screen.getByText(`${prob.baglam.vix.deger} · ${prob.baglam.vix.rejim}`)).toBeInTheDocument();
    expect(screen.getByText(new RegExp(`Model ${prob.model.surum}`))).toBeInTheDocument();
  });

  it("canlı kalibrasyon grafiğini ve mezuniyet durumunu gösterir", () => {
    const { container } = show();
    expect(screen.getByText(/Model ne kadar tutarlı/)).toBeInTheDocument();
    expect(screen.getAllByText(/canlı deneme\./).length).toBe(2);
    expect(screen.getAllByText(/Henüz sınavı geçmedi/).length).toBe(2);
    expect(container.querySelectorAll("svg line").length).toBeGreaterThan(5);
  });

  it("ufuk ve geometri seçicisi hook'u yeni hedefle çağırır", () => {
    show();
    expect(calls.at(-1)).toEqual({ h: "1h", g: "1.5x1.0" });
    fireEvent.click(screen.getByRole("button", { name: "4 saat" }));
    expect(calls.at(-1)?.h).toBe("4h");
    const sel = screen.getByRole("combobox");
    fireEvent.change(sel, { target: { value: "1.0x1.5" } });
    expect(calls.at(-1)).toEqual({ h: "4h", g: "1.0x1.5" });
  });

  it("veri bayatsa tahmin göstermez, nedenini yazar", () => {
    probState = { data: { ...prob, durum: "VERI_BAYAT", tahmin: null, aciklama: "son bar 12 dk önce kapandı" }, isLoading: false, error: null };
    show();
    expect(screen.getAllByText(/taze değil.*12 dk/).length).toBeGreaterThan(0);
    expect(screen.queryByText(/En çok etkileyen 5 şey/)).toBeNull();
  });
});
