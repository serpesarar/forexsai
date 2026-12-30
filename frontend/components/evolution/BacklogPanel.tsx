"use client";

/**
 * Bekleyen İşler — unutulan deneyler/bağlantılar/kararlar.
 * 1. Kural gereği her oturum buraya yazar; hiçbir fikir kaybolmaz.
 */

import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { CheckCircle2, Circle, ListTodo, Play, Plus, Trash2 } from "lucide-react";

import { type BacklogItem, useAddBacklog, useBacklog, useUpdateBacklog } from "@/lib/api/evolution";
import { toast } from "./toast";
import { Badge, EmptyState, GlassCard, Section, Skeleton, catLabel, cx, stagger, timeAgo } from "./ui";

const PRIORITY_TONE = { high: "red", medium: "amber", low: "slate" } as const;
const PRIORITY_LABEL = { high: "Yüksek", medium: "Orta", low: "Düşük" } as const;

function ItemRow({ item, index }: { item: BacklogItem; index: number }) {
  const update = useUpdateBacklog();
  const [open, setOpen] = useState(false);
  const [confirmDrop, setConfirmDrop] = useState(false);
  const done = item.status === "done" || item.status === "dropped";

  const handleDrop = () => {
    if (!confirmDrop) {
      setConfirmDrop(true);
      setTimeout(() => setConfirmDrop(false), 3000);
      return;
    }
    setConfirmDrop(false);
    update.mutate(
      { id: item.id, status: "dropped" },
      { onSuccess: () => toast.info(`Bırakıldı: "${item.title.slice(0, 40)}…"`) }
    );
  };

  return (
    <motion.div
      {...stagger(index)}
      layout
      className={cx(
        "group rounded-2xl border px-4 py-3 transition-colors",
        done ? "border-line/10 opacity-45" : "border-line/10 bg-raised hover:border-line/10"
      )}
    >
      <div className="flex items-start gap-3">
        <button
          onClick={() =>
            update.mutate(
              { id: item.id, status: done ? "pending" : "done" },
              { onSuccess: (u) => toast.success(u.status === "done" ? "Tamamlandı olarak işaretlendi" : "Yeniden açıldı") }
            )
          }
          className="-ml-2 -mt-1.5 flex h-11 w-11 shrink-0 items-center justify-center rounded-full hover:bg-overlay"
          aria-label={`${done ? "Yeniden aç" : "Tamamlandı"}: ${item.title}`}
        >
          {done ? <CheckCircle2 size={24} className="text-up" /> : <Circle size={24} className="text-ink-2 group-hover:text-up" />}
        </button>
        <button type="button" aria-expanded={item.detail ? open : undefined} className="min-w-0 flex-1 text-left" onClick={() => setOpen(!open)}>
          <p className={cx("text-[15px] font-medium leading-snug text-ink", done && "line-through")}>{item.title}</p>
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
            <Badge tone={PRIORITY_TONE[item.priority] ?? "slate"}>{PRIORITY_LABEL[item.priority] ?? item.priority}</Badge>
            <Badge tone="slate">{catLabel(item.category)}</Badge>
            {item.status === "in_progress" && <Badge tone="blue">devam ediyor</Badge>}
            <span className="text-[14px] text-ink-2">{timeAgo(item.updated_at)}</span>
          </div>
          <AnimatePresence>
            {open && item.detail && (
              <motion.p initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="mt-2 overflow-hidden text-[15px] leading-relaxed text-ink-2">
                {item.detail}
              </motion.p>
            )}
          </AnimatePresence>
        </button>
        {!done && (
          <div className="flex shrink-0 gap-0.5 transition ">
            {item.status !== "in_progress" && (
              <button onClick={() => update.mutate({ id: item.id, status: "in_progress" })} className="flex h-11 w-11 items-center justify-center rounded-full text-ink-2 transition hover:bg-info/15 hover:text-info" aria-label={`Başladım: ${item.title}`}>
                <Play size={20} />
              </button>
            )}
            <button
              onClick={handleDrop}
              className={cx("flex h-11 w-11 items-center justify-center rounded-full transition", confirmDrop ? "bg-down/25 text-down ring-1 ring-down/60" : "text-ink-2 hover:bg-down/15 hover:text-down")}
              aria-label={confirmDrop ? "Emin misin? Bırakmak için yeniden dokun" : `Vazgeç: ${item.title}`}
            >
              <Trash2 size={20} />
            </button>
          </div>
        )}
      </div>
    </motion.div>
  );
}

type PriorityKey = "high" | "medium" | "low";
type FilterKey = "all" | PriorityKey;

export default function BacklogPanel() {
  const { data, isLoading } = useBacklog();
  const add = useAddBacklog();
  const [title, setTitle] = useState("");
  const [priority, setPriority] = useState<PriorityKey>("medium");
  const [filter, setFilter] = useState<FilterKey>("all");
  const [showDone, setShowDone] = useState(false);

  const items = data?.items ?? [];
  const allActive = items.filter((i) => i.status === "pending" || i.status === "in_progress");
  const active = filter === "all" ? allActive : allActive.filter((i) => i.priority === filter);
  const finished = items.filter((i) => i.status === "done" || i.status === "dropped");

  const countOf = (p: FilterKey) =>
    p === "all" ? allActive.length : allActive.filter((i) => i.priority === p).length;

  const submit = () => {
    const t = title.trim();
    if (t.length < 3) return;
    add.mutate(
      { title: t, priority },
      {
        onSuccess: () => {
          setTitle("");
          toast.success("Listeye eklendi");
        },
        onError: (e) => toast.error(`Eklenemedi: ${(e as Error).message}`),
      }
    );
  };

  return (
    <Section
      id="bekleyen"
      title="Aklında kalmasın"
      subtitle={`${allActive.length} iş seni bekliyor. Aklına geleni yaz, burada dursun.`}
    >
      <GlassCard>
        <div className="mb-3 flex flex-wrap gap-2">
          <input
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submit()}
            aria-label="Yeni iş"
            placeholder="Aklındaki işi ya da fikri yaz"
            className="min-w-0 flex-1 basis-full rounded-2xl bg-raised sm:basis-0 min-h-[48px] px-4 text-[16px] text-ink placeholder:text-ink-2 transition focus:border-info/50 focus:outline-none"
          />
          {/* öncelik seçimi */}
          <div className="flex shrink-0 items-center gap-1 rounded-2xl bg-raised p-1">
            {(Object.keys(PRIORITY_LABEL) as PriorityKey[]).map((p) => (
              <button
                key={p}
                onClick={() => setPriority(p)}
                className={cx(
                  "min-h-[44px] rounded-full px-4 text-[15px] font-medium transition",
                  priority === p
                    ? p === "high"
                      ? "bg-down/20 text-down"
                      : p === "medium"
                        ? "bg-warn/20 text-warn"
                        : "bg-white/10 text-ink"
                    : "text-ink-2 hover:text-ink-2"
                )}
                title={`Öncelik: ${PRIORITY_LABEL[p]}`}
              >
                {PRIORITY_LABEL[p]}
              </button>
            ))}
          </div>
          <motion.button
            whileTap={{ scale: 0.95 }}
            onClick={submit}
            disabled={add.isPending || title.trim().length < 3}
            className="flex shrink-0 items-center gap-1 min-h-[44px] rounded-full bg-brand px-4 text-[15px] font-semibold text-canvas transition disabled:opacity-40"
          >
            <Plus size={14} /> Ekle
          </motion.button>
        </div>

        {/* öncelik filtresi */}
        {allActive.length > 0 && (
          <div className="mb-4 flex flex-wrap items-center gap-1.5">
            {(["all", "high", "medium", "low"] as FilterKey[]).map((f) => (
              <button
                key={f}
                onClick={() => setFilter(f)}
                className={cx(
                  "min-h-[44px] rounded-full px-4 text-[15px] font-medium transition",
                  filter === f
                    ? "bg-info/25 text-info ring-1 ring-info/50"
                    : "bg-raised text-ink-2 hover:text-ink-2"
                )}
              >
                {f === "all" ? "Hepsi" : PRIORITY_LABEL[f]} · {countOf(f)}
              </button>
            ))}
          </div>
        )}

        {add.isError && <p className="mb-2 text-[15px] text-down">Eklenemedi: {(add.error as Error).message}</p>}
        {isLoading && (
          <div className="space-y-2">
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-full" />
            <Skeleton className="h-16 w-3/4" />
          </div>
        )}
        {!isLoading && active.length === 0 && (
          <EmptyState text={filter === "all" ? "Bekleyen iş yok, hepsi tamam." : `Bu öncelikte açık iş yok.`} />
        )}

        <div className="space-y-2">
          {active.map((i, idx) => (
            <ItemRow key={i.id} item={i} index={idx} />
          ))}
        </div>

        {finished.length > 0 && (
          <div className="mt-3">
            <button onClick={() => setShowDone(!showDone)} className="text-[15px] text-ink-2 transition hover:text-ink-2">
              {showDone ? "▾" : "▸"} Tamamlanan/bırakılan ({finished.length})
            </button>
            {showDone && (
              <div className="mt-2 space-y-2">
                {finished.map((i, idx) => (
                  <ItemRow key={i.id} item={i} index={idx} />
                ))}
              </div>
            )}
          </div>
        )}
      </GlassCard>
    </Section>
  );
}
