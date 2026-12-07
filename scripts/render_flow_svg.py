"""Write docs/images/warehouse-flow.svg: an animated overview of the warehouse for the README.

    python scripts/render_flow_svg.py

Plain SVG with SMIL animation (dots moving along the edges, bars growing), so GitHub plays it
inside an <img> with no scripts. Numbers are properties of the SYNTHETIC simulation.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "images" / "warehouse-flow.svg"
W, H = 1360, 590

COL = {  # stage -> (fill, stroke)
    "source": ("#f1f3f5", "#868e96"),
    "load": ("#fff3bf", "#e0a800"),
    "staging": ("#d0ebff", "#1c7ed6"),
    "intermediate": ("#c3fae8", "#0ca678"),
    "marts": ("#ffe8cc", "#e8590c"),
    "output": ("#d3f9d8", "#2f9e44"),
}

# id: (stage, x, y, w, h, title, subtitle)
NODES = {
    "shop": ("source", 24, 92, 190, 52, "Storefront", "orders, customers"),
    "stripe": ("source", 24, 156, 190, 52, "Stripe", "charges, refunds, disputes"),
    "ads": ("source", 24, 220, 190, 52, "Ad platforms", "Google, Meta, Apple exports"),
    "af": ("source", 24, 284, 190, 52, "AppsFlyer", "installs, in-app events"),
    "ga4": ("source", 24, 348, 190, 52, "GA4 export", "278,572 events"),
    "raw": ("load", 268, 176, 180, 136, "RAW", "DuckDB or Snowflake"),
    "stg": ("staging", 502, 176, 170, 136, "Staging", "16 models"),
    "attr": ("intermediate", 726, 92, 210, 52, "Attribution", "last non-direct touch, 30 days"),
    "fx": ("intermediate", 726, 156, 210, 52, "FX", "AED and USD, dated rates"),
    "rev": ("intermediate", 726, 220, 210, 52, "Net revenue", "Stripe, net of refunds"),
    "ses": ("intermediate", 726, 284, 210, 52, "Sessions", "GA4 visits and channels"),
    "camp": ("intermediate", 726, 348, 210, 52, "Campaigns", "renames kept as SCD2"),
    "marts": ("marts", 990, 176, 150, 136, "Marts", "10 contracted tables"),
    "sl": ("output", 1194, 112, 146, 52, "Semantic layer", "13 metrics"),
    "dash": ("output", 1194, 218, 146, 52, "Dashboard", ""),
    "agent": ("output", 1194, 324, 146, 52, "Budget AI agent", ""),
}
SUBLINES = {
    "raw": ["359,828 rows", "16 tables"],
    "stg": ["rename, cast,", "de-duplicate"],
    "marts": ["claims vs verified,", "by day and channel"],
}
EDGES = [
    ("shop", "raw"), ("stripe", "raw"), ("ads", "raw"), ("af", "raw"), ("ga4", "raw"),
    ("raw", "stg"),
    ("stg", "attr"), ("stg", "fx"), ("stg", "rev"), ("stg", "ses"), ("stg", "camp"),
    ("attr", "marts"), ("fx", "marts"), ("rev", "marts"), ("ses", "marts"), ("camp", "marts"),
    ("marts", "sl"), ("marts", "dash"), ("marts", "agent"),
]
STAGE_ORDER = {"source": 0, "load": 1, "staging": 2, "intermediate": 3, "marts": 4, "output": 5}


def anchor(nid: str, side: str) -> tuple[float, float]:
    _, x, y, w, h, *_ = NODES[nid]
    return (x + w if side == "right" else x, y + h / 2)


def edge_path(a: str, b: str) -> str:
    (x0, y0), (x1, y1) = anchor(a, "right"), anchor(b, "left")
    dx = (x1 - x0) / 2
    return f"M{x0:.0f},{y0:.0f} C{x0 + dx:.0f},{y0:.0f} {x1 - dx:.0f},{y1:.0f} {x1:.0f},{y1:.0f}"


def main() -> None:
    cycle = 6.0  # seconds for one pass of data through the pipeline
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        'font-family="-apple-system, Segoe UI, Helvetica, Arial, sans-serif" role="img" '
        'aria-label="Animated overview of the Wadi and Weft marketing measurement warehouse">',
        "<title>Wadi &amp; Weft marketing measurement warehouse (synthetic data)</title>",
        f'<rect width="{W}" height="{H}" rx="14" fill="#ffffff" stroke="#dee2e6"/>',
        '<text x="24" y="40" font-size="20" font-weight="700" fill="#212529">'
        "Wadi &amp; Weft marketing measurement warehouse</text>",
        '<text x="24" y="64" font-size="13" fill="#868e96">Fictional retailer. Every row is synthetic, '
        "so every number is a property of the simulation.</text>",
    ]
    # stage labels
    for label, x in [("Sources", 24), ("Load", 268), ("Staging", 502), ("Intermediate", 726),
                     ("Marts", 990), ("Use", 1194)]:
        out.append(f'<text x="{x}" y="84" font-size="11" font-weight="700" letter-spacing="1.2" '
                   f'fill="#adb5bd">{label.upper()}</text>')

    # edges, then dots travelling along them; each dot starts when its stage is reached
    for i, (a, b) in enumerate(EDGES):
        d = edge_path(a, b)
        stroke = COL[NODES[b][0]][1]
        out.append(f'<path id="e{i}" d="{d}" fill="none" stroke="{stroke}" stroke-opacity="0.35" '
                   'stroke-width="1.6"/>')
        stage = STAGE_ORDER[NODES[a][0]]
        begin = stage * 0.9
        for k in range(2):
            out.append(
                # one trip per half cycle (moving for the first 60%, then hidden), so the dots stay
                # in step with the box pulses; hidden until their first begin
                f'<circle r="4" fill="{stroke}" opacity="0"><animateMotion dur="{cycle / 2:.2f}s" '
                f'begin="{begin + k * cycle / 4:.2f}s" repeatCount="indefinite" rotate="auto" '
                'keyPoints="0;1;1" keyTimes="0;0.6;1" calcMode="linear">'
                f'<mpath href="#e{i}"/></animateMotion>'
                f'<animate attributeName="opacity" values="0;1;1;0;0" keyTimes="0;0.05;0.55;0.6;1" '
                f'dur="{cycle / 2:.2f}s" begin="{begin + k * cycle / 4:.2f}s" repeatCount="indefinite"/></circle>')

    # nodes, with a soft pulse when data arrives
    for nid, (stage, x, y, w, h, title, sub) in NODES.items():
        fill, stroke = COL[stage]
        begin = STAGE_ORDER[stage] * 0.9
        out.append(f'<g><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" '
                   f'stroke="{stroke}" stroke-width="1.4">'
                   f'<animate attributeName="stroke-width" values="1.4;3;1.4" dur="{cycle / 2:.1f}s" '
                   f'begin="{begin:.1f}s" repeatCount="indefinite"/></rect>')
        if h > 60:
            out.append(f'<text x="{x + w / 2}" y="{y + 34}" text-anchor="middle" font-size="17" '
                       f'font-weight="700" fill="#212529">{title}</text>')
            out.append(f'<text x="{x + w / 2}" y="{y + 56}" text-anchor="middle" font-size="12" '
                       f'fill="#495057">{sub}</text>')
            for j, line in enumerate(SUBLINES.get(nid, [])):
                out.append(f'<text x="{x + w / 2}" y="{y + 86 + j * 18}" text-anchor="middle" '
                           f'font-size="12" fill="#868e96">{line}</text>')
        else:
            out.append(f'<text x="{x + 12}" y="{y + (22 if sub else 31)}" font-size="14" font-weight="600" '
                       f'fill="#212529">{title}</text>')
            if sub:
                out.append(f'<text x="{x + 12}" y="{y + 40}" font-size="11.5" fill="#495057">{sub}</text>')
        out.append("</g>")

    # tests band and answer key
    out += [
        '<rect x="502" y="420" width="638" height="40" rx="8" fill="#f8f9fa" stroke="#ced4da" '
        'stroke-dasharray="4 3"/>',
        '<text x="821" y="445" text-anchor="middle" font-size="13" fill="#495057">'
        "182 data tests, 14 unit test cases, enforced contracts. CI runs it all on every push to main</text>",
        '<rect x="24" y="420" width="424" height="40" rx="8" fill="#fff5f5" stroke="#fa5252" '
        'stroke-dasharray="4 3"/>',
        '<text x="236" y="445" text-anchor="middle" font-size="13" fill="#c92a2a">'
        "Answer key (data/_truth): read by tests only, never by a model</text>",
    ]

    # result panel: claimed vs verified bars grow, then the ratio appears
    bx, by, full = 330, 506, 760
    verified = full * 1138 / 1760
    out += [
        '<text x="24" y="500" font-size="13" font-weight="700" fill="#212529">'
        "What it shows (web orders, Google and Meta)</text>",
        f'<text x="24" y="{by + 17}" font-size="13" fill="#495057">Purchases the platforms claim</text>',
        f'<rect x="{bx}" y="{by}" width="0" height="24" rx="5" fill="#e8590c">'
        f'<animate attributeName="width" values="0;{full};{full};{full}" keyTimes="0;0.35;0.9;1" '
        f'dur="{cycle * 1.5:.1f}s" repeatCount="indefinite"/></rect>',
        f'<text x="{bx + full + 10}" y="{by + 17}" font-size="14" font-weight="700" fill="#e8590c">1,760</text>',
        f'<text x="24" y="{by + 55}" font-size="13" fill="#495057">Orders Stripe verifies for them</text>',
        f'<rect x="{bx}" y="{by + 38}" width="0" height="24" rx="5" fill="#1c7ed6">'
        f'<animate attributeName="width" values="0;0;{verified:.0f};{verified:.0f}" keyTimes="0;0.35;0.6;1" '
        f'dur="{cycle * 1.5:.1f}s" repeatCount="indefinite"/></rect>',
        f'<text x="{bx + verified + 10:.0f}" y="{by + 55}" font-size="14" font-weight="700" fill="#1c7ed6" '
        'opacity="0"><animate attributeName="opacity" values="0;0;1;1" keyTimes="0;0.55;0.62;1" '
        f'dur="{cycle * 1.5:.1f}s" repeatCount="indefinite"/>1,138</text>',
        f'<text x="{bx + full + 70}" y="{by + 36}" font-size="22" font-weight="800" fill="#212529" '
        'opacity="0"><animate attributeName="opacity" values="0;0;1;1" keyTimes="0;0.65;0.72;1" '
        f'dur="{cycle * 1.5:.1f}s" repeatCount="indefinite"/>1.547x</text>',
        f'<text x="{bx + full + 70}" y="{by + 56}" font-size="11.5" fill="#868e96" '
        'opacity="0"><animate attributeName="opacity" values="0;0;1;1" keyTimes="0;0.65;0.72;1" '
        f'dur="{cycle * 1.5:.1f}s" repeatCount="indefinite"/>over-reporting</text>',
        "</svg>",
    ]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(out) + "\n")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
