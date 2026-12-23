/** İşlem sonucunu yalnız kullanıcının başlattığı işlemlerde duyurmak için son tıklamanın zamanı. */

const GESTURE_WINDOW_MS = 1500;
let lastGestureAt = -Infinity;

export function markGesture(): void {
  lastGestureAt = Date.now();
}

/** startedAt: işlemin başladığı an (Date.now ekseni). */
export function startedByUser(startedAt: number): boolean {
  return startedAt - lastGestureAt < GESTURE_WINDOW_MS;
}
