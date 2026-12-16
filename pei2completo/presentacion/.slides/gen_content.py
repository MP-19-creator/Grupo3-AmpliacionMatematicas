"""Vuelca el contenido de <deck>.deck.md al bloque C del build (linea `const C = JSON.parse(...)`).

    python .slides/gen_content.py PEI2_Grupo3.deck.md PEI2_Grupo3.build.cjs

Por slide: title, notes, visuals (claves img:/video:/eq:) y blocks [{type, at, items: [[celdas]]}].
Las celdas de cada item se parten por " | "; el build parte las lineas internas por " / ".
"""
import json
import re
import sys
from pathlib import Path

spec = Path(sys.argv[1]).read_text(encoding="utf-8")
build = Path(sys.argv[2])
body = spec.split("\n---\n", 1)[1]
slides = {}
for chunk in re.split(r"^## Slide (\d+)\s*$", body, flags=re.M)[1:]:
    pass
parts = re.split(r"^## Slide (\d+)\s*$", body, flags=re.M)
for n, txt in zip(parts[1::2], parts[2::2]):
    s = {"title": "", "notes": "", "visuals": [], "blocks": []}
    lines = txt.strip("\n").split("\n")
    i = 0
    cur = None
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("Title:"):
            s["title"] = ln[6:].strip()
        elif ln.startswith("Visual:"):
            m = re.match(r"Visual:\s*(img|video|eq):(\S+)", ln)
            if m:
                s["visuals"].append(m.group(2))
        elif ln.startswith("Block:"):
            m = re.match(r"Block:\s*(\S+)(?:\s+at\s+(.*))?", ln)
            cur = {"type": m.group(1), "at": (m.group(2) or "").strip(), "items": []}
            s["blocks"].append(cur)
        elif ln.startswith("Notes:"):
            s["notes"] = "\n".join(lines[i + 1:]).strip()
            break
        elif re.match(r"^(layout|Brief|Canvas):", ln):
            cur = None
        elif cur is not None and ln.strip():
            cur["items"].append([c.strip() for c in ln.split(" | ")])
        i += 1
    slides["s" + n] = s

lit = json.dumps(json.dumps(slides, ensure_ascii=False), ensure_ascii=False)
line = "const C = JSON.parse(" + lit + ");"
src = build.read_text(encoding="utf-8")
src = re.sub(r"^const C = JSON\.parse\(.*\);$", lambda m: line, src, count=1, flags=re.M)
build.write_text(src, encoding="utf-8")
print(f"{len(slides)} slides volcadas en {build.name}")
