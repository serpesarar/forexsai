"use client";

/**
 * CSV İndir — tarih aralığı seç, bot işlemlerini (giriş/çıkış/TP-SL/net $/R/
 * hangi kurala göre açıldığı) tek dosyada indir.
 *
 * Downloads with the current operator session in the Authorization header.
 * An empty symbol exports all symbols.
 */

import { useState } from "react";
import { Download } from "lucide-react";

import { downloadBotTrades } from "@/lib/api/evolution";
import { cx } from "./ui";
import { toast } from "./toast";

function isoDate(d: Date): string {
  return d.toISOString().slice(0, 10);
}

function daysAgo(n: number): string {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() - n);
  return isoDate(d);
}

export default function CsvExportBar({
  symbol, compact = false,
}: {
  /** Belirli bir sembole daralt; boş bırakılırsa tüm semboller indirilir. */
  symbol?: string | null;
  compact?: boolean;
}) {
  const [start, setStart] = useState(() => daysAgo(30));
  const [end, setEnd] = useState(() => isoDate(new Date()));
  const [downloading, setDownloading] = useState(false);
  const invalid = start > end;

  const download = async () => {
    if (invalid || downloading) return;
    setDownloading(true);
    try {
      await downloadBotTrades({ symbol, start, end });
    } catch (error) {
      toast.error(error instanceof Error ? error.message : "CSV indirilemedi");
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div
      className={cx(
        "flex flex-wrap items-center gap-2 rounded-2xl bg-raised p-3",
        compact && "text-[15px]",
      )}
    >
      <span className="w-full text-[15px] text-ink-2">
        {symbol ? `${symbol} işlemlerini indir` : "Tüm işlemleri indir"}
      </span>
      <input
        type="date"
        value={start}
        max={end}
        onChange={(e) => setStart(e.target.value)}
        className="min-h-[44px] min-w-0 flex-1 rounded-xl border border-line/[0.14] bg-well px-2 text-[16px] text-ink [color-scheme:dark]"
        aria-label="Başlangıç tarihi"
      />
      <span className="text-ink-2">–</span>
      <input
        type="date"
        value={end}
        min={start}
        max={isoDate(new Date())}
        onChange={(e) => setEnd(e.target.value)}
        className="min-h-[44px] min-w-0 flex-1 rounded-xl border border-line/[0.14] bg-well px-2 text-[16px] text-ink [color-scheme:dark]"
        aria-label="Bitiş tarihi"
      />
      <button
        type="button"
        onClick={download}
        disabled={invalid || downloading}
        title={
          invalid
            ? "Başlangıç tarihi bitişten sonra olamaz"
            : "Giriş/çıkış/TP-SL/net $/R + hangi kurala göre açıldığı bilgisiyle CSV indir"
        }
        className={cx(
          "flex min-h-[44px] w-full items-center justify-center gap-2 rounded-full px-4 text-[15px] sm:w-auto font-medium transition",
          invalid || downloading
            ? "cursor-not-allowed bg-raised text-ink-2"
            : "bg-overlay text-ink hover:bg-overlay/80",
        )}
      >
        <Download size={18} /> {downloading ? "İndiriliyor…" : "CSV indir"}
      </button>
    </div>
  );
}
