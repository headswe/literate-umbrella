"""Turns a Claude Docs export of the novel (the connector's `read` reply, JSON with data.xml)
into public/bok/bok.json. Usage: python3 scripts/bok-fran-doc.py <export.txt>
"""
import html
import json
import re
import sys

raw = open(sys.argv[1], encoding="utf-8").read()
doc, _ = json.JSONDecoder().raw_decode(raw)
# Newer exports wrap the reply as [{"type":"text","text":"<json>"}, ...].
if isinstance(doc, list):
    doc = next(json.loads(d["text"]) for d in doc if '"xml"' in d.get("text", ""))
x = doc["data"]["xml"]
x = re.sub(r"<paragraph[^>]*heading='(\d)'[^>]*>", lambda m: "\n" + "#" * int(m.group(1)) + " ", x)
x = re.sub(r"</paragraph>|<paragraph[^>]*>", "\n", x)
# Keep italics as *…* (Necron speech, ship names, prayers); runs split across <text> nodes are joined.
x = x.replace("<italic>", "\x01").replace("</italic>", "\x02")
x = re.sub(r"<[^>]+>", "", x)
x = x.replace("\x02\x01", "")
x = re.sub(r"\x01(\s+)", "\\1\x01", x)
x = re.sub(r"(\s+)\x02", "\x02\\1", x)
x = x.replace("\x01\x02", "").replace("\x01", "*").replace("\x02", "*")
lines = [l.strip() for l in html.unescape(x).split("\n")]
lines = [l for l in lines if l and l not in ("-", "·")]
plain = lambda l: l.replace("*", "")


def section(start):
    out = []
    for l in lines[lines.index(start) + 1:]:
        if l.startswith("#"):
            break
        out.append(l if start.startswith("## Kapitel") else plain(l))
    return out


def split(s):
    a, b = s.split(" – ", 1)
    return a.strip(), b.strip()


if "## Om romanen" not in lines:
    # A partial read (e.g. a sinceRev delta with only new chapters): add its chapters to the
    # existing bok.json and keep everything else as it is.
    with open("public/bok/bok.json", encoding="utf-8") as f:
        bok = json.load(f)
    nya = {}
    for l in lines:
        m = re.match(r"## Kapitel (\d+): (.+)", l)
        if m:
            body = section(l)
            nya[int(m.group(1))] = {
                "nummer": int(m.group(1)),
                "titel": plain(m.group(2)),
                "plats": plain(body[0]),
                "stycken": [p for p in body[1:] if not plain(p).startswith("Slut på kapitel") and plain(p) != "Slut."],
            }
    bok["kapitel"] = sorted([k for k in bok["kapitel"] if k["nummer"] not in nya] + list(nya.values()),
                            key=lambda k: k["nummer"])
    with open("public/bok/bok.json", "w", encoding="utf-8") as f:
        json.dump(bok, f, ensure_ascii=False, indent=1)
    print(f"la till kapitel {sorted(nya)}:", [len(k["stycken"]) for k in bok["kapitel"]])
    sys.exit()

about = section("## Om romanen")
hp, kp = about.index("Huvudpersoner"), about.index("Kapitelplan")
personer = [dict(zip(("namn", "om"), split(l))) for l in about[hp + 1:kp]]
plan = [dict(zip(("titel", "om"), split(l))) for l in about[kp + 1:]]

kapitel = []
for l in lines:
    m = re.match(r"## Kapitel (\d+): (.+)", l)
    if not m:
        continue
    body = section(l)
    kapitel.append({
        "nummer": int(m.group(1)),
        "titel": plain(m.group(2)),
        "plats": plain(body[0]),
        "stycken": [p for p in body[1:] if not plain(p).startswith("Slut på kapitel") and plain(p) != "Slut."],
    })

bok = {
    "titel": plain(lines[0]).lstrip("# "),
    "undertitel": "En Warhammer 40 000-roman",
    "forfattare": "Sebastian",
    "sammanfattning": about[0],
    "personer": personer,
    "kapitelplan": plan,
    "kapitel": kapitel,
}
with open("public/bok/bok.json", "w", encoding="utf-8") as f:
    json.dump(bok, f, ensure_ascii=False, indent=1)
print(f"{len(personer)} personer, {len(kapitel)} kapitel:", [len(k["stycken"]) for k in kapitel])
