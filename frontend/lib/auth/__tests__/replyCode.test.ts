import { describe, expect, it } from "vitest";
import { replyCode } from "../replyCode";

describe("replyCode", () => {
  it("yeni sunucunun kodunu olduğu gibi kullanır", () => {
    expect(replyCode(400, { error_code: "EMAIL_EXISTS", detail: "x" })).toBe("EMAIL_EXISTS");
  });
  it.each([
    [401, "Email veya şifre hatalı", "INVALID_CREDENTIALS"],
    [401, "Hesabınız geçici olarak askıya alınmış", "ACCOUNT_SUSPENDED"],
    [401, "Hesabınız askıya alınmış", "ACCOUNT_BANNED"],
    [403, "Lütfen önce email adresinizi doğrulayın.", "EMAIL_NOT_VERIFIED"],
    [423, "Hesap kilitli. 12 dakika sonra tekrar deneyin.", "ACCOUNT_LOCKED"],
    [400, "Bu email zaten kayıtlı", "EMAIL_EXISTS"],
    [400, "Invalid verification code", "INVALID_CODE"],
    [400, "Geçersiz veya süresi dolmuş token", "INVALID_LINK"],
    [500, "Veritabanı bağlantısı kurulamadı", "UNKNOWN"],
  ])("yalnız metin dönen sunucuda %i '%s' → %s", (status, detail, code) => {
    expect(replyCode(status, { detail })).toBe(code);
  });
  it("alan doğrulama hatasını alanına göre çevirir", () => {
    expect(replyCode(422, { detail: [{ loc: ["body", "email"] }] })).toBe("INVALID_EMAIL");
  });
});
