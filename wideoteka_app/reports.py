"""Build the customer rental PDF with the application's branding."""

from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.utils.formats import date_format, number_format
from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle


BRAND = "Video Club Management System"
LOGO = Path(__file__).parent / "static" / "wideoteka_app" / "images" / "video-club-logo.png"
NAVY = colors.HexColor("#12233C")
MUTED = colors.HexColor("#465973")
LINE = colors.HexColor("#D7E3EE")
MINT = colors.HexColor("#DDF8F0")
PAPER = colors.HexColor("#F4F8FC")

PAGE_WIDTH, PAGE_HEIGHT = A4
MARGIN = 42
CONTENT_WIDTH = PAGE_WIDTH - 2 * MARGIN


# ReportLab ships these TrueType fonts, so the report can embed text on any OS.
REGULAR = "RentalReportRegular"
BOLD = "RentalReportBold"
pdfmetrics.registerFont(TTFont(REGULAR, "Vera.ttf"))
pdfmetrics.registerFont(TTFont(BOLD, "VeraBd.ttf"))

BODY = ParagraphStyle("RentalBody", fontName=REGULAR, fontSize=11, leading=16, textColor=NAVY)
TITLE = ParagraphStyle("RentalTitle", parent=BODY, fontName=BOLD, fontSize=27, leading=34)
CELL = ParagraphStyle("RentalCell", parent=BODY, fontSize=9, leading=14)
NUMBER = ParagraphStyle("RentalNumber", parent=CELL, alignment=TA_RIGHT)
TOTAL = ParagraphStyle("RentalTotal", parent=NUMBER, fontName=BOLD)


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.page_states = []

    def showPage(self):
        self.page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        page_count = len(self.page_states)
        for state in self.page_states:
            self.__dict__.update(state)
            self.setFillColor(MUTED)
            self.setFont(REGULAR, 9)
            self.drawRightString(PAGE_WIDTH - MARGIN, 29, f"Page {self._pageNumber} of {page_count}")
            super().showPage()
        super().save()


def draw_branding(pdf, document):
    pdf.drawImage(str(LOGO), MARGIN, PAGE_HEIGHT - 77, width=34, height=34, mask="auto")
    pdf.setFont(BOLD, 11)
    pdf.setFillColor(NAVY)
    pdf.drawString(MARGIN + 45, PAGE_HEIGHT - 64, BRAND)
    pdf.setStrokeColor(LINE)
    pdf.line(MARGIN, PAGE_HEIGHT - 91, PAGE_WIDTH - MARGIN, PAGE_HEIGHT - 91)
    pdf.line(MARGIN, 45, PAGE_WIDTH - MARGIN, 45)


def build_rental_report(customer_name, rentals):
    output = BytesIO()
    document = SimpleDocTemplate(
        output, pagesize=A4, title="Customer Rental Report", author=BRAND,
        leftMargin=MARGIN - 6, rightMargin=MARGIN - 6, topMargin=108, bottomMargin=55,
    )

    rows = [["#", "Movie title", "Rental date", "Rental days"]]
    total_days = 0
    for index, rental in enumerate(rentals, 1):
        rows.append([
            str(index), Paragraph(escape(rental.movie.title), CELL),
            date_format(rental.rental_date), number_format(rental.rental_days, use_l10n=True),
        ])
        total_days += rental.rental_days
    rows.append(["Total", "", "", Paragraph(number_format(total_days, use_l10n=True), TOTAL)])

    table = LongTable(
        rows, colWidths=[33, CONTENT_WIDTH - 198, 84, 81], repeatRows=1,
        rowSplitRange=(1, -2), hAlign="LEFT",
    )
    table.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, -1), REGULAR),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("ALIGN", (-1, 0), (-1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PAPER]),
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("FONTNAME", (0, 0), (-1, 0), BOLD),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("BACKGROUND", (0, -1), (-1, -1), MINT),
        ("FONTNAME", (0, -1), (-1, -1), BOLD),
        ("SPAN", (0, -1), (2, -1)),
    ]))

    document.build(
        [Paragraph("Customer Rental Report", TITLE), Spacer(1, 10),
         Paragraph(f"Customer: {escape(customer_name)}", BODY), Spacer(1, 22), table],
        onFirstPage=draw_branding, onLaterPages=draw_branding, canvasmaker=NumberedCanvas,
    )
    return output.getvalue()
