import { readFileSync } from "node:fs";
import { describe, expect, it, vi } from "vitest";
import { readControl, resolveControlEvent } from "../dom";
import { createFeedbackEngine, HABITUATION_MS, MASK_MS } from "../engine";
import { isWithinQuietHours } from "../preferences";
import { AUDIO, DURATION, FEEDBACK, FEEDBACK_EVENTS, NOTE, WEB_VIBRATION, type AudioCue } from "../tokens";

function setup(over: { sound?: boolean; haptic?: boolean } = {}) {
  const t = { now: 10_000 };
  const playSound = vi.fn();
  const vibrate = vi.fn();
  const engine = createFeedbackEngine({
    now: () => t.now,
    soundAllowed: () => over.sound ?? true,
    hapticAllowed: () => over.haptic ?? true,
    playSound, vibrate, schedule: (fn) => fn(),
  });
  return { t, playSound, vibrate, engine };
}
const slope = (cue: AudioCue) => NOTE[cue.notes[cue.notes.length - 1][0]] - NOTE[cue.notes[0][0]];

describe("motor", () => {
  it("bir olay ses, titreşim ve dinleyiciyi birlikte tetikler", () => {
    const { engine, playSound, vibrate } = setup();
    const heard = vi.fn();
    engine.subscribe(heard);
    expect(engine.emit("success")).toBe(true);
    expect(playSound).toHaveBeenCalledWith(AUDIO.success, 1);
    expect(vibrate).toHaveBeenCalledWith("success");
    expect(heard).toHaveBeenCalledWith("success", FEEDBACK.success);
  });
  it("kapalı kanal susar, diğerleri çalışır", () => {
    const { engine, playSound, vibrate } = setup({ sound: false });
    engine.emit("open");
    expect(playSound).not.toHaveBeenCalled();
    expect(vibrate).toHaveBeenCalledOnce();
  });
  it("sıradan dokunuş sesi olmayan bir olaydır", () => {
    const { engine, playSound } = setup();
    engine.emit("tap");
    expect(playSound).not.toHaveBeenCalled();
  });
  it("hata duyulurken dokunuş araya girmez, hata her zaman geçer", () => {
    const { engine, t } = setup();
    engine.emit("error");
    t.now += MASK_MS - 1;
    expect(engine.emit("select")).toBe(false);
    t.now += 2;
    expect(engine.emit("select")).toBe(true);
    expect(engine.emit("error")).toBe(false); // minGap
    t.now += FEEDBACK.error.minGap;
    expect(engine.emit("error")).toBe(true);
  });
  it("tekrarlanan ses kısılır, ara verilince toparlanır", () => {
    const { engine, playSound, t } = setup();
    for (let i = 0; i < 6; i++) { engine.emit("select"); t.now += 200; }
    const gains = playSound.mock.calls.map((c) => c[1] as number);
    expect(gains[1]).toBeLessThan(gains[0]);
    expect(Math.min(...gains)).toBe(0.25);
    t.now += HABITUATION_MS;
    engine.emit("select");
    expect(playSound.mock.lastCall?.[1]).toBe(1);
  });
  it("bir kanalın hatası diğerini durdurmaz", () => {
    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    const { engine, playSound, vibrate } = setup();
    vibrate.mockImplementation(() => { throw new Error("yok"); });
    expect(engine.emit("success")).toBe(true);
    expect(playSound).toHaveBeenCalledOnce();
    warn.mockRestore();
  });
});

describe("token'lar", () => {
  it("olumlu ve açan sesler yükselir, kapatan ve olumsuz sesler alçalır", () => {
    for (const cue of [AUDIO.on, AUDIO.open, AUDIO.success, AUDIO.notify]) expect(slope(cue)).toBeGreaterThan(0);
    for (const cue of [AUDIO.off, AUDIO.close, AUDIO.remove, AUDIO.error]) expect(slope(cue)).toBeLessThan(0);
  });
  it("her ses yarım saniyeden kısadır ve düzey öneme göre artar", () => {
    for (const cue of Object.values(AUDIO)) expect(cue.notes[cue.notes.length - 1][1] + cue.decay).toBeLessThan(500);
    expect(AUDIO.tick.level).toBeLessThan(AUDIO.open.level);
    expect(AUDIO.open.level).toBeLessThan(AUDIO.success.level);
    expect(AUDIO.success.level).toBeLessThan(AUDIO.error.level);
  });
  it("başarı, uyarı ve hata titreşimleri birbirinden farklıdır", () => {
    expect(new Set([WEB_VIBRATION.success, WEB_VIBRATION.warning, WEB_VIBRATION.error].map(String)).size).toBe(3);
  });
  it("piyasa sonucu için olay yoktur", () => {
    expect(FEEDBACK_EVENTS.filter((e) => /profit|loss|win|buy|sell|price|signal/i.test(e))).toEqual([]);
  });
  it("CSS süreleri token'larla aynıdır", () => {
    const css = readFileSync("app/motion.css", "utf8");
    for (const [k, v] of Object.entries(DURATION)) expect(css).toContain(`--fx-dur-${k}: ${Math.round(v * 1000)}ms`);
  });
});

describe("öğeden olay okuma", () => {
  const act = (html: string, change?: (el: Element) => void) => {
    document.body.innerHTML = html;
    const before = readControl(document.body.firstElementChild);
    if (before) change?.(before.el);
    return before && resolveControlEvent(before);
  };
  it("anahtar son durumuna göre açılır veya kapanır", () => {
    const flip = (v: string) => (el: Element) => el.setAttribute("aria-checked", v);
    expect(act('<button role="switch" aria-checked="false"></button>', flip("true"))).toBe("toggleOn");
    expect(act('<button role="switch" aria-checked="true"></button>', flip("false"))).toBe("toggleOff");
    expect(act('<button role="switch" aria-checked="false"></button>')).toBe("tap");
  });
  it("menü, sekme, bağlantı ve düğme ayrılır", () => {
    expect(act('<button aria-expanded="false"></button>', (el) => el.setAttribute("aria-expanded", "true"))).toBe("open");
    expect(act('<button aria-pressed="false"></button>')).toBe("select");
    expect(act('<a href="/x">x</a>')).toBe("select");
    expect(act("<button>x</button>")).toBe("tap");
  });
  it("işaretli bileşen ezer veya susar, düz metin olay üretmez", () => {
    expect(act('<button data-feedback="success"></button>')).toBe("success");
    expect(act('<button data-feedback="none"></button>')).toBeNull();
    expect(act("<p>x</p>")).toBeNull();
  });
});

describe("sessiz saatler", () => {
  const at = (h: number, m = 0) => new Date(2026, 0, 1, h, m);
  it("gece yarısını aşan aralık", () => {
    expect(isWithinQuietHours(at(23, 30), "23:00", "07:00")).toBe(true);
    expect(isWithinQuietHours(at(6, 59), "23:00", "07:00")).toBe(true);
    expect(isWithinQuietHours(at(7), "23:00", "07:00")).toBe(false);
    expect(isWithinQuietHours(at(12), "23:00", "07:00")).toBe(false);
  });
  it("bozuk veya boş aralık sesi kapatmaz", () => {
    expect(isWithinQuietHours(at(12), "", "07:00")).toBe(false);
    expect(isWithinQuietHours(at(12), "08:00", "08:00")).toBe(false);
  });
});
