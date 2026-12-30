import { describe, expect, it } from "vitest";
import { checkName, plainReason, splitReasons } from "@/lib/market/plainReason";

describe("plainReason", () => {
  it("strips a leading emoji before matching", () => {
    expect(plainReason("⚠️ Timeframes conflicting", true)).toBe("Zaman dilimleri birbiriyle çelişiyor.");
  });
  it("keeps the direction and the numbers of the original note", () => {
    expect(plainReason("ML HOLD → TA analiz yönü: SELL (3 onay)", true)).toContain("aşağıyı");
    expect(plainReason("ML HOLD → TA analiz yönü: BUY (3 onay)", true)).toContain("yukarıyı");
    expect(plainReason("Benzer setup'larda %70 başarı (23 örnek).", false)).toBe("It was right in 70% of 23 similar cases.");
  });
  it("never drops a note it doesn't know", () => {
    expect(splitReasons(["Düşük hacim", "Rejim: X | ADX=19"], true).raw).toEqual(["Rejim: X | ADX=19"]);
    expect(checkName("Bilinmeyen", true)).toBe("Bilinmeyen");
  });
});
