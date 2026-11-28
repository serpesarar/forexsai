-- GEX duvarları + net drift gölge kaydı (GX-02, 2026-11-28). research/gex_drift_20261128/PROTOCOL.md §3
-- Yazar: backend/services/gex_drift_service.py (service-role). RLS açık, anon politikası YOK.
-- Her süreç kendi writer etiketiyle yazar (drift birikimi süreç başına); çözümleyici gün başına en çok
-- görüntüsü olan yazarı seçer. Satır ~5 dk'da bir (≈78/gün), profil ±%6 strike (küçük jsonb).
create table if not exists public.gex_drift_snapshots (
    id              bigserial primary key,
    symbol          text        not null,
    writer          text        not null,
    ny_date         date        not null,
    snap_ts         timestamptz not null,
    snap_bucket     timestamptz not null,
    spot            double precision,
    call_wall       double precision,
    put_wall        double precision,
    gamma_flip      double precision,
    total_gex       double precision,
    regime          text,
    call_drift      double precision,
    put_drift       double precision,
    call_slope30    double precision,
    put_slope30     double precision,
    gross_premium   double precision,
    state_put_wall  text,
    state_call_wall text,
    drift_gap       boolean,
    n_contracts     integer,
    profile         jsonb,
    created_at      timestamptz not null default now(),
    constraint gex_drift_snapshots_uq unique (symbol, snap_bucket, writer)
);
create index if not exists gex_drift_snapshots_day_idx on public.gex_drift_snapshots (symbol, ny_date, writer, snap_ts);
alter table public.gex_drift_snapshots enable row level security;

create table if not exists public.gex_drift_events (
    id             bigserial primary key,
    symbol         text        not null,
    writer         text        not null,
    ny_date        date        not null,
    wall           text        not null check (wall in ('put','call')),
    strike         double precision not null,
    touch_ts       timestamptz not null,
    snap_ts        timestamptz not null,
    spot_at_snap   double precision,
    gamma_flip     double precision,
    regime         text,
    state          text        not null check (state in ('A_HOLD','BREAK','WAIT')),
    call_slope30   double precision,
    put_slope30    double precision,
    gross_premium  double precision,
    drift_gap      boolean,
    hold           smallint    not null,
    r              double precision not null,
    race_m         double precision not null,
    created_at     timestamptz not null default now(),
    constraint gex_drift_events_uq unique (symbol, ny_date, wall, strike, writer)
);
create index if not exists gex_drift_events_day_idx on public.gex_drift_events (ny_date);
alter table public.gex_drift_events enable row level security;

-- Saklama: görüntüler 180 gün (olaylar kalıcı). Elle/cron:
-- delete from public.gex_drift_snapshots where ny_date < current_date - 180;
