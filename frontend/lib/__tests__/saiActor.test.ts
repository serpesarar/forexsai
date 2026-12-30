import { describe, expect, it } from "vitest";
import { hornTip } from "@/components/feedback/saiShape";
import { SaiActor, type SaiPhase } from "@/components/welcome/saiActor";

function run(actor: SaiActor, seconds: number, drop: number, gap: number) {
  const seen: SaiPhase[] = [];
  let top = 0;
  for (let t = 0; t < seconds; t += 1 / 60) {
    const changed = actor.update(1 / 60, actor.holding || actor.phase === "walk" ? drop : 0, gap);
    if (changed) seen.push(changed);
    top = Math.max(top, actor.y);
    if (changed === "walk") break;
  }
  return { seen, top };
}

describe("sahnedeki Sai", () => {
  it("fiyat düşmüyorsa yürür", () => {
    expect(run(new SaiActor(), 8, 0.02, 4)).toEqual({ seen: [], top: 0 });
  });

  it("düşen mumu fark eder, sıçrar, boynuzunu değdirir, iter ve yere iner", () => {
    const actor = new SaiActor();
    const { seen, top } = run(actor, 8, 0.2, 4);
    expect(seen).toEqual(["notice", "crouch", "leap", "push", "fall", "land", "cheer", "walk"]);
    expect(top).toBeGreaterThanOrEqual(4);
    expect(actor.y).toBe(0);
  });

  it("piyasayı yalnız iterken durdurur", () => {
    const actor = new SaiActor();
    expect(actor.holding).toBe(false);
    actor.update(1 / 60, 0.5, 2);
    expect(actor.holding).toBe(true);
  });

  it("küçük düşüşte önce dinlenir", () => {
    const actor = new SaiActor();
    expect(actor.update(1, 0.1, 2)).toBeNull();
    expect(actor.update(2, 0.1, 2)).toBe("notice");
  });

  it("üç düşüşten birinde destek kırılır: itmez, kenara çekilir", () => {
    const actor = new SaiActor();
    const outcomes = [1, 2, 3].map(() => {
      actor.wake();
      return run(actor, 12, 0.2, 4).seen;
    });
    expect(outcomes.map((seen) => seen.includes("push"))).toEqual([true, true, false]);
    expect(outcomes[2]).toEqual(["notice", "yield", "walk"]);
    expect(actor.y).toBe(0);
  });

  it("kırılan mumun altına bir daha girmez, yeni mumu bekler", () => {
    const actor = new SaiActor();
    expect(run(actor, 12, 0.5, 4).seen).toContain("push");
    actor.wake();
    expect(actor.update(1 / 60, 0.2, 20, true)).toBe("notice");
    expect(run(actor, 5, 0.6, 4).seen).toEqual(["yield", "walk"]);
    expect(run(actor, 8, 0.6, 4).seen).toEqual([]);
    actor.update(1 / 60, 0, 4);
    expect(actor.update(1 / 60, 0.6, 4)).toBe("notice");
  });

  it("kafasını kaldırınca boynuz ucu yükselir", () => {
    expect(hornTip(-20).up).toBeGreaterThan(hornTip(0).up);
  });
});
