"""The workshop job card: what to build, with no prices on it.

Why: the workshop only needs the spec. A loud banner stops anyone starting
work on an order that is still missing decisions.
"""
from orderdesk.paperwork.pdf import line, new_pdf, safe_text, to_bytes, wrapped_height
from orderdesk.rules.spec import missing_fields

OPTIONS = [("Paint", "paint_colour"), ("Stone top", "stone_top"), ("Basin", "basin"),
           ("Taps", "taps"), ("Waste", "waste"), ("Handles", "handles")]


def _surname(name: str) -> str:
    parts = str(name or "").split()
    return parts[-1] if parts else "(unknown)"


def _not_ready_banner(pdf, items: "list[dict]") -> None:
    problems = [f"item {item['item_no']}: {', '.join(fields)}"
                for item in items if (fields := missing_fields(item))]
    if not problems:
        return
    pdf.set_fill_color(200, 30, 30)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 12)
    pdf.multi_cell(0, 8, safe_text("NOT READY: missing " + "; ".join(problems)),
                   fill=True, new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(3)


def _item_lines(item: dict) -> "list[tuple[str, int, bool]]":
    """The (text, font size, bold) lines of one item block."""
    product = item.get("product") or "(product not set)"
    size = " x ".join(str(item.get(key) or "?") for key in ("width_mm", "depth_mm", "height_mm"))
    lines = [(f"Item {item['item_no']}: {product}", 12, True), (f"Size (W x D x H): {size} mm", 10, False)]
    for label, key in OPTIONS:
        value = item.get(key)
        if value or key in missing_fields(item):
            lines.append((f"{label}: {value or '-'}", 10, False))
    if item.get("notes"):
        lines.append((f"Notes: {item['notes']}", 10, False))
    return lines


def _item_block(pdf, item: dict) -> None:
    """Draw one item, starting a new page first if it would be split across two."""
    lines = _item_lines(item)
    height = sum(wrapped_height(pdf, text, pdf.epw, size, bold) for text, size, bold in lines)
    if pdf.will_page_break(height + 3):
        pdf.add_page()
    pdf.ln(3)
    for text, size, bold in lines:
        line(pdf, text, size, bold)


def job_card_pdf(order: dict, customer: dict, items: "list[dict]") -> bytes:
    """Draw the job card for one order."""
    pdf = new_pdf("Job card")
    line(pdf, order["order_id"], 28, bold=True)
    line(pdf, f"Customer: {_surname(customer.get('name'))}")
    line(pdf, f"Deliver to: {order.get('delivery_postcode') or '-'}   "
              f"Week of: {order.get('target_delivery_week') or '-'}")
    pdf.ln(3)
    _not_ready_banner(pdf, items)
    for item in items:
        _item_block(pdf, item)
    return to_bytes(pdf)
