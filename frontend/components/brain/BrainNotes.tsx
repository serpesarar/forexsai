"use client";

import { useState, type FormEvent } from "react";
import { errorText } from "@/components/ai-ops/shared";
import { Details, FIELD, SECONDARY, StateMessage } from "@/components/ui/PageShell";
import { secondBrainApi, type WikiPageItem, type WikiSearchHit } from "@/lib/api/secondBrain";

export default function BrainNotes({ pages }: { pages: WikiPageItem[] }) {
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<WikiSearchHit[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const search = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    if (query.trim().length < 2) {
      setHits(null);
      return;
    }
    try {
      setHits((await secondBrainApi.searchWiki(query.trim())).results ?? []);
    } catch (err) {
      setHits(null);
      setError(errorText(err));
    }
  };

  return (
    <div className="space-y-5">
      <form onSubmit={search} className="flex max-w-2xl flex-wrap items-end gap-3">
        <label className="min-w-0 flex-1 basis-60 text-[15px] text-ink-2">Notlarda ara
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} className={`${FIELD} mt-1.5`} />
        </label>
        <button type="submit" className={SECONDARY}>Ara</button>
      </form>
      {error && <p role="alert" className="text-[16px] text-down">Arama yapılamadı: {error}</p>}
      {hits && (hits.length === 0 ? <StateMessage>Bu aramayla eşleşen not yok.</StateMessage> : (
        <ul className="space-y-3" aria-label="Arama sonuçları">
          {hits.map((h) => (
            <li key={h.id} className="rounded-3xl bg-panel px-6 py-5">
              <h3 className="font-display !text-[19px] !font-bold [overflow-wrap:anywhere]">{h.title}</h3>
              <p className="mt-1 whitespace-pre-wrap text-[16px] leading-7 text-ink-2 [overflow-wrap:anywhere]">{h.snippet}</p>
            </li>
          ))}
        </ul>
      ))}
      <h2 className="pt-3 font-display !text-[26px] !font-bold">Bütün notlar</h2>
      {pages.length === 0 && <StateMessage>Henüz not yok.</StateMessage>}
      {pages.map((p) => (
        <Details key={p.path} title={p.title || p.path}>
          <p className="whitespace-pre-wrap text-[15px] leading-7 text-ink-2 [overflow-wrap:anywhere]">{p.content}</p>
        </Details>
      ))}
    </div>
  );
}
