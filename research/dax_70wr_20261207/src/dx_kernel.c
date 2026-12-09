/* dx_kernel.c — Exact 1-minute pessimistic DAX 40 (GER40) trade simulator & event-bar builder (C99).
 *
 * Execution invariants (CLAUDE.md 2. KURAL):
 *  - Entry at next 1m bar open (entry_idx) + half spread (Berlin-hour realistic or broker spr_bp)
 *  - Intrabar SL-first tie-break (pessimistic)
 *  - Profit-lock: SL checked FIRST on bar j; if lock triggers on bar j,
 *    the locked SL becomes active ONLY from bar j+1 onward (never saves bar j!)
 *  - Swap counted per UTC rollover (22:00 UTC boundary crossed):
 *      realistic GER40 CFD funding = 1.50 bp/night BUY, 0.60 bp/night SELL (configurable via swap_long_bp/swap_short_bp)
 *  - One position at a time: new signal ignored if entry_idx <= prev_exit_idx
 *  - Optimistic mode (opt_mode=1): enters at signal close without spread/swap for Check #5 comparison
 */
#include <math.h>
#include <stdint.h>

static inline int count_rollovers(int64_t t_entry, int64_t t_exit) {
    /* Rollover at 22:00 UTC each day */
    if (t_exit <= t_entry) return 0;
    int64_t d0 = (t_entry + 7200) / 86400;
    int64_t d1 = (t_exit + 7200) / 86400;
    int diff = (int)(d1 - d0);
    return diff > 0 ? diff : 0;
}

int sim_bracket_lock(
    int n_bars,
    const int64_t *t,
    const double *o,
    const double *h,
    const double *l,
    const double *c,
    const double *spr_pts,
    int n_sig,
    const int32_t *sig_entry_idx,
    const int8_t *sig_dir,
    const double *sig_sl_dist,
    const double *sig_tp_dist,
    const double *sig_lock_trig,
    const double *sig_lock_sl,
    const int64_t *sig_max_sec,
    double spread_mult,
    double swap_mult,
    double swap_long_bp,
    double swap_short_bp,
    int one_pos,
    int optimistic,
    const double *opt_entry_px,
    int32_t *out_sig_i,
    int64_t *out_entry_t,
    int64_t *out_exit_t,
    double *out_ret_r,
    double *out_ret_bp,
    int8_t *out_how
) {
    int out_n = 0;
    int last_exit_idx = -1;

    for (int k = 0; k < n_sig; k++) {
        int ei = sig_entry_idx[k];
        if (ei < 0 || ei >= n_bars - 1) continue;
        if (one_pos && ei <= last_exit_idx) continue;

        int8_t dir = sig_dir[k];
        double sd = sig_sl_dist[k];
        if (sd <= 1e-6 || (dir != 1 && dir != -1)) continue;

        double tp_d = sig_tp_dist[k];
        double lk_trig = sig_lock_trig[k];
        double lk_sl = sig_lock_sl[k];
        int64_t max_sec = sig_max_sec[k];

        double raw_en = optimistic ? opt_entry_px[k] : o[ei];
        double half_spr_en = optimistic ? 0.0 : (spr_pts[ei] * spread_mult * 0.5);
        double en_px = raw_en + (double)dir * half_spr_en;

        double cur_sl = en_px - (double)dir * sd;
        double tp_px = (tp_d > 0.0) ? (en_px + (double)dir * tp_d) : 0.0;
        double trig_px = (lk_trig > 0.0) ? (en_px + (double)dir * lk_trig) : 0.0;
        double locked_sl_px = en_px + (double)dir * lk_sl;
        int locked = 0;

        int64_t t0 = t[ei];
        int64_t t_end = t0 + max_sec;

        int ex_idx = ei;
        double raw_ex = c[ei];
        int8_t how = 4;

        for (int j = ei; j < n_bars; j++) {
            if (dir == 1) {
                if (l[j] <= cur_sl) {
                    raw_ex = (j > ei && o[j] < cur_sl) ? o[j] : cur_sl;
                    ex_idx = j;
                    how = locked ? 3 : 2;
                    break;
                }
                if (tp_d > 0.0 && h[j] >= tp_px) {
                    raw_ex = (j > ei && o[j] > tp_px) ? o[j] : tp_px;
                    ex_idx = j;
                    how = 1;
                    break;
                }
                if (!locked && lk_trig > 0.0 && h[j] >= trig_px) {
                    if (locked_sl_px > cur_sl) {
                        cur_sl = locked_sl_px;
                        locked = 1;
                    }
                }
            } else {
                if (h[j] >= cur_sl) {
                    raw_ex = (j > ei && o[j] > cur_sl) ? o[j] : cur_sl;
                    ex_idx = j;
                    how = locked ? 3 : 2;
                    break;
                }
                if (tp_d > 0.0 && l[j] <= tp_px) {
                    raw_ex = (j > ei && o[j] < tp_px) ? o[j] : tp_px;
                    ex_idx = j;
                    how = 1;
                    break;
                }
                if (!locked && lk_trig > 0.0 && l[j] <= trig_px) {
                    if (locked_sl_px < cur_sl) {
                        cur_sl = locked_sl_px;
                        locked = 1;
                    }
                }
            }

            if (t[j] + 60 >= t_end || j == n_bars - 1) {
                raw_ex = c[j];
                ex_idx = j;
                how = 4;
                break;
            }
        }

        double half_spr_ex = optimistic ? 0.0 : (spr_pts[ex_idx] * spread_mult * 0.5);
        double ex_px = raw_ex - (double)dir * half_spr_ex;

        int nights = count_rollovers(t0, t[ex_idx] + 60);
        double swap_bp_night = (dir == 1) ? swap_long_bp : swap_short_bp;
        double swap_px = optimistic ? 0.0 : (raw_en * (swap_bp_night * swap_mult * (double)nights) / 10000.0);

        double pnl = (double)dir * (ex_px - en_px) - swap_px;
        double ret_r = pnl / sd;
        double ret_bp = (pnl / raw_en) * 10000.0;

        out_sig_i[out_n] = k;
        out_entry_t[out_n] = t0;
        out_exit_t[out_n] = t[ex_idx] + 60;
        out_ret_r[out_n] = ret_r;
        out_ret_bp[out_n] = ret_bp;
        out_how[out_n] = how;
        out_n++;
        last_exit_idx = ex_idx;
    }
    return out_n;
}

int sim_dynamic_exit(
    int n_bars,
    const int64_t *t,
    const double *o,
    const double *h,
    const double *l,
    const double *c,
    const double *spr_pts,
    int n_sig,
    const int32_t *sig_entry_idx,
    const int8_t *sig_dir,
    const double *sig_sl_dist,
    const double *sig_tp_dist,
    const int32_t *sig_dyn_exit_idx,
    const int64_t *sig_max_sec,
    double spread_mult,
    double swap_mult,
    double swap_long_bp,
    double swap_short_bp,
    int one_pos,
    int optimistic,
    const double *opt_entry_px,
    int32_t *out_sig_i,
    int64_t *out_entry_t,
    int64_t *out_exit_t,
    double *out_ret_r,
    double *out_ret_bp,
    int8_t *out_how
) {
    int out_n = 0;
    int last_exit_idx = -1;

    for (int k = 0; k < n_sig; k++) {
        int ei = sig_entry_idx[k];
        if (ei < 0 || ei >= n_bars - 1) continue;
        if (one_pos && ei <= last_exit_idx) continue;

        int8_t dir = sig_dir[k];
        double sd = sig_sl_dist[k];
        if (sd <= 1e-6 || (dir != 1 && dir != -1)) continue;

        double tp_d = sig_tp_dist[k];
        int dyn_i = sig_dyn_exit_idx[k];
        int64_t max_sec = sig_max_sec[k];

        double raw_en = optimistic ? opt_entry_px[k] : o[ei];
        double half_spr_en = optimistic ? 0.0 : (spr_pts[ei] * spread_mult * 0.5);
        double en_px = raw_en + (double)dir * half_spr_en;

        double cur_sl = en_px - (double)dir * sd;
        double tp_px = (tp_d > 0.0) ? (en_px + (double)dir * tp_d) : 0.0;

        int64_t t0 = t[ei];
        int64_t t_end = t0 + max_sec;

        int ex_idx = ei;
        double raw_ex = c[ei];
        int8_t how = 4;

        for (int j = ei; j < n_bars; j++) {
            if (dyn_i >= ei && j == dyn_i) {
                raw_ex = o[j];
                ex_idx = j;
                how = 6;
                break;
            }
            if (dir == 1) {
                if (l[j] <= cur_sl) {
                    raw_ex = (j > ei && o[j] < cur_sl) ? o[j] : cur_sl;
                    ex_idx = j;
                    how = 2;
                    break;
                }
                if (tp_d > 0.0 && h[j] >= tp_px) {
                    raw_ex = (j > ei && o[j] > tp_px) ? o[j] : tp_px;
                    ex_idx = j;
                    how = 1;
                    break;
                }
            } else {
                if (h[j] >= cur_sl) {
                    raw_ex = (j > ei && o[j] > cur_sl) ? o[j] : cur_sl;
                    ex_idx = j;
                    how = 2;
                    break;
                }
                if (tp_d > 0.0 && l[j] <= tp_px) {
                    raw_ex = (j > ei && o[j] < tp_px) ? o[j] : tp_px;
                    ex_idx = j;
                    how = 1;
                    break;
                }
            }
            if (t[j] + 60 >= t_end || j == n_bars - 1) {
                raw_ex = c[j];
                ex_idx = j;
                how = 4;
                break;
            }
        }

        double half_spr_ex = optimistic ? 0.0 : (spr_pts[ex_idx] * spread_mult * 0.5);
        double ex_px = raw_ex - (double)dir * half_spr_ex;

        int nights = count_rollovers(t0, t[ex_idx] + 60);
        double swap_bp_night = (dir == 1) ? swap_long_bp : swap_short_bp;
        double swap_px = optimistic ? 0.0 : (raw_en * (swap_bp_night * swap_mult * (double)nights) / 10000.0);

        double pnl = (double)dir * (ex_px - en_px) - swap_px;
        double ret_r = pnl / sd;
        double ret_bp = (pnl / raw_en) * 10000.0;

        out_sig_i[out_n] = k;
        out_entry_t[out_n] = t0;
        out_exit_t[out_n] = t[ex_idx] + 60;
        out_ret_r[out_n] = ret_r;
        out_ret_bp[out_n] = ret_bp;
        out_how[out_n] = how;
        out_n++;
        last_exit_idx = ex_idx;
    }
    return out_n;
}

int sim_two_stage_lock(
    int n_bars,
    const int64_t *t,
    const double *o,
    const double *h,
    const double *l,
    const double *c,
    const double *spr_pts,
    int n_sig,
    const int32_t *sig_entry_idx,
    const int8_t *sig_dir,
    const double *sig_sl_dist,
    const double *sig_tp_dist,
    const double *sig_trig1,
    const double *sig_lock1_sl,
    double partial_frac,
    const double *sig_trig2,
    const double *sig_lock2_sl,
    const int64_t *sig_max_sec,
    double spread_mult,
    double swap_mult,
    double swap_long_bp,
    double swap_short_bp,
    int one_pos,
    int optimistic,
    const double *opt_entry_px,
    int32_t *out_sig_i,
    int64_t *out_entry_t,
    int64_t *out_exit_t,
    double *out_ret_r,
    double *out_ret_bp,
    int8_t *out_how
) {
    int out_n = 0;
    int last_exit_idx = -1;

    for (int k = 0; k < n_sig; k++) {
        int ei = sig_entry_idx[k];
        if (ei < 0 || ei >= n_bars - 1) continue;
        if (one_pos && ei <= last_exit_idx) continue;

        int8_t dir = sig_dir[k];
        double sd = sig_sl_dist[k];
        if (sd <= 1e-6 || (dir != 1 && dir != -1)) continue;

        double tp_d = sig_tp_dist[k];
        double t1 = sig_trig1[k];
        double l1 = sig_lock1_sl[k];
        double t2 = sig_trig2[k];
        double l2 = sig_lock2_sl[k];
        int64_t max_sec = sig_max_sec[k];

        double raw_en = optimistic ? opt_entry_px[k] : o[ei];
        double half_spr_en = optimistic ? 0.0 : (spr_pts[ei] * spread_mult * 0.5);
        double en_px = raw_en + (double)dir * half_spr_en;

        double cur_sl = en_px - (double)dir * sd;
        double tp_px = (tp_d > 0.0) ? (en_px + (double)dir * tp_d) : 0.0;
        double trig1_px = (t1 > 0.0) ? (en_px + (double)dir * t1) : 0.0;
        double lock1_px = en_px + (double)dir * l1;
        double trig2_px = (t2 > 0.0) ? (en_px + (double)dir * t2) : 0.0;
        double lock2_px = en_px + (double)dir * l2;

        int stage = 0;
        double realized_pnl = 0.0;
        double rem_frac = 1.0;

        int64_t t0 = t[ei];
        int64_t t_end = t0 + max_sec;
        double swap_bp_night = (dir == 1) ? swap_long_bp : swap_short_bp;

        int ex_idx = ei;
        double raw_ex = c[ei];
        int8_t how = 4;

        for (int j = ei; j < n_bars; j++) {
            if (dir == 1) {
                if (l[j] <= cur_sl) {
                    raw_ex = (j > ei && o[j] < cur_sl) ? o[j] : cur_sl;
                    ex_idx = j;
                    how = (stage == 0) ? 2 : ((stage == 1) ? 3 : 7);
                    break;
                }
                if (tp_d > 0.0 && h[j] >= tp_px) {
                    raw_ex = (j > ei && o[j] > tp_px) ? o[j] : tp_px;
                    ex_idx = j;
                    how = 1;
                    break;
                }
                if (stage < 1 && t1 > 0.0 && h[j] >= trig1_px) {
                    if (partial_frac > 0.0 && partial_frac < 1.0) {
                        double p_ex = trig1_px - (optimistic ? 0.0 : (spr_pts[j] * spread_mult * 0.5));
                        int p_nights = count_rollovers(t0, t[j] + 60);
                        double p_swap = optimistic ? 0.0 : (raw_en * (swap_bp_night * swap_mult * (double)p_nights) / 10000.0);
                        realized_pnl += partial_frac * ((p_ex - en_px) - p_swap);
                        rem_frac = 1.0 - partial_frac;
                    }
                    if (lock1_px > cur_sl) cur_sl = lock1_px;
                    stage = 1;
                }
                if (stage < 2 && t2 > 0.0 && h[j] >= trig2_px) {
                    if (lock2_px > cur_sl) cur_sl = lock2_px;
                    stage = 2;
                }
            } else {
                if (h[j] >= cur_sl) {
                    raw_ex = (j > ei && o[j] > cur_sl) ? o[j] : cur_sl;
                    ex_idx = j;
                    how = (stage == 0) ? 2 : ((stage == 1) ? 3 : 7);
                    break;
                }
                if (tp_d > 0.0 && l[j] <= tp_px) {
                    raw_ex = (j > ei && o[j] < tp_px) ? o[j] : tp_px;
                    ex_idx = j;
                    how = 1;
                    break;
                }
                if (stage < 1 && t1 > 0.0 && l[j] <= trig1_px) {
                    if (partial_frac > 0.0 && partial_frac < 1.0) {
                        double p_ex = trig1_px + (optimistic ? 0.0 : (spr_pts[j] * spread_mult * 0.5));
                        int p_nights = count_rollovers(t0, t[j] + 60);
                        double p_swap = optimistic ? 0.0 : (raw_en * (swap_bp_night * swap_mult * (double)p_nights) / 10000.0);
                        realized_pnl += partial_frac * ((en_px - p_ex) - p_swap);
                        rem_frac = 1.0 - partial_frac;
                    }
                    if (lock1_px < cur_sl) cur_sl = lock1_px;
                    stage = 1;
                }
                if (stage < 2 && t2 > 0.0 && l[j] <= trig2_px) {
                    if (lock2_px < cur_sl) cur_sl = lock2_px;
                    stage = 2;
                }
            }
            if (t[j] + 60 >= t_end || j == n_bars - 1) {
                raw_ex = c[j];
                ex_idx = j;
                how = 4;
                break;
            }
        }

        double half_spr_ex = optimistic ? 0.0 : (spr_pts[ex_idx] * spread_mult * 0.5);
        double ex_px = raw_ex - (double)dir * half_spr_ex;
        int nights = count_rollovers(t0, t[ex_idx] + 60);
        double swap_px = optimistic ? 0.0 : (raw_en * (swap_bp_night * swap_mult * (double)nights) / 10000.0);

        double rem_pnl = rem_frac * ((double)dir * (ex_px - en_px) - swap_px);
        double pnl = realized_pnl + rem_pnl;

        out_sig_i[out_n] = k;
        out_entry_t[out_n] = t0;
        out_exit_t[out_n] = t[ex_idx] + 60;
        out_ret_r[out_n] = pnl / sd;
        out_ret_bp[out_n] = (pnl / raw_en) * 10000.0;
        out_how[out_n] = how;
        out_n++;
        last_exit_idx = ex_idx;
    }
    return out_n;
}

/* Strictly causal Event-Clock bar builder (mode 0 = Adaptive Range Bar, mode 1 = Adaptive Volume Bar).
 * Threshold is locked at bar START from strictly causal thresh[i_start].
 * Bar closes at the END of 1m bar i when condition is met -> out_t_close = t[i] + 60.
 */
int build_event_bars(
    int n_m1,
    const int64_t *t,
    const double *o,
    const double *h,
    const double *l,
    const double *c,
    const double *v,
    const double *thresh,
    int mode,
    int max_out,
    int64_t *out_t_open,
    int64_t *out_t_close,
    double *out_o,
    double *out_h,
    double *out_l,
    double *out_c,
    double *out_v,
    int32_t *out_n_m1
) {
    int out_n = 0;
    int in_bar = 0;
    int64_t b_t0 = 0;
    double b_o = 0.0, b_h = 0.0, b_l = 0.0, b_v = 0.0, b_th = 0.0;
    int32_t b_cnt = 0;

    for (int i = 0; i < n_m1; i++) {
        if (!in_bar) {
            double th = thresh[i];
            if (!(th > 0.0) || isnan(th)) continue;
            in_bar = 1;
            b_t0 = t[i];
            b_o = o[i];
            b_h = h[i];
            b_l = l[i];
            b_v = v[i];
            b_th = th;
            b_cnt = 1;
        } else {
            if (h[i] > b_h) b_h = h[i];
            if (l[i] < b_l) b_l = l[i];
            b_v += v[i];
            b_cnt++;
        }

        int close_now = 0;
        if (mode == 0) {
            if ((b_h - b_l) >= b_th) close_now = 1;
        } else {
            if (b_v >= b_th) close_now = 1;
        }

        if (close_now) {
            if (out_n < max_out) {
                out_t_open[out_n] = b_t0;
                out_t_close[out_n] = t[i] + 60;
                out_o[out_n] = b_o;
                out_h[out_n] = b_h;
                out_l[out_n] = b_l;
                out_c[out_n] = c[i];
                out_v[out_n] = b_v;
                out_n_m1[out_n] = b_cnt;
                out_n++;
            }
            in_bar = 0;
        }
    }
    return out_n;
}
