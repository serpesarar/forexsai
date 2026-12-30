"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Bug, CheckCircle2, Lightbulb, MessageSquare, X } from "lucide-react";
import { submitReport } from "@/lib/api";
import { feedback } from "@/lib/feedback";
import { useSiteCopy } from "@/lib/site";
import { Button } from "./site/Button";
import { Field, INPUT, Notice } from "./site/Field";

interface FeedbackModalProps {
  isOpen: boolean;
  onClose: () => void;
}

const KINDS = [
  { id: "bug", icon: Bug },
  { id: "feature", icon: Lightbulb },
  { id: "other", icon: MessageSquare },
] as const;

export function FeedbackModal({ isOpen, onClose }: FeedbackModalProps) {
  const { feedback: text } = useSiteCopy();
  const dialog = useRef<HTMLDialogElement>(null);
  const [kind, setKind] = useState<(typeof KINDS)[number]["id"]>("bug");
  const [message, setMessage] = useState("");
  const [email, setEmail] = useState("");
  const [status, setStatus] = useState<"idle" | "sending" | "sent" | "failed">("idle");

  useEffect(() => {
    const node = dialog.current;
    if (!node) return;
    if (isOpen && !node.open) {
      setStatus("idle");
      node.showModal();
    } else if (!isOpen && node.open) node.close();
  }, [isOpen]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setStatus("sending");
    try {
      const reply = (await submitReport({ type: kind, message: message.trim(), email: email.trim() || undefined })) as { success?: boolean };
      if (reply?.success === false) throw new Error("report rejected");
      feedback.emit("success");
      setStatus("sent");
      setMessage("");
    } catch {
      feedback.emit("error");
      setStatus("failed");
    }
  };

  return (
    <dialog
      ref={dialog}
      onClose={onClose}
      onClick={(e) => e.target === dialog.current && onClose()}
      aria-labelledby="sorun-bildir-baslik"
      className="m-auto w-[calc(100%-2rem)] max-w-md rounded-3xl bg-panel p-0 text-ink shadow-elev-3 backdrop:bg-black/70"
    >
      <div className="p-6">
        <div className="mb-6 flex items-center justify-between">
          <h2 id="sorun-bildir-baslik" className="font-display !text-[24px] !font-bold">{text.title}</h2>
          <button type="button" onClick={onClose} aria-label={text.close} className="-mr-2 flex h-11 w-11 items-center justify-center rounded-lg text-ink-2 hover:bg-line/[0.06] hover:text-ink">
            <X size={18} aria-hidden />
          </button>
        </div>
        {status === "sent" ? (
          <div className="py-4" role="status">
            <CheckCircle2 size={28} className="text-up" aria-hidden />
            <p className="mt-4 text-[17px] font-semibold">{text.sent}</p>
            <p className="mt-1 text-[15px] text-ink-2">{text.sentText}</p>
            <Button variant="secondary" onClick={onClose} className="mt-6 w-full">{text.close}</Button>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-5">
            {status === "failed" && <Notice tone="error">{text.failed}</Notice>}
            <div className="grid grid-cols-3 gap-2">
              {KINDS.map(({ id, icon: Icon }) => (
                <button key={id} type="button" aria-pressed={kind === id} onClick={() => setKind(id)}
                  className={`flex h-11 items-center justify-center gap-2 rounded-2xl border text-[14px] font-medium transition-colors ${kind === id ? "border-brand/50 bg-brand/10 text-brand" : "border-line/[0.1] text-ink-2 hover:text-ink"}`}>
                  <Icon size={16} aria-hidden />
                  {text.kinds[id]}
                </button>
              ))}
            </div>
            <div>
              <label htmlFor="sorun-mesaj" className="mb-2 block text-[14px] font-medium">{text.message}</label>
              <textarea id="sorun-mesaj" required value={message} onChange={(e) => setMessage(e.target.value)} placeholder={text.messageHint} className={`${INPUT} !h-32 resize-none py-3`} />
            </div>
            <Field label={text.email} type="email" autoComplete="email" hint={text.emailHint} value={email} onChange={(e) => setEmail(e.target.value)} />
            <Button type="submit" size="lg" loading={status === "sending"} disabled={!message.trim()} className="w-full">
              {status === "sending" ? text.sending : text.send}
            </Button>
          </form>
        )}
      </div>
    </dialog>
  );
}
