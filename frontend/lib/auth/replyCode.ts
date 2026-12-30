/** Sunucu yanıtını ekranda gösterilecek koda çevirir. Yayındaki sunucu yalnız `detail` metni döndürür, yenisi `error_code` da ekler. */
const BY_TEXT: [RegExp, string][] = [
  [/geçici olarak askıya/i, "ACCOUNT_SUSPENDED"],
  [/askıya alınmış/i, "ACCOUNT_BANNED"],
  [/zaten kayıtlı/i, "EMAIL_EXISTS"],
  [/bot doğrulama|captcha/i, "INVALID_CAPTCHA"],
  [/invalid verification code|user not found/i, "INVALID_CODE"],
  [/verification code expired|no verification code/i, "CODE_EXPIRED"],
  [/token/i, "INVALID_LINK"],
];
const BY_STATUS: Record<number, string> = {
  401: "INVALID_CREDENTIALS", 403: "EMAIL_NOT_VERIFIED", 423: "ACCOUNT_LOCKED", 429: "RATE_LIMITED",
};
const BY_FIELD: Record<string, string> = {
  email: "INVALID_EMAIL", password: "WEAK_PASSWORD", new_password: "WEAK_PASSWORD", otp_code: "INVALID_CODE",
};

export function replyCode(status: number, body: any): string {
  if (typeof body?.error_code === "string") return body.error_code;
  if (Array.isArray(body?.detail)) return BY_FIELD[body.detail[0]?.loc?.at(-1)] ?? "UNKNOWN";
  const text = String(body?.detail ?? body?.error ?? "");
  return BY_TEXT.find(([pattern]) => pattern.test(text))?.[1] ?? BY_STATUS[status] ?? "UNKNOWN";
}
