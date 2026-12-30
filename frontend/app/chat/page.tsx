"use client";

import { ArrowUp } from "lucide-react";
import { FormEvent, useEffect, useRef, useState } from "react";
import { Mascot } from "@/components/feedback/Mascot";
import { useNeuralLocale } from "@/components/neural/i18n";
import { feedback } from "@/lib/feedback";
import { fetchNeuralSnapshot } from "@/lib/api/neural";
import { buildAnswer, detectSymbol } from "@/lib/market/answer";

interface Message { id: number; role: "user" | "assistant"; content: string }

const SUGGESTIONS: [string, string][] = [
  ["Altın ne durumda?", "How is gold doing?"],
  ["Nasdaq ne durumda?", "How is the Nasdaq doing?"],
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
    if (messages.length) endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  const push = (role: Message["role"], content: string) =>
    setMessages((prev) => [...prev, { id: nextId.current++, role, content }]);

  const ask = async (question: string) => {
    if (!question || busy) return;
    push("user", question);
    setInput("");
    const symbol = detectSymbol(question);
    if (!symbol) {
      push("assistant", L("Altın, Nasdaq, DAX ve petrolü biliyorum. Hangisine bakayım?", "I know gold, the Nasdaq, DAX and oil. Which one shall I look at?"));
      return;
    }
    setBusy(true);
    try {
      const live = await fetchNeuralSnapshot(symbol.code);
      push("assistant", buildAnswer(L(...symbol.name), { ...live, loading: false }, L));
    } catch (err) {
      console.error("Piyasa özeti alınamadı", err);
      feedback.emit("warning");
      push("assistant", L("Şu an veriye ulaşamıyorum. Birazdan yine sorar mısın?", "I can't reach the data right now. Could you ask again in a moment?"));
    } finally {
      setBusy(false);
    }
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    void ask(input.trim());
  };

  return (
    <div className="flex h-[calc(100dvh-125px-env(safe-area-inset-top)-env(safe-area-inset-bottom))] md:h-[calc(100dvh-65px-env(safe-area-inset-top)-env(safe-area-inset-bottom))] flex-col bg-canvas text-ink">
      <div className="flex-1 space-y-4 overflow-y-auto p-4 md:p-6" aria-live="polite">
        {messages.length === 0 && (
          <div className="mx-auto flex max-w-2xl flex-col items-center pt-[8vh] text-center [@media(max-height:480px)]:pt-0">
            <Mascot size={128} mood="curious" label={L("Fitil'e dokun", "Tap Fitil")} className="[@media(max-height:480px)]:hidden" />
            <h1 className="mt-4 font-display !text-[36px] !font-bold !leading-tight md:!text-[48px]">{L("Neyi merak ediyorsun?", "What are you wondering?")}</h1>
            <p className="mt-2 max-w-md text-[17px] leading-7 text-ink-2">{L("Dört piyasada şu an ne olduğunu düz cümleyle anlatırım. Al ya da sat demem.", "I'll tell you what's going on in four markets in plain words. I won't tell you to buy or sell.")}</p>
            <div className="mt-8 grid w-full gap-3 sm:grid-cols-2">
              {SUGGESTIONS.map((s) => (
                <button key={s[0]} type="button" onClick={() => void ask(L(...s))} className="min-h-[60px] rounded-3xl bg-panel px-6 text-left text-[17px] font-medium hover:bg-raised">
                  {L(...s)}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={`mx-auto flex max-w-3xl ${m.role === "user" ? "justify-end" : "justify-start"}`}>
            <p className={`max-w-2xl whitespace-pre-line rounded-3xl px-5 py-3.5 text-[17px] leading-7 ${m.role === "user" ? "bg-overlay" : "bg-panel"}`}>
              {m.content}
            </p>
          </div>
        ))}
        {busy && <p className="mx-auto flex max-w-3xl items-end gap-3 text-[16px] text-ink-2"><Mascot mood="curious" size={40} />{L("Bakıyorum…", "Let me look…")}</p>}
        <div ref={endRef} />
      </div>

      <form onSubmit={onSubmit} className="mx-auto flex w-full max-w-3xl gap-2 p-4 md:pb-8 [@media(max-height:480px)]:py-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={L("Altın ne durumda?", "How is gold doing?")}
          aria-label={L("Sorun", "Your question")}
          className="min-h-[56px] min-w-0 flex-1 rounded-full border border-line/[0.14] bg-well px-6 text-[17px] text-ink placeholder:text-ink-2"
        />
        <button type="submit" disabled={busy || !input.trim()} aria-label={L("Gönder", "Send")} className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-brand text-canvas disabled:opacity-40">
          <ArrowUp size={22} aria-hidden />
        </button>
      </form>
    </div>
  );
}
