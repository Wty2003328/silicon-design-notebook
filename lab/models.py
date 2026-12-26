"""Small, independent models for the pencil-and-paper examples in Tool_Theory.md.

Run with Python 3.10+ from any directory. No input files or EDA installation.
"""
from heapq import heappop, heappush
from itertools import product
from math import exp, isclose


def rc_charge(steps):
    """Backward Euler at t = RC, starting from zero on a unit step."""
    if steps < 1:
        raise ValueError("use a positive number of steps")
    h = 1 / steps  # normalized time step, dt / RC
    v = 0.0
    for _ in range(steps):
        v = (v + h) / (1 + h)
    return v


def frontier(points):
    """Minimize both latency and energy. Equal points may both survive."""
    def dominates(p, q):
        return p != q and all(x <= y for x, y in zip(p, q))
    return [name for name, p in points.items()
            if not any(dominates(q, p) for q in points.values())]


def classify(trace, lines):
    """Compare a direct-mapped cache with an equally large fully associative LRU."""
    direct = [None] * lines
    seen, shadow = set(), []
    result = []
    for block in trace:  # integer block numbers, not byte addresses
        index = block % lines
        if direct[index] == block:
            result.append("hit")
        elif block not in seen:
            result.append("compulsory")
        elif block in shadow:
            result.append("conflict")
        else:
            result.append("capacity")
        seen.add(block)
        direct[index] = block
        if block in shadow:
            shadow.remove(block)
        shadow.append(block)
        if len(shadow) > lines:
            shadow.pop(0)
    return result


def rail(sources, load_a):
    """One KCL row. Each source is a (voltage in V, resistance in ohms) pair."""
    conductance = sum(1 / r for _, r in sources)
    injection = sum(v / r for v, r in sources)
    node_v = (injection - load_a) / conductance
    return node_v, [(v - node_v) / r for v, r in sources]


def response_windows(requests, responses, consume=False):
    """Each request needs a response one or two cycles later."""
    available = sorted(responses)
    matches = []
    for req in sorted(requests):
        chosen = next((t for t in available if req + 1 <= t <= req + 2), None)
        matches.append((req, chosen))
        if consume and chosen is not None:
            available.remove(chosen)
    return matches


def map_interrupt(a, b, c, deadline):
    """Compare three enumerated covers at fixed load. All times in ps."""
    expanded = max(max(a, b) + 30, max(a, c) + 30) + 40
    factored = max(a, max(b, c) + 40) + 30
    oa21 = max(a + 45, b + 55, c + 55)
    covers = {"expanded": (expanded, 3.2), "factored": (factored, 2.2),
              "OA21": (oa21, 1.8)}
    feasible = [k for k, (t, _) in covers.items() if t <= deadline]
    winner = min(feasible, key=lambda k: covers[k][1], default=None)
    return covers, winner


def route(penalty):
    """Route a second net using nonnegative costs on a directed graph."""
    if penalty < 0:
        raise ValueError("use a nonnegative congestion penalty")
    graph = {"S": [("T", 3 + penalty), ("X", 2)], "X": [("T", 3)]}
    queue = [(0, "S", ("S",))]
    settled = set()
    while queue:
        cost, node, path = heappop(queue)
        if node in settled:
            continue
        settled.add(node)
        if node == "T":
            return cost, path
        for neighbor, weight in graph.get(node, []):
            heappush(queue, (cost + weight, neighbor, path + (neighbor,)))
    raise ValueError("no path")


def detecting_vectors(stuck):
    """Exhaustively check a fault on the internal AND output."""
    for a, b, c in product((0, 1), repeat=3):
        good = (a & b) | c
        faulty = stuck | c
        if good != faulty:
            yield a, b, c


def bracket(fail_mv, pass_mv, passes, resolution_mv):
    """Maintain a failing lower endpoint and a passing upper endpoint."""
    if resolution_mv < 1 or fail_mv >= pass_mv or passes(fail_mv) or not passes(pass_mv):
        raise ValueError("check endpoints and voltage resolution")
    history = [(fail_mv, pass_mv)]
    while pass_mv - fail_mv > resolution_mv:
        trial = (fail_mv + pass_mv) // 2
        if passes(trial):
            pass_mv = trial
        else:
            fail_mv = trial
        history.append((fail_mv, pass_mv))
    return history


def sticky_bit(q, hw_set, sw_clear):
    set_wins = hw_set | (q & (1 - sw_clear))
    clear_wins = (q | hw_set) & (1 - sw_clear)
    return set_wins, clear_wins


def run():
    def check(label, ok, evidence):
        if not ok:
            raise AssertionError(f"{label} failed with {evidence}")
        print(f"{label:<19} {evidence}")

    v = [rc_charge(n) for n in (1, 2, 32)]
    exact = 1 - exp(-1)
    check("RC at one tau", isclose(v[0], .5) and isclose(v[1], 5/9)
          and v[1] < v[2] < exact, f"{[round(x, 4) for x in v]} V, exact {exact:.4f} V")

    options = {"A": (8, 5), "B": (9, 6), "C": (10, 3)}
    keep = frontier(options)
    check("Pareto set", keep == ["A", "C"], keep)

    traces = [[0, 2, 0], [0, 1, 0], [0, 1, 2, 0]]
    last = [classify(t, 2)[-1] for t in traces]
    check("Last cache access", last == ["conflict", "hit", "capacity"], last)

    voltage, currents = rail([(1, .1), (1, .1)], .2)
    check("Static rail", isclose(voltage, .99) and all(isclose(i, .1) for i in currents),
          f"{voltage:.3f} V, branch currents {[round(i, 3) for i in currents]} A")

    overlap = response_windows([4, 5], [6])
    unique = response_windows([4, 5], [6], consume=True)
    check("Response at 6", overlap == [(4, 6), (5, 6)] and unique == [(4, 6), (5, None)],
          f"shared {overlap}, consumed {unique}")

    winners = [map_interrupt(80, 10, 20, due)[1] for due in (100, 120, 130)]
    check("Minimum area", winners == [None, "factored", "OA21"], winners)

    routes = [route(p) for p in (0, 4)]
    check("Second net", routes == [(3, ("S", "T")), (5, ("S", "X", "T"))], routes)

    zero, one = (list(detecting_vectors(f)) for f in (0, 1))
    check("AND fault", zero == [(1, 1, 0)] and one == [(0, 0, 0), (0, 1, 0), (1, 0, 0)],
          f"stuck low {zero}, stuck high {one}")

    history = bracket(700, 740, lambda mv: mv >= 717, 5)
    check("Fail/pass in mV", history == [(700, 740), (700, 720), (710, 720), (715, 720)],
          history)

    differences = [row for row in product((0, 1), repeat=3)
                   if len(set(sticky_bit(*row))) > 1]
    check("Priority differs", differences == [(0, 1, 1), (1, 1, 1)], differences)


if __name__ == "__main__":
    run()
