/* Strictly causal, 100% broker-invariant OHLC event-bar builders for EK-7:
 *  - mode 0: Causal Directional-Move / Renko bars (|c[i] - anchor| >= th[i])
 *  - mode 1: Causal Path-Length / Information bars (sum |c[i] - c[i-1]| >= th[i])
 * Zero tick-volume dependency, real traded OHLC, bar closes strictly at t[i] + 60.
 */
#include <math.h>
#include <stdint.h>

int build_ek7_event_bars(
    int n_m1,
    const int64_t *t,
    const double *o,
    const double *h,
    const double *l,
    const double *c,
    const double *v,
    const double *th,
    int mode,
    int max_out,
    int64_t *out_to,
    int64_t *out_tc,
    double *out_o,
    double *out_h,
    double *out_l,
    double *out_c,
    double *out_v,
    int32_t *out_n
) {
    int out = 0;
    int active = 0;
    int64_t b_to = 0;
    double b_o = 0.0, b_h = 0.0, b_l = 0.0, b_v = 0.0;
    int32_t b_n = 0;

    double anchor = 0.0;
    int has_anchor = 0;
    double cum_path = 0.0;
    double prev_c = 0.0;
    int has_prev = 0;

    for (int i = 0; i < n_m1; i++) {
        double thresh = th[i];
        if (!isfinite(thresh) || thresh <= 1e-9) {
            active = 0;
            has_anchor = 0;
            cum_path = 0.0;
            prev_c = c[i];
            has_prev = 1;
            continue;
        }
        if (mode == 0) {
            /* Causal Directional-Move / Renko */
            if (!has_anchor) {
                anchor = c[i];
                has_anchor = 1;
                active = 0;
                continue;
            }
            if (!active) {
                b_to = t[i];
                b_o = anchor;
                b_h = h[i] > anchor ? h[i] : anchor;
                b_l = l[i] < anchor ? l[i] : anchor;
                b_v = v[i];
                b_n = 1;
                active = 1;
            } else {
                if (h[i] > b_h) b_h = h[i];
                if (l[i] < b_l) b_l = l[i];
                b_v += v[i];
                b_n += 1;
            }
            if (fabs(c[i] - anchor) >= thresh) {
                if (out < max_out) {
                    out_to[out] = b_to;
                    out_tc[out] = t[i] + 60;
                    out_o[out] = b_o;
                    out_h[out] = b_h;
                    out_l[out] = b_l;
                    out_c[out] = c[i];
                    out_v[out] = b_v;
                    out_n[out] = b_n;
                    out++;
                }
                anchor = c[i];
                active = 0;
            }
        } else {
            /* Causal Path-Length / Information Bar */
            if (!active) {
                b_to = t[i];
                b_o = o[i];
                b_h = h[i];
                b_l = l[i];
                b_v = v[i];
                b_n = 1;
                cum_path = has_prev ? fabs(c[i] - prev_c) : fabs(c[i] - o[i]);
                active = 1;
            } else {
                if (h[i] > b_h) b_h = h[i];
                if (l[i] < b_l) b_l = l[i];
                b_v += v[i];
                b_n += 1;
                cum_path += fabs(c[i] - prev_c);
            }
            prev_c = c[i];
            has_prev = 1;
            if (cum_path >= thresh) {
                if (out < max_out) {
                    out_to[out] = b_to;
                    out_tc[out] = t[i] + 60;
                    out_o[out] = b_o;
                    out_h[out] = b_h;
                    out_l[out] = b_l;
                    out_c[out] = c[i];
                    out_v[out] = b_v;
                    out_n[out] = b_n;
                    out++;
                }
                active = 0;
                cum_path = 0.0;
            }
        }
    }
    return out;
}
