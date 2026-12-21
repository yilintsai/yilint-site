#!/usr/bin/env python3
"""Pre-render step: split references.bib by keyword and render each group to an
APA 7 HTML fragment (newest first) via Quarto's bundled pandoc + citeproc.
Outputs _generated/pubs_<group>.md, included by the .qmd pages. Stdlib only."""
import re, subprocess, pathlib, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "_generated"
OUT.mkdir(exist_ok=True)
text = (ROOT / "references.bib").read_text()

# entries start at "@type{key," at line start; comment lines (%) are ignored
entries = re.split(r'(?m)^(?=@\w+\s*\{)', text)
entries = [e for e in entries if e.lstrip().startswith("@")]

def keywords(e):
    m = re.search(r'keywords\s*=\s*\{([^}]*)\}', e)
    return {k.strip() for k in m.group(1).split(",")} if m else set()

def key(e):
    return re.match(r'@\w+\s*\{([^,\s]+)', e).group(1)

groups = {"selected": [], "articles": [], "review": [], "wp": []}
tag = {"selected": "selected", "articles": "article", "review": "underreview", "wp": "workingpaper"}
for e in entries:
    ks = keywords(e)
    if not ks & {"article", "workingpaper"}:
        sys.exit(f"entry {key(e)} has no article/workingpaper keyword")
    for g, t in tag.items():
        if t in ks and not (g == "wp" and "underreview" in ks):
            groups[g].append(e)

for g, es in groups.items():
    bib = OUT / f"{g}.bib"
    bib.write_text("\n".join(es))
    if not es:
        (OUT / f"pubs_{g}.md").write_text("")
        continue
    ids = ", ".join("@" + key(e) for e in es)
    src = OUT / f"{g}.md"
    src.write_text(
        f"---\nbibliography: {bib}\ncsl: {ROOT/'apa-desc.csl'}\nnocite: '{ids}'\n---\n\n::: {{#refs}}\n:::\n")
    r = subprocess.run(["quarto", "pandoc", str(src), "--citeproc", "-t", "html"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(r.stderr)
    html = r.stdout.replace('id="refs"', f'id="refs-{g}"').replace('id="ref-', f'id="{g}-ref-')
    html = html.replace("Tsai, Y.-L.", "<strong>Tsai, Y.-L.</strong>")  # bold the site owner's name
    for e in es:  # optional bib field: simulator = {URL} appends "Online simulator: URL" to that entry
        m = re.search(r'simulator\s*=\s*\{([^}]*)\}', e)
        if m:
            url = m.group(1).strip()
            pat = re.compile(r'(<div id="%s-ref-%s"[^>]*>.*?)(</div>)' % (g, re.escape(key(e))), re.S)
            html, n = pat.subn(lambda mo: mo.group(1) + f' Online simulator: <a href="{url}">{url}</a>' + mo.group(2), html, count=1)
            if n != 1:
                sys.exit(f"could not attach simulator link to {key(e)}")
    (OUT / f"pubs_{g}.md").write_text("```{=html}\n" + html + "\n```\n")
    print(f"built pubs_{g}.md ({len(es)} entries)")
