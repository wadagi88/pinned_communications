# -*- coding: utf-8 -*-
"""Checks the generated site: links, anchors, tokens, SMS length."""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data as D  # noqa: E402

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")
MARKER_RE = re.compile(r"\n\[([^\]]+)\]\s*$")
fails, warns = [], []


def fill(body):
    return TOKEN_RE.sub(lambda m: D.SAMPLES.get(m.group(1), m.group(1)), body)


def segments(n):
    return 1 if n <= 160 else math.ceil(n / 153)


pages = {f for f in os.listdir(ROOT) if f.endswith(".html")}
anchors = {}
for f in pages:
    html = open(os.path.join(ROOT, f)).read()
    anchors[f] = set(re.findall(r'id="([^"]+)"', html))

# every nav target exists
for href, _ in D.NAV:
    if href not in pages:
        fails.append("nav points at a missing page: %s" % href)

# every internal link resolves, anchors included
for f in sorted(pages):
    html = open(os.path.join(ROOT, f)).read()
    for href in re.findall(r'href="([^"#:]*\.html)(#[^"]*)?"', html):
        target, frag = href[0], href[1]
        if target in pages:
            if frag and frag[1:] not in anchors[target]:
                fails.append("%s links to missing anchor %s%s" % (f, target, frag))
        elif not os.path.isfile(os.path.join(ROOT, target)):
            # Served files that are not generated pages — the email artefacts —
            # are legitimate targets; anything that is on neither list is a typo.
            fails.append("%s links to missing page %s" % (f, target))
    # Every non-page link target — the brief, the plain-text sources, the logos
    # and the kit archive — must exist, or a download link ships dead.
    for href in re.findall(r'href="([^"#:]*\.(?:md|txt|zip|png))"', html):
        if not os.path.isfile(os.path.join(ROOT, href)):
            fails.append("%s links to missing file %s" % (f, href))
    if "assets/comms.css" not in html:
        fails.append("%s does not load the stylesheet" % f)

# touchpoint integrity
ids = set()
for t in D.TOUCHPOINTS:
    if t["id"] in ids:
        fails.append("duplicate touchpoint id %s" % t["id"])
    ids.add(t["id"])
    if t["lane"] not in D.LANE_BY_KEY:
        fails.append("%s has unknown lane %s" % (t["id"], t["lane"]))
    if t["status"] not in D.STATUS_WORD:
        fails.append("%s has unknown status %s" % (t["id"], t["status"]))
    msg_channels = {c for c, _ in t["msgs"]}
    if t["status"] == "retire":
        continue  # a retired touchpoint documents a removal, not a message
    if not msg_channels:
        fails.append("%s has no copy" % t["id"])
    for c in msg_channels:
        if c not in t["channels"]:
            fails.append("%s writes %s copy but does not list the channel" % (t["id"], c))
    for c in t["channels"]:
        if c not in msg_channels:
            warns.append("%s lists %s but has no %s copy" % (t["id"], c, c))
    for c, p in t["msgs"]:
        text = p if isinstance(p, str) else " ".join(p)
        for tok in TOKEN_RE.findall(text):
            if tok not in D.SAMPLES:
                fails.append("%s uses unmeasured token {{%s}}" % (t["id"], tok))
        if c in ("sms", "whatsapp"):
            body = MARKER_RE.sub("", p)
            n = len(fill(body))
            if segments(n) > 2:
                fails.append("%s SMS is %d chars (%d segments)" % (t["id"], n, segments(n)))
        if c == "push":
            if len(fill(p[0])) > 45:
                warns.append("%s push title is %d chars" % (t["id"], len(fill(p[0]))))
            if len(fill(p[1])) > 110:
                warns.append("%s push body is %d chars" % (t["id"], len(fill(p[1]))))

# ── WhatsApp interactive limits, and no path that stops in mid-air ─────────
# Meta rejects an over-length row or button at send time, not at build time,
# so the copy has to be measured here or it is measured by a customer.
def u16(text):
    """What Meta counts: UTF-16 code units, so an emoji is two, not one."""
    return len(text.encode("utf-16-le")) // 2


def wa_lim(where, text, cap, what):
    if u16(text) > cap:
        fails.append("WhatsApp %s %s is %d chars (max %d): %r"
                     % (where, what, u16(text), cap, text))

wa_lim("menu", D.WA_MENU["button"], 20, "button")
for _t, _d in D.WA_MENU["rows"]:
    wa_lim("menu", _t, 24, "row title")
    wa_lim("menu", _d, 72, "row description")

for _f in D.WA_FLOWS:
    for _th in _f["threads"]:
        where = "%s/%s" % (_f["key"], _th["cap"].split(" ")[0])
        if not any(m["t"] == "end" for m in _th["msgs"]):
            fails.append("WhatsApp %s has no terminal state" % where)
        for m in _th["msgs"]:
            if m["t"] == "btn":
                if len(m["x"]) > 3:
                    fails.append("WhatsApp %s offers %d reply buttons (max 3)"
                                 % (where, len(m["x"])))
                for _b in m["x"]:
                    wa_lim(where, _b, 20, "reply button")
            elif m["t"] == "list":
                if len(m["rows"]) > 10:
                    fails.append("WhatsApp %s list has %d rows (max 10)"
                                 % (where, len(m["rows"])))
                for _t2, _d2 in m["rows"]:
                    wa_lim(where, _t2, 24, "row title")
                    wa_lim(where, _d2, 72, "row description")
            elif m["t"] == "in":
                wa_lim(where, m["x"], 1024, "body")
            elif m["t"] == "sms" and segments(len(fill(m["x"]))) > 2:
                fails.append("WhatsApp %s hands off an SMS of %d segments"
                             % (where, segments(len(fill(m["x"])))))

# ── no option drawn and left unanswered ───────────────────────────────────
# A reply button with nothing behind it is a promise, and whoever builds this
# would have to invent the other half. Either the option is pressed somewhere
# in its flow, or an end card says in words where it goes.
for _f in D.WA_FLOWS:
    offered, pressed, prose = set(), set(), []
    for _th in _f["threads"]:
        for m in _th["msgs"]:
            if m["t"] == "btn":
                offered.update(m["x"])
            elif m["t"] == "list":
                offered.update(t for t, _ in m["rows"])
            elif m["t"] == "out":
                pressed.add(m["x"])
            elif m["t"] in ("end", "note"):
                prose.append(m["x"].lower())
    blob = " ".join(prose)
    for _opt in sorted(offered - pressed):
        # The emoji is the label's decoration, not its name: prose that says
        # "Adams Arcade" has answered "\U0001F512 Adams Arcade".
        _bare = _opt.lstrip("".join(c for c in _opt if not c.isalnum())).strip().lower()
        if _opt.lower() not in blob and _bare and _bare not in blob:
            warns.append("WhatsApp %s offers %r and never answers it"
                         % (_f["key"], _opt))

for w in warns:
    print("  warn  %s" % w)
for f in fails:
    print("  FAIL  %s" % f)
print("lint: %d pages, %d touchpoints, %d WhatsApp paths, %d warnings, %d failures"
      % (len(pages), len(D.TOUCHPOINTS),
         sum(len(f["threads"]) for f in D.WA_FLOWS), len(warns), len(fails)))
sys.exit(1 if fails else 0)
