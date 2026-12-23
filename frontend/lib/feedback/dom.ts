/**
 * Tıklanan öğenin ne yaptığını erişilebilirlik özniteliklerinden okur. Böylece yüzlerce düğme tek tek
 * bağlanmadan aynı geri bildirimi verir. Bileşen gerekirse data-feedback="none | open | ..." ile ezer.
 */
import { FEEDBACK, type FeedbackEvent } from "./tokens";

const INTERACTIVE = 'button, a[href], summary, select, [role="button"], [role="switch"], [role="tab"], [role="option"], [role="menuitem"], input[type="checkbox"], input[type="radio"]';

export interface ControlState { el: Element; checked: string | null; expanded: string | null }

const readChecked = (el: Element) =>
  el instanceof HTMLInputElement ? String(el.checked) : el.getAttribute("aria-checked");

export function readControl(target: EventTarget | null): ControlState | null {
  const el = target instanceof Element ? target.closest(INTERACTIVE) : null;
  if (!el || el.closest('[data-feedback="none"]') || el.getAttribute("aria-disabled") === "true") return null;
  return { el, checked: readChecked(el), expanded: el.getAttribute("aria-expanded") };
}

const isFeedbackEvent = (v: string | null): v is FeedbackEvent => v !== null && v in FEEDBACK;

const isSelection = (el: Element) =>
  el.matches('a[href], select, [role="tab"], [role="option"], input[type="radio"], [aria-pressed], [aria-selected]');

/** before: tıklama anı; aynı öğe tıklama işlendikten sonra tekrar okunur. Durum değişmediyse açma sesi çalmaz. */
export function resolveControlEvent(before: ControlState): FeedbackEvent {
  const { el } = before;
  const forced = el.getAttribute("data-feedback");
  if (isFeedbackEvent(forced)) return forced;

  // Checkbox tıklama olayı gelmeden değişir; bu yüzden yalnız son hâli okunur
  if (el instanceof HTMLInputElement && el.type === "checkbox") return el.checked ? "toggleOn" : "toggleOff";
  const checked = readChecked(el);
  if (el.matches('[role="switch"]') && checked !== before.checked) return checked === "true" ? "toggleOn" : "toggleOff";
  const expanded = el.getAttribute("aria-expanded");
  if (expanded !== null && expanded !== before.expanded) return expanded === "true" ? "open" : "close";
  return isSelection(el) ? "select" : "tap";
}
