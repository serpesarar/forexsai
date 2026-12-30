/**
 * Bileşenler arası mini olay köprüsü — komut paleti bir analiz başlattığında
 * AnalysisRunner'ın çıktı çekmecesini açması için (prop zinciri kurmadan).
 */

type RunListener = (runId: string) => void;
const runListeners = new Set<RunListener>();

export function emitOpenRun(runId: string): void {
  runListeners.forEach((l) => l(runId));
}

export function onOpenRun(listener: RunListener): () => void {
  runListeners.add(listener);
  return () => {
    runListeners.delete(listener);
  };
}

type SectionListener = (id: string) => void;
const sectionListeners = new Set<SectionListener>();

/** Bölüm başka sekmedeyse sayfa önce o sekmeyi açar, sonra bölüme iner. */
export function goToSection(id: string): void {
  sectionListeners.forEach((l) => l(id));
}

export function onGoToSection(listener: SectionListener): () => void {
  sectionListeners.add(listener);
  return () => {
    sectionListeners.delete(listener);
  };
}
