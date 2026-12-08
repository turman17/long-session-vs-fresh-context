"""Draw the article charts from results.json (SVG). Usage: python charts.py <out_dir>"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_ALL = json.loads((HERE / "results.json").read_text())
R, PREP = _ALL["conditions"], _ALL["prep"]
OUT = Path(sys.argv[1])
CONDS = [("fresh_note", "fresh + handoff note"), ("fresh_agentnote", "fresh + agent's note"),
         ("long_short", "long session, 29k"), ("long_medium", "long session, 85k"),
         ("long_long", "long session, 149k"), ("compact_long", "149k + /compact")]
FONT = "font-family:'Courier New',Courier,monospace"


def chart():
    W, H = 1400, 720
    top, rowh, x0 = 170, 82, 360
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">',
         f'<rect width="{W}" height="{H}" fill="#fff"/>',
         f'<text x="50" y="62" style="{FONT};font-size:32px" fill="#111">Sonnet: same pass rate, very different path and bill</text>',
         f'<text x="50" y="98" style="{FONT};font-size:19px" fill="#555">5 runs per row. Every row passed 10/10 hidden tests in 5/5 runs. Cost = mean USD per run reported by the CLI.</text>',
         f'<text x="{x0}" y="148" style="{FONT};font-size:19px" fill="#333">cost per run</text>',
         f'<text x="930" y="148" style="{FONT};font-size:19px" fill="#333">read code first</text>',
         f'<text x="1135" y="148" style="{FONT};font-size:19px" fill="#333">wrote stale API</text>']
    maxc = max(R[f"{c}__sonnet"]["cost_mean"] for c, _ in CONDS)
    for i, (c, label) in enumerate(CONDS):
        d = R[f"{c}__sonnet"]
        y = top + i * rowh
        w = 480 * d["cost_mean"] / maxc
        color = "#1b4f9c" if c.startswith("fresh") or c == "compact_long" else "#c25b12"
        s.append(f'<text x="50" y="{y + 30}" style="{FONT};font-size:21px" fill="#111">{label}</text>')
        s.append(f'<rect x="{x0}" y="{y + 8}" width="{w:.1f}" height="32" fill="{color}"/>')
        s.append(f'<text x="{x0 + w + 10:.1f}" y="{y + 31}" style="{FONT};font-size:20px" fill="#111">${d["cost_mean"]:.3f}</text>')
        look, stale = d["looked_before_write"], d["ever_wrote_days_between"]
        s.append(f'<text x="960" y="{y + 31}" style="{FONT};font-size:22px" fill="{"#1b7f3b" if look == 5 else "#b3261e"}">{look}/5</text>')
        s.append(f'<text x="1165" y="{y + 31}" style="{FONT};font-size:22px" fill="{"#1b7f3b" if stale == 0 else "#b3261e"}">{stale}/5</text>')
    s.append(f'<text x="50" y="{H - 52}" style="{FONT};font-size:17px" fill="#555">"wrote stale API": the first fees.py called dates.days_between, which no longer exists (fixed after pytest failed).</text>')
    s.append(f'<text x="50" y="{H - 26}" style="{FONT};font-size:17px" fill="#555">/compact row: per-run cost, without the one-time compaction (${PREP["compact_sonnet"]["cost_usd"]:.3f}).</text>')
    s.append("</svg>")
    (OUT / "cost-and-behaviour.svg").write_text("\n".join(s))


def cover():
    ln, cp = R["long_long__sonnet"], R["compact_long__sonnet"]
    fn = R["fresh_note__sonnet"]
    s = ['<svg xmlns="http://www.w3.org/2000/svg" xml:space="preserve" width="1400" height="600" viewBox="0 0 1400 600">',
         '<rect width="1400" height="600" fill="#fff"/>',
         '<rect x="800" y="40" width="560" height="230" rx="18" fill="#18221d"/>',
         f'<text x="830" y="88" style="{FONT};font-size:22px" fill="#7fbf8f">&gt;&gt;&gt; late fees # sonnet, 5 runs</text>',
         f'<text x="830" y="132" style="{FONT};font-size:22px" fill="#e8f0ea">fresh+note  5/5  ${fn["cost_mean"]:.2f}</text>',
         f'<text x="830" y="172" style="{FONT};font-size:22px" fill="#e8f0ea">149k chat   5/5  ${ln["cost_mean"]:.2f}</text>',
         f'<text x="830" y="212" style="{FONT};font-size:22px" fill="#f2c14e">  stale API first: {ln["ever_wrote_days_between"]}/5</text>',
         f'<text x="830" y="252" style="{FONT};font-size:22px" fill="#e8f0ea">/compact    5/5  ${cp["cost_mean"]:.2f}</text>',
         f'<text x="40" y="330" style="{FONT};font-size:64px" fill="#111">One Long Session</text>',
         f'<text x="160" y="420" style="{FONT};font-size:64px" fill="#111">or Fresh Agents?</text>',
         f'<text x="50" y="530" style="{FONT};font-size:28px" fill="#333">a Claude Code experiment · 55 runs</text>',
         "</svg>"]
    (OUT / "cover-1400x600.svg").write_text("\n".join(s))


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    chart()
    cover()
