# -*- coding: utf-8 -*-
"""
build_docx.py — Word (.docx) copies of the CV that mirror the LaTeX PDF layout.

THREE VARIANTS from data/resume.json, matching build_cv_tex.py (DRY):
    resume -> Nishanur_Rahman_Resume.docx    (1 page)
    cv     -> Nishanur_Rahman_CV.docx         (2 pages)
    full   -> Nishanur_Rahman_CV_Full.docx    (exhaustive)

Same tiering policy as the .tex: AI/Data-Science branding (headline story + flagship
Amazon Gen AI projects) always survives; older/secondary material condenses; trimmed
items collapse into a pointer line to the portfolio + LinkedIn (the complete record).
"""
import json
import os

from docx import Document
from docx.shared import Pt, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data", "resume.json")
OUTDIR = os.path.join(ROOT, "cv")

MONTHS = {
    "01": "Jan", "02": "Feb", "03": "Mar", "04": "Apr", "05": "May", "06": "Jun",
    "07": "Jul", "08": "Aug", "09": "Sep", "10": "Oct", "11": "Nov", "12": "Dec",
}

# Variant policy mirrors build_cv_tex.VARIANTS (kept in sync intentionally).
VARIANTS = {
    "resume": {
        "out": "Nishanur_Rahman_Resume.docx", "fontpt": 10.0, "kind": "Resume (1-page summary)",
        "short_summary": True, "use_short": True, "amazon_bullets": 4, "other_roles": "fold",
        "hackathons": "oneline", "certs": "pointer", "coursework": False,
        "awards": "oneline", "publications": "oneline", "volunteer": "pointer",
    },
    "cv": {
        "out": "Nishanur_Rahman_CV.docx", "fontpt": 10.5, "kind": "CV (2-page)",
        "short_summary": False, "amazon_bullets": 6, "other_roles": "oneline",
        "hackathons": "full", "certs": "topN", "certs_top": 8, "coursework": True,
        "awards": "full", "publications": "full", "volunteer": "compact",
    },
    "full": {
        "out": "Nishanur_Rahman_CV_Full.docx", "fontpt": 10.5, "kind": "CV (full record)",
        "short_summary": False, "amazon_bullets": None, "other_roles": "full",
        "hackathons": "full", "certs": "full", "coursework": True,
        "awards": "full", "publications": "full", "volunteer": "compact",
    },
}


def fmt_date(value):
    if not value:
        return ""
    parts = str(value).split("-")
    if len(parts) >= 2 and parts[1] in MONTHS:
        return f"{MONTHS[parts[1]]} {parts[0]}"
    return parts[0]


def date_range(job):
    if job.get("x_dateDisplay"):
        return job["x_dateDisplay"]
    start = fmt_date(job.get("startDate"))
    end = fmt_date(job.get("endDate")) if job.get("endDate") else "Present"
    return f"{start} - {end}"


def set_cell_margins(cell, **kwargs):
    tcPr = cell._tc.get_or_add_tcPr()
    m = OxmlElement("w:tcMar")
    for side in ("top", "left", "bottom", "right"):
        if side in kwargs:
            node = OxmlElement(f"w:{side}")
            node.set(qn("w:w"), str(kwargs[side]))
            node.set(qn("w:type"), "dxa")
            m.append(node)
    tcPr.append(m)


def no_table_borders(table):
    tbl = table._tbl
    tblPr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:val"), "none")
        borders.append(e)
    tblPr.append(borders)


class CVDoc:
    """Encapsulates one document so we can build multiple variants in one run."""

    def __init__(self, fontpt):
        self.doc = Document()
        style = self.doc.styles["Normal"]
        style.font.name = "Calibri"
        style.font.size = Pt(fontpt)
        pf = style.paragraph_format
        pf.space_before = Pt(0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.0
        self.size = fontpt
        for s in self.doc.sections:
            s.top_margin = Inches(0.5)
            s.bottom_margin = Inches(0.5)
            s.left_margin = Inches(0.5)
            s.right_margin = Inches(0.5)

    def two_col(self, left_runs, right_text, left_bold=True, left_italic=False,
                right_italic=False, size=None, space_after=0):
        size = size or self.size
        table = self.doc.add_table(rows=1, cols=2)
        table.alignment = WD_TABLE_ALIGNMENT.LEFT
        table.autofit = False
        no_table_borders(table)
        table.columns[0].width = Inches(5.3)
        table.columns[1].width = Inches(2.2)
        lc, rc = table.rows[0].cells
        lc.width = Inches(5.3)
        rc.width = Inches(2.2)
        set_cell_margins(lc, left=0, right=0, top=0, bottom=0)
        set_cell_margins(rc, left=0, right=0, top=0, bottom=0)
        lp = lc.paragraphs[0]
        lp.paragraph_format.space_after = Pt(space_after)
        if isinstance(left_runs, str):
            left_runs = [(left_runs, left_bold, left_italic)]
        for text, b, i in left_runs:
            r = lp.add_run(text)
            r.bold = b
            r.italic = i
            r.font.size = Pt(size)
        rp = rc.paragraphs[0]
        rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        rp.paragraph_format.space_after = Pt(space_after)
        rr = rp.add_run(right_text)
        rr.italic = right_italic
        rr.font.size = Pt(size)
        return table

    def section(self, title):
        p = self.doc.add_paragraph()
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(title.upper())
        r.bold = True
        r.font.size = Pt(self.size + 1.5)
        pPr = p._p.get_or_add_pPr()
        pbdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "000000")
        pbdr.append(bottom)
        pPr.append(pbdr)
        return p

    def hyperlink(self, paragraph, url, text):
        part = paragraph.part
        r_id = part.relate_to(
            url,
            "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
            is_external=True,
        )
        hyperlink = OxmlElement("w:hyperlink")
        hyperlink.set(qn("r:id"), r_id)
        new_run = OxmlElement("w:r")
        rPr = OxmlElement("w:rPr")
        color = OxmlElement("w:color")
        color.set(qn("w:val"), "0000FF")
        rPr.append(color)
        u = OxmlElement("w:u")
        u.set(qn("w:val"), "single")
        rPr.append(u)
        sz = OxmlElement("w:sz")
        sz.set(qn("w:val"), str(int(self.size * 2)))
        rPr.append(sz)
        new_run.append(rPr)
        t = OxmlElement("w:t")
        t.text = text
        new_run.append(t)
        hyperlink.append(new_run)
        paragraph._p.append(hyperlink)
        return hyperlink

    def bullet(self, title, body):
        p = self.doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.left_indent = Inches(0.25)
        if title:
            r = p.add_run(title + ": ")
            r.bold = True
            r.font.size = Pt(self.size)
        if body:
            r2 = p.add_run(body)
            r2.font.size = Pt(self.size)
        return p

    def italic_note(self, text):
        p = self.doc.add_paragraph()
        p.paragraph_format.left_indent = Inches(0.25)
        p.paragraph_format.space_after = Pt(2)
        r = p.add_run(text)
        r.italic = True
        r.font.size = Pt(self.size)
        return p

    def centered_note(self, text):
        p = self.doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(8)
        r = p.add_run(text)
        r.italic = True
        r.font.size = Pt(self.size - 1.5)
        return p


def build(d, variant):
    cfg = VARIANTS[variant]
    D = CVDoc(cfg["fontpt"])
    b = d["basics"]
    profiles = {p["network"]: p for p in b["profiles"]}
    linkedin = profiles["LinkedIn"]["url"]
    github = profiles["GitHub"]["url"]
    site = b.get("url", "")

    # Heading
    D.two_col([(b["name"], True, False)], f"Email: {b['email']}", size=16, space_after=0)
    D.two_col([(f"LinkedIn: {linkedin}", False, False)], f"Mobile:  {b['phone']}",
              left_bold=False, space_after=0)
    D.two_col([(f"Portfolio: {site}", False, False)], f"GitHub: {github}",
              left_bold=False, space_after=2)

    # Summary
    D.section("Summary")
    summary = b["summary"]
    if cfg["short_summary"]:
        summary = summary.split(". ")[0].rstrip(".") + "."
    p = D.doc.add_paragraph()
    p.paragraph_format.space_after = Pt(2)
    p.add_run(summary).font.size = Pt(cfg["fontpt"])

    # Skills (all variants — AI/ML row is core branding)
    D.section("Skills")
    for g in d["skills"]:
        D.bullet(g["name"], ", ".join(g["keywords"]))

    # Experience
    core = "Amazon"
    D.section("Experience")
    other = []
    for job in d["work"]:
        if job["name"].split("—")[0].strip().startswith(core):
            pos = job["position"]
            if job.get("x_employment") and job["x_employment"] not in (job.get("x_dateDisplay") or ""):
                pos = f"{pos} ({job['x_employment']})"
            D.two_col([(job["name"], True, False)], job.get("location", ""), space_after=0)
            D.two_col([(pos, False, True)], date_range(job),
                      left_bold=False, right_italic=True, space_after=2)
            hi = job.get("highlights", [])
            shown = hi if cfg["amazon_bullets"] is None else hi[:cfg["amazon_bullets"]]
            for h in shown:
                desc = h.get("x_shortDescription", h["description"]) if cfg.get("use_short") else h["description"]
                D.bullet(h["name"], desc)
            if cfg["amazon_bullets"] is not None and len(hi) > cfg["amazon_bullets"]:
                D.italic_note(f"(+{len(hi) - cfg['amazon_bullets']} more Amazon projects — see portfolio: {site})")
        else:
            other.append(job)

    if other:
        if cfg["other_roles"] == "full":
            for job in other:
                pos = job["position"]
                if job.get("x_employment") and job["x_employment"] not in (job.get("x_dateDisplay") or ""):
                    pos = f"{pos} ({job['x_employment']})"
                D.two_col([(job["name"], True, False)], job.get("location", ""), space_after=0)
                D.two_col([(pos, False, True)], date_range(job),
                          left_bold=False, right_italic=True, space_after=2)
                for h in job.get("highlights", []):
                    D.bullet(h["name"], h["description"])
        elif cfg["other_roles"] == "oneline":
            for job in other:
                D.two_col([(f"{job['position']} — {job['name']}", False, True)], date_range(job),
                          left_bold=False, right_italic=True, space_after=2)
        elif cfg["other_roles"] == "fold":
            folded = "; ".join(f"{j['position']}, {j['name']}" for j in other)
            D.bullet("Prior roles", f"{folded}. Full detail on portfolio: {site}")

    # Hackathons
    if d.get("x_hackathons") and cfg["hackathons"]:
        D.section("Hackathons")
        for h in d["x_hackathons"]:
            if cfg["hackathons"] == "oneline":
                D.two_col([(f"{h['name']} — {h['event']}", False, True)], h["year"],
                          left_bold=False, right_italic=True, space_after=2)
            else:
                hack_row = D.two_col([(h["name"], True, False)], "", space_after=0)
                D.hyperlink(hack_row.rows[0].cells[1].paragraphs[0], h["url"], h["event"])
                D.two_col([(h["tagline"], False, True)], h["year"],
                          left_bold=False, right_italic=True, space_after=2)
                for hi in h["highlights"]:
                    D.bullet(hi["name"], hi["description"])
                _sub = D.bullet("Submission", h["status"] + " ")
                D.hyperlink(_sub, h["url"], "View hackathon idea")
                _sub.add_run(".").font.size = Pt(cfg["fontpt"])

    # Education
    D.section("Education")
    for e in d["education"]:
        degree = f"{e['studyType']} - {e['area']}"
        if e.get("score"):
            degree = f"{degree}; {e['score']}"
        right = e.get("x_dateDisplay") or fmt_date(e.get("endDate"))
        D.two_col([(e["institution"], True, False)], e.get("location", ""), space_after=0)
        D.two_col([(degree, False, True)], right, left_bold=False, right_italic=True, space_after=2)
        if e.get("courses") and cfg["coursework"]:
            D.italic_note("Relevant coursework: " + ", ".join(e["courses"]) + ".")

    # Certifications & Awards
    D.section("Certifications and Awards")
    certs = d["certificates"]
    n = len(certs)
    if cfg["certs"] == "full":
        D.bullet("Certifications", "; ".join(c["name"] for c in certs)
                 + f". (Verifiable on my LinkedIn: {linkedin})")
    elif cfg["certs"] == "topN":
        top = cfg.get("certs_top", 8)
        shown = "; ".join(c["name"] for c in certs[:top])
        more = n - top
        tail = (f". ...and {more} more — full verifiable list on LinkedIn / portfolio."
                if more > 0 else f". (Verifiable on LinkedIn: {linkedin})")
        D.bullet(f"Certifications ({n})", shown + tail)
    else:  # pointer
        D.bullet(f"Certifications ({n})",
                 "Agentic AI, Generative AI, AWS, Machine Learning & Six Sigma. "
                 f"Full verifiable list on LinkedIn / portfolio: {site}")
    if cfg["awards"] == "full":
        for a in d["awards"]:
            when = fmt_date(a.get("date"))
            body = f"{a['awarder']} — {a['summary']} {when}." if when else f"{a['awarder']} — {a['summary']}"
            D.bullet(a["title"], body)
    elif cfg["awards"] == "oneline":
        D.bullet("Awards", "; ".join(a["title"] for a in d["awards"]) + f". Detail on portfolio: {site}")

    # Publications
    if d.get("publications") and cfg["publications"]:
        D.section("Publications")
        for pub in d["publications"]:
            para = D.doc.add_paragraph(style="List Bullet")
            para.paragraph_format.space_after = Pt(2)
            para.paragraph_format.left_indent = Inches(0.25)
            r = para.add_run(pub["name"] + ": ")
            r.bold = True
            r.font.size = Pt(cfg["fontpt"])
            if cfg["publications"] == "oneline":
                para.add_run(pub["publisher"] + " ").font.size = Pt(cfg["fontpt"])
            else:
                r2 = para.add_run(pub["summary"] + " ")
                r2.italic = True
                r2.font.size = Pt(cfg["fontpt"])
            if pub.get("url"):
                D.hyperlink(para, pub["url"], "View Publication")
                para.add_run(".").font.size = Pt(cfg["fontpt"])

    # Volunteer & Hobbies
    hobbies = next((g["keywords"] for g in d["interests"] if g["name"] == "Hobbies"), [])
    if cfg["volunteer"] != "pointer":
        D.section("Volunteer Experience and Hobbies")
        for v in d["volunteer"]:
            D.two_col([(v["organization"], True, False)], v.get("location", ""), space_after=0)
            D.two_col([(v["summary"], False, True)], v.get("x_dateDisplay", ""),
                      left_bold=False, right_italic=True, space_after=2)
        if hobbies:
            p = D.doc.add_paragraph()
            p.paragraph_format.space_before = Pt(4)
            r = p.add_run("Hobbies: ")
            r.bold = True
            r.font.size = Pt(cfg["fontpt"])
            p.add_run(", ".join(hobbies)).font.size = Pt(cfg["fontpt"])
    else:
        note = ("Volunteering & more: Amazon Global Month of Volunteering, Education is Key — "
                f"see portfolio: {site}.")
        if hobbies:
            note += " Hobbies: " + ", ".join(hobbies) + "."
        D.italic_note(note)

    # No-loss footer pointer (condensed variants)
    if variant != "full":
        D.centered_note(f"{cfg['kind']} — the complete record (all roles, all {n} certifications, "
                        f"publications & projects) lives on my portfolio ({site}) and LinkedIn.")

    return D.doc


def main():
    with open(DATA, encoding="utf-8") as f:
        d = json.load(f)
    os.makedirs(OUTDIR, exist_ok=True)
    for variant, cfg in VARIANTS.items():
        doc = build(d, variant)
        out = os.path.join(OUTDIR, cfg["out"])
        doc.save(out)
        print(f"[build_docx] wrote {cfg['out']} — {cfg['kind']}")


if __name__ == "__main__":
    main()
