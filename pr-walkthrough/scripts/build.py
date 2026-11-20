#!/usr/bin/env python3
"""Assemble a standalone PR walkthrough page.

Usage:
  build.py --diff pr.diff --content content.html --out walkthrough.html
  build.py --diff pr.diff --lines Planner.scala   # show diff with note keys in the margin

  pr.diff       output of `git diff -M <base>...<head>` (rename detection on)
  content.html  page-specific part: optional <style>, <header>, <template id="t-...">
                blocks, and a <script> that defines `const PAGE = {...}`
                (see SKILL.md for the shape)

The engine (CSS + JS) lives in ../assets/engine.html. Syntax highlighting is
pre-rendered with `bat` (GitHub theme for light, OneHalfDark for dark) if bat
is on PATH; otherwise diffs render unhighlighted.

The script also checks the content against the diff and prints warnings:
  - diff files not covered by any `data-files` pattern (every diff must be visible)
  - files matched by more than one tab (usually a mistake)
  - steps without a matching <template>, duplicate glossary ids
  - glossary aliases claimed by two entries, prose phrases with no glossary entry
  - notes keys that match no file, or note line numbers that aren't a +/context
    line in the new file (notes on those lines would silently never render)
Exit code is 1 if any warning was printed, unless --allow-warnings is given.
"""
import argparse, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "assets", "engine.html")

ANSI = re.compile(r"\x1b\[([0-9;]*)m")


def parse_diff(text):
    files, f = [], None
    for l in text.split("\n"):
        if l.startswith("diff --git "):
            m = re.search(r" b/(.*)$", l)
            f = {"path": m.group(1), "lines": []}
            files.append(f)
            continue
        if f is None:
            continue
        if l.startswith("@@") or (f["lines"] and re.match(r"^[ +\-\\]", l)):
            f["lines"].append(l)
    return files


def note_lines(f):
    """Keys a note can attach to: "N" for new-file + or context lines, "-N" for old-file deleted lines."""
    out, o, n = set(), 0, 0
    for l in f["lines"]:
        if l.startswith("@@"):
            m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", l)
            o, n = int(m.group(1)), int(m.group(2))
            continue
        if not l or l[0] not in "+- ":
            continue
        if l[0] == "-":
            out.add(f"-{o}"); o += 1
        elif l[0] == "+":
            out.add(str(n)); n += 1
        else:
            out.add(str(n)); o += 1; n += 1
    return out


def ansi_to_html(line):
    runs, pos, color = [], 0, None  # [color, text], adjacent same-colour runs merged
    def emit(t):
        if not t:
            return
        if runs and runs[-1][0] == color:
            runs[-1][1] += t
        else:
            runs.append([color, t])
    for m in ANSI.finditer(line):
        emit(line[pos:m.start()])
        pos = m.end()
        codes = m.group(1).split(";")
        if codes[:2] == ["38", "2"] and len(codes) >= 5:
            color = "#%02x%02x%02x" % tuple(int(c) for c in codes[2:5])
        elif codes in (["0"], [""], ["39"]):
            color = None
    emit(line[pos:])
    esc = lambda t: t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "".join(f'<span style="color:{c}">{esc(t)}</span>' if c else esc(t) for c, t in runs)


def highlight(files):
    bat = shutil.which("bat") or shutil.which("batcat")
    if not bat:
        print("note: bat not found, diffs will be unhighlighted", file=sys.stderr)
        return {}
    hl = {}
    for f in files:
        body = [l[1:] for l in f["lines"] if l and l[0] in "+- "]
        if not body:
            continue
        res = {}
        for key, theme in (("l", "GitHub"), ("d", "OneHalfDark")):
            p = subprocess.run(
                [bat, "--color=always", "--style=plain", "--paging=never",
                 f"--theme={theme}", f"--file-name={f['path']}"],
                input="\n".join(body) + "\n", capture_output=True, text=True)
            got = p.stdout.split("\n")[: len(body)]
            if p.returncode != 0 or len(got) != len(body):
                res = None
                break
            res[key] = [ansi_to_html(x) for x in got]
        if res:
            hl[f["path"]] = res
    return hl


def check(files, content):
    warns = []
    pats = []
    for m in re.finditer(r'<template id="t-([^"]+)"([\s\S]*?)</template>', content):
        tid, spec = m.group(1), m.group(2)
        for ds in re.findall(r'data-files="([^"]*)"', spec):
            pats += [(tid, p.strip()) for p in ds.split(",") if p.strip()]
    for f in files:
        hits = sorted({t for t, p in pats if p in f["path"]})
        if not hits:
            warns.append(f"not shown on any tab: {f['path']}")
        elif len(hits) > 1:
            warns.append(f"shown on several tabs ({', '.join(hits)}): {f['path']}")
    m = re.search(r'<script id="page" type="application/json">([\s\S]*?)</script>', content)
    if not m:
        return warns + ['missing <script id="page" type="application/json"> block']
    try:
        page = json.loads(m.group(1))
    except json.JSONDecodeError as e:
        return warns + [f"page JSON is invalid: {e}"]
    tids = {t.group(1) for t in re.finditer(r'<template id="t-([^"]+)"', content)}
    for sid, _ in page.get("steps", []):
        if sid not in tids:
            warns.append(f"step {sid} has no <template id=\"t-{sid}\">")
    for key, notes in page.get("notes", {}).items():
        fs = [f for f in files if f["path"].endswith(key)]
        if not fs:
            warns.append(f"notes key matches no diff file: {key}")
            continue
        if len(fs) > 1:
            warns.append(f"notes key is ambiguous ({len(fs)} files): {key}")
        ok = note_lines(fs[0])
        for ln, v in notes.items():
            if ln not in ok:
                warns.append(f"note on {key}:{ln} won't render: not a +/context line (or, for -N, a deleted line) in this file's diff")
            items = [v] if v and isinstance(v[0], str) else v
            if not all(isinstance(x, list) and len(x) == 2 and x[0] in ("note", "flag") for x in items):
                warns.append(f"note on {key}:{ln} must be [kind, html] or a list of them, kind = note|flag")
            for x in items:
                n = len(re.sub(r"<[^>]+>", "", str(x[1])).split())
                if n > 50:
                    warns.append(f"note on {key}:{ln} is {n} words; keep notes under ~45 (see SKILL.md 'Keep it short')")
    gl = page.get("glossary", [])
    ids = [g[0] for g in gl]
    if len(ids) != len(set(ids)):
        warns.append("duplicate glossary ids")
    owner = {}
    for g in gl:  # engine matches labels and aliases case-insensitively; a later entry would silently win
        for a in {g[1].lower(), *(x.lower() for x in g[2].split("|") if x)}:
            if a in owner and owner[a] != g[0]:
                warns.append(f"glossary alias '{a}' used by both {owner[a]} and {g[0]}")
            owner.setdefault(a, g[0])
    known = set(owner)
    for ph in page.get("prose", []):
        if ph.lower() not in known and not any(g[1].lower().startswith(ph.lower()) for g in gl):
            warns.append(f"prose phrase '{ph}' matches no glossary label or alias")
    return warns


def js_syntax(html):
    """Parse inline scripts with JavaScriptCore (macOS osascript). Returns an error string or None."""
    osa = shutil.which("osascript")
    if not osa:
        return None
    blocks = [b for a, b in re.findall(r"<script([^>]*)>([\s\S]*?)</script>", html) if "json" not in a]
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as t:
        t.write("\n;\n".join(blocks))
    p = subprocess.run([osa, "-l", "JavaScript", "-e",
        'ObjC.import("Foundation");new Function($.NSString.stringWithContentsOfFileEncodingError('
        + json.dumps(t.name) + ',4,null).js);"ok"'], capture_output=True, text=True)
    os.unlink(t.name)
    return None if p.returncode == 0 else p.stderr.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--diff", required=True)
    ap.add_argument("--content")
    ap.add_argument("--out")
    ap.add_argument("--lines", metavar="PATH_SUFFIX",
                    help="print the diff of matching files with note keys in the margin, then exit")
    ap.add_argument("--allow-warnings", action="store_true")
    a = ap.parse_args()

    diff = open(a.diff, encoding="utf-8").read()
    if a.lines:
        for f in parse_diff(diff):
            if a.lines not in f["path"]:
                continue
            print(f"== {f['path']}")
            o = n = 0
            for l in f["lines"]:
                if l.startswith("@@"):
                    m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)", l)
                    o, n = int(m.group(1)), int(m.group(2))
                    print(f"{'':>6} {l}")
                elif l[:1] == "-":
                    print(f"{'-' + str(o):>6} {l}"); o += 1
                elif l[:1] == "+":
                    print(f"{n:>6} {l}"); n += 1
                elif l[:1] == " ":
                    print(f"{n:>6} {l}"); o += 1; n += 1
        return
    if not (a.content and a.out):
        ap.error("--content and --out are required unless --lines is given")
    content = open(a.content, encoding="utf-8").read()
    engine = open(ENGINE, encoding="utf-8").read()
    files = parse_diff(diff)

    def js(o):  # safe inside <script>
        return json.dumps(o).replace("</", "<\\/")

    data = (f'<script id="diffdata" type="application/json">{js(diff)}</script>\n'
            f'<script id="hldata" type="application/json">{js(highlight(files))}</script>')
    out = engine.replace("<!--CONTENT-->", content).replace("<!--DATA-->", data)
    open(a.out, "w", encoding="utf-8").write(out)

    warns = check(files, content)
    err = js_syntax(out)
    if err:
        warns.append(f"JavaScript syntax error: {err}")
    for w in warns:
        print("warning:", w, file=sys.stderr)
    print(f"wrote {a.out} ({len(out)//1024} KB, {len(files)} files in diff, {len(warns)} warnings)")
    sys.exit(1 if warns and not a.allow_warnings else 0)


if __name__ == "__main__":
    main()
