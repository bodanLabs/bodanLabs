"""The contribution graph that spells words with the busiest days of the year."""
import math
from datetime import date, timedelta

WORDS = ["BOGDAN", "MANTAILA", "BUILDS AI", "BREAKS IT", "SHIPS IT"]
REST, TRAVEL, HOLD, STAGGER = 4.5, 1.0, 1.7, .55   # seconds

FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "D": "11110 10001 10001 10001 10001 10001 11110", "E": "11111 10000 10000 11110 10000 10000 11111",
    "G": "01110 10001 10000 10111 10001 10001 01110", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "111 010 010 010 010 010 111", "K": "10001 10010 10100 11000 10100 10010 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111", "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001", "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", " ": "00 00 00 00 00 00 00",
}
THEMES = {  # GitHub's own colours, plus one orange
    "light": dict(fg="#1f2328", muted="#59636e", border="#d1d9e0", levels=["#eff2f5", "#aceebb", "#4ac26b", "#2da44e", "#116329"], word="#ef8700"),
    "dark": dict(fg="#f0f6fc", muted="#9198a1", border="#3d444d", levels=["#151b23", "#033a16", "#196c2e", "#2ea043", "#56d364"], word="#ff9a1f"),
}
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
W, H, X0, Y0, STEP, CELL = 880, 196, 34, 56, 15.9, 12.4


def cells(word, columns):
    glyphs = [FONT[c].split() for c in word]
    x = (columns - sum(len(g[0]) + 1 for g in glyphs) + 1) // 2
    out = []
    for g in glyphs:
        out += [(x + c, r) for r, row in enumerate(g) for c, bit in enumerate(row) if bit == "1"]
        x += len(g[0]) + 1
    return sorted(out)


def graph(theme, data):
    t = THEMES[theme]
    days = [(date.fromisoformat(d), n) for d, n, _ in data["days"]]
    shade = {date.fromisoformat(d): lv for d, _, lv in data["days"]}  # the shade GitHub itself gives each day
    first = days[0][0] - timedelta(days=(days[0][0].weekday() + 1) % 7)
    spot = lambda d: ((d - first).days // 7, (d.weekday() + 1) % 7)
    columns = max(spot(d)[0] for d, _ in days) + 1
    words = [cells(w, columns) for w in WORDS]
    need = max(map(len, words))
    busiest = {d for d, _ in sorted(days, key=lambda x: -x[1])[:need]}

    total = REST + len(words) * (TRAVEL + STAGGER + HOLD) + TRAVEL + STAGGER
    k = lambda s: f"{s / total:.4f}"
    px = lambda c: f"{X0 + c[0] * STEP:.1f} {Y0 + c[1] * STEP:.1f}"
    rect = lambda c, fill, inner="", extra="": (
        f'<rect x="{X0 + c[0] * STEP:.1f}" y="{Y0 + c[1] * STEP:.1f}" width="{CELL}" height="{CELL}" rx="2.5" fill="{fill}" {extra}>{inner}</rect>')

    grid = "".join(rect(spot(d), t["levels"][0]) for d, _ in days)
    still = "".join(rect(spot(d), t["levels"][shade[d]]) for d, n in days if n)
    quiet = "".join(rect(spot(d), t["levels"][shade[d]]) for d, n in days if n and d not in busiest)
    quiet = (f'<g>{quiet}<animate attributeName="opacity" dur="{total:.2f}s" repeatCount="indefinite" '
             f'keyTimes="0;{k(REST)};{k(REST + 1)};{k(total - 1)};1" values="1;1;0;0;1"/></g>')

    movers = sorted((spot(d), shade[d]) for d, n in days if d in busiest)
    stops = [[] for _ in movers]
    for word in words:
        keep = [round(i * (len(movers) - 1) / (len(word) - 1)) for i in range(len(word))] if len(word) < len(movers) else range(len(movers))
        target = dict(zip(keep, word))
        for i in range(len(movers)):
            stops[i].append(target.get(i))
    flying = []
    for (home, lv), path in zip(movers, stops):
        green = t["levels"][max(lv, 1)]
        times, spots, fills, show = [0.0], [home], [green], [1]
        at, now = home, REST
        for stop in path + [home]:
            last = stop is home
            goal = stop or at
            delay = STAGGER * goal[0] / columns
            begin, end = now + delay, now + delay + TRAVEL
            fill = green if last else t["word"]
            seen = 1 if stop else 0
            times += [begin, end]
            spots += [at, goal]
            fills += [fills[-1], fill]
            show += [show[-1], seen]
            at = goal
            now += TRAVEL + STAGGER + HOLD
        times[-1] = min(times[-1], total)
        if times[-1] < total:
            times.append(total); spots.append(home); fills.append(green); show.append(1)
        kt = ";".join(k(x) for x in times)
        ease = ";".join(".6 0 .2 1" for _ in times[1:])
        dx = lambda c: f"{(c[0] - home[0]) * STEP:.1f} {(c[1] - home[1]) * STEP:.1f}"
        common = f'dur="{total:.2f}s" repeatCount="indefinite" keyTimes="{kt}"'
        inner = (f'<animateTransform attributeName="transform" type="translate" calcMode="spline" keySplines="{ease}" {common} values="{";".join(map(dx, spots))}"/>'
                 f'<animate attributeName="fill" calcMode="discrete" {common} values="{";".join(fills)}"/>')
        if 0 in show:
            inner += f'<animate attributeName="opacity" {common} values="{";".join(map(str, show))}"/>'
        flying.append(rect(home, green, inner))

    # Like GitHub: a month is named at its first full week, if it has at least two columns
    months = [(first + timedelta(weeks=w)).month for w in range(columns)]
    starts = [w for w in range(columns) if w == 0 or months[w] != months[w - 1]]
    labels = "".join(
        f'<text x="{X0 + w * STEP:.1f}" y="46" font-size="12" fill="{t["fg"]}">{first + timedelta(weeks=w):%b}</text>'
        for w, end in zip(starts, starts[1:] + [columns]) if end - w >= 2)
    for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        labels += f'<text x="0" y="{Y0 + r * STEP + 10:.1f}" font-size="12" fill="{t["fg"]}">{name}</text>'
    lx = X0 + columns * STEP - 5 * 16 - 38
    legend = f'<text x="{lx - 34:.1f}" y="187" font-size="12" fill="{t["muted"]}">Less</text>' + "".join(
        f'<rect x="{lx + i * 16:.1f}" y="177" width="{CELL}" height="{CELL}" rx="2.5" fill="{c}"/>' for i, c in enumerate(t["levels"])
    ) + f'<text x="{lx + 83:.1f}" y="187" font-size="12" fill="{t["muted"]}">More</text>'
    title = "Bogdan Mantaila builds AI, breaks it, ships it"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="{title}">'
        f'<title>{title}</title><desc>A contribution graph whose busiest days move around to spell words.</desc>'
        f'<style>text{{font-family:{SANS}}}.still{{display:none}}@media (prefers-reduced-motion:reduce){{.move{{display:none}}.still{{display:inline}}}}</style>'
        f'<text x="0" y="16" font-size="16" fill="{t["fg"]}">{data["total"]:,} contributions in the last year</text>'
        f'{labels}{grid}<g class="still">{still}</g><g class="move">{quiet}{"".join(flying)}</g>'
        f'<text x="{X0}" y="187" font-size="12" fill="{t["muted"]}">Every orange square is one of my {need} busiest days</text>{legend}</svg>\n')
