"""KH-02 seçim kenarı: KEŞİF (%60) sıralaması İLERİ (%40) sıralamasını taşıyor mu? (PROTOCOL.md)

Girdi: results/kh02_web_ham.txt — sayfa içi hesap: id;n_kesif;n_ileri;kesif;ileri;kesim_tarihi.
Ölçü: işlem başı net / KEŞİF medyan |net| (ölçekten bağımsız). Spearman ρ > 0 ∧ permütasyon p < 0,10 → B.
Not: bu ölçü İLERİ'de de pozitif mi sorusunu ayrıca raporlar (sıralama dışı).
"""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

KOK = Path(__file__).resolve().parents[1]
d = pd.read_csv(KOK / "results" / "kh02_web_ham.txt", sep=";", names=["sinyal_id", "n_k", "n_i", "kesif", "ileri", "kesim"],
                dtype={"sinyal_id": str})
m = pd.read_csv(KOK / "data" / "raw" / "manifest.csv", dtype={"sinyal_id": str})[["sinyal_id", "grup", "isim", "growth_pct"]]
d = m.merge(d, on="sinyal_id")
rho, _ = spearmanr(d["kesif"], d["ileri"])
rng = np.random.default_rng(20261122)
perm = np.array([spearmanr(d["kesif"], rng.permutation(d["ileri"].to_numpy()))[0] for _ in range(20000)])
p = float((perm >= rho).mean())
ust = d["kesif"] >= d["kesif"].median()
print(d.sort_values("kesif", ascending=False).to_string(index=False))
print(f"Spearman ρ={rho:.3f}, permütasyon p={p:.4f} → {'B' if (rho > 0 and p < 0.10) else 'X'}")
print(f"İLERİ ort.: KEŞİF üst yarı {d.loc[ust, 'ileri'].mean():.3f} vs alt yarı {d.loc[~ust, 'ileri'].mean():.3f}")
print(f"İLERİ'de pozitif hesap: {(d['ileri'] > 0).sum()}/{len(d)}; Growth sırası ile İLERİ ρ={spearmanr(d['growth_pct'], d['ileri'])[0]:.3f}")
d.to_csv(KOK / "results" / "kh02_secim.csv", index=False)
