"use client";

import { MessageSquare, Send } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { useNeuralLocale } from "@/components/neural/i18n";
import { feedback } from "@/lib/feedback";
import { fetchNeuralSnapshot } from "@/lib/api/neural";
import { buildAnswer, detectSymbol } from "@/lib/market/answer";

interface Message { id: number; role: "user" | "assistant"; content: string }

const SUGGESTIONS: [string, string][] = [
  ["Altın ne durumda?", "How is gold doing?"],
  ["NASDAQ ne durumda?", "How is NASDAQ doing?"],
  ["DAX ne durumda?", "How is DAX doing?"],
  ["Petrol ne durumda?", "How is oil doing?"],
];

export default function ChatPage() {
  const { L } = useNeuralLocale();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const endRef = useRef<HTMLDivElement>(null);
  const nextId = useRef(0);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  const push = (role: Message["role"], content: string) =>
    setMessages((prev) => [...prev, { id: nextId.current++, role, content }]);

  const ask = async (question: string) => {
    if (!question || busy) return;
    push("user", question);
    setInput("");
    const symbol = detectSymbol(question);
    if (!symbol) {
      push("assistant", L("Altın, NASDAQ, DAX ve petrol için sistemdeki güncel veriyi özetleyebilirim. Hangisine bakayım?", "I can summarize the system's current data for gold, NASDAQ, DAX and oil. Which one?"));
      return;
    }
    setBusy(true);
    try {
      const live = await fetchNeuralSnapshot(symbol.code);
      push("assistant", buildAnswer(L(...symbol.name), { ...live, loading: false }, L));
    } catch (err) {
      console.error("Piyasa özeti alınamadı", err);
      feedback.emit("warning");
      push("assistant", L("Sunucuya ulaşılamadı. Biraz sonra tekrar deneyin.", "The server couldn't be reached. Try again in a moment."));
    } finally {
      setBusy(false);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void ask(input.trim());
  };

  return (
    <div className="flex h-[calc(100dvh-55px-env(safe-area-inset-top)-env(safe-area-inset-bottom))] flex-col bg-canvas text-ink">
      <header className="border-b border-white/[0.08] px-4 py-3 md:px-6">
        <h1 className="flex items-center gap-2 font-semibold">
          <MessageSquare className="h-5 w-5 text-ink-3" aria-hidden />
          {L("Piyasa Asistanı", "Market Assistant")}
        </h1>
        <p className="mt-0.5 text-sm text-ink-3">{L("Sistemdeki güncel veriyi özetler. Yorum veya tavsiye üretmez.", "Summarizes the system's current data. It doesn't give opinions or advice.")}</p>
      </header>

      <div className="flex-1 space-y-4 overflow-y-auto p-4 md:p-6" aria-live="polite">
        {messages.length === 0 && (
          <div className="mx-auto flex max-w-2xl flex-wrap justify-center gap-2 pt-10">
            <div className="mb-4 flex w-full justify-center"><Mascot size={104} label={L("Fitil'e dokun", "Tap Fitil")} /></div>
            {SUGGESTIONS.map((s) => (
              <button key={s[0]} type="button" onClick={() => void ask(L(...s))} className="min-h-[44px] rounded-full border border-white/[0.08] bg-panel px-5 text-sm text-ink-2 hover:text-ink">
                {L(...s)}
              </button>
            ))}
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <p className={`max-w-2xl whitespace-pre-line rounded-2xl px-4 py-3 text-sm leading-relaxed ${m.role === "user" ? "bg-raised" : "border border-white/[0.08] bg-panel"}`}>
              {m.content}
            </p>
          </div>
        ))}
        {busy && <p className="flex items-end gap-3 text-sm text-ink-3"><Mascot mood="curious" size={40} />{L("Güncel veri alınıyor…", "Fetching current data…")}</p>}
        <div ref={endRef} />
      </div>

      <form onSubmit={onSubmit} className="flex gap-2 border-t border-white/[0.08] p-4">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={L("Örneğin: altın ne durumda?", "For example: how is gold doing?")}
          aria-label={L("Sorunuz", "Your question")}
          className="min-h-[44px] min-w-0 flex-1 rounded-xl border border-white/[0.08] bg-panel px-4 text-ink placeholder:text-ink-3"
        />
        <button type="submit" disabled={busy || !input.trim()} aria-label={L("Gönder", "Send")} className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-action text-white disabled:opacity-40">
          <Send className="h-4 w-4" aria-hidden />
        </button>
      </form>
    </div>
  );
}
