"""Branded PDF reports (ReportLab)."""
import io
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

NAVY, TEAL, GREY, LIGHT = colors.HexColor("#0F2540"), colors.HexColor("#0E7C86"), colors.HexColor("#5B6B7C"), colors.HexColor("#EEF2F6")
BAND = {"Low": colors.HexColor("#1E7F4F"), "Moderate": colors.HexColor("#B7791F"), "High": colors.HexColor("#B42318")}
ss = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=ss["Title"], textColor=NAVY, fontSize=20, alignment=0, spaceAfter=2)
H2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=NAVY, fontSize=12.5, spaceBefore=12, spaceAfter=5)
BODY = ParagraphStyle("b", parent=ss["Normal"], fontSize=9.5, leading=13)
SMALL = ParagraphStyle("s", parent=BODY, fontSize=8, textColor=GREY, leading=11)
CELL = ParagraphStyle("c", parent=BODY, fontSize=8.5, leading=11)


def _table(header, rows, widths=None, zebra=True):
    data = [[Paragraph(f"<b>{escape(str(h))}</b>", ParagraphStyle("th", parent=CELL, textColor=colors.white)) for h in header]]
    data += [[Paragraph(escape("" if c is None else str(c)), CELL) for c in r] for r in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    st = [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("LINEBELOW", (0, 0), (-1, -1), .25, colors.HexColor("#D5DCE4")),
          ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if zebra:
        st += [("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT])]
    t.setStyle(TableStyle(st))
    return t


def _footer(canvas, doc):
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5); canvas.setFillColor(GREY)
    canvas.drawString(18 * mm, 10 * mm, "TREKVERSE Smart Campus - confidential academic record")
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc.page}")
    canvas.setFillColor(TEAL); canvas.rect(0, A4[1] - 6 * mm, A4[0], 6 * mm, stroke=0, fill=1)
    canvas.restoreState()


def _build(story):
    b = io.BytesIO()
    SimpleDocTemplate(b, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                      title="TREKVERSE report").build(story, onFirstPage=_footer, onLaterPages=_footer)
    return b.getvalue()


def student_report(d: dict, model_info: dict) -> bytes:
    s, p = d["student"], d.get("prediction")
    story = [Paragraph("Student Academic Report", H1),
             Paragraph(escape(f"{s['name']} ({s['id']}) | {s['dept']} | Semester {s['semester']} | Generated {date.today():%d %b %Y}"), SMALL),
             Spacer(1, 8)]
    kp = [["Overall attendance", f"{d['overall_attendance']}%" if d["overall_attendance"] is not None else "n/a",
           "Previous CGPA", s["prev_cgpa"], "Backlogs", s["backlogs"]]]
    if p:
        kp.append(["Estimated final marks", f"{p['estimate']} / 100", "Likely range", f"{p['low']} - {p['high']}", "Support band", p["band"]])
    t = Table([[Paragraph(f"<b>{escape(str(c))}</b>" if i % 2 == 0 else escape(str(c)), CELL) for i, c in enumerate(r)] for r in kp],
              colWidths=[38 * mm, 28 * mm, 30 * mm, 28 * mm, 26 * mm, 24 * mm])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("BOX", (0, 0), (-1, -1), .5, colors.HexColor("#D5DCE4")),
                           ("INNERGRID", (0, 0), (-1, -1), .25, colors.white), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story += [t, Paragraph("Subject performance", H2)]
    story.append(_table(["Code", "Subject", "Internal /40", "Quiz /10", "Assign. /10", "Attendance", "Classes to reach target"],
                        [[x["code"], x["name"], x["internal"], x["quiz"], x["assignment"],
                          f"{x['attendance_pct']}% ({x['attended']}/{x['held']})" if x["held"] else "-", x["classes_needed"]] for x in d["subjects"]],
                        [16 * mm, 42 * mm, 20 * mm, 17 * mm, 20 * mm, 32 * mm, 27 * mm]))
    if p:
        story += [Paragraph("Why this estimate", H2),
                  Paragraph("Contribution of each factor compared with an average student (SHAP). Positive values raise the estimate. "
                            "This explains the model, it does not prove cause.", SMALL), Spacer(1, 3),
                  _table(["Factor", "Student's value", "Effect on estimate (marks)"],
                         [[f["factor"], f["value"], f"{f['effect']:+.2f}"] for f in p["factors"]], [60 * mm, 40 * mm, 60 * mm])]
        for r in p["reasons"]:
            story.append(Paragraph("- " + escape(r), BODY))
    strengths = [x["name"] for x in d["subjects"] if (x["score_pct"] or 0) >= 75]
    weak = [x["name"] for x in d["subjects"] if x["score_pct"] is not None and x["score_pct"] < 60]
    story += [Paragraph("Strengths and areas for practice", H2),
              Paragraph("<b>Strengths:</b> " + escape(", ".join(strengths) or "Keep building consistency across subjects."), BODY),
              Paragraph("<b>Practice:</b> " + escape(", ".join(weak) or "No subject currently below 60%."), BODY)]
    if d.get("topics"):
        wt = [t for t in d["topics"] if t["score"] < 50][:6]
        if wt:
            story.append(Paragraph("<b>Weak topics:</b> " + escape("; ".join(f"{t['topic']} ({t['subject']}, {t['score']:g}%)" for t in wt)), BODY))
    plan = (d.get("plan") or {}).get("plan") or []
    if plan:
        story += [Paragraph("Weekly study plan", H2),
                  _table(["Subject", "Hours/week", "Focus", "Revise before"], [[r["subject"], r["hours"], r["focus"], r["revise_before"] or "-"] for r in plan],
                         [38 * mm, 22 * mm, 80 * mm, 26 * mm])]
    story += [Spacer(1, 12), Paragraph(
        f"<b>Report details:</b> model {escape(model_info['algorithm'])} ({model_info['version']}), trained on {escape(model_info['source'])}. "
        "Predictions are estimates that can be wrong or reflect incomplete data. They support discussion and timely help; "
        "consequential decisions remain with qualified faculty.", SMALL)]
    return _build(story)


def table_report(title: str, header: list[str], rows: list[list], note: str = "") -> bytes:
    story = [Paragraph(escape(title), H1), Paragraph(f"Generated {date.today():%d %b %Y}", SMALL), Spacer(1, 10),
             _table(header, rows)]
    if note:
        story += [Spacer(1, 10), Paragraph(escape(note), SMALL)]
    return _build(story)
