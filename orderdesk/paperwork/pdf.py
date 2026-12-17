"""Shared PDF helpers: text clean-up, the letterhead and a few drawing shortcuts.

Why: job cards, quotes and invoices all start the same way, so that lives here
once. We use fpdf2's built-in Helvetica, which only knows latin-1 characters.
"""
from fpdf import FPDF

COMPANY = "Hollins & Marsh"
TAGLINE = "Made-to-measure bathroom furniture, Surrey"
VAT_PLACEHOLDER = "VAT reg. GB 000 0000 00 (demo)"  # invented: no real VAT number

# Characters customers paste in that Helvetica cannot draw, and a plain stand-in.
LOOK_ALIKES = {
    "‘": "'", "’": "'", "“": '"', "”": '"',
    "–": "-", "—": "-", "…": "...", " ": " ", "•": "*",
}


def safe_text(text: object) -> str:
    """Make any text safe to print: swap look-alikes, then drop what latin-1 can't hold.

    Why: fpdf2 raises an error on a character outside latin-1 (emoji, curly
    quotes), which would stop a whole job card over one customer note. The
    pound sign is latin-1, so it is kept.
    """
    cleaned = "".join(LOOK_ALIKES.get(char, char) for char in str(text or ""))
    return cleaned.encode("latin-1", "ignore").decode("latin-1").strip()


def money(amount) -> str:
    """£1,234.50 style text for a Decimal or float."""
    return f"£{amount:,.2f}"


def new_pdf(title: str) -> FPDF:
    """An A4 page with the company letterhead and the document title."""
    pdf = FPDF(format="A4")
    pdf.set_compression(False)  # files are tiny, and uncompressed text can be searched in tests
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 9, COMPANY, new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 5, TAGLINE, new_x="LMARGIN", new_y="NEXT")
    pdf.cell(0, 5, VAT_PLACEHOLDER, new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, safe_text(title), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    return pdf


def line(pdf: FPDF, text: object, size: int = 10, bold: bool = False) -> None:
    """One paragraph of text, cleaned first. It wraps if it is longer than the page is wide."""
    pdf.set_font("Helvetica", "B" if bold else "", size)
    pdf.multi_cell(0, line_height(size), safe_text(text), new_x="LMARGIN", new_y="NEXT")


def line_height(size: int) -> float:
    return size * 0.55 + 1.5


def wrapped_height(pdf: FPDF, text: object, width: float, size: int = 10, bold: bool = False) -> float:
    """How tall this text will be once wrapped to `width`, so callers can keep blocks together."""
    pdf.set_font("Helvetica", "B" if bold else "", size)
    rows = pdf.multi_cell(width, line_height(size), safe_text(text), dry_run=True, output="LINES")
    return max(len(rows), 1) * line_height(size)


def to_bytes(pdf: FPDF) -> bytes:
    return bytes(pdf.output())
