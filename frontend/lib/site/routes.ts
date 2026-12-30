/** Oturum istemeyen tanıtım, yasal ve üyelik sayfaları: panelin telefon menüsü buralarda görünmez. */
const SITE_ROUTES = new Set([
  "/welcome", "/features", "/demo", "/pricing", "/about", "/careers", "/privacy", "/terms", "/risk", "/sai",
  "/login", "/signup", "/verify-email", "/forgot-password", "/reset-password",
]);

export function isSiteRoute(pathname: string): boolean {
  return SITE_ROUTES.has(pathname.replace(/\/$/, ""));
}
