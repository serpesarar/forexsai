"""formatter.py — Clean, airy, bilingual (TR + EN) notification templates for Telegram & ntfy.

Typography principles:
  - Minimal bold: ONLY the single top title line uses <b> in Telegram HTML.
  - Zero bold/code walls inside body paragraphs — regular weight everywhere for calm readability.
  - Distinct <blockquote> sections in Telegram HTML cleanly separate 🇹🇷 Türkçe and 🇬🇧 English.
  - Short, scannable lines (max 2-3 metrics per line) with plain-language wording.
"""
from __future__ import annotations

import html
from typing import Any, Optional

from channels import NotificationPayload


def _fmt_price(v: Optional[float]) -> str:
    if v is None or v <= 0:
        return "—"
    return f"{v:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".")


def _fmt_price_en(v: Optional[float]) -> str:
    if v is None or v <= 0:
        return "—"
    return f"{v:,.1f}"


def _fmt_pts(v: Optional[float], signed: bool = False) -> str:
    if v is None:
        return "—"
    fmt = f"{v:+.1f}" if signed else f"{abs(v):.1f}"
    return f"{fmt.rstrip('0').rstrip('.')}p"


def _fmt_pct_tr(v: Optional[float]) -> str:
    if v is None:
        return "—"
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    return f"%{s.replace('.', ',')}"


def _fmt_pct_en(v: Optional[float]) -> str:
    if v is None:
        return "—"
    s = f"{v:.1f}".rstrip("0").rstrip(".")
    return f"{s}%"


def _fmt_usd(v: Optional[float]) -> str:
    if v is None:
        return "—"
    sign = "+" if v > 0 else ("-" if v < 0 else "")
    return f"{sign}${abs(v):,.0f}"


def _fmt_dur_tr(minutes: Optional[float]) -> str:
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


def _fmt_dur_en(minutes: Optional[float]) -> str:
    if minutes is None or minutes < 0:
        return "—"
    m = int(round(minutes))
    if m < 60:
        return f"{m}m"
    h, rem = divmod(m, 60)
    if h < 24:
        return f"{h}h {rem}m" if rem else f"{h}h"
    d, hr = divmod(h, 24)
    return f"{d}d {hr}h" if hr else f"{d}d"


def _esc(s: Any) -> str:
    return html.escape(str(s), quote=False)


def _quote_block(lines: list[str]) -> str:
    """Wrap regular-weight escaped lines in Telegram's sleek left-accent blockquote."""
    return "<blockquote>" + "\n".join(_esc(ln) for ln in lines) + "</blockquote>"


def _ctx_footer(vix_ctx: dict[str, Any], session_ctx: dict[str, Any]) -> str:
    vix_txt = vix_ctx.get("short_bilingual") or vix_ctx.get("label") or "VIX N/A"
    s_tr = session_ctx.get("session_name") or ""
    s_en = session_ctx.get("session_name_en") or s_tr
    sess_lbl = s_tr if s_tr == s_en else f"{s_tr} / {s_en}"
    ny_t = session_ctx.get("ny_time") or ""
    return f"{vix_txt} · {sess_lbl} ({ny_t})"


def _form_text(strat: Optional[dict[str, Any]]) -> tuple[str, str]:
    if not strat:
        return "", ""
    rf = strat.get("recent_form") or {}
    n = int(rf.get("n") or 0)
    if n <= 0:
        return "", ""
    w = int(rf.get("wins") or 0)
    l = int(rf.get("losses") or 0)
    streak = rf.get("streak") or ""
    st_tr = f" · seri {streak}" if streak else ""
    st_en = f" · streak {streak}" if streak else ""
    return f"son {n}: {w}W {l}L{st_tr}", f"last {n}: {w}W {l}L{st_en}"


def _build_bilingual_message(
    title: str,
    subtitle: str,
    header_lines: list[str],
    tr_lines: list[str],
    en_lines: list[str],
    footer: str = "",
) -> tuple[str, str]:
    """Assemble both light-weight Telegram HTML (single <b> title + blockquotes) and ntfy plain text."""
    # Plain text (ntfy)
    p: list[str] = []
    if subtitle:
        p.append(subtitle)
    if header_lines:
        if p:
            p.append("")
        p.extend(header_lines)
    if tr_lines:
        p.append("")
        p.append("──────────")
        p.extend(tr_lines)
    if en_lines:
        p.append("")
        p.append("──────────")
        p.extend(en_lines)
    if footer:
        p.append("")
        p.append(footer)

    # Telegram HTML (calm, light typography: ONLY 1 <b> tag on the title!)
    h: list[str] = [f"<b>{_esc(title)}</b>"]
    if subtitle:
        h.append(f"<i>{_esc(subtitle)}</i>")
    if header_lines:
        h.append("")
        h.extend(_esc(ln) for ln in header_lines)
    if tr_lines:
        h.append("")
        h.append(_quote_block(tr_lines))
    if en_lines:
        h.append("")
        h.append(_quote_block(en_lines))
    if footer:
        h.append("")
        h.append(f"<i>{_esc(footer)}</i>")

    return "\n".join(p), "\n".join(h)


def format_open_alert(
    pos: dict[str, Any],
    strategy: dict[str, str],
    stats_lookup: dict[str, Any],
    vix_ctx: dict[str, Any],
    session_ctx: dict[str, Any],
    panel_url: str = "",
) -> NotificationPayload:
    """Unified single-card bilingual (TR + EN) Trade Open alert."""
    direction = str(pos.get("direction") or "BUY").upper()
    emoji = "🟢" if direction == "BUY" else "🔴"
    sym = str(pos.get("symbol") or "NAS100")
    code = strategy.get("code") or "BOT"
    lbl_tr = strategy.get("label") or code
    lbl_en = strategy.get("label_en") or code
    entry = float(pos.get("entry") or 0.0)
    sl = float(pos.get("sl") or 0.0)
    tp = float(pos.get("tp") or 0.0)
    lot = float(pos.get("lot") or 0.0)
    ticket = pos.get("ticket")

    d_sign = 1 if direction == "BUY" else -1
    sl_dist = abs(entry - sl) if (entry > 0 and sl > 0) else None
    tp_dist = abs(tp - entry) if (entry > 0 and tp > 0) else None
    rr = (tp_dist / sl_dist) if (tp_dist and sl_dist and sl_dist > 0) else None
    tp50 = (entry + 0.5 * (tp - entry)) if (entry > 0 and tp > 0) else None
    has_fixed_tp = bool(tp_dist and tp_dist > 0)
    cont_target = (tp + d_sign * 50.0) if has_fixed_tp else None

    strat = stats_lookup.get("strategy") or {}
    overall = stats_lookup.get("overall") or {}
    catalog = strat.get("catalog") if isinstance(strat, dict) else None
    live_n = int(strat.get("n") or 0)
    tp_n = int(strat.get("tp_n") or 0)
    sl_n = int(strat.get("sl_n") or 0)
    form_tr, form_en = _form_text(strat)

    title = f"{emoji} {sym} {direction} · {code}"
    subtitle = f"{lbl_tr} / {lbl_en} · Lot {lot:g} · #{ticket}"

    # Shared compact price levels block
    sl_line = f"{_fmt_price(sl)} (-{_fmt_pts(sl_dist)})" if sl_dist else "Acil SL / Emergency"
    header_lines = [
        f"Entry / Giriş:  {_fmt_price(entry)}",
        f"SL:  {sl_line}",
    ]
    if has_fixed_tp:
        rr_txt = f" · {rr:.2f}R" if rr else ""
        header_lines.append(f"TP:  {_fmt_price(tp)} (+{_fmt_pts(tp_dist)}{rr_txt})")
        header_lines.append(f"TP 50%:  {_fmt_price(tp50)}   ·   TP +50p:  {_fmt_price(cont_target)}")
    else:
        header_lines.append("TP:  Zaman çıkışı / Time exit")

    # ── 🇹🇷 Türkçe section ──
    tr: list[str] = ["🇹🇷 Türkçe Özet"]
    if live_n > 0:
        f_part = f" · {form_tr}" if form_tr else ""
        tr.append(f"Başarı Oranı: {_fmt_pct_tr(strat.get('wr_pct'))} ({tp_n} TP / {sl_n} SL{f_part})")
    elif catalog:
        tr.append(f"Katalog Başarısı: {catalog.get('isabet')} (n={catalog.get('n')} · {catalog.get('ort')})")
    else:
        tr.append("Başarı Oranı: İlk canlı işlem")

    if has_fixed_tp:
        use_sl = bool(stats_lookup.get("use_own_post_sl"))
        ps = (strat.get("post_sl") if use_sl else overall.get("post_sl")) or {}
        sl_ev = int(ps.get("sl_eval") or 0)
        sl_tag = f"n={sl_ev}" if use_sl else f"genel bot n={sl_ev}"
        tr.append("")
        if sl_ev > 0:
            tr.append(f"SL Olursa Geri Dönüş ({sl_tag}):")
            tr.append(f"  TP %50 → 4s {_fmt_pct_tr(ps.get('tp50_4h_pct'))} · 24s {_fmt_pct_tr(ps.get('tp50_24h_pct'))} · Temiz {_fmt_pct_tr(ps.get('clean_tp50_24h_pct'))}")
            tr.append(f"  Tam TP → 4s {_fmt_pct_tr(ps.get('tp100_4h_pct'))} · 24s {_fmt_pct_tr(ps.get('tp100_24h_pct'))} · Temiz {_fmt_pct_tr(ps.get('clean_tp100_24h_pct'))}")
        else:
            tr.append("SL Olursa Geri Dönüş: henüz yeterli veri yok")

        use_tp = bool(stats_lookup.get("use_own_post_tp"))
        pt = (strat.get("post_tp") if use_tp else overall.get("post_tp")) or {}
        tp_ev = int(pt.get("tp_eval") or 0)
        tp_tag = f"n={tp_ev}" if use_tp else f"genel bot n={tp_ev}"
        dir_tr = "Yukarı" if direction == "BUY" else "Aşağı"
        tr.append("")
        if tp_ev > 0:
            med_tr = f" · ort. {_fmt_dur_tr(pt.get('median_min_cont50'))}" if pt.get("median_min_cont50") is not None else ""
            tr.append(f"TP Olursa +50p {dir_tr} Devam ({tp_tag}):")
            tr.append(f"  4s {_fmt_pct_tr(pt.get('cont50_4h_pct'))} · 24s {_fmt_pct_tr(pt.get('cont50_24h_pct'))} · Temiz {_fmt_pct_tr(pt.get('clean_cont50_24h_pct'))}{med_tr}")
        else:
            tr.append(f"TP Olursa +50p {dir_tr} Devam: henüz yeterli veri yok")
    else:
        if catalog and catalog.get("dusus"):
            tr.append(f"Çıkış: {catalog.get('tp') or 'Zaman çıkışı'}")
            tr.append(f"Geçmiş MAE: {catalog['dusus'][:140]}")
        else:
            tr.append("Çıkış: Sabit TP yok (zaman/kural çıkışı)")

    # ── 🇬🇧 English section ──
    en: list[str] = ["🇬🇧 English Summary"]
    if live_n > 0:
        f_part = f" · {form_en}" if form_en else ""
        en.append(f"Win Rate: {_fmt_pct_en(strat.get('wr_pct'))} ({tp_n} TP / {sl_n} SL{f_part})")
    elif catalog:
        en.append(f"Catalog Rate: {catalog.get('isabet')} (n={catalog.get('n')})")
    else:
        en.append("Win Rate: First live trade")

    if has_fixed_tp:
        use_sl = bool(stats_lookup.get("use_own_post_sl"))
        ps = (strat.get("post_sl") if use_sl else overall.get("post_sl")) or {}
        sl_ev = int(ps.get("sl_eval") or 0)
        sl_tag = f"n={sl_ev}" if use_sl else f"bot baseline n={sl_ev}"
        en.append("")
        if sl_ev > 0:
            en.append(f"If SL Hits — Recovery ({sl_tag}):")
            en.append(f"  50% TP  → 4h {_fmt_pct_en(ps.get('tp50_4h_pct'))} · 24h {_fmt_pct_en(ps.get('tp50_24h_pct'))} · Clean {_fmt_pct_en(ps.get('clean_tp50_24h_pct'))}")
            en.append(f"  Full TP → 4h {_fmt_pct_en(ps.get('tp100_4h_pct'))} · 24h {_fmt_pct_en(ps.get('tp100_24h_pct'))} · Clean {_fmt_pct_en(ps.get('clean_tp100_24h_pct'))}")
        else:
            en.append("If SL Hits — Recovery: not enough samples yet")

        use_tp = bool(stats_lookup.get("use_own_post_tp"))
        pt = (strat.get("post_tp") if use_tp else overall.get("post_tp")) or {}
        tp_ev = int(pt.get("tp_eval") or 0)
        tp_tag = f"n={tp_ev}" if use_tp else f"bot baseline n={tp_ev}"
        dir_en = "Up" if direction == "BUY" else "Down"
        en.append("")
        if tp_ev > 0:
            med_en = f" · med. {_fmt_dur_en(pt.get('median_min_cont50'))}" if pt.get("median_min_cont50") is not None else ""
            en.append(f"If TP Hits — +50p {dir_en} Continuation ({tp_tag}):")
            en.append(f"  4h {_fmt_pct_en(pt.get('cont50_4h_pct'))} · 24h {_fmt_pct_en(pt.get('cont50_24h_pct'))} · Clean {_fmt_pct_en(pt.get('clean_cont50_24h_pct'))}{med_en}")
        else:
            en.append(f"If TP Hits — +50p {dir_en} Continuation: not enough samples yet")
    else:
        en.append("Exit: Time / rule-based exit (no fixed TP)")

    footer = _ctx_footer(vix_ctx, session_ctx)
    plain, htm = _build_bilingual_message(title, subtitle, header_lines, tr, en, footer)
    tags = ("chart_with_upwards_trend", "green_circle") if direction == "BUY" else ("chart_with_downwards_trend", "red_circle")
    return NotificationPayload(
        title=title,
        text_plain=plain,
        text_html=htm,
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
    """Clean bilingual Trade Close alert (with SL recovery plan or TP +50p target)."""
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
        icon, st_lbl, prio, tags = "✅", "TP", 3, ("white_check_mark",)
    elif reason == "sl":
        icon, st_lbl, prio, tags = "🛑", "SL", 4, ("octagonal_sign",)
    else:
        icon = "🟢" if net_usd > 0 else ("🔴" if net_usd < 0 else "⚪")
        st_lbl, prio, tags = "CLOSED", 3, ("bell",)

    title = f"{icon} {sym} {direction} {st_lbl} · {code} ({_fmt_pts(pts, signed=True)})"
    subtitle = f"Net {_fmt_usd(net_usd)} · {_fmt_dur_tr(hold_min)} / {_fmt_dur_en(hold_min)} · #{ticket}"
    header_lines = [
        f"Entry → Exit:  {_fmt_price(entry)} → {_fmt_price(close_p)}",
    ]

    strat = stats_lookup.get("strategy") or {}
    overall = stats_lookup.get("overall") or {}
    tr: list[str] = []
    en: list[str] = []

    if reason == "sl" and sl_watch:
        use_sl = bool(stats_lookup.get("use_own_post_sl"))
        ps = (strat.get("post_sl") if use_sl else overall.get("post_sl")) or {}
        tp50 = float(sl_watch["tp50"])
        tp100 = float(sl_watch["tp100"])
        tr = [
            "🇹🇷 24s SL Dönüş Takibi Başladı",
            f"  TP %50: {_fmt_price(tp50)} → 4s {_fmt_pct_tr(ps.get('tp50_4h_pct'))} · 24s {_fmt_pct_tr(ps.get('tp50_24h_pct'))} · Temiz {_fmt_pct_tr(ps.get('clean_tp50_24h_pct'))}",
            f"  Tam TP: {_fmt_price(tp100)} → 4s {_fmt_pct_tr(ps.get('tp100_4h_pct'))} · 24s {_fmt_pct_tr(ps.get('tp100_24h_pct'))} · Temiz {_fmt_pct_tr(ps.get('clean_tp100_24h_pct'))}",
            "Fiyat bu seviyelere gelince anlık uyarı düşer.",
        ]
        en = [
            "🇬🇧 24h Post-SL Recovery Watch Started",
            f"  50% TP:  {_fmt_price_en(tp50)} → 4h {_fmt_pct_en(ps.get('tp50_4h_pct'))} · 24h {_fmt_pct_en(ps.get('tp50_24h_pct'))} · Clean {_fmt_pct_en(ps.get('clean_tp50_24h_pct'))}",
            f"  Full TP: {_fmt_price_en(tp100)} → 4h {_fmt_pct_en(ps.get('tp100_4h_pct'))} · 24h {_fmt_pct_en(ps.get('tp100_24h_pct'))} · Clean {_fmt_pct_en(ps.get('clean_tp100_24h_pct'))}",
            "Instant alert will fire if price reaches these levels.",
        ]
    elif reason == "tp" and close_p > 0:
        use_tp = bool(stats_lookup.get("use_own_post_tp"))
        pt = (strat.get("post_tp") if use_tp else overall.get("post_tp")) or {}
        cont_target = close_p + d_sign * 50.0
        dir_tr = "yukarı" if direction == "BUY" else "aşağı"
        dir_en = "up" if direction == "BUY" else "down"
        tr = [
            f"🇹🇷 TP Sonrası +50p {dir_tr.capitalize()} Devam",
            f"  Hedef: {_fmt_price(cont_target)}",
            f"  4s {_fmt_pct_tr(pt.get('cont50_4h_pct'))} · 24s {_fmt_pct_tr(pt.get('cont50_24h_pct'))} · Temiz {_fmt_pct_tr(pt.get('clean_cont50_24h_pct'))}",
        ]
        en = [
            f"🇬🇧 Post-TP +50p {dir_en.capitalize()} Continuation",
            f"  Target: {_fmt_price_en(cont_target)}",
            f"  4h {_fmt_pct_en(pt.get('cont50_4h_pct'))} · 24h {_fmt_pct_en(pt.get('cont50_24h_pct'))} · Clean {_fmt_pct_en(pt.get('clean_cont50_24h_pct'))}",
        ]

    plain, htm = _build_bilingual_message(title, subtitle, header_lines, tr, en)
    return NotificationPayload(
        title=title,
        text_plain=plain,
        text_html=htm,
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
    """Clean bilingual real-time Post-SL recovery milestone alert."""
    code = watch.get("strategy_code") or "BOT"
    direction = str(watch.get("direction") or "BUY").upper()
    sym = str(watch.get("symbol") or "NAS100")
    ticket = watch.get("ticket")
    broke_2r = bool(watch.get("broke_2r"))
    max_adv = float(watch.get("max_adverse_pts") or 0.0)

    if milestone == "tp50":
        icon, m_lbl, tags = "🔄", "TP 50%", ("arrows_counterclockwise",)
        rem_tp = abs(float(watch["tp100"]) - current_price)
        extra_tr = f"Tam TP ({_fmt_price(watch['tp100'])}) kalan: {_fmt_pts(rem_tp)}"
        extra_en = f"Distance to Full TP ({_fmt_price_en(watch['tp100'])}): {_fmt_pts(rem_tp)}"
    else:
        icon, m_lbl, tags = "🎯", "FULL TP", ("dart",)
        extra_tr = "SL olmasaydı işlem tam TP ile kapanacaktı."
        extra_en = "Price reached the original Full TP level."

    clean_tr = "Temiz dönüş (-1R görmeden)" if not broke_2r else "Önce -1R ötesine savruldu"
    clean_en = "Clean recovery (before -1R)" if not broke_2r else "Swept past -1R first"

    title = f"{icon} SL Dönüşü / Recovery · {sym} {direction} ({m_lbl})"
    subtitle = f"{code} · #{ticket}"
    header_lines = [
        f"SL → Now:  {_fmt_price(watch.get('sl_close_price'))} → {_fmt_price(current_price)}",
    ]
    tr = [
        f"🇹🇷 Türkçe ({_fmt_dur_tr(elapsed_min)} sonra)",
        f"  Durum: {clean_tr}",
        f"  SL sonrası maks ters sapma: -{_fmt_pts(max_adv)}",
        f"  {extra_tr}",
    ]
    en = [
        f"🇬🇧 English (after {_fmt_dur_en(elapsed_min)})",
        f"  Path: {clean_en}",
        f"  Max adverse move after SL: -{_fmt_pts(max_adv)}",
        f"  {extra_en}",
    ]
    plain, htm = _build_bilingual_message(title, subtitle, header_lines, tr, en)
    return NotificationPayload(
        title=title,
        text_plain=plain,
        text_html=htm,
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
    """Clean bilingual end-of-NY-session daily Nasdaq summary."""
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
        k = f"{c.get('code', '?')} {c.get('direction', '?')}"
        by_strat.setdefault(k, []).append(float(c.get("net_usd") or 0.0))

    title = f"📋 NAS100 Günlük Özet / Daily Summary · {ny_date}"
    subtitle = f"Net {_fmt_usd(net_usd)} ({_fmt_pts(net_pts, signed=True)})"

    strat_lines = [
        f"  {k}: {len(vals)} ({sum(1 for v in vals if v > 0)}W/{len(vals)-sum(1 for v in vals if v > 0)}L) · {_fmt_usd(sum(vals))}"
        for k, vals in sorted(by_strat.items(), key=lambda kv: -len(kv[1]))
    ]

    tr = [
        "🇹🇷 Türkçe Özet",
        f"  Açılan: {opened} · Kapanan: {len(closed_list)} ({tp_n} TP / {sl_n} SL / {other_n} diğer)",
        f"  SL Dönüşü: TP %50'ye dönen {rec_50} · Tam TP'ye dönen {rec_100} (temiz: {rec_clean})",
    ]
    if strat_lines:
        tr.append("")
        tr.extend(strat_lines)

    en = [
        "🇬🇧 English Summary",
        f"  Opened: {opened} · Closed: {len(closed_list)} ({tp_n} TP / {sl_n} SL / {other_n} other)",
        f"  SL Recoveries: 50% TP {rec_50} · Full TP {rec_100} (clean: {rec_clean})",
    ]

    footer = vix_ctx.get("short_bilingual") or vix_ctx.get("label") or ""
    plain, htm = _build_bilingual_message(title, subtitle, [], tr, en, footer)
    return NotificationPayload(
        title=title,
        text_plain=plain,
        text_html=htm,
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
    """Clean bilingual live verification card showing real bot-only Nasdaq metrics."""
    ov = stats_cache.get("overall") or {}
    ps = ov.get("post_sl") or {}
    pt = ov.get("post_tp") or {}
    total = int(stats_cache.get("total_trades") or 0)
    ev = int(ps.get("sl_eval") or 0)
    tev = int(pt.get("tp_eval") or 0)
    date_span = f"{stats_cache.get('date_from') or '?'} → {stats_cache.get('date_to') or '?'}"

    strats = stats_cache.get("strategies") or {}
    top = sorted(
        [(k, v) for k, v in strats.items() if int(v.get("n") or 0) >= 5],
        key=lambda kv: -int(kv[1].get("n") or 0),
    )[:4]

    title = "✅ ForexsAI · NAS100 Live Signals"
    subtitle = f"{total} bot trades ({date_span}) · Open NAS100: {open_nas_count}"

    tr = [
        "🇹🇷 Türkçe Özet",
        "Yalnız MT5 canlı bot NAS100 işlemleri izlenir (Decider hariç).",
        "",
        f"SL Sonrası Geri Dönüş (n={ev} SL):",
        f"  TP %50 → 4s {_fmt_pct_tr(ps.get('tp50_4h_pct'))} · 24s {_fmt_pct_tr(ps.get('tp50_24h_pct'))} · Temiz {_fmt_pct_tr(ps.get('clean_tp50_24h_pct'))}",
        f"  Tam TP → 4s {_fmt_pct_tr(ps.get('tp100_4h_pct'))} · 24s {_fmt_pct_tr(ps.get('tp100_24h_pct'))} · Temiz {_fmt_pct_tr(ps.get('clean_tp100_24h_pct'))}",
        "",
        f"TP Sonrası +50p Aynı Yönde Devam (n={tev} TP):",
        f"  4s {_fmt_pct_tr(pt.get('cont50_4h_pct'))} · 24s {_fmt_pct_tr(pt.get('cont50_24h_pct'))} · Temiz {_fmt_pct_tr(pt.get('clean_cont50_24h_pct'))} (ort. {_fmt_dur_tr(pt.get('median_min_cont50'))})",
    ]
    if top:
        tr.append("")
        tr.append("Başlıca Stratejiler (WR · TP+50p 4s/24s):")
        for k, v in top:
            vpt = v.get("post_tp") or {}
            tr.append(f"  {k}: {_fmt_pct_tr(v.get('wr_pct'))} (n={v.get('n')}) · +50p {_fmt_pct_tr(vpt.get('cont50_4h_pct'))}/{_fmt_pct_tr(vpt.get('cont50_24h_pct'))}")

    en = [
        "🇬🇧 English Summary",
        "Live MT5 bot NAS100 trades only (Decider & manual excluded).",
        "",
        f"Post-SL Recovery Odds (n={ev} SL):",
        f"  50% TP  → 4h {_fmt_pct_en(ps.get('tp50_4h_pct'))} · 24h {_fmt_pct_en(ps.get('tp50_24h_pct'))} · Clean {_fmt_pct_en(ps.get('clean_tp50_24h_pct'))}",
        f"  Full TP → 4h {_fmt_pct_en(ps.get('tp100_4h_pct'))} · 24h {_fmt_pct_en(ps.get('tp100_24h_pct'))} · Clean {_fmt_pct_en(ps.get('clean_tp100_24h_pct'))}",
        "",
        f"Post-TP +50p Continuation (n={tev} TP):",
        f"  4h {_fmt_pct_en(pt.get('cont50_4h_pct'))} · 24h {_fmt_pct_en(pt.get('cont50_24h_pct'))} · Clean {_fmt_pct_en(pt.get('clean_cont50_24h_pct'))} (med. {_fmt_dur_en(pt.get('median_min_cont50'))})",
    ]
    if top:
        en.append("")
        en.append("Top Bot Strategies (WR · TP+50p 4h/24h):")
        for k, v in top:
            vpt = v.get("post_tp") or {}
            en.append(f"  {k}: {_fmt_pct_en(v.get('wr_pct'))} (n={v.get('n')}) · +50p {_fmt_pct_en(vpt.get('cont50_4h_pct'))}/{_fmt_pct_en(vpt.get('cont50_24h_pct'))}")

    footer = _ctx_footer(vix_ctx, session_ctx) + " · Temiz/Clean = -1R / -50p öncesi"
    plain, htm = _build_bilingual_message(title, subtitle, [], tr, en, footer)
    return NotificationPayload(
        title=title,
        text_plain=plain,
        text_html=htm,
        priority=3,
        tags=("white_check_mark",),
        click_url=panel_url,
        event_kind="test",
    )
