"""PDF building blocks shared by the document renderers."""

import random
from datetime import date

from reportlab import rl_config
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, Table, TableStyle

from oracle.documents import Address, Document, NamedSite, Signature
from oracle.synth.world import World

rl_config.invariant = 1

STYLES = getSampleStyleSheet()
H1 = ParagraphStyle("h1", parent=STYLES["Heading1"], fontSize=15, spaceAfter=8)
H2 = ParagraphStyle("h2", parent=STYLES["Heading2"], fontSize=11.5, spaceBefore=8, spaceAfter=4)
BODY = ParagraphStyle("body", parent=STYLES["BodyText"], fontSize=9.5, leading=12.5)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=7.5, leading=9, textColor=colors.grey)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8, leading=10)


class Renderer:
    def __init__(self, world: World, doc: Document):
        self.w = world
        self.doc = doc
        self.rng = random.Random(f"{world.seed}:{doc.path}")

    def d(self, day: date | None) -> str:
        if day is None:
            return "________"
        return {
            "iso": day.isoformat(),
            "us": day.strftime("%m/%d/%Y"),
            "long": day.strftime("%B %-d, %Y"),
            "dmy": day.strftime("%d-%b-%Y"),
        }[self.w.date_style]

    def address(self, a: Address | None) -> str:
        return f"{a.line}, {a.city}, {a.state} {a.zip}" if a else ""

    def site(self, s: NamedSite | None) -> str:
        return f"{s.name}<br/>{self.address(s.address)}" if s else ""

    def signature(self, sig: Signature | None, label: str = "Signature") -> list:
        if sig and sig.signed:
            style = self.rng.choice(["slash", "esign", "wet"])
            mark = {
                "slash": f"/s/ {sig.signer}",
                "esign": f"Electronically signed by {sig.signer} on {self.d(sig.signed_date)} "
                f"(Signature ID {self.rng.randrange(16**8):08X})",
                "wet": f"<font name='Times-Italic' size='13'>{sig.signer}</font>",
            }[style]
            return [kv([(label, mark), ("Date", self.d(sig.signed_date))])]
        return [kv([(label, "_______________________________"), ("Date", "______________")])]


def para(text: str, style=BODY) -> Paragraph:
    return Paragraph(text, style)


def kv(rows: list[tuple[str, str]], widths=(1.9 * inch, 4.9 * inch)) -> Table:
    table = Table([[para(f"<b>{k}</b>", CELL), para(v, CELL)] for k, v in rows], colWidths=widths)
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    return table


def grid(header: list[str], rows: list[list[str]], widths=None) -> Table:
    data = [[para(f"<b>{h}</b>", CELL) for h in header]] + [[para(str(c), CELL) for c in row] for row in rows]
    table = Table(data, colWidths=widths, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    return table
