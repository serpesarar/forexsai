"""formatter.py — Concise, institutional Turkish notification templates for ntfy & Telegram.

Produces both clean UTF-8 plain text (for ntfy) and safe HTML (for Telegram)
from the exact same structured payload. Prices and distances for Nasdaq are
shown in NAS100 points (pips) per project convention.
"""
from __future__ import annotations

import html
from typing import Any, Optional

from channels import NotificationPayload


def _fmt_price(v: Optional[float]) -> str:
    if v is None or v <= 0:
        return "—"
    return f"{v:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _fmt_pts(v: Optional[float], signed: bool = False) -> str:
    if v is None:
        return "—"
    fmt = f"{v:+.1f}" if signed else f"{abs(v):.1f}"
    return f"{fmt.replace('.', ',')}p"


def _fmt_pct(v: Optional[float]) -> str:
    if v is None:
        return "—"
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    return f"%{s.replace('.', ',')}"


def _fmt_usd(v: Optional[float]) -> str:
    if v is None:
        return "—"
    sign = "+" if v > 0 else ("-" if v < 0 else "")
    return f"{sign}${abs(v):,.0f}".replace(",", ".")


def _fmt_duration(minutes: Optional[float]) -> str:
    if minutes is None or minutes < 0:
        return "—"
    m = int(round(minutes))
    if m < 60:
        return f"{m} dk"
    h, rem = divmod(m, 60)
    if h < 24:
        return f"{h} sa {rem} dk" if rem else f"{h} sa"
    d, hr = divmod(h, 24)
    return f"{d}g {hr}sa" if hr else f"{d}g"


def _esc(s: str) -> str:
    return html.escape(str(s), quote=False)


def _format_form_line(strat: Optional[dict[str, Any]]) -> str:
    if not strat:
        return ""
    rf = strat.get("recent_form") or {}
    n = int(rf.get("n") or 0)
    if n <= 0:
        return ""
    w = int(rf.get("wins") or 0)
    l = int(rf.get("losses") or 0)
    wr = _fmt_pct(rf.get("wr_pct"))
    streak = rf.get("streak") or ""
    fire = ""
    if streak.endswith("W") and len(streak) >= 2 and int(streak[:-1]) >= 3:
        fire = " 🔥"
    elif streak.endswith("L") and len(streak) >= 2 and int(streak[:-1]) >= 3:
        fire = " ❄️"
    streak_txt = f" · Seri: {streak}{fire}" if streak else ""
    return f"Son {n}: {w}W {l}L ({wr}){streak_txt}"


def _format_post_sl_block(
    stats_lookup: dict[str, Any],
    has_fixed_tp: bool,
    catalog: Optional[dict[str, Any]],
) -> tuple[list[str], list[str]]:
    """Build (plain_lines, html_lines) for the post-SL recovery probability section."""
    strat = stats_lookup.get("strategy") or {}
    overall = stats_lookup.get("overall") or {}
    own_ps = strat.get("post_sl") or {}
    ov_ps = overall.get("post_sl") or {}
    use_own = bool(stats_lookup.get("use_own_post_sl"))

    plain: list[str] = []
    htm: list[str] = []

    if not has_fixed_tp:
        if catalog and catalog.get("dusus"):
            plain.append(f"• Çıkış kuralı: {catalog.get('tp') or 'zaman çıkışı'} (sabit TP yok)")
            plain.append(f"• Geçmiş geri çekilme (MAE): {catalog['dusus'][:180]}")
            htm.append(f"• <b>Çıkış kuralı:</b> {_esc(catalog.get('tp') or 'zaman çıkışı')} (sabit TP yok)")
            htm.append(f"• <b>Geçmiş geri çekilme (MAE):</b> {_esc(catalog['dusus'][:180])}")
        else:
            plain.append("• Sabit TP yok (zaman/kural çıkışı) — SL sonrası TP istatistiği uygulanmaz.")
            htm.append("• <i>Sabit TP yok (zaman/kural çıkışı).</i>")
        return plain, htm

    src_ps = own_ps if use_own else ov_ps
    ev = int(src_ps.get("sl_eval") or 0)
    if ev <= 0:
        plain.append("• SL dönüş istatistiği: henüz yeterli SL örneği yok.")
        htm.append("• <i>SL dönüş istatistiği: henüz yeterli SL örneği yok.</i>")
        return plain, htm

    if use_own:
        hdr = f"SL Olursa Dönüş İhtimali (bu strateji, n={ev} SL):"
    else:
        own_ev = int(own_ps.get("sl_eval") or 0)
        hdr = f"SL Olursa Dönüş İhtimali (genel NAS100 tabanı n={ev} SL; bu kuralda n={own_ev}):"

    p4_50, p4_100 = _fmt_pct(src_ps.get("tp50_4h_pct")), _fmt_pct(src_ps.get("tp100_4h_pct"))
    p24_e = _fmt_pct(src_ps.get("entry_24h_pct"))
    p24_50, p24_100 = _fmt_pct(src_ps.get("tp50_24h_pct")), _fmt_pct(src_ps.get("tp100_24h_pct"))
    pc_50, pc_100 = _fmt_pct(src_ps.get("clean_tp50_24h_pct")), _fmt_pct(src_ps.get("clean_tp100_24h_pct"))
    med50 = _fmt_duration(src_ps.get("median_min_tp50"))
    med100 = _fmt_duration(src_ps.get("median_min_tp100"))

    plain.append(f"📊 {hdr}")
    plain.append(f"  • 4 saatte:  TP %50 → {p4_50} | Tam TP → {p4_100}")
    plain.append(f"  • 24 saatte: Giriş → {p24_e} | TP %50 → {p24_50} | Tam TP → {p24_100}")
    plain.append(f"  • Temiz dönüş (-1R görmeden): TP %50 → {pc_50} | Tam TP → {pc_100}")
    if src_ps.get("median_min_tp50") is not None:
        plain.append(f"  • Ortanca dönüş süresi: TP %50 ≈ {med50} | Tam TP ≈ {med100}")

    htm.append(f"📊 <b>{_esc(hdr)}</b>")
    htm.append(f"  • 4 saatte: TP %50 → <b>{p4_50}</b> | Tam TP → <b>{p4_100}</b>")
    htm.append(f"  • 24 saatte: Giriş → <b>{p24_e}</b> | TP %50 → <b>{p24_50}</b> | Tam TP → <b>{p24_100}</b>")
    htm.append(f"  • Temiz dönüş (-1R öncesi): TP %50 → <b>{pc_50}</b> | Tam TP → <b>{pc_100}</b>")
    if src_ps.get("median_min_tp50") is not None:
        htm.append(f"  • Ortanca süre: TP %50 ≈ <b>{med50}</b> | Tam TP ≈ <b>{med100}</b>")

    return plain, htm


def _format_post_tp_block(
    stats_lookup: dict[str, Any],
    direction: str,
    tp_price: Optional[float],
    has_fixed_tp: bool,
) -> tuple[list[str], list[str]]:
    """Build (plain_lines, html_lines) for post-TP +50p continuation probabilities."""
    if not has_fixed_tp:
        return [], []
    strat = stats_lookup.get("strategy") or {}
    overall = stats_lookup.get("overall") or {}
    own_pt = strat.get("post_tp") or {}
    ov_pt = overall.get("post_tp") or {}
    use_own = bool(stats_lookup.get("use_own_post_tp"))

    src_pt = own_pt if use_own else ov_pt
    tev = int(src_pt.get("tp_eval") or 0)
    pts = float(src_pt.get("cont_pts") or 50.0)
    pts_lbl = f"{pts:g}p"
    ds = (direction or "BUY").upper()
    dir_tr = "yukarı" if ds == "BUY" else "aşağı"
    d_sign = 1 if ds == "BUY" else -1
    cont_target = (tp_price + d_sign * pts) if (tp_price and tp_price > 0) else None
    target_txt = f" (hedef {_fmt_price(cont_target)})" if cont_target else ""

    if tev <= 0:
        return (
            [f"🚀 TP Olursa +{pts_lbl} Daha {dir_tr.capitalize()} Devam: henüz yeterli TP örneği yok."],
            [f"🚀 <i>TP sonrası +{pts_lbl} devam: henüz yeterli TP örneği yok.</i>"],
        )

    if use_own:
        hdr = f"TP Olursa +{pts_lbl} Daha {dir_tr.capitalize()} Devam{target_txt} (bu strateji, n={tev} TP):"
    else:
        own_tev = int(own_pt.get("tp_eval") or 0)
        hdr = f"TP Olursa +{pts_lbl} Daha {dir_tr.capitalize()} Devam{target_txt} (bot NAS100 tabanı n={tev} TP; bu kuralda n={own_tev}):"

    p4 = _fmt_pct(src_pt.get("cont50_4h_pct"))
    p24 = _fmt_pct(src_pt.get("cont50_24h_pct"))
    pc = _fmt_pct(src_pt.get("clean_cont50_24h_pct"))
    med = _fmt_duration(src_pt.get("median_min_cont50"))

    plain = [
        f"🚀 {hdr}",
        f"  • 4 saatte: {p4} | 24 saatte: {p24} | Temiz (-{pts_lbl} geri çekilmeden): {pc}",
    ]
    htm = [
        f"🚀 <b>{_esc(hdr)}</b>",
        f"  • 4 saatte: <b>{p4}</b> | 24 saatte: <b>{p24}</b> | Temiz (-{pts_lbl} çekilmeden): <b>{pc}</b>",
    ]
    if src_pt.get("median_min_cont50") is not None:
        plain.append(f"  • Ortanca +{pts_lbl} devam süresi: ≈ {med}")
        htm.append(f"  • Ortanca +{pts_lbl} devam süresi: ≈ <b>{med}</b>")
    return plain, htm


def format_open_alert(
    pos: dict[str, Any],
    strategy: dict[str, str],
    stats_lookup: dict[str, Any],
    vix_ctx: dict[str, Any],
    session_ctx: dict[str, Any],
    panel_url: str = "",
) -> NotificationPayload:
    """Format Feature A + D instant trade-open notification."""
    direction = str(pos.get("direction") or "BUY").upper()
    emoji = "🟢" if direction == "BUY" else "🔴"
    sym = str(pos.get("symbol") or "NAS100")
    code = strategy.get("code") or "BOT"
    label = strategy.get("label") or code
    entry = float(pos.get("entry") or 0.0)
    sl = float(pos.get("sl") or 0.0)
    tp = float(pos.get("tp") or 0.0)
    lot = float(pos.get("lot") or 0.0)
    ticket = pos.get("ticket")

    sl_dist = abs(entry - sl) if (entry > 0 and sl > 0) else None
    tp_dist = abs(tp - entry) if (entry > 0 and tp > 0) else None
    rr = (tp_dist / sl_dist) if (tp_dist and sl_dist and sl_dist > 0) else None
    tp50 = (entry + 0.5 * (tp - entry)) if (entry > 0 and tp > 0) else None
    has_fixed_tp = bool(tp_dist and tp_dist > 0)

    strat = stats_lookup.get("strategy") or {}
    catalog = strat.get("catalog") if isinstance(strat, dict) else None
    live_n = int(strat.get("n") or 0)
    live_wr = _fmt_pct(strat.get("wr_pct"))
    tp_n = int(strat.get("tp_n") or 0)
    sl_n = int(strat.get("sl_n") or 0)
    form_line = _format_form_line(strat)

    title = f"{emoji} {sym} {direction} AÇILDI — {code}"

    # Plain (ntfy)
    p: list[str] = [
        f"Strateji: {label}",
        f"Giriş: {_fmt_price(entry)} · Lot: {lot:g} · Ticket #{ticket}",
    ]
    sl_txt = f"{_fmt_price(sl)} (-{_fmt_pts(sl_dist)})" if sl_dist else "Yok / acil SL"
    if has_fixed_tp:
        rr_txt = f" ({rr:.2f}R)" if rr else ""
        p.append(f"SL: {sl_txt}")
        p.append(f"TP: {_fmt_price(tp)} (+{_fmt_pts(tp_dist)}{rr_txt}) · TP %50: {_fmt_price(tp50)}")
    else:
        p.append(f"SL: {sl_txt} · TP: Zaman / kural çıkışı")

    p.append("")
    if live_n > 0:
        p.append(f"🏆 Canlı Başarı: {live_wr} (n={live_n} · {tp_n} TP / {sl_n} SL)")
    if catalog:
        p.append(f"📚 Katalog Kanıtı: {catalog.get('isabet')} (n={catalog.get('n')}) · {catalog.get('ort')} · Sınıf {catalog.get('sinif')}")
    if live_n == 0 and not catalog:
        p.append("🏆 Canlı Başarı: ilk işlem (geçmiş kayıt yok)")
    if form_line:
        p.append(f"📈 Form: {form_line}")

    ps_plain, ps_html = _format_post_sl_block(stats_lookup, has_fixed_tp, catalog)
    pt_plain, pt_html = _format_post_tp_block(stats_lookup, direction, tp if has_fixed_tp else None, has_fixed_tp)
    p.append("")
    p.extend(ps_plain)
    if pt_plain:
        p.append("")
        p.extend(pt_plain)

    p.append("")
    p.append(f"🧭 Bağlam: {vix_ctx.get('label', 'VIX yok')}")
    p.append(f"{session_ctx.get('emoji', '⏱️')} Seans: {session_ctx.get('session_name')} · {session_ctx.get('label')} ({session_ctx.get('ny_time')})")

    # HTML (Telegram)
    h: list[str] = [
        f"{emoji} <b>{_esc(sym)} {_esc(direction)} AÇILDI — {_esc(code)}</b>",
        f"<i>{_esc(label)}</i>",
        "",
        f"• <b>Giriş:</b> <code>{_fmt_price(entry)}</code> · <b>Lot:</b> {lot:g} · <code>#{ticket}</code>",
        f"• <b>SL:</b> <code>{_esc(sl_txt)}</code>",
    ]
    if has_fixed_tp:
        rr_txt = f" ({rr:.2f}R)" if rr else ""
        h.append(f"• <b>TP:</b> <code>{_fmt_price(tp)}</code> (+{_fmt_pts(tp_dist)}{rr_txt}) · <b>TP %50:</b> <code>{_fmt_price(tp50)}</code>")
    else:
        h.append("• <b>TP:</b> Zaman / kural çıkışı")

    h.append("")
    if live_n > 0:
        h.append(f"🏆 <b>Canlı Başarı:</b> {live_wr} (n={live_n} · {tp_n} TP / {sl_n} SL)")
    if catalog:
        h.append(f"📚 <b>Katalog:</b> {_esc(catalog.get('isabet'))} (n={catalog.get('n')}) · {_esc(catalog.get('ort'))} · Sınıf {_esc(catalog.get('sinif'))}")
    if live_n == 0 and not catalog:
        h.append("🏆 <b>Canlı Başarı:</b> ilk işlem")
    if form_line:
        h.append(f"📈 <b>Form:</b> {_esc(form_line)}")

    h.append("")
    h.extend(ps_html)
    if pt_html:
        h.append("")
        h.extend(pt_html)
    h.append("")
    h.append(f"🧭 <b>Bağlam:</b> {_esc(vix_ctx.get('label', 'VIX yok'))}")
    h.append(f"{session_ctx.get('emoji', '⏱️')} <b>Seans:</b> {_esc(session_ctx.get('session_name'))} · {_esc(session_ctx.get('label'))} ({_esc(session_ctx.get('ny_time'))})")

    tags = ("chart_with_upwards_trend", "green_circle") if direction == "BUY" else ("chart_with_downwards_trend", "red_circle")
    return NotificationPayload(
        title=title,
        text_plain="\n".join(p),
        text_html="\n".join(h),
        priority=4,
        tags=tags,
        click_url=panel_url,
        event_kind="open",
    )


def format_close_alert(
    trade: dict[str, Any],
    strategy: dict[str, str],
    stats_lookup: dict[str, Any],
    sl_watch: Optional[dict[str, Any]] = None,
    panel_url: str = "",
) -> NotificationPayload:
    """Format Feature B instant trade-close notification (with post-SL recovery plan when SL'd)."""
    reason = str(trade.get("close_reason") or "other").lower()
    direction = str(trade.get("direction") or "BUY").upper()
    sym = str(trade.get("symbol") or "NAS100")
    code = strategy.get("code") or "BOT"
    entry = float(trade.get("entry") or 0.0)
    close_p = float(trade.get("close_price") or 0.0)
    net_usd = float(trade.get("net_usd") or 0.0)
    d_sign = 1 if direction == "BUY" else -1
    pts = (close_p - entry) * d_sign if (entry > 0 and close_p > 0) else None
    hold_min = trade.get("hold_min")
    ticket = trade.get("ticket")

    if reason == "tp":
        icon, status_tr, prio, tags = "✅", "TP VURDU", 3, ("white_check_mark",)
    elif reason == "sl":
        icon, status_tr, prio, tags = "🛑", "SL OLDU", 4, ("octagonal_sign",)
    else:
        icon = "🟢" if net_usd > 0 else ("🔴" if net_usd < 0 else "⚪")
        status_tr, prio, tags = "KAPANDI", 3, ("bell",)

    title = f"{icon} {sym} {direction} {status_tr} — {code} ({_fmt_pts(pts, signed=True)})"

    p: list[str] = [
        f"Strateji: {strategy.get('label') or code} · Ticket #{ticket}",
        f"Giriş → Çıkış: {_fmt_price(entry)} → {_fmt_price(close_p)} ({_fmt_pts(pts, signed=True)})",
        f"Net Kâr/Zarar: {_fmt_usd(net_usd)} · Tutuş: {_fmt_duration(hold_min)}",
    ]
    h: list[str] = [
        f"{icon} <b>{_esc(sym)} {_esc(direction)} {_esc(status_tr)} — {_esc(code)}</b>",
        f"• <b>Giriş → Çıkış:</b> <code>{_fmt_price(entry)}</code> → <code>{_fmt_price(close_p)}</code> (<b>{_fmt_pts(pts, signed=True)}</b>)",
        f"• <b>Net:</b> <b>{_fmt_usd(net_usd)}</b> · <b>Tutuş:</b> {_fmt_duration(hold_min)} · <code>#{ticket}</code>",
    ]

    if reason == "sl" and sl_watch:
        strat = stats_lookup.get("strategy") or {}
        overall = stats_lookup.get("overall") or {}
        use_own = bool(stats_lookup.get("use_own_post_sl"))
        ps = (strat.get("post_sl") if use_own else overall.get("post_sl")) or {}
        ev = int(ps.get("sl_eval") or 0)
        scope_note = f"bu kural n={ev}" if use_own else f"genel NAS100 n={ev}"

        tp50 = float(sl_watch["tp50"])
        tp100 = float(sl_watch["tp100"])
        d_entry = abs(entry - close_p)
        d_tp50 = abs(tp50 - close_p)
        d_tp100 = abs(tp100 - close_p)

        p.append("")
        p.append(f"🔄 24 Saatlik SL Dönüş Takibi Başlatıldı ({scope_note}):")
        p.append(f"  • Giriş:  {_fmt_price(entry)} (+{_fmt_pts(d_entry)}) → 24s {_fmt_pct(ps.get('entry_24h_pct'))}")
        p.append(f"  • TP %50: {_fmt_price(tp50)} (+{_fmt_pts(d_tp50)}) → 4s {_fmt_pct(ps.get('tp50_4h_pct'))} | 24s {_fmt_pct(ps.get('tp50_24h_pct'))} (temiz {_fmt_pct(ps.get('clean_tp50_24h_pct'))})")
        p.append(f"  • Tam TP: {_fmt_price(tp100)} (+{_fmt_pts(d_tp100)}) → 4s {_fmt_pct(ps.get('tp100_4h_pct'))} | 24s {_fmt_pct(ps.get('tp100_24h_pct'))} (temiz {_fmt_pct(ps.get('clean_tp100_24h_pct'))})")
        p.append("  → Fiyat bu seviyelere ulaşınca anlık bildirim gelecek.")

        h.append("")
        h.append(f"🔄 <b>24s SL Dönüş Takibi Başladı</b> ({_esc(scope_note)}):")
        h.append(f"  • Giriş: <code>{_fmt_price(entry)}</code> (+{_fmt_pts(d_entry)}) → 24s <b>{_fmt_pct(ps.get('entry_24h_pct'))}</b>")
        h.append(f"  • TP %50: <code>{_fmt_price(tp50)}</code> (+{_fmt_pts(d_tp50)}) → 4s <b>{_fmt_pct(ps.get('tp50_4h_pct'))}</b> | 24s <b>{_fmt_pct(ps.get('tp50_24h_pct'))}</b> (temiz {_fmt_pct(ps.get('clean_tp50_24h_pct'))})")
        h.append(f"  • Tam TP: <code>{_fmt_price(tp100)}</code> (+{_fmt_pts(d_tp100)}) → 4s <b>{_fmt_pct(ps.get('tp100_4h_pct'))}</b> | 24s <b>{_fmt_pct(ps.get('tp100_24h_pct'))}</b> (temiz {_fmt_pct(ps.get('clean_tp100_24h_pct'))})")

    elif reason == "tp" and close_p > 0:
        pt_plain, pt_html = _format_post_tp_block(stats_lookup, direction, close_p, has_fixed_tp=True)
        if pt_plain:
            p.append("")
            p.extend(pt_plain)
            h.append("")
            h.extend(pt_html)

    return NotificationPayload(
        title=title,
        text_plain="\n".join(p),
        text_html="\n".join(h),
        priority=prio,
        tags=tags,
        click_url=panel_url,
        event_kind=f"close_{reason}",
    )


def format_sl_recovery_alert(
    watch: dict[str, Any],
    milestone: str,
    current_price: float,
    elapsed_min: float,
    panel_url: str = "",
) -> NotificationPayload:
    """Format Feature C real-time alert when an SL'd trade recovers to 50% TP or 100% TP."""
    code = watch.get("strategy_code") or "BOT"
    direction = str(watch.get("direction") or "BUY").upper()
    sym = str(watch.get("symbol") or "NAS100")
    ticket = watch.get("ticket")
    broke_2r = bool(watch.get("broke_2r"))
    clean_tag = "Temiz dönüş (-1R görmeden) ✅" if not broke_2r else "Önce -1R ötesine savruldu ⚠️"
    max_adv = float(watch.get("max_adverse_pts") or 0.0)

    if milestone == "tp50":
        icon = "🔄"
        m_label = "TP %50 SEVİYESİNE DÖNDÜ"
        target_p = float(watch["tp50"])
        rem_tp = abs(float(watch["tp100"]) - current_price)
        extra_p = f"Tam TP ({_fmt_price(watch['tp100'])}) kalan mesafe: {_fmt_pts(rem_tp)}"
        tags = ("arrows_counterclockwise",)
    else:
        icon = "🎯"
        m_label = "ESKİ TAM TP SEVİYESİNE DÖNDÜ"
        target_p = float(watch["tp100"])
        extra_p = "SL olmasaydı işlem tam TP ile kapanacaktı."
        tags = ("dart",)

    title = f"{icon} SL SONRASI DÖNÜŞ ({code} {direction}) — {m_label}"
    p = [
        f"{sym} {direction} · {watch.get('strategy_label') or code} (#{ticket})",
        f"SL Fiyatı: {_fmt_price(watch.get('sl_close_price'))} → Şu An: {_fmt_price(current_price)} (Hedef: {_fmt_price(target_p)})",
        f"Süre: SL'den {_fmt_duration(elapsed_min)} sonra · {clean_tag}",
        f"SL sonrası maks ters gidiş: -{_fmt_pts(max_adv)}",
        extra_p,
    ]
    h = [
        f"{icon} <b>SL SONRASI DÖNÜŞ — {_esc(m_label)}</b>",
        f"• <b>{_esc(sym)} {_esc(direction)}</b> · {_esc(watch.get('strategy_label') or code)} (<code>#{ticket}</code>)",
        f"• <b>SL → Şimdi:</b> <code>{_fmt_price(watch.get('sl_close_price'))}</code> → <code>{_fmt_price(current_price)}</code>",
        f"• <b>Süre:</b> {_fmt_duration(elapsed_min)} · <b>{_esc(clean_tag)}</b>",
        f"• <b>SL sonrası maks ters sapma:</b> -{_fmt_pts(max_adv)}",
        f"• {_esc(extra_p)}",
    ]
    return NotificationPayload(
        title=title,
        text_plain="\n".join(p),
        text_html="\n".join(h),
        priority=4,
        tags=tags,
        click_url=panel_url,
        event_kind=f"sl_recovery_{milestone}",
    )


def format_daily_summary(
    ny_date: str,
    ledger: dict[str, Any],
    vix_ctx: dict[str, Any],
    panel_url: str = "",
) -> NotificationPayload:
    """Format Feature C end-of-NY-session daily Nasdaq summary."""
    opened = int(ledger.get("opened") or 0)
    closed_list: list[dict[str, Any]] = list(ledger.get("closed") or [])
    tp_n = sum(1 for c in closed_list if c.get("reason") == "tp")
    sl_n = sum(1 for c in closed_list if c.get("reason") == "sl")
    other_n = len(closed_list) - tp_n - sl_n
    net_usd = sum(float(c.get("net_usd") or 0.0) for c in closed_list)
    net_pts = sum(float(c.get("pts") or 0.0) for c in closed_list)
    rec_50 = int(ledger.get("sl_rec_tp50") or 0)
    rec_100 = int(ledger.get("sl_rec_tp100") or 0)
    rec_clean = int(ledger.get("sl_rec_clean") or 0)

    by_strat: dict[str, list[float]] = {}
    for c in closed_list:
        k = f"{c.get('code', '?')}:{c.get('direction', '?')}"
        by_strat.setdefault(k, []).append(float(c.get("net_usd") or 0.0))

    title = f"📋 Günlük NAS100 Özeti ({ny_date}) · {_fmt_usd(net_usd)}"
    p = [
        f"Tarih: {ny_date} (NY Kapanış Özeti)",
        f"Açılan: {opened} · Kapanan: {len(closed_list)} ({tp_n} TP / {sl_n} SL / {other_n} Diğer)",
        f"Toplam Net: {_fmt_usd(net_usd)} ({_fmt_pts(net_pts, signed=True)})",
    ]
    h = [
        f"📋 <b>Günlük NAS100 Özeti — {_esc(ny_date)}</b>",
        f"• <b>İşlem:</b> {opened} açıldı · {len(closed_list)} kapandı (<b>{tp_n} TP</b> / <b>{sl_n} SL</b> / {other_n} diğer)",
        f"• <b>Net:</b> <b>{_fmt_usd(net_usd)}</b> ({_fmt_pts(net_pts, signed=True)})",
    ]
    if sl_n > 0 or rec_50 > 0 or rec_100 > 0:
        p.append(f"SL Dönüşleri: TP %50'ye dönen {rec_50} · Tam TP'ye dönen {rec_100} (temiz: {rec_clean})")
        h.append(f"• <b>SL Dönüşleri:</b> TP %50 → <b>{rec_50}</b> · Tam TP → <b>{rec_100}</b> (temiz: {rec_clean})")
    if by_strat:
        p.append("")
        p.append("Strateji Kırılımı:")
        h.append("")
        h.append("<b>Strateji Kırılımı:</b>")
        for k, vals in sorted(by_strat.items(), key=lambda kv: -len(kv[1])):
            w = sum(1 for v in vals if v > 0)
            tot = sum(vals)
            p.append(f"  • {k}: n={len(vals)} ({w}W/{len(vals)-w}L) {_fmt_usd(tot)}")
            h.append(f"  • {_esc(k)}: n={len(vals)} ({w}W/{len(vals)-w}L) <b>{_fmt_usd(tot)}</b>")

    p.append("")
    p.append(f"🧭 Kapanış Bağlamı: {vix_ctx.get('label', 'VIX yok')}")
    h.append("")
    h.append(f"🧭 <b>Kapanış:</b> {_esc(vix_ctx.get('label', 'VIX yok'))}")

    return NotificationPayload(
        title=title,
        text_plain="\n".join(p),
        text_html="\n".join(h),
        priority=3,
        tags=("bar_chart",),
        click_url=panel_url,
        event_kind="daily_summary",
    )


def format_test_alert(
    stats_cache: dict[str, Any],
    vix_ctx: dict[str, Any],
    session_ctx: dict[str, Any],
    active_channels: list[str],
    open_nas_count: int = 0,
    panel_url: str = "",
) -> NotificationPayload:
    """Format a live verification alert showing real computed Nasdaq stats."""
    ov = stats_cache.get("overall") or {}
    ps = ov.get("post_sl") or {}
    pt = ov.get("post_tp") or {}
    total = int(stats_cache.get("total_trades") or 0)
    ev = int(ps.get("sl_eval") or 0)
    tev = int(pt.get("tp_eval") or 0)
    excl = stats_cache.get("excluded_strategies") or []
    excl_txt = ", ".join(excl) if excl else "yok"
    date_span = f"{stats_cache.get('date_from') or '?'} → {stats_cache.get('date_to') or '?'}"
    ch_txt = ", ".join(active_channels) if active_channels else "yok"

    # Top 4 live bot strategies by sample count
    strats = stats_cache.get("strategies") or {}
    top = sorted(
        [(k, v) for k, v in strats.items() if int(v.get("n") or 0) >= 5],
        key=lambda kv: -int(kv[1].get("n") or 0),
    )[:4]

    title = "✅ ForexSAI NAS100 Canlı Bot Bildirici — TEST"
    p = [
        "Yalnız MT5 canlı bot NAS100 işlemleri izlenir (salt-okuma, 2 sn tarama).",
        f"Hariç tutulanlar: {excl_txt}",
        f"Aktif Kanallar: {ch_txt} · Şu an açık NAS100: {open_nas_count}",
        f"Bot Havuzu: {total} işlem ({date_span}) · {ev} SL / {tev} TP analizli",
        "",
        f"📊 SL Sonrası Dönüş (Canlı Bot NAS100, n={ev} SL):",
        f"  • 4 saatte:  TP %50 → {_fmt_pct(ps.get('tp50_4h_pct'))} | Tam TP → {_fmt_pct(ps.get('tp100_4h_pct'))}",
        f"  • 24 saatte: Giriş → {_fmt_pct(ps.get('entry_24h_pct'))} | TP %50 → {_fmt_pct(ps.get('tp50_24h_pct'))} | Tam TP → {_fmt_pct(ps.get('tp100_24h_pct'))}",
        f"  • Temiz dönüş (-1R görmeden): TP %50 → {_fmt_pct(ps.get('clean_tp50_24h_pct'))} | Tam TP → {_fmt_pct(ps.get('clean_tp100_24h_pct'))}",
        "",
        f"🚀 TP Sonrası +50p Daha Devam (Aynı Yönde, n={tev} TP):",
        f"  • 4 saatte: {_fmt_pct(pt.get('cont50_4h_pct'))} | 24 saatte: {_fmt_pct(pt.get('cont50_24h_pct'))} | Temiz (-50p çekilmeden): {_fmt_pct(pt.get('clean_cont50_24h_pct'))}",
    ]
    h = [
        "✅ <b>ForexSAI NAS100 Canlı Bot Bildirici — TEST</b>",
        "• <b>Kapsam:</b> Yalnız MT5 canlı bot NAS100 işlemleri (salt-okuma, 2 sn)",
        f"• <b>Hariç:</b> {_esc(excl_txt)}",
        f"• <b>Kanallar:</b> {_esc(ch_txt)} · <b>Açık NAS100:</b> {open_nas_count}",
        f"• <b>Bot Havuzu:</b> {total} işlem ({_esc(date_span)}) · {ev} SL / {tev} TP analizli",
        "",
        f"📊 <b>SL Sonrası Dönüş (n={ev} SL):</b>",
        f"  • 4s: TP %50 → <b>{_fmt_pct(ps.get('tp50_4h_pct'))}</b> | Tam TP → <b>{_fmt_pct(ps.get('tp100_4h_pct'))}</b>",
        f"  • 24s: Giriş → <b>{_fmt_pct(ps.get('entry_24h_pct'))}</b> | TP %50 → <b>{_fmt_pct(ps.get('tp50_24h_pct'))}</b> | Tam TP → <b>{_fmt_pct(ps.get('tp100_24h_pct'))}</b>",
        f"  • Temiz (-1R öncesi): TP %50 → <b>{_fmt_pct(ps.get('clean_tp50_24h_pct'))}</b> | Tam TP → <b>{_fmt_pct(ps.get('clean_tp100_24h_pct'))}</b>",
        "",
        f"🚀 <b>TP Sonrası +50p Daha Devam (n={tev} TP):</b>",
        f"  • 4s: <b>{_fmt_pct(pt.get('cont50_4h_pct'))}</b> | 24s: <b>{_fmt_pct(pt.get('cont50_24h_pct'))}</b> | Temiz (-50p çekilmeden): <b>{_fmt_pct(pt.get('clean_cont50_24h_pct'))}</b>",
    ]
    if top:
        p.append("")
        p.append("🏆 Başlıca Canlı Bot Stratejileri (WR · TP→+50p 4s/24s):")
        h.append("")
        h.append("🏆 <b>Başlıca Canlı Bot Stratejileri (WR · TP→+50p):</b>")
        for k, v in top:
            vpt = v.get("post_tp") or {}
            c4, c24 = _fmt_pct(vpt.get("cont50_4h_pct")), _fmt_pct(vpt.get("cont50_24h_pct"))
            p.append(f"  • {k}: {_fmt_pct(v.get('wr_pct'))} (n={v.get('n')}) · TP+50p: {c4}/{c24}")
            h.append(f"  • {_esc(k)}: <b>{_fmt_pct(v.get('wr_pct'))}</b> (n={v.get('n')}) · TP+50p: <b>{c4}/{c24}</b>")

    p.append("")
    p.append(f"🧭 {vix_ctx.get('label', 'VIX yok')}")
    p.append(f"{session_ctx.get('emoji', '⏱️')} {session_ctx.get('session_name')} · {session_ctx.get('label')} ({session_ctx.get('ny_time')})")

    h.append("")
    h.append(f"🧭 {_esc(vix_ctx.get('label', 'VIX yok'))}")
    h.append(f"{session_ctx.get('emoji', '⏱️')} {_esc(session_ctx.get('session_name'))} · {_esc(session_ctx.get('label'))} ({_esc(session_ctx.get('ny_time'))})")

    return NotificationPayload(
        title=title,
        text_plain="\n".join(p),
        text_html="\n".join(h),
        priority=4,
        tags=("white_check_mark", "bell"),
        click_url=panel_url,
        event_kind="test",
    )
