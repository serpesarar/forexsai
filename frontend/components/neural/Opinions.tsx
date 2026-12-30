"use client";

import { ChevronRight } from "lucide-react";
import { Mascot } from "@/components/feedback/Mascot";
import { wholePercent } from "@/lib/market/format";
import { useNeuralLocale, type LFn } from "./i18n";
import { DIR_TONE, DirIcon, dirWord, type Dir, type ModelVote } from "./panels";

const COLUMNS: Dir[] = ["SELL", "HOLD", "BUY"];
const TR_COUNT = ["hiçbiri", "biri", "ikisi", "üçü", "dördü", "beşi", "altısı"];
const EN_COUNT = ["none", "one", "two", "three", "four", "five", "six"];

/** Oyların dağılımını bir insanın söyleyeceği gibi özetler. */
export function opinionSentence(votes: ModelVote[], loading: boolean, L: LFn): string {
  const heard = votes.filter((v) => !v.missing);
  if (!heard.length) return loading ? L("Modellere soruyoruz…", "Asking the models…") : L("Modeller şu an yanıt vermiyor.", "The models aren't responding right now.");
  const count = (d: Dir) => heard.filter((v) => v.dir === d).length;
  const [up, down, unsure] = [count("BUY"), count("SELL"), count("HOLD")];
  const top = Math.max(up, down, unsure);
  const says = { up: L("yukarı diyor", "say up"), down: L("aşağı diyor", "say down"), unsure: L("kararsız", "are undecided") };
  const winners = [up === top && says.up, down === top && says.down, unsure === top && says.unsure].filter(Boolean) as string[];
  if (winners.length === 2 && top > 1) {
    const [a, b] = winners;
    const [trCount, enCount] = [TR_COUNT[top], EN_COUNT[top]];
    return L(`${trCount[0].toLocaleUpperCase("tr")}${trCount.slice(1)} ${a}, ${trCount} ${b}.`, `${enCount[0].toUpperCase()}${enCount.slice(1)} ${a}, ${enCount} ${b}.`);
  }
  if (winners.length > 1) return L("Modeller aynı fikirde değil.", "The models don't agree.");
  if (top === heard.length) return L(`Yanıt veren modellerin hepsi ${winners[0]}.`, `Every model that answered: ${winners[0].replace(/^(say|are) /, "")}.`);
  const said = top === 1 ? winners[0].replace(/^say /, "says ").replace(/^are /, "is ") : winners[0];
  return L(`${heard.length} modelden ${TR_COUNT[top]} ${winners[0]}.`, `${EN_COUNT[top][0].toUpperCase()}${EN_COUNT[top].slice(1)} of ${heard.length} models ${said}.`);
}

/** Altı model, söyledikleri yöne göre üç sütuna oturur: dağılım okunmadan görülür. */
export default function Opinions({ votes, verdict, loading, onSelect }: {
  votes: ModelVote[];
  verdict: { dir: Dir; confidence: number } | null;
  loading: boolean;
  onSelect: (id: string) => void;
}) {
  const { L } = useNeuralLocale();
  const silent = votes.filter((v) => v.missing);
  // Sai uzlaşmaya tepki verir, yöne değil: çoğu aynı şeyi söylüyorsa dikkat kesilir
  const strongest = Math.max(...(["BUY", "SELL"] as Dir[]).map((d) => votes.filter((v) => !v.missing && v.dir === d).length));
  return (
    <section aria-labelledby="opinions-title">
      <div className="mb-6 flex items-start gap-4 md:items-center md:gap-6">
        <Mascot size={88} mood={strongest >= 5 ? "curious" : "idle"} className="shrink-0" />
        <div>
          <h1 id="opinions-title" className="font-display !text-[28px] font-bold leading-tight md:!text-[40px]">
            {opinionSentence(votes, loading, L)}
          </h1>
          <p className="mt-2 flex flex-wrap items-center gap-x-2 text-base text-ink-2 md:text-lg">
            {verdict?.dir === "HOLD" ? (
              L("Ortak bir yön çıkmadı. Beklemek de bir karardır.", "No shared direction. Waiting is a decision too.")
            ) : verdict ? (
              <>
                {L("Hepsi birlikte tartıldığında:", "Weighed together:")}
                <span className={`inline-flex items-center gap-1 font-semibold ${DIR_TONE[verdict.dir]}`}>
                  <DirIcon dir={verdict.dir} size={20} /> {dirWord(verdict.dir, L)}
                </span>
                {verdict.confidence > 0 && <span>{L(`${wholePercent(verdict.confidence)} güvenle`, `with ${wholePercent(verdict.confidence)} confidence`)}</span>}
              </>
            ) : loading ? (
              L("Birazdan burada olacak.", "It'll be here in a moment.")
            ) : (
              L("Ortak bir görüş çıkmadı.", "There's no combined view.")
            )}
          </p>
        </div>
      </div>

      <div className="grid gap-3 md:grid-cols-3">
        {COLUMNS.map((dir) => {
          const group = votes.filter((v) => !v.missing && v.dir === dir);
          return (
            <div key={dir} className={`rounded-3xl bg-panel p-3 ${group.length ? "" : "hidden md:block"}`}>
              <h2 className={`flex items-center gap-2 px-2 pb-3 pt-1 font-display !text-xl font-bold ${DIR_TONE[dir]}`}>
                <DirIcon dir={dir} size={22} /> {dirWord(dir, L)}
                <span className="ml-auto text-base font-semibold text-ink-2">{group.length}</span>
              </h2>
              <ul className="space-y-2">
                {group.map((v) => (
                  <li key={v.id}>
                    <button type="button" onClick={() => onSelect(v.id)} className="flex w-full items-center gap-2 rounded-2xl bg-raised p-4 text-left transition-colors hover:bg-overlay">
                      <span className="min-w-0 flex-1">
                        <span className="flex items-baseline justify-between gap-2">
                          <span className="font-semibold">{v.label}</span>
                          {v.conf > 0 && <span className="text-[15px] font-semibold tabular-nums text-ink-2">{wholePercent(v.conf)}</span>}
                        </span>
                        <span className="mt-0.5 block text-sm leading-snug text-ink-2">{v.note || v.engine}</span>
                      </span>
                      <ChevronRight size={18} aria-hidden className="shrink-0 text-ink-3" />
                    </button>
                  </li>
                ))}
              </ul>
              {!group.length && !loading && <p className="px-2 pb-3 text-[15px] text-ink-2">{L("Şu an kimse yok.", "Nobody right now.")}</p>}
            </div>
          );
        })}
      </div>
      {silent.length > 0 && !loading && (
        <p className="mt-3 text-[15px] text-ink-2">
          {L("Yanıt vermeyenler", "Not responding")}: {silent.map((v) => v.label).join(", ")}
        </p>
      )}
    </section>
  );
}
