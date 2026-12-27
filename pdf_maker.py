"""Calculates totals and draws the PDF. AI never does the maths."""
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, Spacer, Image

SECTIONS = ["info", "supplier", "items", "delivery", "totals", "signature"]
COLOURS = {"blue": "#1f4e79", "green": "#1e6b45", "maroon": "#7b1e3a", "grey": "#333f4b"}
DEFAULT = {"colour": "blue", "compact": False, "highlight_delivery": False,
           "large_supplier": False, "order": SECTIONS}

def validate(raw):
    """Accept only approved layout options from the AI."""
    raw = raw if isinstance(raw, dict) else {}
    spec = dict(DEFAULT)
    if raw.get("colour") in list(COLOURS):
        spec["colour"] = raw["colour"]
    for key in ("compact", "highlight_delivery", "large_supplier"):
        if isinstance(raw.get(key), bool):
            spec[key] = raw[key]
    wanted = raw.get("order") if isinstance(raw.get("order"), list) else []
    order = list(dict.fromkeys(s for s in wanted if s in SECTIONS))
    spec["order"] = order + [s for s in SECTIONS if s not in order]
    return spec

def money(x):
    return x.quantize(Decimal("0.01"), ROUND_HALF_UP)

def totals(items, tax_rate):
    lines = [money(Decimal(str(i["Quantity"])) * Decimal(str(i["Unit price"]))) for i in items]
    sub = sum(lines, Decimal("0"))
    tax = money(sub * Decimal(str(tax_rate)) / 100)
    return lines, sub, tax, sub + tax

def make_pdf(po, items, spec, logo=None):
    accent = colors.HexColor(COLOURS[spec["colour"]])
    size, gap = (8, 6) if spec["compact"] else (10, 12)
    body = ParagraphStyle("b", fontName="Helvetica", fontSize=size, leading=size * 1.35)
    head = ParagraphStyle("h", parent=body, fontName="Helvetica-Bold", fontSize=size + 8,
                          leading=(size + 8) * 1.3, textColor=accent)
    P = lambda text, style=body: Paragraph(escape(str(text)).replace("\n", "<br/>"), style)
    width = A4[0] - 72

    def table(rows, widths, extra=(), **kw):
        t = Table(rows, colWidths=[width * w for w in widths], **kw)
        t.setStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.lightgrey),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"), *extra])
        return t

    lines, sub, tax, grand = totals(items, po["tax_rate"])
    shade = [("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#fff2b3"))]
    supplier = ParagraphStyle("s", parent=body, fontSize=size + 3, leading=(size + 3) * 1.35) \
        if spec["large_supplier"] else body
    rows = [[P(h) for h in ("Code", "Description", "Qty", "Unit price", "Amount")]]
    rows += [[P(i["Code"]), P(i["Description"]), P(i["Quantity"]),
              P(f'{Decimal(str(i["Unit price"])):,.2f}'), P(f"{a:,.2f}")]
             for i, a in zip(items, lines)]
    blocks = {
        "info": table([[P(f'PO number: {po["number"]}'), P(f'PO date: {po["date"]}'),
                        P(f'Plant: {po["plant"]}')]], [.34, .33, .33]),
        "supplier": table([[P("SUPPLIER"), P("BUYER")],
                           [P(po["supplier"], supplier), P(po["company"])]], [.5, .5]),
        "items": table(rows, [.14, .42, .1, .16, .18], repeatRows=1,
                       extra=[("LINEBELOW", (0, 0), (-1, 0), 1.5, accent)]),
        "delivery": table([[P(f'Delivery date: {po["delivery"]}'),
                            P(f'Payment terms: {po["terms"]}')]], [.5, .5],
                          extra=shade if spec["highlight_delivery"] else []),
        "totals": table([[P("Subtotal"), P(f"INR {sub:,.2f}")],
                         [P(f'Tax ({po["tax_rate"]:g}%)'), P(f"INR {tax:,.2f}")],
                         [P("GRAND TOTAL", head), P(f"INR {grand:,.2f}", head)]], [.5, .5]),
        "signature": P("\n\nAuthorised signatory: ______________________"),
    }
    story = []
    if logo:
        w, h = ImageReader(BytesIO(logo)).getSize()
        k = min(120 / w, 50 / h)
        story.append(Image(BytesIO(logo), w * k, h * k, hAlign="LEFT"))
    story.append(P("PURCHASE ORDER", head))
    for name in spec["order"]:
        story += [Spacer(1, gap), blocks[name]]
    out = BytesIO()
    SimpleDocTemplate(out, pagesize=A4, leftMargin=36, rightMargin=36,
                      title=f'PO {po["number"]}').build(story)
    return out.getvalue()
