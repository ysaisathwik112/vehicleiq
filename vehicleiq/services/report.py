"""PDF inspection report (ReportLab)."""
from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape


def build_report_pdf(r: dict) -> bytes:
    from reportlab.lib.pagesizes import A4  # lazy: reportlab needs Pillow, keep the core importable without it
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table
    e = lambda x: escape(str(x))
    buf, st = BytesIO(), getSampleStyleSheet()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="Vehicle Inspection Report")
    f = [Paragraph("VEHICLE INSPECTION REPORT", st["Title"]),
         Paragraph(f"Vehicle: {e(r.get('vehicle', 'Unknown (Generic Vehicle Mode)'))} &nbsp; Type: {e(r.get('category', 'unknown'))}", st["Normal"]),
         Paragraph(f"Date: {e(r.get('date', '-'))} &nbsp; Overall health: {e(r['overall_health']) if r.get('overall_health') is not None else 'N/A (insufficient evidence)'}", st["Normal"]),
         Spacer(1, 10), Paragraph("Domain scores", st["Heading2"]),
         Table([["Domain", "Score"]] + [[k, "N/A" if v is None else str(v)] for k, v in r.get("domains", {}).items()]),
         Paragraph("Findings", st["Heading2"])]
    for d in r.get("findings") or [{"damage_type": "None recorded", "location": "-", "severity": "-", "confidence": None, "recommendation": "", "source": "-"}]:
        c = d.get("confidence")
        f.append(Paragraph(f"{e(d['damage_type'])} at {e(d['location'])} — {e(d['severity'])}"
                           f"{f' (confidence {c:.0%})' if c is not None else ''}; source: {e(d.get('source', '-'))}. {e(d['recommendation'])}", st["Normal"]))
    f += [Spacer(1, 10), Paragraph("Visual analysis is advisory only and cannot confirm mechanical failure.", st["Italic"])]
    doc.build(f)
    return buf.getvalue()
