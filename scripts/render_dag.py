"""Draw the dbt lineage (sources to exposures) from target/manifest.json as a PNG.

    dbt parse                                  # or any dbt command that writes the manifest
    python scripts/render_dag.py               # writes docs/images/warehouse-dag.png

Needs matplotlib (requirements-docs.txt). Tests, analyses and semantic models are left out.
Columns are the longest path from a source; within a column, nodes are ordered to keep edges
short (a few rounds of the barycenter heuristic).
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, PathPatch  # noqa: E402
from matplotlib.path import Path as MplPath  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

STYLE = {  # kind -> (fill, edge, label in the legend)
    "source": ("#e9ecef", "#868e96", "Raw source (file export or API)"),
    "seed": ("#fff3bf", "#e0a800", "Seed (reference data)"),
    "staging": ("#d0ebff", "#1c7ed6", "Staging: rename, cast, de-duplicate"),
    "intermediate": ("#c3fae8", "#0ca678", "Intermediate: business logic"),
    "marts": ("#ffe8cc", "#e8590c", "Mart: contract-enforced"),
    "snapshot": ("#e5dbff", "#7048e8", "Snapshot (SCD2)"),
    "exposure": ("#d3f9d8", "#2f9e44", "Exposure (downstream use)"),
}


def load_graph(manifest: dict):
    nodes, edges = {}, []
    for uid, s in manifest["sources"].items():
        nodes[uid] = ("source", f"{s['source_name']}.{s['name']}")
    for uid, n in manifest["nodes"].items():
        rt = n["resource_type"]
        if rt == "seed":
            nodes[uid] = ("seed", n["name"])
        elif rt == "snapshot":
            nodes[uid] = ("snapshot", n["name"])
        elif rt == "model":
            nodes[uid] = (n["fqn"][1] if n["fqn"][1] in STYLE else "marts", n["name"])
    for uid, e in manifest["exposures"].items():
        nodes[uid] = ("exposure", e["name"])
    for uid in nodes:
        obj = manifest["nodes"].get(uid) or manifest["exposures"].get(uid) or {}
        for parent in obj.get("depends_on", {}).get("nodes", []):
            if parent in nodes:
                edges.append((parent, uid))
    return nodes, edges


def layer(nodes, edges):
    parents = defaultdict(list)
    for a, b in edges:
        parents[b].append(a)
    depth: dict[str, int] = {}

    def d(u):
        if u not in depth:
            depth[u] = 1 + max((d(p) for p in parents[u]), default=-1)
        return depth[u]

    for u in nodes:
        d(u)
    last = max(depth.values())
    for u, (kind, _) in nodes.items():  # exposures in their own last column
        if kind == "exposure":
            depth[u] = last + 1
    # seeds, and models fed only by seeds (dim_date, dim_channel), sit just left of their first consumer, not in column 0
    children = defaultdict(list)
    for a, b in edges:
        children[a].append(b)
    for _ in range(len(nodes)):
        moved = False
        for u, (kind, _) in nodes.items():
            seed_fed = all(nodes[p][0] == "seed" for p in parents[u])  # true for no parents too
            if kind != "source" and seed_fed and children[u]:
                want = min(depth[c] for c in children[u]) - 1
                if want != depth[u]:
                    depth[u], moved = want, True
        if not moved:
            break
    rank = {d: i for i, d in enumerate(sorted(set(depth.values())))}  # no empty columns
    return {u: rank[d] for u, d in depth.items()}, parents


def order(nodes, edges, depth, rounds=12):
    cols = defaultdict(list)
    for u in sorted(nodes, key=lambda u: (nodes[u][0] != "source", nodes[u][1])):
        cols[depth[u]].append(u)
    nbrs = defaultdict(list)
    for a, b in edges:
        nbrs[a].append(b)
        nbrs[b].append(a)
    for r in range(rounds):
        pos = {u: i / max(1, len(c) - 1) for c in cols.values() for i, u in enumerate(c)}
        seq = sorted(cols) if r % 2 == 0 else sorted(cols, reverse=True)
        for x in seq:
            def key(u):
                ns = [pos[n] for n in nbrs[u] if depth[n] != x]
                return sum(ns) / len(ns) if ns else pos[u]
            cols[x].sort(key=key)
            pos.update({u: i / max(1, len(cols[x]) - 1) for i, u in enumerate(cols[x])})
    return cols


def draw(nodes, edges, cols, out: Path):
    col_w, row_h, box_h = 3.3, 0.42, 0.30
    n_rows = max(len(c) for c in cols.values())
    height = n_rows * row_h
    fig_w, fig_h = len(cols) * col_w + 0.6, height + 1.6
    fig, ax = plt.subplots(figsize=(fig_w, fig_h))
    ax.set_xlim(-0.3, len(cols) * col_w + 0.3)
    ax.set_ylim(-1.1, height + 0.5)
    ax.axis("off")

    xy, width = {}, {}
    for x, col in cols.items():
        offset = (height - len(col) * row_h) / 2
        for i, u in enumerate(col):
            w = min(col_w - 0.35, 0.3 + 0.074 * len(nodes[u][1]))
            cx = x * col_w + col_w / 2
            cy = height - offset - (i + 0.5) * row_h
            xy[u], width[u] = (cx, cy), w

    for a, b in edges:
        (x0, y0), (x1, y1) = xy[a], xy[b]
        x0 += width[a] / 2
        x1 -= width[b] / 2
        dx = (x1 - x0) * 0.5
        path = MplPath([(x0, y0), (x0 + dx, y0), (x1 - dx, y1), (x1, y1)],
                       [MplPath.MOVETO, MplPath.CURVE4, MplPath.CURVE4, MplPath.CURVE4])
        colour = STYLE[nodes[b][0]][1]
        ax.add_patch(PathPatch(path, fill=False, lw=0.7, edgecolor=colour, alpha=0.45, zorder=1))

    for u, (cx, cy) in xy.items():
        kind, label = nodes[u]
        fill, edge, _ = STYLE[kind]
        w = width[u]
        ax.add_patch(FancyBboxPatch((cx - w / 2, cy - box_h / 2), w, box_h,
                                    boxstyle="round,pad=0.02,rounding_size=0.06",
                                    fc=fill, ec=edge, lw=1.0, zorder=2))
        ax.text(cx, cy, label, ha="center", va="center", fontsize=7.2, family="DejaVu Sans Mono", zorder=3)

    kinds = [k for k in STYLE if any(v[0] == k for v in nodes.values())]
    for i, k in enumerate(kinds):
        fill, edge, text = STYLE[k]
        lx = 0.1 + i * (len(cols) * col_w / len(kinds))
        ax.add_patch(FancyBboxPatch((lx, -0.85), 0.35, 0.22, boxstyle="round,pad=0.02", fc=fill, ec=edge))
        ax.text(lx + 0.45, -0.74, text, va="center", fontsize=8)

    counts = defaultdict(int)
    for kind, _ in nodes.values():
        counts[kind] += 1
    title = ("Wadi & Weft marketing measurement warehouse: dbt lineage. "
             f"{counts['source']} sources, {counts['staging']} staging, {counts['intermediate']} intermediate, "
             f"{counts['marts']} marts. Fictional retailer, SYNTHETIC data.")
    ax.text(0.1, height + 0.25, title, fontsize=10.5, weight="bold", va="center")
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=170, bbox_inches="tight", facecolor="white", metadata={"Software": None})
    print(f"wrote {out.relative_to(ROOT)} ({len(nodes)} nodes, {len(edges)} edges)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(ROOT / "target" / "manifest.json"))
    ap.add_argument("--out", default=str(ROOT / "docs" / "images" / "warehouse-dag.png"))
    args = ap.parse_args()
    nodes, edges = load_graph(json.loads(Path(args.manifest).read_text()))
    depth, _ = layer(nodes, edges)
    cols = order(nodes, edges, depth)
    draw(nodes, edges, dict(sorted(cols.items())), Path(args.out))


if __name__ == "__main__":
    main()
