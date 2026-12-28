# -*- coding: utf-8 -*-
"""Generate the Pinned Communications surface. Run: _build/build.sh"""
import html
import math
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import data as D  # noqa: E402

OUT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
V = D.BUILD

TOKEN_RE = re.compile(r"\{\{(\w+)\}\}")
MARKER_RE = re.compile(r"\n\[([^\]]+)\]\s*$")
BUTTON_RE = re.compile(r"\[\s([^\]]+?)\s\]")


def e(s):
    return html.escape(str(s), quote=False)


def attr(s):
    """e() leaves quotes alone, which is fine in text and fatal in an
    attribute. The modal carries its note in one."""
    return html.escape(str(s), quote=True)


def split_marker(body):
    """Trailing '[−7 days]' line is a label for the rung, not part of the copy."""
    m = MARKER_RE.search(body)
    if not m:
        return body, None
    return body[: m.start()], m.group(1)


def fill(body):
    return TOKEN_RE.sub(lambda m: D.SAMPLES.get(m.group(1), m.group(1)), body)


def segments(n):
    if n <= 160:
        return 1
    return math.ceil(n / 153)


def tok_html(body):
    """Escape, then put tokens in mono so a reader sees what is variable."""
    out = e(body)
    out = TOKEN_RE.sub(lambda m: '<span class="tok">{{%s}}</span>' % m.group(1), out)
    return out


def buttons_html(body):
    return BUTTON_RE.sub(lambda m: '<span class="chip">%s</span>' % e(m.group(1)), tok_html(body))


def chips(channels):
    return "".join(
        '<span class="chip %s">%s</span>' % (D.CHANNEL_CLASS[c], D.CHANNEL_LABEL[c])
        for c in channels
    )


STATUS_WORD = D.STATUS_WORD


def badge(status):
    return '<span class="badge %s">%s</span>' % (status, STATUS_WORD[status])


# ── message rendering ────────────────────────────────────────────────────────

def render_sms(body, label="SMS"):
    body, marker = split_marker(body)
    n = len(fill(body))
    seg = segments(n)
    over = " over" if seg > 2 else ""
    cap = label + (" · " + marker if marker else "")
    return (
        '<div class="msg"><div class="msg-cap"><span class="lbl">%s</span>'
        '<span class="count%s">%d chars · %d segment%s</span></div>'
        '<div class="sms-bubble">%s</div></div>'
        % (e(cap), over, n, seg, "" if seg == 1 else "s", tok_html(body))
    )


def render_push(payload):
    title, body = payload
    tn, bn = len(fill(title)), len(fill(body))
    warn = " over" if (tn > 45 or bn > 110) else ""
    return (
        '<div class="msg"><div class="msg-cap"><span class="lbl">Push · lock screen</span>'
        '<span class="count%s">title %d · body %d</span></div>'
        '<div class="lock"><span class="ico"><i></i><i></i><i></i><i></i></span><span>'
        '<span class="l-app">Pinned Runner</span>'
        '<span class="l-title">%s</span><span class="l-body">%s</span></span></div></div>'
        % (warn, tn, bn, tok_html(title), tok_html(body))
    )


def render_in_app(payload):
    title, body = payload
    return (
        '<div class="msg"><div class="msg-cap"><span class="lbl">In-app</span></div>'
        '<div class="toast"><b>%s</b><p>%s</p></div></div>'
        % (tok_html(title), buttons_html(body).replace("\n", "<br>"))
    )


def render_email(payload):
    subject, body = payload
    return (
        '<div class="msg"><div class="msg-cap"><span class="lbl">Email</span></div>'
        '<div class="email"><div class="email-head"><span>Pinned · notifications@pinnedflow.app</span>'
        '<b>%s</b></div><div class="email-body">%s</div></div></div>'
        % (tok_html(subject), tok_html(body))
    )


def render_whatsapp(body):
    return render_sms(body, label="WhatsApp")


def render_msg(channel, payload):
    if channel == "sms":
        return render_sms(payload)
    if channel == "whatsapp":
        return render_whatsapp(payload)
    if channel == "push":
        return render_push(payload)
    if channel == "in_app":
        return render_in_app(payload)
    if channel == "email":
        return render_email(payload)
    raise ValueError(channel)


def render_old(old):
    if not old:
        return ""
    n = len(fill(old.split("\n— ")[0]))
    return (
        '<div class="msg"><div class="msg-cap"><span class="lbl">Live today</span>'
        '<span class="count">%d chars · %d segment%s</span></div>'
        '<div class="old">%s</div></div>'
        % (n, segments(n), "" if segments(n) == 1 else "s", tok_html(old))
    )


def render_tp(t):
    left = "".join(render_msg(c, p) for c, p in t["msgs"])
    right = []
    if t["old"]:
        right.append(render_old(t["old"]))
    if t["rules"]:
        right.append('<div class="msg"><span class="lbl">Rules</span><ul>%s</ul></div>'
                     % "".join("<li>%s</li>" % r for r in t["rules"]))
    notes = ""
    if t.get("review"):
        notes += ('<div class="tp-note team"><span class="nlbl">Review note</span>%s</div>'
                  % t["review"])
    if t.get("warmth"):
        notes += ('<div class="tp-note warm"><span class="nlbl">Warmth</span>%s</div>'
                  % e(t["warmth"]))
    notes += "".join('<div class="tp-note %s">%s</div>' % (kind, text) for kind, text in t["notes"])
    meta = []
    if t["key"]:
        meta.append('<span class="chip">%s</span>' % e(t["key"]))
    if t["hook"]:
        meta.append('<span class="chip">Hook · %s</span>' % e(t["hook"]))
    return """
<article class="tp" id="%(id)s">
  <div class="tp-head">
    <span class="tp-id">%(id)s</span>
    <span class="tp-title"><h3>%(name)s</h3><p>%(intent)s</p></span>
    <span class="tp-meta">%(badge)s<span class="chips">%(chips)s</span></span>
  </div>
  <div class="tp-body">
    <div class="kv">
      <div><b>Trigger</b><span>%(trigger)s</span></div>
      <div><b>Timing</b><span>%(timing)s</span></div>
      <div><b>Source</b><span>%(source)s</span></div>
    </div>
    <div class="chips" style="margin-top:14px">%(meta)s</div>
    %(notes)s
    <div class="tp-cols" style="margin-top:18px">
      <div>%(left)s</div>
      <div>%(right)s</div>
    </div>
  </div>
</article>""" % dict(
        id=e(t["id"]), name=e(t["name"]), intent=e(t["intent"]), badge=badge(t["status"]),
        chips=chips(t["channels"]), trigger=e(t["trigger"]), timing=e(t["timing"]),
        source=e(t["source"] or "—"), meta="".join(meta), notes=notes,
        left=left, right="".join(right))


# ── page shell ───────────────────────────────────────────────────────────────

HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<meta name="robots" content="noindex, nofollow">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,300;0,9..40,400;0,9..40,500;0,9..40,700;0,9..40,800;1,9..40,400&family=DM+Mono:wght@400;500&display=swap">
<link rel="stylesheet" href="assets/comms.css?v=%(v)d">
<link rel="icon" href="data:image/svg+xml,%%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%%3E%%3Crect width='32' height='32' fill='%%23C8005A'/%%3E%%3Cg fill='%%23fff'%%3E%%3Cpath d='M6 8h20l-3 5H9z'/%%3E%%3Cpath d='M8 15h16l-2.5 4.5h-11z'/%%3E%%3Cpath d='M10 21h12l-2 3.5h-8z'/%%3E%%3C/g%%3E%%3C/svg%%3E">
<script>
  // Theme choice is a per-device convenience; failure must never blank the page.
  try { var t = localStorage.getItem("pinned-comms-theme"); if (t) document.documentElement.dataset.theme = t; } catch (err) {}
</script>
</head>
<body>
"""

FOOT = """
<footer>
  <div class="wrap">
    <p><b>Pinned Communications</b> · drafted from the Communication Map and the live templates in pinned-core · %(updated)s</p>
    <p>Internal working document. Build %(v)d.</p>
  </div>
</footer>
<script>
  // On a narrow screen the left menu becomes a horizontal strip; put the page
  // you are on inside the visible part of it.
  (function () {
    var on = document.querySelector(".side-nav a.on"), bar = document.querySelector(".side-in");
    if (on && bar && bar.scrollWidth > bar.clientWidth) {
      bar.scrollLeft = on.offsetLeft - 90;
    }
  })();
  // ── Examples open here, not in a tab you then have to find again.
  (function () {
    var box = null, last = null;
    function build() {
      box = document.createElement("div");
      box.className = "mdl";
      box.innerHTML =
        '<div class="mdl-card" role="dialog" aria-modal="true" aria-labelledby="mdl-t">' +
          '<div class="mdl-head">' +
            '<div class="t"><span class="mdl-sub"></span><h3 id="mdl-t"></h3>' +
              '<span class="mdl-file"></span></div>' +
            '<div class="mdl-acts">' +
              '<a class="mdl-out" target="_blank" rel="noopener">Open in a tab</a>' +
              '<button class="mdl-x" type="button">Close</button>' +
            '</div>' +
          '</div>' +
          '<p class="mdl-note"></p>' +
          '<div class="mdl-body"></div>' +
        '</div>';
      document.body.appendChild(box);
      box.addEventListener("click", function (ev) {
        if (ev.target === box || ev.target.className === "mdl-x") { close(); }
      });
    }
    function close() {
      if (!box) { return; }
      box.classList.remove("on");
      box.querySelector(".mdl-body").innerHTML = "";   // stop the iframe loading
      document.body.classList.remove("mdl-open");
      if (last) { last.focus(); last = null; }
    }
    function open(a) {
      if (!box) { build(); }
      var href = a.getAttribute("href"),
          note = a.getAttribute("data-modal-note") || "",
          png  = /\.(png|jpe?g|gif|svg)$/i.test(href);
      box.querySelector(".mdl-sub").textContent = a.getAttribute("data-modal-sub") || "";
      box.querySelector("#mdl-t").textContent = a.getAttribute("data-modal-title") || "";
      box.querySelector(".mdl-file").textContent = href;
      box.querySelector(".mdl-out").setAttribute("href", href);
      var n = box.querySelector(".mdl-note");
      n.innerHTML = note;
      n.style.display = note ? "" : "none";
      box.querySelector(".mdl-body").innerHTML = png
        ? '<img alt="" src="' + href + '">'
        : '<iframe title="Preview" src="' + href + '" loading="lazy"></iframe>';
      box.classList.add("on");
      document.body.classList.add("mdl-open");
      box.querySelector(".mdl-x").focus();
    }
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest ? ev.target.closest("a[data-modal]") : null;
      if (!a) { return; }
      // Leave cmd/ctrl/middle-click alone — that is someone asking for a tab.
      if (ev.metaKey || ev.ctrlKey || ev.shiftKey || ev.altKey || ev.button !== 0) { return; }
      ev.preventDefault();
      last = a;
      open(a);
    });
    document.addEventListener("keydown", function (ev) {
      if (ev.key === "Escape" && box && box.classList.contains("on")) { close(); }
    });
  })();
  // ── the left rail: groups collapse, and remember ──
  (function () {
    var KEY = "pinned-comms-nav", shut = {};
    try { shut = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (err) { shut = {}; }
    function save() { try { localStorage.setItem(KEY, JSON.stringify(shut)); } catch (err) {} }
    document.querySelectorAll(".side-g").forEach(function (g) {
      var btn = g.querySelector("[data-grp]"), box = g.querySelector(".side-items");
      if (!btn || !box) { return; }
      var id = box.id, here = !!box.querySelector("a.on");
      // The group holding this page always opens, whatever was stored.
      var closed = !here && shut[id] === 1;
      function paint() {
        g.classList.toggle("shut", closed);
        btn.setAttribute("aria-expanded", closed ? "false" : "true");
      }
      paint();
      btn.addEventListener("click", function () {
        closed = !closed;
        shut[id] = closed ? 1 : 0;
        save();
        paint();
      });
    });
    // Which section of this page am I in? Light the matching sub-link.
    var subs = document.querySelectorAll(".side-subs a");
    if (!subs.length || !window.IntersectionObserver) { return; }
    var byId = {};
    subs.forEach(function (a) { byId[a.getAttribute("href").slice(1)] = a; });
    var seen = {};
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { seen[en.target.id] = en.isIntersecting; });
      var first = null;
      Object.keys(byId).forEach(function (id) { if (!first && seen[id]) { first = id; } });
      subs.forEach(function (a) {
        a.classList.toggle("here", a.getAttribute("href") === "#" + first);
      });
    }, { rootMargin: "-72px 0px -62%% 0px" });
    Object.keys(byId).forEach(function (id) {
      var el = document.getElementById(id);
      if (el) { io.observe(el); }
    });
  })();
  document.querySelectorAll("[data-themer]").forEach(function (b) {
    b.addEventListener("click", function () {
      var root = document.documentElement;
      var now = root.dataset.theme === "dark" ? "light" : "dark";
      root.dataset.theme = now;
      try { localStorage.setItem("pinned-comms-theme", now); } catch (err) {}
    });
  });
</script>
</body>
</html>
"""


SECS = []


def sidenav(current):
    """The tabs, vertically, with this page's own sections nested under it —
    so 'where is the SMS summary' is answered by looking, not by scrolling.
    Round twelve: each group is a disclosure button. The rail carries fifteen
    destinations now, which is more than a flat list can hold at a glance."""
    out = []
    for group, items in D.NAV_GROUPS:
        gid = slug(group)
        out.append(
            '<div class="side-g">'
            '<button class="side-grp" type="button" data-grp aria-expanded="true" '
            'aria-controls="g-%s"><span>%s</span>'
            '<svg class="side-caret" viewBox="0 0 12 12" aria-hidden="true">'
            '<path d="M3 4.5L6 7.5L9 4.5" fill="none" stroke="currentColor" stroke-width="1.7" '
            'stroke-linecap="round" stroke-linejoin="round"/></svg></button>'
            '<div class="side-items" id="g-%s">' % (gid, e(group), gid))
        for href, label in items:
            on = href == current
            out.append('<a href="%s"%s>%s</a>' % (
                href, ' class="on" aria-current="page"' if on else "", e(label)))
            if on and SECS:
                out.append('<span class="side-subs">%s</span>' % "".join(
                    '<a href="#%s">%s</a>' % (e(a), e(t)) for a, t in SECS))
        out.append('</div></div>')
    return """
<div class="shell">
<aside class="side"><div class="side-in">
  <a class="side-home" href="index.html"><span class="logomark sm"><span></span><span></span><span></span><span></span></span>Pinned Comms</a>
  <nav class="side-nav" aria-label="Sections">%s</nav>
  <button class="themer" type="button" data-themer>Theme</button>
</div></aside>
<main class="main">""" % "\n  ".join(out)


def page(filename, title, desc, body, current=None):
    out = HEAD % dict(title=e(title), desc=e(desc), v=V)
    if current:
        out += sidenav(current)
    out += body
    if current:
        out += "\n</main></div>"
    out += FOOT % dict(updated=D.UPDATED, v=V)
    with open(os.path.join(OUT, filename), "w") as fh:
        fh.write(out)
    del SECS[:]
    return filename


def phead(crumb, eyebrow, h1, lede=None):
    """Deliberately thin. The reviews said the old page intros were the thing
    standing between a reader and the summary they came for."""
    lede_html = '<p class="lede">%s</p>' % lede if lede else ""
    return """
<header class="phead"><div class="wrap">
  <p class="eyebrow">%s</p>
  <h1>%s</h1>
  <p class="phead-meta">%s</p>
  %s
</div></header>""" % (e(crumb), e(h1), e(eyebrow), lede_html)


def slug(title):
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")


def section(num, title, sub, body, anchor=None):
    a = anchor or slug(title)
    SECS.append((a, title))
    sub_html = '<p class="sec-sub">%s</p>' % sub if sub else ""
    return """
<section id="%s"><div class="wrap">
  <div class="sec-head"><span class="sec-num">%s</span><h2>%s</h2></div>
  %s
  <div class="rule"></div>
  %s
</div></section>""" % (a, e(num), e(title), sub_html, body)


WORDS = {7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}

CH_SHORT = {"sms": "SMS", "push": "Push", "in_app": "In-app", "email": "Email",
            "whatsapp": "WhatsApp", "retire": "None"}


def render_journey(lane_key):
    j = D.JOURNEYS.get(lane_key)
    if not j:
        return ""
    rows = []
    for st in j["steps"]:
        if st.get("grp"):
            rows.append('<div class="jgrp">%s</div>' % e(st["grp"]))
        cls = "jstep"
        if st["ch"] == "sms":
            cls += " is-sms"
        if st["ch"] == "retire" or st.get("flag") == "retire":
            cls += " is-retire"
        chip_cls = D.CHANNEL_CLASS.get(st["ch"], "")
        flag = ""
        if st.get("flag") == "open":
            flag = '<span class="flag">open question</span>'
        elif st.get("flag") == "retire":
            flag = '<span class="flag">retired</span>'
        rows.append(
            '<div class="%s"><span class="jn">%s</span>'
            '<span class="jwhen">%s</span>'
            '<span class="jch"><span class="chip %s">%s</span></span>'
            '<span class="jwhat">%s%s</span>'
            '<span class="jwhy">%s</span>'
            '<span class="jgo"><a href="#%s">%s &darr;</a></span></div>'
            % (cls, e(st["n"]), e(st["when"]), chip_cls, e(CH_SHORT.get(st["ch"], st["ch"])),
               tok_html(st["what"]), flag, e(st["why"]), e(st["tp"]), e(st["tp"])))
    return """
<div class="jrny">
  <div class="jrny-head"><h3>%s</h3><p>%s</p></div>
  %s
</div>""" % (e(j["headline"]), j["sub"], "\n  ".join(rows))


# ── the dispatch cases ───────────────────────────────────────────────────────

def _ids(pairs):
    out = []
    for tid, note in pairs:
        if tid == "\u2014":
            out.append('<span class="muted">%s</span>' % e(note))
        else:
            out.append('<a class="idchip" href="#%s">%s</a>%s'
                       % (e(tid), e(tid), (' <span class="muted">%s</span>' % e(note)) if note else ""))
    return " ".join(out)


def dispatch_rules(only=None):
    rs = [r for r in D.DISPATCH_RULES if only is None or r["n"] in only]
    return '<div class="grid g2">%s</div>' % "".join(
        '<div class="card accent-mag"><span class="sec-num">%s</span>'
        '<h3 style="margin-top:6px">%s</h3><p>%s</p></div>' % (e(r["n"]), e(r["t"]), r["p"])
        for r in rs)


def dispatch_table():
    blocks = []
    for g in D.DISPATCH:
        rows = "".join(
            '<tr><td><span class="act">%s</span><b>%s</b><span class="muted">%s</span></td><td>%s</td>'
            '<td class="id">%s</td><td class="id">%s</td><td class="id">%s</td></tr>'
            % (r.get("act", "&mdash;"), e(r["case"]), e(r["var"]), e(r["first"]),
               _ids(r["c1"]), _ids(r["c2"]), _ids(r["s"]))
            for r in g["rows"])
        blocks.append("""
<div class="card %s" style="padding:0;overflow:hidden">
  <div style="padding:20px 22px 0"><h3>%s</h3>
    <p class="tight" style="margin-top:6px"><b style="color:var(--text)">%s</b> %s</p></div>
  <div class="scroller" style="margin-top:16px"><table class="dtab">
  <thead><tr><th>They have to&hellip;</th><th>What the first SMS carries</th><th>1st SMS</th><th>2nd SMS</th><th>To the sender</th></tr></thead>
  <tbody>%s</tbody></table></div>
</div>""" % (g["colour"], e(g["title"]), g["who"], g["axis"], rows))
    return "".join(blocks)


def dispatch_sender():
    rows = "".join(
        '<tr><td><b>%s</b></td><td class="id">%s</td><td>%s</td>'
        '<td class="id"><span class="idchip no">%s</span></td><td>%s</td></tr>'
        % (e(r["case"]), _ids([(r["sms"], "")]), e(r["what"]), e(r["never"]), e(r["why"]))
        for r in D.DISPATCH_SENDER)
    return ("""
<div class="scroller"><table class="dtab">
<thead><tr><th>The booking</th><th>Sends</th><th>Saying</th><th>Never also</th><th>Why not</th></tr></thead>
<tbody>%s</tbody></table></div>""" % rows)


# ── pages ────────────────────────────────────────────────────────────────────

def by_lane(key):
    return [t for t in D.TOUCHPOINTS if t["lane"] == key]


def counts():
    c = {k: 0 for k in STATUS_WORD}
    for t in D.TOUCHPOINTS:
        c[t["status"]] += 1
    return c


def sms_steps(lane_key, path_only=False):
    j = D.JOURNEYS.get(lane_key)
    if not j:
        return []
    return [st for st in j["steps"]
            if st["ch"] == "sms" and not (path_only and st["off"])]


def matrix_rows(tps, link_page=None):
    rows = []
    for t in tps:
        href = "%s#%s" % (link_page or D.LANE_BY_KEY[t["lane"]]["page"], t["id"])
        rows.append(
            "<tr data-lane=\"%s\" data-status=\"%s\"><td class=\"id\"><a href=\"%s\">%s</a></td>"
            "<td><b>%s</b><span class=\"muted\">%s</span></td>"
            "<td>%s</td><td><span class=\"chips\">%s</span></td><td>%s</td>"
            "<td class=\"id\">%s</td></tr>"
            % (t["lane"], t["status"], href, e(t["id"]), e(t["name"]), e(t["trigger"]),
               e(t["timing"]), chips(t["channels"]), badge(t["status"]),
               e(t["key"] or "—")))
    return "\n".join(rows)


def build_index():
    c = counts()
    lanes = []
    for l in LANES_ORDERED:
        tps = by_lane(l["key"])
        items = "".join(
            '<li><b>%s</b> %s <em>%s</em></li>' % (e(t["id"]), e(t["name"]), e(" · ".join(D.CHANNEL_LABEL[x] for x in t["channels"])))
            for t in tps)
        lanes.append("""
<div class="lane %s">
  <div class="lane-head"><h3>%s</h3><a href="%s#journey">%d touchpoints · %d SMS →</a></div>
  <p style="padding:0 20px;color:var(--text-2);font-size:.93rem">%s</p>
  <ol>%s</ol>
</div>""" % (l["colour"], e(l["title"]), l["page"], len(tps),
             len(sms_steps(l["key"], True)), e(l["who"]), items))

    body = """
<header class="mast">
  <div class="mast-wedges"><i></i><i></i><i></i><i></i></div>
  <div class="wrap">
    <span class="logomark"><span></span><span></span><span></span><span></span></span>
    <p class="eyebrow">Communications &amp; messaging system</p>
    <h1>One voice, <em>every</em> parcel.</h1>
    <p class="lede">Every message Pinned sends to a sender, a receiver, a runner, a host or someone
      who has not signed up yet — what fires it, which channel carries it, what it says, and why.
      Drafted from the Communication Map and audited against the templates running in pinned-core today.</p>
    <div class="mast-facts">
      <div><b>%(total)d</b><small>touchpoints</small></div>
      <div><b>%(live)d</b><small>live today</small></div>
      <div><b>%(partial)d</b><small>partial</small></div>
      <div><b>%(gap)d</b><small>not built</small></div>
      <div><b>%(change)d</b><small>channel changes</small></div>
      <div><b>%(retire)d</b><small>retired</small></div>
      <div><b>%(defect)d</b><small>defects</small></div>
    </div>
  </div>
</header>
""" % dict(total=len(D.TOUCHPOINTS), **c)

    body += section("00", "Why this exists", None, """
<div class="grid g3">
  <div class="card accent-org">
    <span class="lbl">Evidence</span>
    <h3 style="margin-top:8px">%s</h3>
    <p>%s</p>
    <p><b style="color:var(--text)">%s</b></p>
  </div>
  <div class="card accent-mag">
    <span class="lbl">The philosophy</span>
    <h3 style="margin-top:8px">Great products are not an accident</h3>
    <p>A delivery business is judged on the messages far more often than on the deliveries. Most
      customers touch Pinned four times a year and read our SMS six times a week. The messages
      <i>are</i> the product for everyone who is not holding a parcel.</p>
    <p>Clarity and intuitiveness are not a tone of voice. They are a set of decisions taken once,
      written down, and then enforced in code: one event one message, one action per message,
      four rungs then silence, the code on its own line.</p>
    <p><a href="principles.html">The nine principles →</a></p>
  </div>
  <div class="card accent-flow">
    <span class="lbl">Round six · 1 November</span>
    <h3 style="margin-top:8px">The count was wrong, and the gate has three rails</h3>
    <p>Walked against the dev branch with the team building the receiver page. Two of this site's
      published rules did not survive it. <b>“Exactly two SMS”</b> was tidy and false: a business
      door delivery is three the first time, an individual send is four, and a free collection is
      two and never gets asked to rate anything. <b>The gate has three rails</b>, not two — an
      unpaid relocation holds the code on a parcel that owed nothing ten minutes earlier.</p>
    <p>Two live messages had no entry here at all: <b>C1e</b>, the drop SMS that is the present-tense
      half of the individual split, and <b>S7</b>, which tells a sender their receiver moved the
      delivery — the one message in the estate built inline instead of from a template.</p>
    <p><a href="receivers.html#journey">The real counts →</a> ·
       <a href="receivers.html#gate">The three rails →</a> ·
       <a href="gaps.html#open-questions">Fourteen open questions →</a></p>
  </div>
</div>""" % (e(D.EVIDENCE["title"]), D.EVIDENCE["body"], e(D.EVIDENCE["close"])))

    body += section("01", "How to read this", None, """
<div class="grid g4">
  <div class="card"><span class="lbl">Live</span><p class="tight">A template exists in
    <code>NotificationTemplate</code> and fires. The copy here is a rewrite of what is already sending.</p></div>
  <div class="card"><span class="lbl">Partial</span><p class="tight">Something fires, but it is
    missing a channel the map asks for, a rung in its ladder, or the point of the message.</p></div>
  <div class="card"><span class="lbl">Not built</span><p class="tight">The map asks for it, or the
    hook needs it, and nothing sends it today.</p></div>
  <div class="card"><span class="lbl">Defect</span><p class="tight">It fires, and what it does is
    wrong — a duplicate, a wrong token, or a notification that damages trust each time it lands.</p></div>
</div>
<p class="sec-sub" style="margin-top:20px">Character counts are measured with the longest realistic
  values filled in, not with the tokens left empty. An SMS that fits “Jay” and breaks on
  “Wanjiru” has not been written.</p>""")

    body += section("02", "The six lanes", None,
                    '<div class="grid g2">%s</div>' % "".join(lanes))

    body += section("03", "Every touchpoint", None, """
<div class="scroller"><table>
<thead><tr><th>ID</th><th>Touchpoint</th><th>Timing</th><th>Channels</th><th>Status</th><th>Template key</th></tr></thead>
<tbody>%s</tbody></table></div>""" % matrix_rows(D.TOUCHPOINTS))

    body += '<div class="wrap"><div class="endrule"></div></div>'
    return page("index.html", "Pinned Communications", SITE_DESC, body, "index.html")


def build_principles():
    body = phead("Voice", "How Pinned speaks",
                 "Nine principles, a warmth layer, and a contract every message signs",
                 "Clarity is not a style. It is the same four questions answered in the same order, "
                 "every time, in every channel.")

    cards = []
    for p in D.PRINCIPLES:
        cards.append("""
<div class="card">
  <span class="sec-num">%s</span>
  <h3 style="margin-top:6px">%s</h3>
  <p>%s</p>
  <div class="dd" style="margin-top:14px">
    <div class="y"><span class="lbl">Write this</span><span class="ex">%s</span></div>
    <div class="n"><span class="lbl">Not this</span><span class="ex">%s</span></div>
  </div>
</div>""" % (e(p["n"]), e(p["t"]), e(p["p"]), e(p["yes"]).replace("\n", "<br>"), e(p["no"])))
    body += section("01", "The principles", None, '<div class="grid">%s</div>' % "".join(cards))

    wcards = []
    for w in D.WARMTH_MOVES:
        wcards.append("""
<div class="card accent-mag">
  <span class="sec-num">%s</span>
  <h3 style="margin-top:6px">%s</h3>
  <p>%s</p>
  <div class="dd" style="margin-top:14px">
    <div class="y"><span class="lbl">Write this</span><span class="ex">%s</span></div>
    <div class="n"><span class="lbl">Not this</span><span class="ex">%s</span></div>
  </div>
</div>""" % (e(w["n"]), e(w["t"]), e(w["p"]), e(w["yes"]), e(w["no"])))
    budget = "".join('<div class="card"><span class="lbl">%s</span><p class="tight">%s</p></div>'
                     % (e(a), e(b)) for a, b in D.WARMTH_BUDGET)
    tr = D.TONE_REFERENCE
    tr_rules = "".join('<div class="card"><span class="lbl">%s</span><p class="tight">%s</p></div>'
                       % (e(a), b) for a, b in tr["rules"])
    body += section("02", "The reference", None,
                    '<div class="card accent-lock"><span class="lbl">%s</span>'
                    '<h3 style="margin-top:8px">%s</h3><p>%s</p></div>'
                    '<div class="grid g2" style="margin-top:16px">%s</div>'
                    % (e(tr["url"]), e(tr["title"]), e(tr["body"]), tr_rules),
                    anchor="tone")

    pos = D.POSITIONING
    pos_rules = "".join('<div class="card"><span class="lbl">%s</span><p class="tight">%s</p></div>'
                        % (e(a), e(b)) for a, b in pos["where"])
    body += section("03", "The warmth layer",
                    D.WARMTH_INTRO,
                    '<div class="grid g2">%s</div>'
                    '<h3 style="margin:38px 0 0">Where the warmth is allowed to go</h3>'
                    '<p class="sec-sub" style="margin-top:10px">Warmth spent everywhere is warmth nobody '
                    'feels. Each lane gets a short list of moments, and the messages in between stay plain.</p>'
                    '<div class="grid g4" style="margin-top:16px">%s</div>'
                    '<h3 style="margin:38px 0 0">The positioning line</h3>'
                    '<div class="card accent-mag" style="margin-top:16px">'
                    '<p style="font-size:1.5rem;font-weight:800;letter-spacing:-.02em;color:var(--text);margin:0">%s</p>'
                    '<p>%s</p></div>'
                    '<div class="grid g4" style="margin-top:16px">%s</div>'
                    % ("".join(wcards), budget, e(pos["line"]), e(pos["body"]), pos_rules),
                    anchor="warmth")

    rows = "".join(
        '<div class="card"><span class="lbl">%d. %s</span><p class="tight">%s</p></div>' % (i + 1, e(q), e(a))
        for i, (q, a) in enumerate(D.CONTRACT))
    body += section("04", "The clarity contract",
                    "Every Pinned message answers these four questions, in this order. A message that "
                    "cannot answer the third should not be sent.",
                    '<div class="grid g4">%s</div>' % rows)

    hooks = "".join(
        '<div><span class="n">%s</span><h4>%s</h4><p>%s</p></div>' % (e(h["n"]), e(h["t"]), e(h["p"]))
        for h in D.HOOK_FRAME)
    lane_hooks = []
    for l in LANES_ORDERED:
        h = l["hook"]
        lane_hooks.append("""
<div class="card %s">
  <h3>%s</h3>
  <div class="kv">
    <div><b>Trigger</b><span>%s</span></div>
    <div><b>Action</b><span>%s</span></div>
    <div><b>Reward</b><span>%s</span></div>
    <div><b>Investment</b><span>%s</span></div>
  </div>
</div>""" % (l["colour"], e(l["title"]), e(h["trigger"]), e(h["action"]), e(h["reward"]), e(h["investment"])))
    body += section("05", "The hook, applied",
                    "Trigger, action, variable reward, investment. Pinned already has genuine variable "
                    "rewards — the runner's payout, the host's weekly figure, the proof photo. None of "
                    "them are currently where the person looks.",
                    '<div class="hook">%s</div><div class="grid g2" style="margin-top:22px">%s</div>'
                    % (hooks, "".join(lane_hooks)))

    gl = "".join('<tr><td><b>%s</b></td><td>%s</td></tr>' % (e(a), e(b)) for a, b in D.GLOSSARY)
    body += section("06", "Words we do not use",
                    "Internal vocabulary leaks into customer copy whenever nobody writes it down.",
                    '<div class="scroller"><table><thead><tr><th>Inside Pinned</th>'
                    '<th>What the customer reads</th></tr></thead><tbody>%s</tbody></table></div>' % gl)
    body += '<div class="wrap"><div class="endrule"></div></div>'
    return page("principles.html", "Voice · Pinned Communications",
                "The principles, the clarity contract and the hook framework.", body,
                "principles.html")


def build_channels():
    body = phead("Channels & rules", "What each channel is for",
                 "Six channels, eight laws",
                 "A channel is a job, not a copy of the message. “(sms, email, in-app)” in the map "
                 "means three different jobs — not the same sentence three times.")

    cards = []
    for c in D.CHANNELS:
        cards.append("""
<div class="card">
  <span class="chips"><span class="chip %s">%s</span></span>
  <h3 style="margin-top:10px">%s</h3>
  <div class="kv">
    <div><b>Use for</b><span>%s</span></div>
    <div><b>Never for</b><span>%s</span></div>
  </div>
  <span class="lbl" style="margin-top:16px">Rules</span>
  <ul>%s</ul>
</div>""" % (D.CHANNEL_CLASS[c["k"]], D.CHANNEL_LABEL[c["k"]], e(c["role"]), e(c["use"]), e(c["avoid"]),
             "".join("<li>%s</li>" % r for r in c["rules"])))
    body += section("01", "Channel doctrine", None, '<div class="grid g2">%s</div>' % "".join(cards))

    laws = "".join(
        '<div class="card accent-mag"><span class="sec-num">%02d</span><h3 style="margin-top:6px">%s</h3><p>%s</p></div>'
        % (i + 1, e(l["t"]), l["p"]) for i, l in enumerate(D.LAWS))
    body += section("02", "The %s laws" % WORDS.get(len(D.LAWS), len(D.LAWS)),
                    "These are the decisions that stop the estate drifting back into noise. Each one is "
                    "enforceable in <code>Notifications::DispatchWorker</code> rather than trusted to "
                    "whoever writes the next template.",
                    '<div class="grid g2">%s</div>' % laws)

    body += section("03", "The escalation ladder",
                    "Every reminder sequence uses the same four rungs. Tone escalates by specificity, "
                    "never by volume, and nothing follows the fourth.",
                    """
<div class="grid g4">
  <div class="card accent-flow"><span class="lbl">Rung 1 · neutral</span>
    <p class="tight">State the fact and the opening hours. Mention no charge, because none applies.</p>
    <span class="ex" style="display:block;font-family:var(--mono);font-size:.84rem;background:var(--sunk);padding:9px 11px;border-radius:3px;margin-top:10px">Your parcel is still at Shell Kileleshwa, open until 21:00.</span></div>
  <div class="card accent-lock"><span class="lbl">Rung 2 · specific</span>
    <p class="tight">Name the deadline, the rate that follows it, and the alternative.</p>
    <span class="ex" style="display:block;font-family:var(--mono);font-size:.84rem;background:var(--sunk);padding:9px 11px;border-radius:3px;margin-top:10px">Free storage ends Fri 18:00. After that: Ksh 50/hr.</span></div>
  <div class="card accent-org"><span class="lbl">Rung 3 · consequence</span>
    <p class="tight">The charge has started. Say how to stop it in the same line.</p>
    <span class="ex" style="display:block;font-family:var(--mono);font-size:.84rem;background:var(--sunk);padding:9px 11px;border-radius:3px;margin-top:10px">Ksh 50/hr, Ksh 1,250 so far. It stops the moment you collect.</span></div>
  <div class="card accent-ink"><span class="lbl">Rung 4 · final</span>
    <p class="tight">A fact already in motion, a total, and a human to talk to. Then silence.</p>
    <span class="ex" style="display:block;font-family:var(--mono);font-size:.84rem;background:var(--sunk);padding:9px 11px;border-radius:3px;margin-top:10px">Last day: it goes back to the sender today.</span></div>
</div>""")

    sc = D.STORAGE_CLOCK
    sc_rules = "".join('<div class="card"><span class="lbl">%s</span><p class="tight">%s</p></div>'
                       % (e(a), b) for a, b in sc["rules"])
    body += section("04", "The storage clock",
                    "The one fact that most copy on this site depends on, and the easiest to get wrong.",
                    '<div class="card accent-org"><h3>%s</h3><p>%s</p></div>'
                    '<div class="grid g2" style="margin-top:16px">%s</div>'
                    % (e(sc["headline"]), sc["body"], sc_rules),
                    anchor="storage")

    toks = "".join('<tr><td class="id">{{%s}}</td><td>%s</td></tr>' % (e(k), e(v))
                   for k, v in sorted(D.SAMPLES.items()))
    body += section("05", "Tokens",
                    "The value in the right column is what the character counts on this site are measured "
                    "with — the longest realistic value, not a short one.",
                    '<div class="scroller"><table><thead><tr><th>Token</th><th>Measured as</th></tr>'
                    '</thead><tbody>%s</tbody></table></div>' % toks)
    body += '<div class="wrap"><div class="endrule"></div></div>'
    return page("channels.html", "Channels & rules · Pinned Communications",
                "Channel doctrine, the eight laws, the escalation ladder and the token set.", body,
                "channels.html")


def build_lane(lane):
    key = lane["key"]
    tps = by_lane(key)
    h = lane["hook"]
    n_path, n_all = len(sms_steps(key, True)), len(sms_steps(key))
    budget = D.JOURNEYS.get(key, {}).get("budget") or \
        "%d SMS on a journey that works" % n_path
    body = phead("The lanes",
                 "%d touchpoints · %s · %d more only when something goes wrong"
                 % (len(tps), budget, n_all - n_path),
                 lane["title"])

    body += section("01", "The SMS journey",
                    "Every moment in order, grouped, and the channel that carries it. Highlighted rows "
                    "cost an SMS — <b>%s</b> — and everything unhighlighted is a deliberate decision "
                    "not to spend one. The arrow on the right of each row jumps to the copy."
                    % budget,
                    render_journey(key), anchor="journey")

    if key == "receiver":
        body += section("02", "Which message fires, and when",
                        D.DISPATCH_INTRO,
                        dispatch_rules(only=("01", "02", "03"))
                        + '<div class="grid" style="margin-top:22px">%s</div>' % dispatch_table()
                        + '<div class="card accent-org" style="margin-top:22px"><p>%s</p></div>'
                        % D.DISPATCH_NOTE,
                        anchor="cases")
        body += section("03", "The gate", D.GATE_INTRO,
                        '<div class="grid g2">%s</div>' % "".join(
                            '<div class="card"><span class="lbl">%s</span><p class="tight">%s</p></div>'
                            % (e(g["t"]), g["p"]) for g in D.GATE_RAILS),
                        anchor="gate")
    elif key == "sender":
        body += section("02", "Which message fires, and when",
                        "A sender is told what to do with the parcel exactly once. Which message that "
                        "is depends on one thing only: whether a runner is coming to them.",
                        dispatch_rules(only=("04",))
                        + '<div style="margin-top:22px">%s</div>' % dispatch_sender(),
                        anchor="cases")

    nxt = iter({"receiver": ["04", "05"], "sender": ["03", "04"]}.get(key, ["02", "03"]))
    body += section(next(nxt), "What they are here for", e(lane["who"]), """
<div class="grid g2">
  <div class="card %s"><span class="lbl">The job they hire Pinned for</span>
    <h3 style="margin-top:8px">%s</h3>
    <p>Every message on this page is judged against that sentence. If it does not help with
      it, or protect it, it should not be sent.</p></div>
  <div class="card"><span class="lbl">The hook</span>
    <div class="kv">
      <div><b>Trigger</b><span>%s</span></div>
      <div><b>Action</b><span>%s</span></div>
      <div><b>Reward</b><span>%s</span></div>
      <div><b>Investment</b><span>%s</span></div>
    </div></div>
</div>""" % (lane["colour"], e(lane["job"]), e(h["trigger"]), e(h["action"]),
             e(h["reward"]), e(h["investment"])))

    stages, seen = [], []
    for t in tps:
        if t["stage"] not in seen:
            seen.append(t["stage"])
    for stage in seen:
        items = "".join(render_tp(t) for t in tps if t["stage"] == stage)
        stages.append('<h3 class="stage">%s</h3>%s' % (e(stage), items))
    body += section(next(nxt), "Touchpoints", None, "".join(stages))
    body += '<div class="wrap"><div class="endrule"></div></div>'
    return page(lane["page"], "%s · Pinned Communications" % lane["title"],
                "Every Pinned message to %s." % lane["title"].lower(), body, lane["page"])


def build_email():
    body = phead("Foundations", "Three senders, one voice", "Email",
                 D.EMAIL_LEDE)

    cards = "".join("""
<div class="card %s">
  <span class="lbl">%s</span>
  <p class="tight" style="margin-top:8px;color:var(--text)"><b>%s</b></p>
  <div class="kv" style="margin-top:14px">
    <div><b>Template</b><span>%s</span></div>
    <div><b>Limit</b><span>%s</span></div>
    <div><b>So</b><span>%s</span></div>
  </div>
</div>""" % (x["colour"], e(x["k"]), e(x["who"]), x["tmpl"], x["cant"], x["do"])
        for x in D.EMAIL_SURFACES)
    body += section("01", "Where mail comes from",
                    "Three composition surfaces, and only two of them can share a template. "
                    "Knowing which is which is the whole of the consistency question.",
                    '<div class="grid">%s</div>'
                    '<div class="card accent-mag" style="margin-top:22px">'
                    '<h3>%s</h3><p>%s</p></div>'
                    % (cards, e(D.EMAIL_ANSWER["t"]), D.EMAIL_ANSWER["p"]),
                    anchor="senders")

    dns = "".join('<tr><td><b>%s</b></td><td>%s</td></tr>' % (a, b)
                  for a, b in D.EMAIL_DNS["rows"])
    body += section("02", "What is actually configured",
                    "Rules are cheap and DNS is not. This is the live state, and two of the "
                    "brief's pre-send items turn out to be build items rather than checks.",
                    '<div class="card accent-org"><h3>%s</h3><p>%s</p></div>'
                    '<div class="scroller" style="margin-top:18px"><table class="dtab">'
                    '<thead><tr><th>Record</th><th>State</th></tr></thead>'
                    '<tbody>%s</tbody></table></div>'
                    % (e(D.EMAIL_DNS["headline"]), D.EMAIL_DNS["body"], dns),
                    anchor="dns")

    d = D.EMAIL_DMARC
    dnotes = "".join('<div class="card"><span class="lbl">%s</span><p class="tight">%s</p></div>'
                     % (a, b) for a, b in d["notes"])
    body += section("03", "Publish this",
                    d["body"],
                    """
<div class="card accent-mag">
  <h3>%s</h3>
  <div class="kv" style="margin-top:14px">
    <div><b>Name</b><span><code>%s</code></span></div>
    <div><b>Type</b><span><code>%s</code></span></div>
  </div>
  <span class="lbl" style="margin-top:16px">Value</span>
  <div class="sms-bubble" style="margin-top:8px;word-break:break-word">%s</div>
</div>
<div class="grid g2" style="margin-top:22px">%s</div>"""
                    % (e(d["headline"]), e(d["name"]), e(d["rtype"]), e(d["value"]), dnotes),
                    anchor="dmarc")

    cls = "".join("""
<div class="card %s">
  <h3>%s</h3>
  <div class="kv" style="margin-top:12px">
    <div><b>Examples</b><span>%s</span></div>
    <div><b>Unsubscribe</b><span>%s</span></div>
    <div><b>From</b><span>%s</span></div>
    <div><b>Domain</b><span>%s</span></div>
  </div>
</div>""" % (x["colour"], e(x["k"]), e(x["ex"]), e(x["unsub"]), x["frm"], x["dom"])
        for x in D.EMAIL_CLASSES)
    body += section("04", "Three sending classes",
                    "They differ for legal and deliverability reasons, not visual ones. Same shell "
                    "for all three.",
                    '<div class="grid g3">%s</div>'
                    '<div class="card accent-mag" style="margin-top:22px">'
                    '<h3>%s</h3><p>%s</p>'
                    '<div class="kv" style="margin-top:14px">'
                    '<div><b>The mailbox</b><span>%s</span></div>'
                    '<div><b>Answered</b><span>%s</span></div>'
                    '</div></div>'
                    % (cls, e(D.EMAIL_MAILBOX["t"]), D.EMAIL_MAILBOX["p"],
                       D.EMAIL_MAILBOX["box"], D.EMAIL_MAILBOX["hours"]),
                    anchor="classes")

    rules = "".join(
        '<div class="card accent-mag"><span class="sec-num">%02d</span>'
        '<h3 style="margin-top:6px">%s</h3><p>%s</p></div>' % (i + 1, e(r["t"]), r["p"])
        for i, r in enumerate(D.EMAIL_RULES))
    body += section("05", "The rules", None, '<div class="grid g2">%s</div>' % rules,
                    anchor="rules")

    mk = "".join('<tr><td><b>%s</b></td><td>%s</td></tr>' % (a, e(b)) for a, b in D.EMAIL_MARKUP)
    body += section("06", "Why the markup looks like 2004",
                    "Do not modernise it. Each of these is load-bearing, and a developer who "
                    "tidies one of them breaks a client they are not testing in.",
                    '<div class="scroller"><table class="dtab"><thead><tr><th>What</th>'
                    '<th>Why it is there</th></tr></thead><tbody>%s</tbody></table></div>' % mk,
                    anchor="markup")

    kit = []
    for r in D.EMAIL_KIT_ROWS:
        acts = []
        if r["preview"]:
            acts.append('<a class="kact" href="%s" target="_blank" rel="noopener" data-modal '
                        'data-modal-title="%s" data-modal-sub="Preview" data-modal-note="%s">'
                        'Preview</a>'
                        % (r["preview"], attr(r["title"]), attr(r.get("note", ""))))
        if r["source"]:
            acts.append('<a class="kact" href="%s" target="_blank" rel="noopener" data-modal '
                        'data-modal-title="%s" data-modal-sub="Source" data-modal-note="%s">'
                        'Source</a>'
                        % (r["source"], attr(r["title"]), attr(D.EMAIL_SOURCE_NOTE)))
        acts.append('<a class="kact dl" href="%s" download>Download</a>' % r["file"])
        kit.append("""
<div class="card">
  <span class="lbl">%s</span>
  <h3 style="margin-top:8px">%s</h3>
  <p class="tight" style="margin-top:8px">%s</p>
  <div class="kv" style="margin-top:12px"><div><b>Lands in</b><span>%s</span></div></div>
  <div class="kacts">%s</div>
</div>""" % (e(r["file"]), e(r["title"]), r["what"], r["dest"], "".join(acts)))

    body += section("07", "The kit",
                    "Three things for each artefact: see it rendered, read the markup, take the "
                    "file. <b>Source</b> opens the markup as plain text, because a browser asked "
                    "for an email renders it instead of showing it.",
                    """
<div class="card accent-mag">
  <h3>Everything, in one file</h3>
  <p>%s</p>
  <div class="kacts"><a class="kact dl big" href="email/pinned-email-kit.zip" download>Download the kit &nbsp;·&nbsp; %.0f KB</a></div>
</div>
<div class="grid g2" style="margin-top:22px">%s</div>
<p class="sec-sub" style="margin-top:20px">The brief at
  <a href="email/src/IMPLEMENTATION.md.txt" target="_blank" rel="noopener" data-modal
     data-modal-title="The brief" data-modal-sub="IMPLEMENTATION.md">email/IMPLEMENTATION.md</a>
  is canonical for
  <b>destinations</b>; this page is canonical for <b>rules</b>. Stating a rule in both places is
  how the two drift.</p>"""
                    % (D.EMAIL_KIT_NOTE, globals().get("KIT_BYTES", 0) / 1024.0, "".join(kit)),
                    anchor="artefacts")

    chk = "".join('<div class="card"><span class="lbl">%s</span><p class="tight">%s</p></div>'
                  % (a, b) for a, b in D.EMAIL_CHECKLIST)
    body += section("08", "Before the first send", None,
                    '<div class="grid g2">%s</div>' % chk, anchor="checklist")
    body += '<div class="wrap"><div class="endrule"></div></div>'
    return page("email.html", "Email · Pinned Communications",
                "How Pinned sends email: three surfaces, three classes, one shell.", body,
                "email.html")


def build_library():
    body = phead("Copy library", "%d touchpoints, every channel" % len(D.TOUCHPOINTS),
                 "The library",
                 "One table of everything Pinned sends. Filter by lane or status; each ID links to "
                 "the full copy, the live version and the rules behind it.")
    lane_btns = "".join('<button class="themer" data-f="lane" data-v="%s">%s</button>' % (l["key"], e(l["title"]))
                        for l in LANES_ORDERED)
    status_btns = "".join('<button class="themer" data-f="status" data-v="%s">%s</button>' % (k, v)
                          for k, v in STATUS_WORD.items())
    body += section("01", "Everything, in one table", None, """
<div class="chips" style="gap:8px;margin-bottom:6px">
  <button class="themer" data-f="all" data-v="all">All %d</button>%s
</div>
<div class="chips" style="gap:8px">%s</div>
<div class="scroller"><table id="lib">
<thead><tr><th>ID</th><th>Touchpoint</th><th>Timing</th><th>Channels</th><th>Status</th><th>Template key</th></tr></thead>
<tbody>%s</tbody></table></div>
<script>
  var rows = Array.prototype.slice.call(document.querySelectorAll("#lib tbody tr"));
  document.querySelectorAll("[data-f]").forEach(function (b) {
    b.addEventListener("click", function () {
      var f = b.dataset.f, v = b.dataset.v;
      rows.forEach(function (r) {
        r.style.display = (f === "all" || r.dataset[f] === v) ? "" : "none";
      });
    });
  });
</script>""" % (len(D.TOUCHPOINTS), lane_btns, status_btns, matrix_rows(D.TOUCHPOINTS)))

    rewrites = [t for t in D.TOUCHPOINTS if t["old"]]
    cards = []
    for t in rewrites:
        new_sms = [p for c, p in t["msgs"] if c in ("sms", "whatsapp")]
        after = "".join(render_sms(p) for p in new_sms) if new_sms else \
            "".join(render_msg(c, p) for c, p in t["msgs"])
        cards.append("""
<div class="card">
  <div class="tp-head" style="background:transparent;border:0;padding:0 0 12px">
    <span class="tp-id">%s</span>
    <span class="tp-title"><h3>%s</h3><p>%s</p></span>
    <span class="tp-meta">%s</span>
  </div>
  <div class="tp-cols">
    <div>%s</div>
    <div>%s</div>
  </div>
  <p style="margin-top:10px"><a href="%s#%s">Rules and channels →</a></p>
</div>""" % (e(t["id"]), e(t["name"]), e(t["intent"]), badge(t["status"]),
             render_old(t["old"]), after, D.LANE_BY_KEY[t["lane"]]["page"], e(t["id"])))
    body += section("02", "Rewrites, side by side",
                    "%d of the live templates change. None of them need a migration — every one is a "
                    "<code>body</code> edit against an existing <code>NotificationTemplate</code> key."
                    % len(rewrites),
                    '<div class="grid">%s</div>' % "".join(cards))
    body += '<div class="wrap"><div class="endrule"></div></div>'
    return page("library.html", "Copy library · Pinned Communications",
                "Every Pinned message, with the live version beside the rewrite.", body,
                "library.html")


def build_gaps():
    c = counts()
    body = phead("Build order", "From map to shipped", "What to build, in what order",
                 "Four weeks, smallest blast radius first: stop the damage, rewrite what already "
                 "fires, close the map's gaps, then make the system enforce its own rules.")
    body += """
<div class="wrap"><div class="stats">
  <div><b>%(total)d</b><small>touchpoints</small></div>
  <div><b>%(live)d</b><small>live today</small></div>
  <div><b>%(partial)d</b><small>partial</small></div>
  <div><b>%(gap)d</b><small>not built</small></div>
  <div><b>%(change)d</b><small>channel changes</small></div>
  <div class="hot"><b>%(defect)d</b><small>defects</small></div>
</div></div>""" % dict(total=len(D.TOUCHPOINTS), **c)

    pvp = "".join(
        '<div class="card"><h3>%s</h3><p>%s</p><p style="color:var(--text)">%s</p></div>'
        % (e(x["t"]), x["p"], x["v"]) for x in D.PACK_VS_PAGE)
    body += section("01", "The pack against the page",
                    "The receiver pack and the live receiver page disagreed in six places. The page wins "
                    "on voice, because it is the surface the receiver is holding when the SMS arrives; "
                    "the pack wins on triggers, because operations knows what fires when.",
                    '<div class="grid g2">%s</div>' % pvp,
                    anchor="packvspage")

    changes = [t for t in D.TOUCHPOINTS if t["status"] in ("change", "retire")]
    srcs = "".join('<div><b>%s</b><p>%s</p></div>' % (e(a), e(b)) for a, b in D.REVIEW_SOURCES)
    body += section("02", "What the reviews changed",
                    "Three documents and an annotated screenshot came back from the team on 13 October. "
                    "Every channel decision below is theirs; the copy follows their wording wherever they "
                    "wrote it.",
                    '<div class="srcs">%s</div>'
                    '<div class="scroller" style="margin-top:22px"><table><thead><tr><th>ID</th>'
                    '<th>Touchpoint</th><th>Timing</th><th>Channels now</th><th>Status</th>'
                    '<th>Template key</th></tr></thead><tbody>%s</tbody></table></div>'
                    % (srcs, matrix_rows(changes)))

    qs = "".join('<div><span class="who">%s</span><h4>%s</h4><p>%s</p></div>'
                 % (e(q["who"]), e(q["q"]), e(q["why"])) for q in D.OPEN_QUESTIONS)
    body += section("03", "Open questions",
                    "Decisions that are not ours to make. Each one blocks copy that is otherwise "
                    "written and ready.",
                    '<div class="qs">%s</div>' % qs)

    weeks = []
    for w in D.BUILD_ORDER:
        items = "".join(
            ('<li>%s</li>' % i[1]) if i[0] == "\u2014" else ('<li><b>%s</b> — %s</li>' % (e(i[0]), i[1]))
            for i in w["items"])
        weeks.append('<div class="card accent-mag"><span class="lbl">%s</span>'
                     '<h3 style="margin-top:8px">%s</h3><ul>%s</ul></div>'
                     % (e(w["w"]), e(w["t"]), items))
    body += section("04", "Four weeks", None, '<div class="grid g2">%s</div>' % "".join(weeks))

    defects = [t for t in D.TOUCHPOINTS if t["status"] == "defect"]
    body += section("05", "The defects",
                    "Not copy preferences. Each one is doing measurable damage every day it ships.",
                    "".join(render_tp(t) for t in defects))

    gaps = [t for t in D.TOUCHPOINTS if t["status"] == "gap"]
    body += section("06", "Not built",
                    "%d touchpoints the map asks for, or the hook needs, that nothing sends today."
                    % len(gaps),
                    '<div class="scroller"><table><thead><tr><th>ID</th><th>Touchpoint</th>'
                    '<th>Timing</th><th>Channels</th><th>Status</th><th>Template key</th></tr></thead>'
                    '<tbody>%s</tbody></table></div>' % matrix_rows(gaps))

    notes = "".join('<div class="kv"><div><b style="min-width:230px">%s</b><span>%s</span></div></div>'
                    % (a, b) for a, b in D.CODE_NOTES)
    body += section("07", "Where this lands in the code",
                    "Nothing here needs a new messaging stack. The seams already exist.",
                    '<div class="card">%s</div>' % notes)
    body += '<div class="wrap"><div class="endrule"></div></div>'
    return page("gaps.html", "Build order · Pinned Communications",
                "The defects, the gaps and a four-week build order.", body, "gaps.html")


LANES_ORDERED = D.LANES
SITE_DESC = ("Every message Pinned sends — senders, receivers, runners, hosts, admin and prospects — "
             "with the copy, the rules and the build order.")


EMAIL_KIT = [
    ("pinned-email-template.html", "The shell"),
    ("pinned-email-blocks.html", "Seven blocks"),
    ("psv-pitch.html", "Worked example"),
    ("IMPLEMENTATION.md", "Implementation brief"),
    ("assets/pinned-email-logo-light.png", "Logo · light"),
    ("assets/pinned-email-logo-dark.png", "Logo · dark"),
]

# The three that are HTML and therefore previewable. IMPLEMENTATION.md reads
# fine as text and the logos are already images.
EMAIL_PREVIEWABLE = [k for k, _ in EMAIL_KIT if k.endswith(".html")]

KIT_README = """Pinned email kit
================

The rules are NOT in this archive. They are on the Email page:

    https://pinnedcomms.netlify.app/email.html

That page is canonical for rules; IMPLEMENTATION.md in here is canonical for
destinations — which file goes to which repo. Stating a rule in both places is
how the two drift.

Contents
--------
  pinned-email-template.html   the shell  -> app/views/layouts/mailer.html.erb
  pinned-email-blocks.html     7 blocks   -> the Messaging Centre composer
  psv-pitch.html               example    -> AdminApi.messaging.templates
  IMPLEMENTATION.md            where each piece goes, and the merge tokens
  assets/*.png                 the lockup at 2x -> a stable HTTPS path

Before you edit the HTML
------------------------
Read https://pinnedcomms.netlify.app/email.html#markup first. The tables, the
inline CSS, the MSO conditional block and the VML button are load-bearing —
each one is there for a client you are probably not testing in.

Generated from the pinned-comms surface, build %d.
"""


def build_email_previews():
    """A third copy of each HTML artefact, with every {{token}} filled.

    The shell and the blocks are unreadable as a preview — they are nothing but
    placeholders, which is exactly what the developer wants from the file they
    take away. Rather than compromise one job for the other, the build renders
    a separate preview. Source and Download still serve the real file.
    """
    out_dir = os.path.join(OUT, "email", "preview")
    os.makedirs(out_dir, exist_ok=True)
    made = []
    for rel in EMAIL_PREVIEWABLE:
        raw = open(os.path.join(OUT, "email", rel)).read()
        tokens = dict(D.EMAIL_PREVIEW_TOKENS,
                      **D.EMAIL_PREVIEW_OVERRIDES.get(rel, {}))
        for k, v in tokens.items():
            raw = raw.replace("{{%s}}" % k, v)
        # The preview sits one folder deeper, so a path the artefact resolves
        # from email/ has to climb back out.
        raw = raw.replace('src="./assets/', 'src="../assets/')
        left = re.findall(r"\{\{[a-z_0-9]+\}\}", raw)
        if left:
            raise SystemExit("preview %s has unfilled tokens: %s"
                             % (rel, ", ".join(sorted(set(left)))))
        with open(os.path.join(out_dir, rel), "w") as fh:
            fh.write(raw)
        made.append(rel)
    return made


def build_email_kit():
    """Plain-text copies so the markup is readable in a browser, and one zip so
    a developer takes the whole thing in a click rather than six."""
    import zipfile
    src_dir = os.path.join(OUT, "email", "src")
    os.makedirs(src_dir, exist_ok=True)
    written = []
    for rel, _ in EMAIL_KIT:
        if rel.endswith(".png"):
            continue
        raw = open(os.path.join(OUT, "email", rel)).read()
        name = rel.replace("/", "-") + ".txt"
        with open(os.path.join(src_dir, name), "w") as fh:
            fh.write(raw)
        written.append(name)

    # Fixed timestamps, or every build rewrites the archive and git sees churn.
    zpath = os.path.join(OUT, "email", "pinned-email-kit.zip")
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        def add(arcname, data):
            info = zipfile.ZipInfo(arcname, date_time=(2026, 11, 10, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
        add("README.txt", KIT_README % V)
        for rel, _ in EMAIL_KIT:
            mode = "rb" if rel.endswith(".png") else "r"
            with open(os.path.join(OUT, "email", rel), mode) as fh:
                add(rel, fh.read())
    return written, os.path.getsize(zpath)



# ── WhatsApp: the billboard's other end ───────────────────────────────────

SIM_JS = r"""
(function () {
  var root = document.querySelector('[data-sim]');
  if (!root) return;
  var D = JSON.parse(document.getElementById('sim-data').textContent);
  var body = root.querySelector('[data-body]');
  var trail = root.querySelector('[data-trail]');
  var note = root.querySelector('[data-note]');
  var field = root.querySelector('[data-field]');
  var clock = root.querySelector('[data-clock]');
  var ooh = root.querySelector('[data-ooh]');
  var path = [];

  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function br(s) { return esc(s).split('\n').join('<br>'); }
  function u16(s) { return s.length; }  // JS strings are already UTF-16

  function msg(m) {
    if (m.t === 'in')   return '<div class="wa-b in">' + br(m.x) + '</div>';
    if (m.t === 'pin')  return '<p class="wa-k">Location message</p>' +
        '<div class="wa-b in wa-map"><span class="wa-strip"></span>' + esc(m.x) + '</div>';
    if (m.t === 'sms')  return '<div class="wa-sms"><span class="lbl">Leaves WhatsApp ' +
        '&middot; SMS from PINNED</span><p>' + br(m.x) + '</p></div>';
    if (m.t === 'human') return '<p class="wa-join">' + esc(m.x) + '</p>';
    if (m.t === 'note') return '<p class="ph-note">' + esc(m.x) + '</p>';
    return '';
  }
  function out(x, kind) {
    if (kind === 'loc') {
      return '<div class="wa-out"><div class="wa-b out wa-map">' +
        '<span class="wa-strip"></span>Location shared</div>' +
        '<span class="wa-src">shared</span></div>';
    }
    return '<div class="wa-out"><div class="wa-b out">' + br(x) + '</div>' +
      '<span class="wa-src">' + (kind === 'typed' ? 'typed' : 'tapped') + '</span></div>';
  }

  function target(k) {
    var n = D.nodes[k];
    if (ooh.checked && n && n.ooh) return n.ooh;
    return k;
  }

  function optionBlock(node) {
    var btns = [], rows = [], typed = [], loc = null, cta = null;
    node.opts.forEach(function (o, i) {
      if (o.k === 'row') rows.push([o, i]);
      else if (o.k === 'typed') typed.push([o, i]);
      else if (o.k === 'loc') loc = [o, i];
      else if (o.k === 'cta') cta = [o, i];
      else btns.push([o, i]);
    });
    var h = '';
    if (rows.length) {
      h += '<p class="wa-k">List message</p><div class="wa-sheet">' +
        (node.sheet ? '<p class="wa-sheet-t">' + esc(node.sheet) + '</p>' : '') +
        rows.map(function (r) {
          return '<button type="button" class="wa-row" data-opt="' + r[1] + '"><b>' +
            esc(r[0].x) + '</b><i>' + esc(r[0].d) + '</i></button>';
        }).join('') + '</div>';
    }
    if (loc) {
      h += '<p class="wa-k">Location request</p><div class="wa-btns">' +
        '<button type="button" class="wa-btn wa-loc" data-opt="' + loc[1] + '">' +
        esc(loc[0].x) + '</button></div>';
    }
    if (btns.length) {
      h += '<p class="wa-k">Reply buttons</p><div class="wa-btns">' +
        btns.map(function (b) {
          return '<button type="button" class="wa-btn" data-opt="' + b[1] + '">' +
            esc(b[0].x) + '<em>' + u16(b[0].x) + '</em></button>';
        }).join('') + '</div>';
    }
    if (cta) {
      h += '<p class="wa-k">CTA URL button</p><div class="wa-btns">' +
        '<button type="button" class="wa-btn wa-cta" data-opt="' + cta[1] + '">' +
        esc(cta[0].x) + '<i>' + esc(cta[0].url) + '</i></button></div>';
    }
    if (node.lbtn) h += '';
    return { html: h, typed: typed };
  }

  function draw(animate) {
    body.innerHTML = '';
    note.hidden = true;
    var last = null;
    path.forEach(function (st, si) {
      if (st.echo !== null && st.echo !== undefined) {
        body.insertAdjacentHTML('beforeend', out(st.echo, st.kind));
      }
      var n = D.nodes[st.node];
      var mark = animate && si === path.length - 1;
      n.msgs.forEach(function (m, mi) {
        body.insertAdjacentHTML('beforeend', msg(m));
        if (mark) {
          var el = body.lastElementChild;
          el.classList.add('wa-new');
          el.style.animationDelay = (mi * 0.22) + 's';
        }
      });
      last = n;
    });

    var chips = [];
    if (last) {
      var ob = optionBlock(last);
      if (ob.html) body.insertAdjacentHTML('beforeend',
        '<div class="wa-opts">' + ob.html + '</div>');
      chips = ob.typed;
      if (last.end) {
        note.hidden = false;
        note.querySelector('p').innerHTML = last.end;
      }
    }

    field.innerHTML = chips.length
      ? chips.map(function (c) {
          return '<button type="button" class="sim-chip" data-opt="' + c[1] + '">' +
            esc(c[0].x) + '</button>';
        }).join('')
      : 'Message';
    field.classList.toggle('ph-chips', chips.length > 0);

    trail.innerHTML = path.map(function (st) {
      return '<li><code>' + esc(st.node) + '</code></li>';
    }).join('');

    body.scrollTop = body.scrollHeight;
  }

  function go(key, echo, kind) {
    path.push({ node: target(key), echo: echo, kind: kind });
    draw(true);
  }

  function start(entryIdx) {
    var ent = D.entries[entryIdx];
    path = [{ node: 'welcome', echo: ent.x, kind: 'typed' }];
    draw(true);
  }

  root.addEventListener('click', function (ev) {
    var t = ev.target.closest('[data-opt],[data-entry],[data-jump],[data-back],[data-restart]');
    if (!t) return;
    if (t.hasAttribute('data-entry')) return start(+t.getAttribute('data-entry'));
    if (t.hasAttribute('data-jump')) {
      var k = t.getAttribute('data-jump');
      var row = (D.nodes.menu.opts.filter(function (o) { return o.to === k; })[0] || {}).x;
      path = [{ node: 'welcome', echo: 'Hi', kind: 'typed' },
              { node: 'menu', echo: "Let’s Get Started", kind: 'tapped' }];
      return go(k, row || k, 'tapped');
    }
    if (t.hasAttribute('data-back')) {
      if (path.length > 1) path.pop();
      return draw(false);
    }
    if (t.hasAttribute('data-restart')) return start(0);

    var node = D.nodes[path[path.length - 1].node];
    var o = node.opts[+t.getAttribute('data-opt')];
    if (!o) return;
    if (o.k === 'loc') return go(o.to, null, 'loc');
    if (o.k === 'cta') return go(o.to, o.x, 'tapped');
    go(o.to, o.x, o.k === 'typed' ? 'typed' : 'tapped');
  });

  ooh.addEventListener('change', function () {
    clock.textContent = ooh.checked ? '21:40' : '09:41';
    start(0);
  });

  start(0);
})();
"""

def simulator():
    """One handset, driven by WA_SIM. Nothing is on screen until it is asked
    for, which is the whole point: a gallery shows you screens, a walk shows
    you the journey."""
    data = json.dumps({
        "nodes": D.WA_SIM,
        "entries": [{"cap": t["cap"],
                     "x": next(m["x"] for m in t["msgs"] if m["t"] in ("out", "typed"))}
                    for t in D.WA_ENTRY["threads"]],
        "lanes": [{"key": k, "n": n, "row": r} for k, n, r in D.WA_SIM_LANES],
    }, ensure_ascii=False)

    entries = "".join(
        '<button type="button" class="sim-pick" data-entry="' + str(i) + '">'
        + e(t["cap"].split("· ")[1]) + "</button>"
        for i, t in enumerate(D.WA_ENTRY["threads"]))
    jump = "".join(
        '<button type="button" class="sim-jump" data-jump="' + k + '">' + e(r) + "</button>"
        for k, n, r in D.WA_SIM_LANES)

    return ('<div class="sim" data-sim>'
            '<div class="ph ph-sim">'
            '<div class="ph-dev"><div class="ph-scr">'
            '<div class="ph-bar"><span data-clock>09:41</span>'
            '<span class="ph-sig"><i></i><i></i><i></i><b></b></span></div>'
            '<div class="wa-hd">'
            '<svg class="wa-back" viewBox="0 0 16 16" aria-hidden="true">'
            '<path d="M10 2 4 8l6 6" fill="none" stroke="currentColor" stroke-width="1.6"/>'
            '</svg><span class="wa-av">P</span>'
            '<span class="wa-who"><b>Pinned Flow</b><i>online</i></span>'
            '<span class="wa-icons" aria-hidden="true"><i></i><i></i><i></i></span></div>'
            '<div class="wa-body" data-body></div>'
            '<div class="ph-input" data-input>'
            '<span class="ph-plus">+</span>'
            '<span class="ph-field" data-field>Message</span>'
            '<span class="ph-mic"></span></div>'
            '</div></div></div>'
            '<div class="sim-side">'
            '<p class="lbl">Arrive as</p>'
            '<div class="sim-picks">' + entries + '</div>'
            '<p class="lbl">Or open a lane directly</p>'
            '<div class="sim-picks sim-lanes">' + jump + '</div>'
            '<label class="sim-ooh"><input type="checkbox" data-ooh>'
            '<span>It is 21:40 &mdash; out of hours</span></label>'
            '<p class="lbl">Where you have been</p>'
            '<ol class="sim-trail" data-trail></ol>'
            '<div class="sim-acts">'
            '<button type="button" data-back>&larr; Back</button>'
            '<button type="button" data-restart>Start over</button></div>'
            '<div class="ph-end" data-note hidden>'
            '<span class="lbl">Ends here</span><p></p></div>'
            '</div></div>'
            '<script type="application/json" id="sim-data">' + data + '</script>'
            '<script>' + SIM_JS + '</script>')


WA_KIND = {"btn": "Reply buttons", "list": "List message", "loc": "Location request",
           "cta": "CTA URL button", "pin": "Location message",
           "sms": "Leaves WhatsApp", "human": "Agent takes over"}


def u16(x):
    """What Meta counts when it measures a label: UTF-16 code units, so an
    emoji costs two. Python's len() would quietly let an over-long row ship."""
    return len(x.encode("utf-16-le")) // 2


def br(x):
    return e(x).replace("\n", "<br>")


def wa_bubbles(msgs):
    out = []
    for m in msgs:
        t = m["t"]
        if t == "in":
            out.append('<div class="wa-b in">%s</div>' % br(m["x"]))
        elif t in ("out", "typed"):
            # Two different acts that look identical in a screenshot: WhatsApp
            # echoing a label somebody tapped (our emoji, our wording) and
            # somebody's own typing (never either).
            out.append('<div class="wa-out"><div class="wa-b out">%s</div>'
                       '<span class="wa-src">%s</span></div>'
                       % (br(m["x"]), "tapped" if t == "out" else "typed"))
        elif t == "lbtn":
            out.append('<p class="wa-k">%s</p>' % WA_KIND["list"])
            out.append('<div class="wa-btns"><span class="wa-btn wa-lbtn">%s'
                       '<em>%d</em></span></div>' % (e(m["x"]), u16(m["x"])))
        elif t == "btn":
            out.append('<p class="wa-k">%s</p>' % WA_KIND["btn"])
            out.append('<div class="wa-btns">%s</div>' % "".join(
                '<span class="wa-btn">%s<em>%d</em></span>' % (e(b), u16(b)) for b in m["x"]))
        elif t == "list":
            rows = "".join(
                '<span class="wa-row"><b>%s</b><i>%s</i></span>' % (e(a), e(d))
                for a, d in m["rows"])
            out.append('<p class="wa-k">%s</p>' % WA_KIND["list"])
            out.append('<div class="wa-sheet"><p class="wa-sheet-t">%s</p>%s</div>'
                       % (e(m["title"]), rows))
        elif t == "loc":
            out.append('<p class="wa-k">%s</p>' % WA_KIND["loc"])
            out.append('<div class="wa-btns"><span class="wa-btn wa-loc">%s</span></div>'
                       % e(m["x"]))
        elif t == "shared":
            out.append('<div class="wa-b out wa-map"><span class="wa-strip"></span>%s</div>'
                       % e(m["x"]))
        elif t == "pin":
            out.append('<p class="wa-k">%s</p>' % WA_KIND["pin"])
            out.append('<div class="wa-b in wa-map"><span class="wa-strip"></span>%s</div>'
                       % e(m["x"]))
        elif t == "cta":
            out.append('<p class="wa-k">%s</p>' % WA_KIND["cta"])
            out.append('<div class="wa-btns"><span class="wa-btn wa-cta">%s'
                       '<i>%s</i></span></div>' % (e(m["x"]), e(m["url"])))
        elif t == "sms":
            out.append('<div class="wa-sms"><span class="lbl">%s &middot; SMS from PINNED</span>'
                       '<p>%s</p></div>' % (WA_KIND["sms"], br(m["x"])))
        elif t == "human":
            out.append('<p class="wa-join">%s</p>' % e(m["x"]))
        elif t == "note":
            out.append('<p class="ph-note">%s</p>' % e(m["x"]))
        elif t == "end":
            out.append('<div class="ph-end"><span class="lbl">Ends here</span>'
                       '<p>%s</p></div>' % e(m["x"]))
    return "".join(out)


def wa_thread(th):
    """One path, inside a handset. Annotations (the terminal state, and any
    note about where a path rejoins another) sit UNDER the device, never in
    the chat — the screen shows only what WhatsApp would actually show."""
    inside = [m for m in th["msgs"] if m["t"] not in ("end", "note")]
    after = [m for m in th["msgs"] if m["t"] in ("end", "note")]
    return """
<div class="ph">
  <p class="ph-cap">%s</p>
  <div class="ph-dev"><div class="ph-scr">
    <div class="ph-bar"><span>09:41</span><span class="ph-sig"><i></i><i></i><i></i><b></b></span></div>
    <div class="wa-hd">
      <svg class="wa-back" viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3L5 8l5 5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
      <span class="wa-av">P</span>
      <span class="wa-who"><b>Pinned Flow</b><i>online</i></span>
      <span class="wa-icons" aria-hidden="true"><i></i><i></i><i></i></span>
    </div>
    <div class="wa-body">%s</div>
    <div class="ph-input"><span class="ph-plus">+</span><span class="ph-field">Message</span><span class="ph-mic"></span></div>
  </div></div>
  %s
</div>""" % (e(th["cap"]), wa_bubbles(inside), wa_bubbles(after))


def build_whatsapp():
    body = phead("Foundations", "Build %d \u00b7 %s" % (D.BUILD, D.UPDATED),
                 "WhatsApp", D.WA_LEDE)

    body += section("01", "Why the thread exists", None,
                    '<div class="grid g2">%s</div>' % "".join(
                        '<div class="card"><span class="lbl">%s</span>'
                        '<p class="tight">%s</p></div>' % (e(t), x)
                        for t, x in D.WA_WHY))

    cards = []
    for o in D.WA_OPENERS:
        cards.append(
            '<div class="card%s"><span class="lbl">%s</span>'
            '<div class="wa wa-solo"><div class="wa-body">'
            '<div class="wa-b in"><b>%s</b><br>%s</div></div></div>'
            '<p class="tight">%s</p></div>'
            % (" accent-mag" if o["pick"] else "", e(o["label"]),
               e(o["head"]), br(o["body"]), o["why"]))
    body += section("02", "How it starts",
                    D.WA_ENTRY["lede"],
                    '<div class="wa-set">%s</div>'
                    '<h3 class="stage">Why the welcome is worded that way</h3>'
                    '<div class="grid g2">%s</div>'
                    '<h3 class="stage">And the button under it</h3>'
                    '<p class="note">The three candidate labels were measured against '
                    'Meta\u2019s ceilings, and all three ended up used \u2014 just not all '
                    'three as buttons.</p>'
                    '<div class="scroller"><table>'
                    '<thead><tr><th>The line</th><th>Characters</th><th>Now serving as</th>'
                    '<th>Why</th></tr></thead><tbody>%s</tbody></table></div>'
                    % ("".join(wa_thread(t) for t in D.WA_ENTRY["threads"]),
                       "".join(cards), "".join(
                        "<tr><td><b>%s</b></td><td><code>%d</code></td><td>%s</td>"
                        "<td>%s</td></tr>"
                        % (e(lab), u16(lab), e(use), why)
                        for lab, use, why in D.WA_BUTTONS)))


    body += section("03", "Walk the whole thread",
                    "Every screen below this point is behind a tap. Pick how you arrived, "
                    "then go \u2014 buttons, list rows, a location share and typing all "
                    "work, and nothing is shown until you ask for it. "
                    "<b>%d screens, %d ways out of them, %d places it can end.</b> "
                    "The flat gallery is gone: this is generated from the same graph the "
                    "build checks, so the walkthrough and the spec cannot disagree."
                    % (len(D.WA_SIM),
                       sum(len(n["opts"]) for n in D.WA_SIM.values()),
                       sum(1 for n in D.WA_SIM.values() if n["end"])),
                    simulator())

    body += section("04", "The four beats",
                    "Every branch opens the same way, so that by the third parcel somebody is "
                    "answering before they are asked. This is the shape \u2014 and it is why "
                    "the thread teaches the system instead of merely operating it.",
                    '<div class="grid g4">%s</div>'
                    '<h3 class="stage">And the four at the close</h3>'
                    '<div class="grid g4">%s</div>'
                    % ("".join(
                        '<div class="card accent-mag"><span class="lbl">%d &middot; %s</span>'
                        '<div class="wa-b in wa-demo">%s</div>'
                        '<p class="tight">%s</p></div>'
                        % (i + 1, e(lab), br(ex), why)
                        for i, (lab, ex, why) in enumerate(D.WA_BEATS)),
                       "".join(
                        '<div class="card"><span class="lbl">%d &middot; %s</span>'
                        '<div class="wa-b in wa-demo">%s</div>'
                        '<p class="tight">%s</p></div>'
                        % (i + 1, e(lab), br(ex), why)
                        for i, (lab, ex, why) in enumerate(D.WA_CLOSE))))

    rows = "".join('<span class="wa-row"><b>%s</b><i>%s</i></span>' % (e(a), e(d))
                   for a, d in D.WA_MENU["rows"])
    body += section("05", "The menu", None, """
<div class="wa-split">
  <div class="ph ph-plain">
    <div class="ph-dev"><div class="ph-scr">
    <div class="ph-bar"><span>09:41</span><span class="ph-sig"><i></i><i></i><i></i><b></b></span></div>
    <div class="wa-hd">
      <svg class="wa-back" viewBox="0 0 16 16" aria-hidden="true"><path d="M10 3L5 8l5 5" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
      <span class="wa-av">P</span>
      <span class="wa-who"><b>Pinned Flow</b><i>online</i></span>
      <span class="wa-icons" aria-hidden="true"><i></i><i></i><i></i></span>
    </div>
    <div class="wa-body">
      <p class="wa-k">List message</p>
      <div class="wa-btns"><span class="wa-btn">%s<em>%d</em></span></div>
      <div class="wa-sheet"><p class="wa-sheet-t">%s</p>%s</div>
    </div>
    <div class="ph-input"><span class="ph-plus">+</span><span class="ph-field">Message</span><span class="ph-mic"></span></div>
    </div></div>
  </div>
  <div>
    <p>%s</p>
    <div class="kv">
      <div><b>Button</b><span>20 characters. &ldquo;%s&rdquo; is %d.</span></div>
      <div><b>Row title</b><span>24 characters. Longest here is %d.</span></div>
      <div><b>Row description</b><span>72 characters. Longest here is %d.</span></div>
      <div><b>Rows</b><span>Ten allowed, %d used. The ceiling is a design limit, not a technical one.</span></div>
    </div>
  </div>
</div>""" % (e(D.WA_MENU["button"]), u16(D.WA_MENU["button"]), e(D.WA_MENU["title"]), rows,
             D.WA_MENU["note"], e(D.WA_MENU["button"]), u16(D.WA_MENU["button"]),
             max(u16(a) for a, _ in D.WA_MENU["rows"]),
             max(u16(d) for _, d in D.WA_MENU["rows"]), len(D.WA_MENU["rows"])))


    body += section("06", "Where every path ends",
                    "Twenty-four terminal states, each one a decision about where the "
                    "automation stops. Reach any of them in the simulator above and the same "
                    "note appears beside the handset.",
                    '<div class="scroller"><table><thead><tr><th>Ends at</th>'
                    '<th>Why it stops there</th></tr></thead><tbody>'
                    + "".join('<tr><td><code>%s</code></td><td>%s</td></tr>' % (k, n["end"])
                              for k, n in D.WA_SIM.items() if n["end"])
                    + '</tbody></table></div>')


    body += section("07", "What this thread never does",
                    "Every one of these is a line somebody will be tempted to cross because it "
                    "would be helpful. Each of them is the reason a fake Pinned thread fails.",
                    '<div class="grid g2">%s</div>' % "".join(
                        '<div class="card accent-org"><span class="lbl">%s</span>'
                        '<p class="tight">%s</p></div>' % (e(t), x)
                        for t, x in D.WA_RULES))

    types = "".join(
        "<tr><td><b>%s</b></td><td>%s</td><td>%s</td></tr>" % (e(a), e(b), c)
        for a, b, c in D.WA_TYPES)
    body += section("08", "Before any of it works",
                    "The message types are Meta\u2019s and cost nothing to design against. The "
                    "four lines under the table are the ones that cost money or time, and all "
                    "four are decisions rather than tasks.", """
<div class="scroller"><table>
  <thead><tr><th>In the thread</th><th>Message type</th><th>The limit that bites</th></tr></thead>
  <tbody>%s</tbody>
</table></div>
<div class="grid g2" style="margin-top:20px">%s</div>""" % (types, "".join(
        '<div class="card"><span class="lbl">%s</span><p class="tight">%s</p></div>'
        % (e(t), x) for t, x in D.WA_BUILD)))

    return page("whatsapp.html", "WhatsApp \u00b7 Pinned Communications",
                "The WhatsApp thread behind the billboard number: the first message, the menu, "
                "and all six paths run to a terminal state.", body, "whatsapp.html")


def main():
    previews = build_email_previews()
    kit, kit_bytes = build_email_kit()
    globals()["KIT_BYTES"] = kit_bytes
    built = [build_index(), build_principles(), build_channels(), build_whatsapp(),
             build_email()]
    for lane in LANES_ORDERED:
        built.append(build_lane(lane))
    built.append(build_library())
    built.append(build_gaps())
    print("built %d pages: %s" % (len(built), ", ".join(built)))
    print("email kit: %d source files + zip (%.1f KB)" % (len(kit), kit_bytes / 1024.0))
    print("email previews: %d rendered with sample values" % len(previews))


if __name__ == "__main__":
    main()
