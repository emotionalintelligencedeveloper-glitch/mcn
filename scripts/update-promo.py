#!/usr/bin/env python3
"""Add or refresh the PDF promo section in every EID tool.

How to use each time there is a new PDF:
  1. Edit promo.json (new image URL, new Patreon link, new title and words).
  2. Run:  python3 scripts/update-promo.py
  3. Commit the changes.

The section is placed just before the credit footer ("Created by Clive Ngwenya
(M.C.N) for Emotional Intelligence Developer ..."), so the credit stays last.
Running the script again replaces the old section, it never doubles it.
"""
import html
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent.parent
START = "<!-- EID PROMO START (managed by scripts/update-promo.py, edit promo.json) -->"
END = "<!-- EID PROMO END -->"

# The credit footer element, either the usual div or the p used in one tool.
FOOTER_RE = re.compile(r'^([ \t]*)<(?:div|p) class="eid-credit"', re.M)
BLOCK_RE = re.compile(re.escape(START) + r".*?" + re.escape(END) + r"\n*", re.S)


def drive_id(url):
    m = re.search(r"/d/([A-Za-z0-9_-]+)", url)
    if m:
        return m.group(1)
    q = parse_qs(urlparse(url).query)
    return q.get("id", [None])[0]


def image_src(url):
    """Turn a Google Drive share link into a link that works inside <img>."""
    if "drive.google.com" in url or "docs.google.com" in url:
        fid = drive_id(url)
        if not fid:
            sys.exit("Could not find the file id in the image link: " + url)
        return "https://drive.google.com/thumbnail?id=%s&sz=w1600" % fid
    return url


CSS = """<style>
.eid-promo{max-width:720px;margin:32px auto 8px;padding:0 16px;box-sizing:border-box;font-family:system-ui,-apple-system,Segoe UI,Roboto,Arial,sans-serif;text-align:left}
.eid-promo *{box-sizing:border-box}
.eid-promo .eid-promo-card{background:#123a47;color:#f4f8fa;border-radius:16px;overflow:hidden;box-shadow:0 6px 20px rgba(0,0,0,.18)}
.eid-promo .eid-promo-img{display:block;line-height:0;background:#0d2c36}
.eid-promo .eid-promo-img img{display:block;width:100%;height:auto;border:0;margin:0;max-width:100%}
.eid-promo .eid-promo-body{padding:20px 20px 22px;text-align:center}
.eid-promo .eid-promo-kicker{display:block;margin:0 0 6px;font-size:12px;letter-spacing:.08em;text-transform:uppercase;font-weight:700;color:#f6c453}
.eid-promo .eid-promo-title{display:block;margin:0 0 10px;font-size:22px;line-height:1.25;font-weight:800;color:#ffffff}
.eid-promo .eid-promo-text{display:block;margin:0 auto 16px;max-width:520px;font-size:15px;line-height:1.55;color:#e3eef2}
.eid-promo .eid-promo-btn{display:inline-block;padding:13px 26px;border-radius:999px;background:#f6c453;color:#1b2a30 !important;font-size:16px;font-weight:800;text-decoration:none !important;line-height:1.2;min-height:44px}
.eid-promo .eid-promo-btn:hover{background:#ffd97a}
.eid-promo .eid-promo-btn:focus-visible{outline:3px solid #ffffff;outline-offset:3px}
.eid-promo .eid-promo-note{display:block;margin:12px 0 0;font-size:12.5px;color:#b9cfd7}
@media (max-width:480px){.eid-promo{padding:0 12px}.eid-promo .eid-promo-title{font-size:20px}.eid-promo .eid-promo-btn{display:block;width:100%}}
@media print{.eid-promo{display:none !important}}
</style>"""


def build(cfg):
    e = lambda s: html.escape(s, quote=True)
    link = cfg["link"]
    if not link.startswith("https://"):
        sys.exit("The link must start with https://")
    src = image_src(cfg["image"])
    note = ""
    if cfg.get("note"):
        note = '\n      <span class="eid-promo-note">%s</span>' % e(cfg["note"])
    return """%s
%s
<section class="eid-promo" aria-label="%s">
  <div class="eid-promo-card">
    <a class="eid-promo-img" href="%s" target="_blank" rel="noopener noreferrer" aria-label="%s (opens Patreon in a new tab)"><img src="%s" alt="%s" loading="lazy" decoding="async" referrerpolicy="no-referrer" onerror="this.parentNode.style.display='none'"></a>
    <div class="eid-promo-body">
      <span class="eid-promo-kicker">%s</span>
      <span class="eid-promo-title">%s</span>
      <span class="eid-promo-text">%s</span>
      <a class="eid-promo-btn" href="%s" target="_blank" rel="noopener noreferrer">%s</a>%s
    </div>
  </div>
</section>
%s
""" % (START, CSS, e(cfg["title"]), e(link), e(cfg["title"]), e(src), e(cfg["alt"]),
       e(cfg["kicker"]), e(cfg["title"]), e(cfg["body"]), e(link), e(cfg["button"]), note, END)


def main():
    cfg = json.loads((ROOT / "promo.json").read_text(encoding="utf-8"))
    block = build(cfg)
    skip = set(cfg.get("skip", []))
    done, skipped, missing = [], [], []
    for path in sorted(ROOT.glob("*.html")):
        text = path.read_text(encoding="utf-8")
        if path.name in skip:
            # Remove an older section if the file was added to the skip list later.
            new = BLOCK_RE.sub("", text)
            if new != text:
                path.write_text(new, encoding="utf-8")
            skipped.append(path.name)
            continue
        text = BLOCK_RE.sub("", text)
        matches = list(FOOTER_RE.finditer(text))
        if not matches:
            missing.append(path.name)
            continue
        m = matches[-1]  # the real page footer is the last one in the file
        indent = m.group(1)
        # Keep the credit comment line (if present) attached to the footer.
        pos = m.start()
        prev_line_start = text.rfind("\n", 0, max(pos - 1, 0)) + 1
        prev_line = text[prev_line_start:pos]
        if "EID credit footer" in prev_line:
            pos = prev_line_start
        text = text[:pos] + block + "\n" + text[pos:]
        path.write_text(text, encoding="utf-8")
        done.append(path.name)
    print("Updated %d files." % len(done))
    if skipped:
        print("Skipped on purpose (promo.json skip list): " + ", ".join(skipped))
    if missing:
        print("No credit footer found, left alone: " + ", ".join(missing))


if __name__ == "__main__":
    main()
