# -*- coding: utf-8 -*-
"""poe2db.tw/kr/Essence 페이지(raw/Essence.html)에서 에센스 목록과 확정 옵션을 추출."""
import json
import os
import re
import html as htmllib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw", "Essence.html")
OUT = os.path.join(ROOT, "data", "essences.json")


def strip_tags(s):
    s = re.sub(r"<br\s*/?>", " / ", s or "")
    s = re.sub(r"<span[^>]*>", "", s)
    s = re.sub(r"</span>", "", s)
    s = re.sub(r"<[^>]+>", "", s)
    return re.sub(r"\s+", " ", htmllib.unescape(s)).strip()


def main():
    h = open(RAW, encoding="utf-8", errors="replace").read()
    i = h.find("</header>")
    seg = h[i:]
    blocks = re.split(r'<div class="col">', seg)
    out = []
    seen = set()
    for b in blocks[1:]:
        a = re.search(
            r'<a class="item_currency[^"]*"[^>]*href="([^"]+)"[^>]*>(?:<img[^>]*>)?([^<]+)</a>',
            b,
        )
        if not a:
            continue
        slug = a.group(1).strip()
        name = htmllib.unescape(a.group(2)).strip()
        if slug in seen or not name.endswith("에센스"):
            continue
        seen.add(slug)
        mods = [
            strip_tags(m)
            for m in re.findall(r'<div class="explicitMod">(.*?)</div>', b, re.S)
        ]
        out.append({"slug": slug, "name_kr": name, "mods": mods})
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("essences:", len(out))
    for e in out:
        print("%-34s | %-22s | %s" % (e["slug"], e["name_kr"], " || ".join(e["mods"])[:150]))


if __name__ == "__main__":
    main()
