# -*- coding: utf-8 -*-
"""
build_cv_tex.py — generate the LaTeX CV variants from data/resume.json.
The .tex files are compiled to PDF by TeX Live (locally or in CI).

THREE VARIANTS, one source of truth (DRY). Method: progressive disclosure —
each shorter variant keeps the AI/Data-Science BRANDING intact (headline story +
the flagship Amazon Gen AI projects always survive) and only condenses older /
secondary material. Nothing is ever LOST: anything trimmed collapses into a
compact POINTER line to the portfolio + LinkedIn, which hold the complete record.

    resume -> Nishanur_Rahman_Resume.tex    (1 page  — screening doc)
    cv     -> Nishanur_Rahman_CV.tex         (2 pages — standard professional CV)
    full   -> Nishanur_Rahman_CV_Full.tex    (all roles + all 40 certs, exhaustive)

The portfolio WEBSITE (index.html) is the exhaustive, always-current record and is
the target of every pointer line — so "condensed" never means "incomplete".
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data", "resume.json")
OUTDIR = os.path.join(ROOT, "cv")

MONTHS = {
    "01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May", "06": "Jun",
    "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dec",
}

# Order matters: backslash first, then the rest. Unicode punctuation last.
_ESCAPES = [
    ("\\", r"\textbackslash{}"),
    ("&", r"\&"),
    ("%", r"\%"),
    ("$", r"\$"),
    ("#", r"\#"),
    ("_", r"\_"),
    ("{", r"\{"),
    ("}", r"\}"),
    ("~", r"\textasciitilde{}"),
    ("^", r"\textasciicircum{}"),
    ("—", "---"),   # em dash
    ("–", "--"),    # en dash
    ("·", r"$\cdot$"),  # middle dot (used in the LinkedIn-style label)
    ("“", "``"), ("”", "''"),   # curly double quotes
    ("‘", "`"), ("’", "'"),      # curly single quotes / apostrophe
]


def tex(s):
    """Escape a plain string for LaTeX body text."""
    if s is None:
        return ""
    out = str(s)
    for a, b in _ESCAPES:
        out = out.replace(a, b)
    return out


def tex_url(u):
    """Escape a URL for use inside \\href{...} (only # needs escaping here)."""
    return u.replace("#", r"\#")


def fmt_date(value):
    if not value:
        return ""
    parts = str(value).split("-")
    if len(parts) >= 2 and parts[1] in MONTHS:
        return f"{MONTHS[parts[1]]} {parts[0]}"
    return parts[0]


def date_range(job):
    if job.get("x_dateDisplay"):
        return tex(job["x_dateDisplay"])
    start = fmt_date(job.get("startDate"))
    end = fmt_date(job.get("endDate")) if job.get("endDate") else "Present"
    return f"{tex(start)} - {tex(end)}"


# -----------------------------------------------------------------------------
# Variant configuration — the whole tiering policy lives here.
#   core_org        : the employer whose bullets are the brand (never trimmed)
#   amazon_bullets  : how many Amazon highlights to show (None = all)
#   other_roles     : 'full' | 'oneline' | 'fold'  (fold = single "Prior roles" line)
#   hackathons      : 'full' | 'oneline' | False
#   certs           : 'full' | 'topN' | 'pointer'
#   coursework/pubs/volunteer/awards: level of detail
# -----------------------------------------------------------------------------
VARIANTS = {
    "resume": {
        "out": "Nishanur_Rahman_Resume.tex",
        "fontpt": "10pt", "margin": "0.4in",
        "kind": "Resume (1-page summary)",
        "short_summary": True,
        "use_short": True,   # use x_shortDescription bullets to fit one page
        "amazon_bullets": 4,
        "other_roles": "fold",
        "hackathons": "oneline",
        "certs": "pointer",
        "coursework": False,
        "awards": "oneline",
        "publications": "oneline",
        "volunteer": "pointer",
    },
    "cv": {
        "out": "Nishanur_Rahman_CV.tex",
        "fontpt": "11pt", "margin": "0.5in",
        "kind": "CV (2-page)",
        "short_summary": False,
        "amazon_bullets": 6,
        "other_roles": "oneline",
        "hackathons": "full",
        "certs": "topN", "certs_top": 8,
        "coursework": True,
        "awards": "full",
        "publications": "full",
        "volunteer": "compact",
    },
    "full": {
        "out": "Nishanur_Rahman_CV_Full.tex",
        "fontpt": "11pt", "margin": "0.5in",
        "kind": "CV (full record)",
        "short_summary": False,
        "amazon_bullets": None,
        "other_roles": "full",
        "hackathons": "full",
        "certs": "full",
        "coursework": True,
        "awards": "full",
        "publications": "full",
        "volunteer": "compact",
    },
}


def preamble(fontpt, margin):
    return r"""%-------------------------------------------------------------------------------
% Nishanur Rahman - Resume / CV
% GENERATED FILE -- do not edit by hand. Source of truth: data/resume.json
% Regenerate with: python build/build_cv_tex.py  (or python build/build.py)
%-------------------------------------------------------------------------------
\documentclass[a4paper,__FONTPT__]{article}

\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{latexsym}
\usepackage{titlesec}
\usepackage{marvosym}
\usepackage[usenames,dvipsnames]{color}
\usepackage{enumitem}
\usepackage{tabularx}
\usepackage{hyperref}
\hypersetup{
  colorlinks=true,
  urlcolor=blue,
  linkcolor=blue,
  citecolor=blue,
}
\usepackage{geometry}

\geometry{a4paper, left=__MARGIN__, right=__MARGIN__, top=__MARGIN__, bottom=__MARGIN__}
\pagestyle{empty}

\urlstyle{rm}
\raggedright
\setlength{\tabcolsep}{0in}

\titleformat{\section}
  {\scshape\large}{}{0em}{}[\color{black}\titlerule]
\titlespacing*{\section}{0pt}{8pt}{4pt}

\newcommand{\resumeItem}[2]{%
  \item\textbf{#1}: #2%
}
\newcommand{\resumeSubItem}[2]{\resumeItem{#1}{#2}}
\newcommand{\resumeSubheading}[4]{%
  \item
  \begin{tabularx}{0.99\textwidth}{@{}X@{\extracolsep{\fill}}r@{}}
    \textbf{#1} & #2 \\
    \textit{\small #3} & \textit{\small #4} \\
  \end{tabularx}%
}
\newcommand{\resumeSubheadingCompact}[2]{%
  \item
  \begin{tabularx}{0.99\textwidth}{@{}X@{\extracolsep{\fill}}r@{}}
    \textbf{#1} & \textit{\small #2} \\
  \end{tabularx}%
}
\renewcommand{\labelitemii}{$\circ$}
\newcommand{\resumeSubHeadingListStart}{%
  \begin{itemize}[leftmargin=0.0in, label={}, topsep=2pt, parsep=2pt, itemsep=2pt]%
}
\newcommand{\resumeSubHeadingListEnd}{\end{itemize}}
\newcommand{\resumeItemListStart}{%
  \begin{itemize}[leftmargin=*, topsep=2pt, parsep=1pt, itemsep=2pt]%
}
\newcommand{\resumeItemListEnd}{\end{itemize}}

%===============================================================================
\begin{document}
""".replace("__FONTPT__", fontpt).replace("__MARGIN__", margin)


def build(d, variant):
    cfg = VARIANTS[variant]
    b = d["basics"]
    profiles = {p["network"]: p for p in b["profiles"]}
    linkedin = profiles["LinkedIn"]["url"]
    github = profiles["GitHub"]["url"]
    site = b.get("url", "")

    L = [preamble(cfg["fontpt"], cfg["margin"])]

    # ---- Heading ----
    L.append("\n%----------HEADING--------------------------------------------------------------\n")
    L.append(r"""\begin{tabular*}{\textwidth}{l@{\extracolsep{\fill}}r}
  \textbf{\LARGE {NAME}} & Email: \href{mailto:{EMAIL}}{{EMAILT}} \\
  \href{{LINK}}{LinkedIn: {LINK}} & Mobile:~~~{PHONE} \\
  \href{{SITE}}{Portfolio: {SITE}} & \href{{GH}}{GitHub: {GH}} \\
\end{tabular*}
"""
        .replace("{NAME}", tex(b["name"]))
        .replace("{EMAILT}", tex(b["email"]))
        .replace("{EMAIL}", b["email"])
        .replace("{PHONE}", tex(b["phone"]))
        .replace("{SITE}", site)
        .replace("{GH}", github)
        .replace("{LINK}", linkedin))

    # ---- Summary (short variant keeps only the branding-forward lead sentence) ----
    L.append("\n%-----------SUMMARY-------------------------------------------------------------\n")
    L.append("\\section{Summary}\n")
    summary = b["summary"]
    if cfg["short_summary"]:
        summary = summary.split(". ")[0].rstrip(".") + "."
    L.append(tex(summary) + "\n")

    # ---- Skills (all variants: the AI/ML + Languages rows are core branding) ----
    L.append("\n%-----------SKILLS--------------------------------------------------------------\n")
    L.append("\\section{Skills}\n\\resumeSubHeadingListStart\n")
    for g in d["skills"]:
        L.append("  \\resumeSubItem{%s}{%s}\n" % (tex(g["name"]), tex(", ".join(g["keywords"]))))
    L.append("\\resumeSubHeadingListEnd\n")

    # ---- Experience ----
    core = cfg.get("core_org", "Amazon")
    L.append("\n%-----------EXPERIENCE---------------------------------------------------------\n")
    L.append("\\section{Experience}\n\\resumeSubHeadingListStart\n")
    other = []
    for job in d["work"]:
        is_core = job["name"].split("—")[0].strip().startswith(core)
        if is_core:
            pos = job["position"]
            if job.get("x_employment") and job["x_employment"] not in (job.get("x_dateDisplay") or ""):
                pos = f"{pos} ({job['x_employment']})"
            L.append("  \\resumeSubheading{%s}{%s}{%s}{%s}\n" % (
                tex(job["name"]), tex(job.get("location", "")), tex(pos), date_range(job)))
            hi = job.get("highlights", [])
            if cfg["amazon_bullets"] is not None:
                hi = hi[:cfg["amazon_bullets"]]
            if hi:
                L.append("  \\resumeItemListStart\n")
                for h in hi:
                    desc = h.get("x_shortDescription", h["description"]) if cfg.get("use_short") else h["description"]
                    L.append("    \\resumeItem{%s}{%s}\n" % (tex(h["name"]), tex(desc)))
                if cfg["amazon_bullets"] is not None and len(job.get("highlights", [])) > cfg["amazon_bullets"]:
                    extra = len(job["highlights"]) - cfg["amazon_bullets"]
                    L.append("    \\item[] \\textit{\\small (+%d more Amazon projects --- see \\href{%s}{portfolio}.)}\n"
                             % (extra, site))
                L.append("  \\resumeItemListEnd\n")
        else:
            other.append(job)

    # secondary roles, per policy
    if other:
        if cfg["other_roles"] == "full":
            for job in other:
                pos = job["position"]
                if job.get("x_employment") and job["x_employment"] not in (job.get("x_dateDisplay") or ""):
                    pos = f"{pos} ({job['x_employment']})"
                L.append("  \\resumeSubheading{%s}{%s}{%s}{%s}\n" % (
                    tex(job["name"]), tex(job.get("location", "")), tex(pos), date_range(job)))
                if job.get("highlights"):
                    L.append("  \\resumeItemListStart\n")
                    for h in job["highlights"]:
                        L.append("    \\resumeItem{%s}{%s}\n" % (tex(h["name"]), tex(h["description"])))
                    L.append("  \\resumeItemListEnd\n")
        elif cfg["other_roles"] == "oneline":
            for job in other:
                right = date_range(job)
                left = "%s --- %s" % (tex(job["position"]), tex(job["name"]))
                L.append("  \\resumeSubheadingCompact{%s}{%s}\n" % (left, right))
        elif cfg["other_roles"] == "fold":
            folded = "; ".join("%s, %s" % (tex(j["position"]), tex(j["name"])) for j in other)
            L.append("  \\resumeSubItem{Prior roles}{%s. Full detail on \\href{%s}{portfolio}.}\n"
                     % (folded, site))
    L.append("\\resumeSubHeadingListEnd\n")

    # ---- Hackathons ----
    if d.get("x_hackathons") and cfg["hackathons"]:
        L.append("\n%-----------HACKATHONS---------------------------------------------------------\n")
        L.append("\\section{Hackathons}\n\\resumeSubHeadingListStart\n")
        for h in d["x_hackathons"]:
            if cfg["hackathons"] == "oneline":
                left = "%s --- %s" % (tex(h["name"]), tex(h["event"]))
                L.append("  \\resumeSubheadingCompact{%s}{%s}\n" % (left, tex(h["year"])))
            else:
                href = "\\href{%s}{%s}" % (tex_url(h["url"]), tex(h["event"]))
                L.append("  \\resumeSubheading{%s}{%s}{%s}{%s}\n" % (
                    tex(h["name"]), href, tex(h["tagline"]), tex(h["year"])))
                L.append("  \\resumeItemListStart\n")
                for hi in h["highlights"]:
                    L.append("    \\resumeItem{%s}{%s}\n" % (tex(hi["name"]), tex(hi["description"])))
                L.append("    \\resumeItem{Submission}{%s \\href{%s}{View hackathon idea}.}\n" % (
                    tex(h["status"]), tex_url(h["url"])))
                L.append("  \\resumeItemListEnd\n")
        L.append("\\resumeSubHeadingListEnd\n")

    # ---- Education ----
    L.append("\n%-----------EDUCATION----------------------------------------------------------\n")
    L.append("\\section{Education}\n\\resumeSubHeadingListStart\n")
    for e in d["education"]:
        degree = f"{e['studyType']} in {e['area']}" if e.get("studyType") else e["area"]
        if e.get("score"):
            degree = f"{e['studyType']} - {e['area']}; {e['score']}"
        right = e.get("x_dateDisplay") or fmt_date(e.get("endDate"))
        L.append("  \\resumeSubheading{%s}{%s}{%s}{%s}\n" % (
            tex(e["institution"]), tex(e.get("location", "")), tex(degree), tex(right)))
        if e.get("courses") and cfg["coursework"]:
            L.append("  \\resumeItemListStart\n")
            L.append("    \\item[] \\textit{\\textbf{Relevant coursework:} %s.}\n" % tex(", ".join(e["courses"])))
            L.append("  \\resumeItemListEnd\n")
    L.append("\\resumeSubHeadingListEnd\n")

    # ---- Certifications & Awards ----
    L.append("\n%-----------CERTIFICATIONS & AWARDS--------------------------------------------\n")
    L.append("\\section{Certifications and Awards}\n\\resumeSubHeadingListStart\n")
    certs = d["certificates"]
    n = len(certs)
    if cfg["certs"] == "full":
        cert_names = "; ".join(c["name"] for c in certs)
        L.append("  \\resumeSubItem{Certifications}{%s. (Verifiable on my \\href{%s}{LinkedIn}.)}\n"
                 % (tex(cert_names), linkedin))
    elif cfg["certs"] == "topN":
        top = cfg.get("certs_top", 8)
        shown = "; ".join(c["name"] for c in certs[:top])
        more = n - top
        tail = (" \\textit{\\small ...and %d more --- full verifiable list on \\href{%s}{LinkedIn} / \\href{%s}{portfolio}.}"
                % (more, linkedin, site)) if more > 0 else (" (Verifiable on \\href{%s}{LinkedIn}.)" % linkedin)
        L.append("  \\resumeSubItem{Certifications (%d)}{%s.%s}\n" % (n, tex(shown), tail))
    else:  # pointer
        L.append("  \\resumeSubItem{Certifications (%d)}{Agentic AI, Generative AI, AWS, Machine Learning "
                 "\\& Six Sigma. Full verifiable list on \\href{%s}{LinkedIn} / \\href{%s}{portfolio}.}\n"
                 % (n, linkedin, site))
    # awards
    if cfg["awards"] == "full":
        for a in d["awards"]:
            when = fmt_date(a.get("date"))
            body = f"{a['awarder']} --- {a['summary']} {when}." if when else f"{a['awarder']} --- {a['summary']}"
            L.append("  \\resumeSubItem{%s}{%s}\n" % (tex(a["title"]), tex(body)))
    elif cfg["awards"] == "oneline":
        titles = "; ".join(tex(a["title"]) for a in d["awards"])
        L.append("  \\resumeSubItem{Awards}{%s. Detail on \\href{%s}{portfolio}.}\n" % (titles, site))
    L.append("\\resumeSubHeadingListEnd\n")

    # ---- Publications ----
    if d.get("publications") and cfg["publications"]:
        L.append("\n%-----------PUBLICATIONS-------------------------------------------------------\n")
        L.append("\\section{Publications}\n\\resumeSubHeadingListStart\n")
        for p in d["publications"]:
            if cfg["publications"] == "oneline":
                body = "\\href{%s}{View}." % tex_url(p["url"]) if p.get("url") else ""
                L.append("  \\resumeSubItem{%s}{%s %s}\n" % (tex(p["name"]), tex(p["publisher"]), body))
            else:
                body = "\\textit{%s} \\href{%s}{View Publication}." % (tex(p["summary"]), tex_url(p["url"])) \
                    if p.get("url") else "\\textit{%s}" % tex(p["summary"])
                L.append("  \\resumeSubItem{%s}{%s}\n" % (tex(p["name"]), body))
        L.append("\\resumeSubHeadingListEnd\n")

    # ---- Volunteer & Hobbies ----
    if cfg["volunteer"] != "pointer":
        L.append("\n%-----------VOLUNTEER & HOBBIES------------------------------------------------\n")
        L.append("\\section{Volunteer Experience and Hobbies}\n\\resumeSubHeadingListStart\n")
        for v in d["volunteer"]:
            L.append("  \\resumeSubheading{%s}{%s}{%s}{%s}\n" % (
                tex(v["organization"]), tex(v.get("location", "")), tex(v["summary"]), tex(v.get("x_dateDisplay", ""))))
        L.append("\\resumeSubHeadingListEnd\n")
        hobbies = next((g["keywords"] for g in d["interests"] if g["name"] == "Hobbies"), [])
        if hobbies:
            L.append("\\vspace{4pt}\n")
            L.append("\\noindent\\textbf{Hobbies:} %s\n" % tex(", ".join(hobbies)))
    else:
        hobbies = next((g["keywords"] for g in d["interests"] if g["name"] == "Hobbies"), [])
        hob = (" \\quad \\textbf{Hobbies:} " + tex(", ".join(hobbies))) if hobbies else ""
        L.append("\n\\vspace{4pt}\n\\noindent\\textit{\\small \\textbf{Volunteering \\& more:} "
                 "Amazon Global Month of Volunteering, Education is Key --- see \\href{%s}{portfolio}.}%s\n"
                 % (site, hob))

    # ---- No-loss footer pointer (condensed variants) ----
    if variant != "full":
        L.append("\n\\vfill\n")
        L.append("\\begin{center}\\footnotesize\\textit{%s --- the complete record (all roles, all %d "
                 "certifications, publications \\& projects) lives on my \\href{%s}{portfolio} and "
                 "\\href{%s}{LinkedIn}.}\\end{center}\n"
                 % (tex(cfg["kind"]), n, site, linkedin))

    L.append("\n\\end{document}\n")
    return "".join(L)


def main():
    with open(DATA, encoding="utf-8") as f:
        d = json.load(f)
    os.makedirs(OUTDIR, exist_ok=True)
    written = []
    for variant, cfg in VARIANTS.items():
        content = build(d, variant)
        out = os.path.join(OUTDIR, cfg["out"])
        with open(out, "w", encoding="utf-8") as f:
            f.write(content)
        written.append(cfg["out"])
        print(f"[build_cv_tex] wrote {cfg['out']} ({len(content)} chars) — {cfg['kind']}")
    return written


if __name__ == "__main__":
    main()
