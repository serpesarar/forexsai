"use client";

import { formatNumber } from "@/lib/market/format";
import { Download } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useNeuralLocale } from "@/components/neural/i18n";
import { LoadingRows, PageShell, Panel, Pills, Stat, StateMessage, TH } from "@/components/ui/PageShell";
import { downloadBotTrades, useBotPerformance, useBotSymbolHistory, useRemoteStatus, type BotTradeRow } from "@/lib/api/evolution";

const DAY_OPTIONS = [7, 30, 90];
const MAX_ROWS = 200;
const DAY_MS = 86_400_000;

const usd = (v: number) => `${v < 0 ? "−" : "+"}$${formatNumber(Math.abs(v), 0)}`;
const price = (v: number | null) => (v === null ? "—" : formatNumber(v, 2, 0));
const tone = (v: number) => (v >= 0 ? "text-up" : "text-down");
const isoDay = (ms: number) => new Date(ms).toISOString().slice(0, 10);

function TradeTable({ rows }: { rows: BotTradeRow[] }) {
  const { L, locale } = useNeuralLocale();
  const when = new Intl.DateTimeFormat(locale === "tr" ? "tr-TR" : "en-GB", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  return (
    <Panel className="overflow-x-auto">
      <table className="w-full min-w-[760px] text-[15px]">
        <thead>
          <tr className="border-b border-white/[0.08]">
            <th className={`${TH} text-left`}>{L("Kapanış", "Closed")}</th>
            <th className={`${TH} text-left`}>{L("Yön", "Side")}</th>
            <th className={`${TH} text-right`}>{L("Giriş", "Entry")}</th>
            <th className={`${TH} text-right`}>{L("Çıkış", "Exit")}</th>
            <th className={`${TH} text-right`}>Lot</th>
            <th className={`${TH} text-right`}>{L("Net", "Net")}</th>
            <th className={`${TH} text-left`}>{L("Çıkış nedeni", "Exit reason")}</th>
            <th className={`${TH} text-left`}>{L("Strateji", "Strategy")}</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-white/[0.06]">
          {rows.slice(0, MAX_ROWS).map((t, i) => (
            <tr key={t.ticket ?? `${t.ts}-${i}`}>
              <td className="px-6 py-3.5 tabular-nums text-ink-2">{when.format(new Date(t.ts))}</td>
              <td className={`px-6 py-3.5 font-semibold ${t.direction === "BUY" ? "text-up" : "text-down"}`}>{t.direction ?? "—"}</td>
              <td className="px-6 py-3.5 text-right tabular-nums">{price(t.entry)}</td>
              <td className="px-6 py-3.5 text-right tabular-nums">{price(t.exit)}</td>
              <td className="px-6 py-3.5 text-right tabular-nums text-ink-2">{t.volume ?? "—"}</td>
              <td className={`px-6 py-3.5 text-right tabular-nums font-semibold ${tone(t.net)}`}>{usd(t.net)}</td>
              <td className="px-6 py-3.5 text-ink-2">{t.exit_reason}</td>
              <td className="px-6 py-3.5 text-ink-2">{t.strategy?.label ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </Panel>
  );
}

function SymbolTrades({ symbol, days }: { symbol: string; days: number }) {
  const { L } = useNeuralLocale();
  const { data, isLoading, error } = useBotSymbolHistory(symbol, days);
  if (isLoading) return <LoadingRows />;
  if (error || !data) return <StateMessage mood="worried">{L("İşlemler alınamadı.", "Trades couldn't be loaded.")}</StateMessage>;
  const rows = [...data.decisions].sort((a, b) => Date.parse(b.ts) - Date.parse(a.ts));
  if (!rows.length) return <StateMessage>{L("Bu dönemde kapanan işlem yok.", "No trades closed in this period.")}</StateMessage>;
  return (
    <>
      <TradeTable rows={rows} />
      {rows.length > MAX_ROWS && (
        <p className="mt-3 text-sm text-ink-2">{L(`Son ${MAX_ROWS} işlem gösteriliyor; tamamı CSV dosyasında.`, `Showing the latest ${MAX_ROWS} trades; the CSV has all of them.`)}</p>
      )}
    </>
  );
}

function CsvButton({ days }: { days: number }) {
  const { L } = useNeuralLocale();
  const [failed, setFailed] = useState(false);
  const download = async () => {
    setFailed(false);
    try {
      await downloadBotTrades({ start: isoDay(Date.now() - days * DAY_MS), end: isoDay(Date.now()) });
    } catch (err) {
      console.error("CSV indirilemedi", err);
      setFailed(true);
    }
  };
  return (
    <button type="button" onClick={() => void download()} className="flex min-h-[44px] items-center gap-2 rounded-full bg-raised px-5 text-[15px] text-ink hover:bg-overlay">
      <Download className="h-4 w-4" aria-hidden />
      {failed ? L("İndirilemedi, tekrar dene", "Download failed, retry") : L("CSV indir", "Download CSV")}
    </button>
  );
}

export default function TradesPage() {
  const { L } = useNeuralLocale();
  const [days, setDays] = useState(30);
  const [symbol, setSymbol] = useState<string | null>(null);
  const perf = useBotPerformance(days);
  const box = useRemoteStatus();
  const symbols = Object.entries(perf.data?.by_symbol ?? {}).sort((a, b) => b[1].n - a[1].n).map(([s]) => s);
  const firstSymbol = symbols[0] ?? null;

  useEffect(() => {
    if (!symbol && firstSymbol) setSymbol(firstSymbol);
  }, [symbol, firstSymbol]);

  const unauthorized = /HTTP 40[13]/.test(String(perf.error ?? ""));
  return (
    <PageShell
      title={L("İşlemlerim", "My Trades")}
      subtitle={L("Botun MetaTrader hesabında kapattığı işlemler.", "Trades your bot closed on your MetaTrader account.")}
      actions={
        <div className="flex flex-wrap gap-2">
          <Pills<number> value={days} onChange={setDays} options={DAY_OPTIONS.map((d) => ({ value: d, label: L(`${d} gün`, `${d} days`) }))} />
          {perf.data && <CsvButton days={days} />}
        </div>
      }
    >
      {perf.isLoading ? <LoadingRows /> : !perf.data ? (
        <StateMessage action={unauthorized ? <Link href="/login" className="inline-flex min-h-[48px] items-center rounded-full bg-brand px-6 font-semibold text-canvas">{L("Giriş yap", "Sign in")}</Link> : undefined}>
          {unauthorized
            ? L("İşlem geçmişi yalnız sana özel. Görmek için giriş yap.", "Trade history is private to your account. Sign in to see it.")
            : L("İşlem geçmişi şu an alınamıyor.", "Trade history can't be loaded right now.")}
        </StateMessage>
      ) : (
        <>
          <div className="mb-6 grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label={L("Net kâr/zarar", "Net P&L")} value={usd(perf.data.net_profit)} tone={tone(perf.data.net_profit)} />
            <Stat label={L("Kapanan işlem", "Closed trades")} value={String(perf.data.total_trades)} />
            <Stat label={L("Kazanma oranı", "Win rate")} value={perf.data.win_rate === null ? "—" : `%${perf.data.win_rate.toFixed(1)}`} />
            <Stat label={L("Açık pozisyon", "Open positions")} value={box.data?.meta?.open_positions === undefined ? "—" : String(box.data.meta.open_positions)} />
          </div>
          {symbol ? (
            <>
              <div className="mb-4"><Pills<string> value={symbol} onChange={setSymbol} options={symbols.map((s) => ({ value: s, label: `${s} · ${perf.data.by_symbol[s].n}` }))} /></div>
              <SymbolTrades symbol={symbol} days={days} />
            </>
          ) : <StateMessage>{L("Bu dönemde kapanan işlem yok.", "No trades closed in this period.")}</StateMessage>}
        </>
      )}
    </PageShell>
  );
}
