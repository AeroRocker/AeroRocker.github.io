"""
Analyse the A/B test (table vs plain-language answer) from feedback.csv.

Usage:  python ab_analysis.py feedback.csv
Pure Python, no extra packages. With 5-10 users no test can prove a winner, so the script
reports effect sizes and exact p-values and says plainly when the sample is too small.
"""
import csv
import itertools
import sys
from math import comb


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    groups = {}
    for r in rows:
        groups.setdefault(r["variant"], []).append(r)
    return groups


def perm_test(a, b):
    """Exact two-sided permutation test on the difference in means."""
    pooled, n = a + b, len(a)
    obs = abs(sum(a) / len(a) - sum(b) / len(b))
    hits = total = 0
    for idx in itertools.combinations(range(len(pooled)), n):
        s = set(idx)
        x = [pooled[i] for i in s]
        y = [pooled[i] for i in range(len(pooled)) if i not in s]
        total += 1
        hits += abs(sum(x) / len(x) - sum(y) / len(y)) >= obs - 1e-12
    return hits / total


def fisher(a_yes, a_n, b_yes, b_n):
    """Two-sided Fisher exact test for 'understood: yes' counts."""
    k, n = a_yes + b_yes, a_n + b_n
    p = lambda x: comb(a_n, x) * comb(b_n, k - x) / comb(n, k)
    p_obs = p(a_yes)
    return sum(p(x) for x in range(max(0, k - b_n), min(k, a_n) + 1) if p(x) <= p_obs + 1e-12)


def main(path):
    g = load(path)
    if set(g) != {"A_table", "B_plain"} or min(len(v) for v in g.values()) < 2:
        print("Need at least 2 responses in each variant (A_table, B_plain). Found:",
              {k: len(v) for k, v in g.items()})
        return
    trust = {k: [int(r["trust_1to5"]) for r in v] for k, v in g.items()}
    yes_words = {"yes", "అవును"}
    und = {k: sum(r["understood"].strip().lower() in yes_words for r in v) for k, v in g.items()}
    A, B = "A_table", "B_plain"
    print(f"{'':22}{'A: table':>12}{'B: plain':>12}")
    print(f"{'users':22}{len(g[A]):>12}{len(g[B]):>12}")
    print(f"{'mean trust (1-5)':22}{sum(trust[A])/len(trust[A]):>12.2f}{sum(trust[B])/len(trust[B]):>12.2f}")
    print(f"{'understood (yes)':22}{und[A]:>9}/{len(g[A]):<2}{und[B]:>9}/{len(g[B]):<2}")
    p_t = perm_test(trust[A], trust[B])
    p_u = fisher(und[A], len(g[A]), und[B], len(g[B]))
    print(f"\nTrust difference: exact permutation p = {p_t:.2f}")
    print(f"Understanding difference: Fisher exact p = {p_u:.2f}")
    n = len(g[A]) + len(g[B])
    if n < 20:
        print(f"\nOnly {n} users: treat this as a direction to explore, not proof. "
              "Combine it with what users said and did during the sessions.")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "feedback.csv")
