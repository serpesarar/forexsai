"use client";

/**
 * Fiyat alarmları: /api/alerts (backend price_alert_service; 60 sn'de bir taze MT5 fiyatıyla değerlendirilir,
 * tetikte Telegram). Yönetici oturumu gerekir.
 */
import { BellRing, Pause, Play, Plus, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent, type ReactNode } from "react";
import { type LFn, useNeuralLocale } from "@/components/neural/i18n";
import { FIELD, LoadingRows, PageShell, Panel, Pills, PRIMARY, SECONDARY, StateMessage } from "@/components/ui/PageShell";
import { AlertsError, type AlertKind, type PriceAlert, useAlerts, useCreateAlert, useDeleteAlert, useSetAlertStatus } from "@/lib/api/alerts";
import { formatNumber, formatQuote } from "@/lib/market/format";
import { formatPercent, marketName } from "@/lib/market/names";

const SYMBOLS: Record<string, string> = { NDX: "NDX.INDX", DAX: "GDAXI.INDX", XAUUSD: "XAUUSD", USOIL: "USOIL.FOREX" };
const FORM_KINDS = ["above", "below", "pct_move", "time"] as const;
type FormKind = (typeof FORM_KINDS)[number];
const KIND: Record<FormKind, [string, string]> = {
  above: ["Üstüne çıkınca", "Goes above"], below: ["Altına inince", "Drops below"], pct_move: ["Şu kadar oynayınca", "Moves by"], time: ["Saati gelince", "At a set time"],
};
type Filter = "all" | PriceAlert["status"];

const when = (iso: string, locale: string) => new Date(iso).toLocaleString(locale === "tr" ? "tr-TR" : "en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });

/** Alarmı cümleyle anlatır: "Altın 3.600 üstüne çıkınca". */
function sentence(a: PriceAlert, L: LFn, locale: string): string {
  const tr = locale === "tr";
  const name = marketName(SYMBOLS[a.symbol] ?? a.symbol, tr);
  const at = a.price === null ? "—" : formatQuote(a.price);
  const texts: Record<AlertKind, string> = {
    above: L(`${name} ${at} üstüne çıkınca`, `When ${name} goes above ${at}`),
    below: L(`${name} ${at} altına inince`, `When ${name} drops below ${at}`),
    pct_move: L(`${name} ${formatPercent(a.pct ?? 0, tr)} oynayınca`, `When ${name} moves ${formatPercent(a.pct ?? 0, tr)}`),
    time: L(`${name} için ${a.at_utc ? when(a.at_utc, locale) : "—"}`, `${name} at ${a.at_utc ? when(a.at_utc, locale) : "—"}`),
    stop: L(`${name} stop fiyatına, ${at} seviyesine gelince`, `When ${name} hits the stop at ${at}`),
    target: L(`${name} hedefe, ${at} seviyesine gelince`, `When ${name} reaches the target at ${at}`),
  };
  return texts[a.kind];
}

function Labelled({ label, children }: { label: string; children: ReactNode }) {
  return <label className="block"><span className="mb-1.5 block text-[15px] text-ink-2">{label}</span>{children}</label>;
}

function CreateForm({ onDone }: { onDone: () => void }) {
  const { L, locale } = useNeuralLocale();
  const create = useCreateAlert();
  const [symbol, setSymbol] = useState("NDX");
  const [kind, setKind] = useState<FormKind>("above");
  const [value, setValue] = useState("");
  const [note, setNote] = useState("");
  const [repeat, setRepeat] = useState(false);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    const condition = kind === "time" ? { at_utc: new Date(value).toISOString() } : kind === "pct_move" ? { pct: Number(value) } : { price: Number(value) };
    create.mutate({ symbol, kind, label: note || undefined, one_shot: !repeat, ...condition }, { onSuccess: onDone });
  };

  return (
    <Panel title={L("Sana ne zaman haber verelim?", "When should we let you know?")} className="mb-6">
      <form onSubmit={submit} className="space-y-5 p-6 pt-4">
        <Pills<string> label={L("Piyasa", "Market")} value={symbol} onChange={setSymbol} options={Object.entries(SYMBOLS).map(([key, code]) => ({ value: key, label: marketName(code, locale === "tr") }))} />
        <Pills<FormKind> label={L("Koşul", "Condition")} value={kind} onChange={(k) => { setKind(k); setValue(""); }} options={FORM_KINDS.map((k) => ({ value: k, label: L(...KIND[k]) }))} />
        <div className="grid gap-4 sm:grid-cols-2">
          <Labelled label={kind === "time" ? L("Tarih ve saat", "Date and time") : kind === "pct_move" ? L("Yüzde kaç?", "By how many percent?") : L("Fiyat", "Price")}>
            <input required className={FIELD} type={kind === "time" ? "datetime-local" : "number"} inputMode={kind === "time" ? undefined : "decimal"} step="any" min={kind === "time" ? undefined : 0} value={value} onChange={(e) => setValue(e.target.value)} />
          </Labelled>
          <Labelled label={L("Kendine not (istersen)", "Note to self (optional)")}>
            <input className={FIELD} value={note} onChange={(e) => setNote(e.target.value)} />
          </Labelled>
        </div>
        <label className="flex min-h-[44px] items-center gap-3 text-[16px]">
          <input type="checkbox" className="h-5 w-5 accent-[rgb(var(--fx-brand))]" checked={repeat} onChange={(e) => setRepeat(e.target.checked)} />
          {L("Her seferinde haber ver (en fazla saatte bir)", "Tell me every time (at most once an hour)")}
        </label>
        {create.error && <p role="alert" className="text-[16px] text-down">{L("Alarm kurulamadı:", "The alert couldn't be saved:")} {(create.error as Error).message}</p>}
        <div className="flex flex-wrap gap-3">
          <button type="submit" disabled={!value || create.isPending} className={PRIMARY}>{create.isPending ? L("Kuruluyor…", "Saving…") : L("Alarmı kur", "Set the alert")}</button>
          <button type="button" onClick={onDone} className={SECONDARY}>{L("Vazgeç", "Cancel")}</button>
        </div>
      </form>
    </Panel>
  );
}

function AlertRow({ a }: { a: PriceAlert }) {
  const { L, locale } = useNeuralLocale();
  const setStatus = useSetAlertStatus();
  const del = useDeleteAlert();
  const active = a.status === "active";
  const text = sentence(a, L, locale);
  const icon = "flex h-11 w-11 items-center justify-center rounded-full text-ink-2 hover:bg-raised hover:text-ink";
  return (
    <li className="flex flex-wrap items-center gap-x-4 rounded-3xl bg-panel px-6 py-4">
      <div className="min-w-0 flex-1">
        <p className={`text-[17px] font-medium ${active ? "" : "text-ink-2"}`}>{text}</p>
        <p className="mt-0.5 text-[15px] leading-6 text-ink-2">
          {[
            a.triggered_at ? L(`${when(a.triggered_at, locale)} haber verdik`, `We told you on ${when(a.triggered_at, locale)}`) + (a.triggered_price ? ` (${formatNumber(a.triggered_price, 2, 0)})` : "")
              : active ? L("Bekliyor", "Waiting") : L("Durduruldu", "Paused"),
            !a.one_shot && L("her seferinde", "every time"),
            a.label,
          ].filter(Boolean).join(" · ")}
        </p>
      </div>
      {a.status !== "triggered" && (
        <button type="button" aria-label={active ? L(`Durdur: ${text}`, `Pause: ${text}`) : L(`Yeniden başlat: ${text}`, `Resume: ${text}`)} onClick={() => setStatus.mutate({ id: a.id, status: active ? "disabled" : "active" })} className={icon}>
          {active ? <Pause size={20} aria-hidden /> : <Play size={20} aria-hidden />}
        </button>
      )}
      <button type="button" aria-label={L(`Sil: ${text}`, `Delete: ${text}`)} disabled={del.isPending} onClick={() => del.mutate(a.id)} className={`${icon} hover:!text-down`}><Trash2 size={20} aria-hidden /></button>
      {(setStatus.error || del.error) && <p role="alert" className="w-full pt-1 text-[15px] text-down">{L("Bu olmadı, alarm olduğu gibi duruyor. Tekrar dener misin?", "That didn't work and the alert is unchanged. Could you try again?")}</p>}
    </li>
  );
}

export default function AlertsPage() {
  const { L, locale } = useNeuralLocale();
  const { data, isLoading, error, refetch } = useAlerts();
  const locked = error instanceof AlertsError && (error.status === 401 || error.status === 403);
  const [filter, setFilter] = useState<Filter>("all");
  const [showForm, setShowForm] = useState(false);
  const alerts = data?.alerts ?? [];
  const shown = alerts.filter((a) => filter === "all" || a.status === filter);
  const last = data?.service.last_run;
  const count = (s: PriceAlert["status"]) => alerts.filter((a) => a.status === s).length;

  return (
    <PageShell narrow title={L("Alarmların", "Your alerts")}
      subtitle={L("Fiyatın başında bekleme. Beklediğin an gelince Telegram'dan haber veririz.", "No need to watch the price. We'll message you on Telegram when the moment comes.")}
      actions={data && !showForm && <button type="button" onClick={() => setShowForm(true)} className={PRIMARY}><Plus size={20} aria-hidden /> {L("Alarm kur", "New alert")}</button>}>
      {showForm && <CreateForm onDone={() => setShowForm(false)} />}
      {isLoading ? <LoadingRows rows={3} />
        : error && !locked ? (
          <StateMessage mood="worried" action={<button type="button" onClick={() => void refetch()} className={PRIMARY}>{L("Yeniden dene", "Try again")}</button>}>
            {L("Alarmlarına şu an ulaşamadık.", "We couldn't reach your alerts just now.")}
          </StateMessage>
        ) : error ? (
          <StateMessage mood="worried" action={<Link href="/login" className={PRIMARY}>{L("Giriş yap", "Sign in")}</Link>}>
            {L("Alarmlarını göremiyoruz. Bunun için yönetici hesabıyla giriş yapman gerekiyor.", "We can't show your alerts. You need to sign in with an administrator account.")}
          </StateMessage>
        ) : alerts.length === 0 ? (
          !showForm && <StateMessage action={<button type="button" onClick={() => setShowForm(true)} className={PRIMARY}><BellRing size={20} aria-hidden /> {L("İlk alarmını kur", "Set your first alert")}</button>}>{L("Henüz alarmın yok.", "You don't have any alerts yet.")}</StateMessage>
        ) : (
          <div className="space-y-5">
            <Pills<Filter> label={L("Göster", "Show")} value={filter} onChange={setFilter} options={[
              { value: "all", label: L(`Hepsi ${alerts.length}`, `All ${alerts.length}`) },
              { value: "active", label: L(`Bekleyen ${count("active")}`, `Waiting ${count("active")}`) },
              { value: "triggered", label: L(`Gerçekleşen ${count("triggered")}`, `Done ${count("triggered")}`) },
              { value: "disabled", label: L(`Durdurulan ${count("disabled")}`, `Paused ${count("disabled")}`) },
            ]} />
            {shown.length ? <ul className="space-y-3">{shown.map((a) => <AlertRow key={a.id} a={a} />)}</ul> : <StateMessage>{L("Burada alarm yok.", "Nothing here.")}</StateMessage>}
          </div>
        )}
      {data && (
        <p className="mt-6 text-[15px] text-ink-2">
          {!data.service.enabled || last?.error
            ? <span className="text-warn">{L("Alarm servisi şu an fiyatlara bakamıyor.", "The alert service can't check prices right now.")}</span>
            : last?.at && L(`Fiyatlara en son ${when(last.at, locale)} baktık.`, `We last checked prices on ${when(last.at, locale)}.`)}
        </p>
      )}
    </PageShell>
  );
}
