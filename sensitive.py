"""Finds emails, phone numbers and card numbers in recognized text (for Auto-blur)."""
import re

from PyQt6.QtCore import QRect

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"(?<!\w)\+?\d[\d ().-]{6,}\d(?!\w)")
CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
BANGLA = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


def find_spans(text):
    """Character ranges in `text` that look like an email, phone or card number."""
    text = text.translate(BANGLA)  # same length, so the positions stay valid
    spans = []
    for pattern in (EMAIL, CARD, PHONE):
        for match in pattern.finditer(text):
            value = match.group()
            if pattern is not EMAIL and sum(c.isdigit() for c in value) < 8:
                continue
            spans.append((match.start(), match.end()))
    return spans


def boxes_from_lines(lines, padding=3):
    """`lines` is a list of lines, each a list of (word, QRect). Returns the rectangles
    that cover every sensitive match."""
    boxes = []
    for words in lines:
        text, ranges = "", []
        for word, rect in words:
            if text:
                text += " "
            ranges.append((len(text), len(text) + len(word), rect))
            text += word
        for start, end in find_spans(text):
            hit = [rect for a, b, rect in ranges if a < end and b > start]
            if not hit:
                continue
            united = QRect(hit[0])
            for rect in hit[1:]:
                united = united.united(rect)
            boxes.append(united.adjusted(-padding, -padding, padding, padding))
    return merge(boxes)


def merge(boxes):
    """Drops boxes that are inside another box (a card number is also a 'phone')."""
    boxes = sorted(boxes, key=lambda r: -(r.width() * r.height()))
    kept = []
    for box in boxes:
        if not any(big.contains(box) or big.intersected(box).width() * big.intersected(box).height()
                   > 0.6 * box.width() * box.height() for big in kept):
            kept.append(box)
    return kept
