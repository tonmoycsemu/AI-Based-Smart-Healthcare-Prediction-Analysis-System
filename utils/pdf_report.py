"""PDF prediction report built in memory with ReportLab (FR-RPT-01 .. 05)."""
from __future__ import annotations

import io
from xml.sax.saxutils import escape

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (  # noqa: E402
    Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

from config import APP_FULL_NAME, DISCLAIMER, DISEASES  # noqa: E402
from utils.feature_specs import FIELDS, display_value, label_of  # noqa: E402
from utils.helpers import age_from_dob, fmt_dt, fmt_pct, now_local  # noqa: E402

INK = colors.HexColor("#12343B")
TEAL = colors.HexColor("#0E7C86")
MUTED = colors.HexColor("#5E7275")
LINE = colors.HexColor("#D3DFDC")
AMBER = colors.HexColor("#B45309")
SAGE = colors.HexColor("#2F7D5B")


def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontName="Helvetica-Bold", fontSize=17,
                                textColor=INK, alignment=TA_LEFT, spaceAfter=2),
        "sub": ParagraphStyle("s", parent=ss["Normal"], fontSize=9, textColor=MUTED, spaceAfter=10),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold", fontSize=12,
                             textColor=INK, spaceBefore=10, spaceAfter=5),
        "body": ParagraphStyle("b", parent=ss["Normal"], fontSize=9.5, leading=13.5, textColor=colors.black),
        "small": ParagraphStyle("sm", parent=ss["Normal"], fontSize=8, leading=11, textColor=MUTED),
        "cell": ParagraphStyle("c", parent=ss["Normal"], fontSize=8.5, leading=11),
        "result": ParagraphStyle("r", parent=ss["Normal"], fontName="Helvetica-Bold", fontSize=12, leading=16),
    }


def _p(text, style) -> Paragraph:
    return Paragraph(escape("" if text is None else str(text)), style)


def _importance_png(disease: str, importance: dict, top: int = 10) -> io.BytesIO:
    items = sorted(importance.items(), key=lambda kv: kv[1])[-top:]
    fig, ax = plt.subplots(figsize=(6.4, 0.32 * len(items) + 0.7))
    ax.barh([label_of(disease, k) for k, _ in items], [v for _, v in items], color=DISEASES[disease]["color"])
    for i, (_, v) in enumerate(items):
        ax.text(v, i, f" {v:.1%}", va="center", fontsize=7.5)
    ax.set_xlabel("Relative importance in the model", fontsize=8)
    ax.tick_params(labelsize=7.5)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_xlim(0, max(v for _, v in items) * 1.22 if items else 1)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=170)
    plt.close(fig)
    buf.seek(0)
    return buf


def _table(data, widths, header=True, zebra=True) -> Table:
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("FONT", (0, 0), (-1, -1), "Helvetica", 8.5),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E7EFED")),
                  ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5), ("TEXTCOLOR", (0, 0), (-1, 0), INK)]
    if zebra:
        for r in range(2 if header else 1, len(data), 2):
            style.append(("BACKGROUND", (0, r), (-1, r), colors.HexColor("#F6FAF9")))
    t.setStyle(TableStyle(style))
    return t


def report_filename(prediction: dict) -> str:
    """Descriptive file name, e.g. Report_Diabetes_42_2026-11-28.pdf (FR-RPT-03)."""
    label = DISEASES[prediction["disease"]]["label"].replace("'", "").replace(" ", "")
    return f"Report_{label}_{prediction['prediction_id']}_{prediction['created_at']:%Y-%m-%d}.pdf"


def build_report(prediction: dict, metadata: dict | None, recommendations: list[dict]) -> bytes:
    """Return the PDF bytes for one stored prediction."""
    s = _styles()
    disease = prediction["disease"]
    d = DISEASES[disease]
    label = int(prediction["result_label"])
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=16 * mm, bottomMargin=18 * mm,
                            title=f"{d['label']} prediction report #{prediction['prediction_id']}",
                            author="AI Smart Healthcare (academic prototype)")
    width = A4[0] - 36 * mm
    story = []

    story.append(Paragraph(f"{escape(d['label'])} Prediction Report", s["title"]))
    story.append(Paragraph(f"{escape(APP_FULL_NAME)}<br/>Generated {escape(fmt_dt(now_local()))}", s["sub"]))

    # --- Patient and prediction information --------------------------------
    age = age_from_dob(prediction.get("date_of_birth"))
    info = [
        [_p("Patient name", s["cell"]), _p(prediction.get("full_name"), s["cell"]),
         _p("Prediction ID", s["cell"]), _p(f"#{prediction['prediction_id']}", s["cell"])],
        [_p("Age", s["cell"]), _p(age if age is not None else "Not provided", s["cell"]),
         _p("Date and time", s["cell"]), _p(fmt_dt(prediction["created_at"]), s["cell"])],
        [_p("Gender", s["cell"]), _p(prediction.get("gender") or "Not provided", s["cell"]),
         _p("Disease module", s["cell"]), _p(d["label"], s["cell"])],
        [_p("Username", s["cell"]), _p(prediction.get("username"), s["cell"]),
         _p("Model", s["cell"]), _p(f"{prediction['model_name']} ({prediction['model_version']})", s["cell"])],
    ]
    t = _table(info, [width * 0.17, width * 0.33, width * 0.17, width * 0.33], header=False, zebra=False)
    t.setStyle(TableStyle([("TEXTCOLOR", (0, 0), (0, -1), MUTED), ("TEXTCOLOR", (2, 0), (2, -1), MUTED)]))
    story.append(t)

    # --- Result ----------------------------------------------------------------
    story.append(Paragraph("Result", s["h2"]))
    wording = d["positive"] if label == 1 else d["negative"]
    state = AMBER if label == 1 else SAGE
    res = Table([[Paragraph(f'<font color="{state.hexval().replace("0x", "#")}">{escape(wording)}.</font>',
                            s["result"]),
                  Paragraph(f'<font size="20"><b>{fmt_pct(prediction.get("probability"))}</b></font><br/>'
                            '<font size="7.5" color="#5E7275">estimated probability of the positive class '
                            '(decision threshold 50%)</font>', s["body"])]],
                colWidths=[width * 0.6, width * 0.4])
    res.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, LINE), ("LINEBEFORE", (0, 0), (0, 0), 4, state),
                             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                             ("TOPPADDING", (0, 0), (-1, -1), 9), ("BOTTOMPADDING", (0, 0), (-1, -1), 9)]))
    story.append(res)

    # --- Inputs -------------------------------------------------------------
    story.append(Paragraph("Input parameters", s["h2"]))
    stats = (metadata or {}).get("feature_stats", {})
    categorical = {f["name"] for f in FIELDS[disease] if f["kind"] == "select"}
    hdr = ParagraphStyle("hdr", parent=s["cell"], fontName="Helvetica-Bold", textColor=INK)
    rows = [[Paragraph(h, hdr) for h in ("Parameter", "Entered value", "Typical range", "Mean (neg.)",
                                         "Mean (pos.)")]]
    for name, value in prediction["input_data"].items():
        st_ = None if name in categorical else stats.get(name)
        rows.append([_p(label_of(disease, name), s["cell"]), _p(display_value(disease, name, value), s["cell"]),
                     f"{st_['q25']:.4g} - {st_['q75']:.4g}" if st_ else "-",
                     f"{st_['mean_negative']:.4g}" if st_ else "-", f"{st_['mean_positive']:.4g}" if st_ else "-"])
    story.append(_table(rows, [width * 0.38, width * 0.17, width * 0.17, width * 0.14, width * 0.14]))
    story.append(Spacer(1, 3))
    story.append(Paragraph("Typical range = 25th to 75th percentile of the training dataset. Mean (neg.) and "
                           "Mean (pos.) = average of records labelled negative and positive. These figures give "
                           "context only; they are not healthy ranges.", s["small"]))

    # --- Feature analysis --------------------------------------------------------
    if metadata and metadata.get("feature_importance"):
        block = [Paragraph("Feature analysis", s["h2"]),
                 Paragraph(f"How much each input contributes to the {escape(metadata['algorithm'])} model "
                           f"overall ({escape(metadata['importance_method'])}). Feature importance describes "
                           "the model; it does not show that a factor causes the disease.", s["body"]),
                 Spacer(1, 4)]
        png = _importance_png(disease, metadata["feature_importance"])
        img = Image(png)
        ratio = img.imageHeight / img.imageWidth
        img.drawWidth, img.drawHeight = width * 0.85, width * 0.85 * ratio
        block.append(img)
        story.append(KeepTogether(block))

    # --- General health information -----------------------------------------------
    if recommendations:
        story.append(Paragraph("General health information", s["h2"]))
        for r in recommendations:
            story.append(Paragraph(f"<b>{escape(r['title'])}.</b> {escape(r['text'])}", s["body"]))
            story.append(Spacer(1, 4))

    def _footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 10 * mm, f"Prediction #{prediction['prediction_id']}  |  Educational estimate, "
                                            "not a diagnosis")
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {doc_.page}")
        canvas.setStrokeColor(TEAL)
        canvas.setLineWidth(2)
        canvas.line(18 * mm, A4[1] - 10 * mm, A4[0] - 18 * mm, A4[1] - 10 * mm)
        canvas.restoreState()

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
