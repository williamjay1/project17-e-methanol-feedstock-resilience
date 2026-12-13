"""Verify the reference constructions, reserve screens and controller identities."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE.parent / "results"
K = 1.5494
KH = 191.24 / 30
Q_MAX = 1700 / 191.24
Q = 0.82 * Q_MAX
DUE = 24 * Q
F = K * Q
C0 = 288.0
M0 = 0.50 * 2640 * 3.6 / 19.9
S0 = C0 + K * M0
RAMP = 0.05 * Q_MAX
INSTALLED = 242.12
TOL = 1e-7


def read_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def close(x, y, detail):
    require(abs(x - y) <= TOL, f"{detail}: {x} vs {y}")


def verify_dispatch(n, headroom, daily):
    """Check all 1,440 hours using the online PEM projection and constant H2 stock."""
    recovery_days = 60 - n
    outage = 24 * n
    recovery = 24 * recovery_days
    draw = min(headroom * F * recovery, S0 if daily else C0)
    scale = draw / S0 if daily else 0
    x = (M0 / 24 - 2 * RAMP) / (n - 2)
    y = M0 / (24 * (recovery_days - 1))
    offsets = [-RAMP] + [-x] * (n - 2) + [-RAMP, 0] + [y] * (recovery_days - 1)
    backup = F - draw / outage
    primary = F + draw / recovery
    require(backup >= 0 and primary <= F * (1 + headroom) + TOL, "Source rates")
    carbon, product, previous = C0, M0, Q
    peak = 0.0
    for hour in range(1440):
        rate = Q + scale * offsets[hour // 24]
        require(0.20 * Q_MAX <= rate <= Q_MAX, "Synthesis bounds")
        require(abs(rate - previous) <= RAMP + TOL, "Hourly ramp")
        require(15.7700231 <= KH * rate <= 63.49405, "Online PEM projection")
        previous = rate
        carbon += (backup if hour < outage else primary) - K * rate
        product += rate
        peak = max(peak, product)
        require(-TOL <= carbon <= 360 + TOL, "Carbon inventory")
        require(product <= 2 * M0 + TOL, "Inventory before collection")
        if (hour + 1) % 24 == 0:
            product -= DUE
            require(product >= -TOL, "Daily collection")
    close(carbon, C0, "Restored carbon")
    close(product, M0, "Restored product")
    return 24 * backup, peak


def reference_cases():
    records = read_rows(RESULTS / "sizing/sizing_experiments.csv")
    require(Counter(r["solver_status"] for r in records) == {"0": 33, "2": 3},
            "Status counts across 36 archived sizing runs")
    rows = []
    for n in (14, 21):
        recovery = (60 - n) * 24
        low, high = C0 / (F * recovery), S0 / (F * recovery)
        capacities = {r["case"]: float(r["backup_t_day"]) for r in records
                      if r["group"] == "benchmark" and int(r["L_days"]) == n}
        for h in sorted([0, low / 2, low, (low + high) / 2, 0.05, high, 0.15, 0.40]):
            daily, peak = verify_dispatch(n, h, True)
            flat, _ = verify_dispatch(n, h, False)
            close(flat - daily, (min(F * h * recovery, S0) - min(F * h * recovery, C0)) / n,
                  "Capacity saving against flat output")
            if h == 0.15:
                for key in ["unrestricted", "daily_setpoint"]:
                    close(daily, capacities[key], key)
                for key in ["flat_mean", "periodic_24h"]:
                    close(flat, capacities[key], key)
                fixed = capacities["fixed_price"]
                trace = read_rows(RESULTS / f"sizing/fixed_price_{n}d.csv")
                close(24 * max(float(t["backup"]) for t in trace), fixed, "Frozen rate")
                close(fixed - daily, (fixed - flat) + K * M0 / n, "Benchmark decomposition")
            rows.append(dict(outage_days=n, recovery_days=60 - n, headroom=h,
                             first_threshold=low, second_threshold=high,
                             daily_or_hourly_t_day=daily, flat_or_repeating_t_day=flat,
                             saving_vs_flat_t_day=flat - daily, max_precollection_t=peak,
                             frozen_t_day=capacities["fixed_price"] if h == 0.15 else None))
    return rows


def reserve_screens():
    source = HERE / "inputs/unique_scenarios.csv"
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    require(digest == "f0f76fead17a5b77d94dfe17e0f6453be6a6d7c7bf7591e7792d7c4f40c897cd",
            "The original scenario grid has changed")
    counts = Counter()
    for row in read_rows(source):
        outage, recovery, load, ratio, carbon, product, ramp, floor, _, delay = json.loads(row["scenario_key"])
        initial = load * Q_MAX
        f = K * initial
        phase = 2 * M0 - product - 24 * initial
        due_before = (delay // 24) * 24 * initial
        if phase < -TOL or due_before > product + carbon / K + TOL:
            require(row["feasible"] == "False", "Failed preliminary test")
            counts["tank_before_collection" if phase < -TOL else "deadline_before_supply"] += 1
            continue
        require(row["feasible"] == "True", "Unexpected infeasible design")
        stock = carbon + K * product
        lower = max(0, f * outage - stock, f * outage - (ratio - 1) * f * recovery) / (outage - delay)
        close(lower / f, float(row["normalized_lower_bound"]), "Stock screen")
        minimum_feed, flow = 0, 0
        for j in range(1, outage + 1):
            minimum_feed += K * max(floor * Q_MAX, initial - j * ramp * Q_MAX)
            if j <= delay:
                require(minimum_feed <= carbon + TOL, "Insufficient carbon before activation")
            else:
                flow = max(flow, (minimum_feed - carbon) / (j - delay))
        observed = float(row["normalized_optimized_backup"])
        close(max(lower, flow) / f, observed, "Stock and ramp screens")
        counts["stock" if abs(observed - lower / f) < TOL else "ramp"] += 1
    require(counts == {"tank_before_collection": 10, "deadline_before_supply": 2,
                       "stock": 55, "ramp": 2}, counts)
    return [dict(classification=name, cases=count) for name, count in sorted(counts.items())]


def surprise_cases():
    base = RESULTS / "controller"
    rows, may = [], []
    for month in ("01", "05"):
        for n in (14, 21):
            folder = base / f"2026-{month}-01_{n}d_reference_onset7"
            trace = read_rows(folder / "certificate_mpc_trace.csv")
            initial = trace[167]
            carbon, previous = float(initial["C"]), float(initial["q"])
            close(float(initial["M"]), 0, "Product stock at onset")
            available = carbon + 3 * INSTALLED / 24
            needed = K * sum(max(0.2 * Q_MAX, previous - j * RAMP) for j in range(1, 4))
            ceiling = (carbon + INSTALLED) / K
            require(ceiling < DUE, "First delivery upper bound")
            result = dict(start_month=month, outage_days=n, executed_h=len(trace),
                          opening_CO2_at_onset_t=carbon, first_delivery_ceiling_t=ceiling,
                          first_3h_CO2_required_t=needed, first_3h_CO2_available_t=available,
                          missed_deadlines=None, lower_shortfall_t=None, observed_shortfall_t=None,
                          carbon_at_repair_t=None, product_at_repair_t=None, postrepair_shortfall_t=None)
            if month == "01":
                require(len(trace) == 168 and needed > available, "January prefix violation")
            else:
                require(len(trace) == 1440, "May execution")
                may.append(trace)
                stop = (7 + n) * 24
                short = [float(t["shortfall"]) for t in trace]
                close(sum(short[:168]) + sum(short[stop:]), 0, "Shortfall outside interruption")
                end_c, end_m = float(trace[stop - 1]["C"]), float(trace[stop - 1]["M"])
                lower = n * DUE - (carbon + n * INSTALLED) / K
                close(sum(short), lower + end_c / K + end_m, "May shortfall decomposition")
                result.update(missed_deadlines=sum(x > TOL for x in short), lower_shortfall_t=lower,
                              observed_shortfall_t=sum(short), carbon_at_repair_t=end_c,
                              product_at_repair_t=end_m, postrepair_shortfall_t=sum(short[stop:]))
            rows.append(result)
    for earlier, later in zip(may[0][:504], may[1][:504]):
        for key in ["C", "M", "delivery_t", "q", "shortfall"]:
            close(float(earlier[key]), float(later[key]), f"Common May prefix {key}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Optional directory for recomputed tables")
    args = parser.parse_args()
    outputs = {"reference_rates": reference_cases(), "screen_counts": reserve_screens(),
               "surprise_outcomes": surprise_cases()}
    print("All checks passed for the two reference durations, 69 designs and four surprise cases.")
    if args.out:
        args.out.mkdir(exist_ok=True, parents=True)
        for name, records in outputs.items():
            with (args.out / f"{name}.csv").open("w", newline="", encoding="utf-8") as file:
                writer = csv.DictWriter(file, fieldnames=records[0].keys(), lineterminator="\n")
                writer.writeheader()
                writer.writerows(records)


if __name__ == "__main__":
    main()

