import re, sys
src = open("/tmp/claude-0/s/213505076758/scratchpad/bt_cache/tabelle.md").read().split("\n")

def section(title_start, level=None):
    """Corpo (senza titolo) della sezione il cui titolo inizia con title_start, fino al titolo successivo."""
    for i, l in enumerate(src):
        if l.lstrip("#").strip().startswith(title_start) and l.startswith("#"):
            lev = len(l) - len(l.lstrip("#"))
            out = []
            for l2 in src[i + 1:]:
                if l2.startswith("#") and len(l2) - len(l2.lstrip("#")) <= lev:
                    break
                out.append(l2)
            return "\n".join(out).strip("\n")
    raise SystemExit("sezione non trovata: " + title_start)

S = section
parts = open(__import__("os").path.join(__import__("os").path.dirname(__file__), "template.md")).read()
def repl(m):
    key = m.group(1)
    if key.endswith("|ROI"):
        body = S(key[:-4])
        a = body.index("Controllo: ROI flat")
        b = body.index("CLV del motore attuale")
        return body[a:b].strip()
    body = S(key)
    if "Controllo: ROI flat" in body:
        a = body.index("Controllo: ROI flat")
        b = body.index("CLV del motore attuale")
        body = (body[:a].rstrip() + "\n\n" + body[b:]).strip()
    return body
out = re.sub(r"\{\{(.+?)\}\}", repl, parts)
open("/home/user/clauderesearch/valuebet/ml/BACKTEST_MODELLI.md", "w").write(out)
print("ok", len(out.splitlines()))
