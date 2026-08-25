#!/usr/bin/env python3
"""Build a fillable AcroForm PDF from a JSON spec — plain native PDF form
styling (black text, gray-bordered widgets, standard Helvetica), no theme.

Uses ONLY native AcroForm widget appearance streams (fillColor/borderColor/
borderStyle on the widgets themselves) — no painted background boxes, no
external icon libraries.

Usage: python3 notion_form.py spec.json -o out.pdf
Prints {"pages": N, "fields": M} JSON on success; exits non-zero with a
clear error on spec problems.
"""
import argparse
import json
import sys

from reportlab.lib.pagesizes import A4, letter
from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

# ---- Native/classic PDF form styling (no theme) ----
from reportlab.lib.colors import black, Color
INK = black                      # primary text
GRAY = Color(0.35, 0.35, 0.35)   # secondary text
BOX_FILL = None                  # widget default background (white)
BOX_BORDER = Color(0.55, 0.55, 0.55)  # neutral gray widget border
ACCENT = black                   # required asterisk (native look: same ink)
DIVIDER = Color(0.75, 0.75, 0.75)

PAGE_SIZES = {"A4": A4, "Letter": letter}
FIELD_TYPES = {"text", "textarea", "checkbox", "radio", "dropdown", "date"}


class Layout:
    """Cursor + pagination over the page."""

    def __init__(self, c, pw, ph, margin, footer=None):
        self.c, self.pw, self.ph, self.margin = c, pw, ph, margin
        self.footer = footer
        self.y = ph - margin
        self.pages = 1

    def finish_page(self):
        if self.footer:
            self.c.setFillColor(GRAY)
            self.c.setFont("Helvetica", 8)
            self.c.drawString(self.margin, 28, self.footer)
        self.c.showPage()
        self.pages += 1

    def need(self, h):
        if self.y - h < self.margin + 36:  # keep room for footer
            self.finish_page()
            self.y = self.ph - self.margin


def wrap_text(c, text, font, size, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if c.stringWidth(trial, font, size) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def build(spec, out_path):
    pw, ph = PAGE_SIZES[spec.get("page_size", "A4")]
    margin = spec.get("margin", 56)
    c = canvas.Canvas(out_path, pagesize=(pw, ph))

    lay = Layout(c, pw, ph, margin, footer=spec.get("footer"))
    content_w = pw - 2 * margin

    # ---- Document header (Notion page style) ----
    c.setFillColor(INK)
    c.setFont("Helvetica-Bold", 18)
    c.drawString(margin, lay.y - 26, spec.get("title", "Untitled Form"))
    lay.y -= 36
    if spec.get("subtitle"):
        c.setFillColor(GRAY)
        c.setFont("Helvetica", 10)
        c.drawString(margin, lay.y - 10, spec["subtitle"])
        lay.y -= 24
    c.setStrokeColor(DIVIDER)
    c.setLineWidth(1)
    c.line(margin, lay.y, pw - margin, lay.y)
    lay.y -= 24

    field_count = 0
    seen = set()

    for sec in spec.get("sections", []):
        lay.need(60)
        c.setFillColor(INK)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(margin, lay.y - 11, sec.get("title", ""))
        lay.y -= 28

        for f in sec.get("fields", []):
            ftype = f.get("type")
            if ftype not in FIELD_TYPES:
                raise SystemExit(f"ERROR: field '{f.get('name')}': unknown "
                                 f"type '{ftype}' (allowed: {sorted(FIELD_TYPES)})")
            name = f["name"]
            if name in seen:
                raise SystemExit(f"ERROR: duplicate field name '{name}'")
            seen.add(name)
            if ftype == "radio" and len(f.get("options", [])) < 2:
                raise SystemExit(f"ERROR: radio '{name}' needs >= 2 options")
            if ftype == "dropdown" and not f.get("options"):
                raise SystemExit(f"ERROR: dropdown '{name}' needs options")
            field_count += 1
            draw_field(c, lay, margin, content_w, f, ftype)

    # ---- Close the final page (stamps footer) and save ----
    lay.finish_page()
    c.save()
    from pypdf import PdfReader
    n_pages = len(PdfReader(out_path).pages)
    result = {"pages": n_pages, "fields": field_count}
    # Post-build structural sanity check: catches malformed AP keys (the
    # Acrobat error-135 class of bug) and missing tooltips before delivery.
    try:
        import pikepdf
        pdf = pikepdf.open(out_path)
        bad_ap = 0
        for fld in pdf.Root.AcroForm.Fields:
            kids = fld.get("/Kids")
            for w in (kids if kids is not None else [fld]):
                if w.get("/TU") is None and fld.get("/TU") is None:
                    print(f"WARNING: field '{fld.get('/T')}' has no tooltip",
                          file=sys.stderr)
                for state in ("/N", "/D", "/R"):
                    d = (w.get("/AP") or {}).get(state)
                    if d is None:
                        continue
                    for k in d.keys():
                        if str(k) in ("/", "") or "QPDFFake" in str(k):
                            bad_ap += 1
        if bad_ap:
            print(f"ERROR: {bad_ap} malformed appearance-state keys — "
                  "PDF is corrupt (Acrobat will fail to save). Rebuild with "
                  "slash-free radio export values.", file=sys.stderr)
            sys.exit(1)
        pdf.close()
        result["structure_ok"] = True
    except ImportError:
        result["structure_ok"] = "unchecked (pikepdf not installed)"
    return result


def draw_field(c, lay, margin, content_w, f, ftype):
    label = f.get("label", f["name"].replace("_", " ").title())
    # Accessibility (WebAIM/Adobe 508 guidance): every field carries a /TU
    # tooltip mirroring the visible label; required fields say "(required)".
    req = bool(f.get("required"))
    tip = label + (" (required)" if req else "")
    if f.get("hint"):
        tip += " — " + f["hint"]
    # Tab order follows widget creation order (PDF spec: structure/Annots
    # order); fields are emitted in visual order so tabbing is correct.
    half = f.get("width") == "half"
    w = content_w / 2 - 8 if half else content_w
    x = margin

    label_h = 14
    hint_lines = wrap_text(c, f["hint"], "Helvetica", 8, w) if f.get("hint") else []
    hint_h = 10 * len(hint_lines) + (4 if hint_lines else 0)

    if ftype == "checkbox":
        lay.need(label_h + hint_h + 22)
        # Native AcroForm checkbox: the widget's own appearance stream draws
        # the box, fill, border and check mark.
        box_y = lay.y - 14
        c.acroForm.checkbox(name=f["name"], tooltip=tip, x=x, y=box_y, size=14,
                            buttonStyle="check", borderWidth=1,
                            borderStyle="solid",
                            borderColor=BOX_BORDER, fillColor=BOX_FILL,
                            textColor=INK, forceBorder=True,
                            fieldFlags="required" if req else "")
        c.setFillColor(INK)
        c.setFont("Helvetica", 10)
        c.drawString(x + 22, box_y + 3, label)
        if req:
            c.setFillColor(ACCENT)
            c.drawString(x + 24 + c.stringWidth(label, "Helvetica", 10),
                         box_y + 3, " *")
        lay.y = box_y - 6 - hint_h
    elif ftype == "radio":
        opts = f["options"]
        lay.need(label_h + hint_h + 26)
        c.setFillColor(GRAY)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(x, lay.y - 10, label.upper())
        if req:
            c.setFillColor(ACCENT)
            c.drawString(x + c.stringWidth(label.upper(), "Helvetica-Bold", 9) + 3,
                         lay.y - 10, "*")
        lay.y -= 22
        cx = x
        # radio group flags must be identical for every kid (reportlab enforces)
        rflags = "noToggleToOff radio" + (" required" if req else "")
        for i, opt in enumerate(opts):
            # NOTE: value must NOT start with '/' — reportlab writes it as an
            # AP name key; a leading slash yields a malformed empty-name key
            # that breaks Acrobat (error 135 on save) and widget interaction.
            # Use readable sanitized option text: the export value is read
            # aloud by screen readers alongside the group tooltip.
            export = "".join(ch if ch.isalnum() else "_" for ch in opt)[:40] or f"opt_{i}"
            c.acroForm.radio(name=f["name"], value=export, tooltip=tip,
                             selected=False, x=cx, y=lay.y - 4, size=12,
                             buttonStyle="circle", shape="circle",
                             borderWidth=1, borderStyle="solid",
                             borderColor=BOX_BORDER, fillColor=BOX_FILL,
                             forceBorder=True, fieldFlags=rflags)
            c.setFillColor(INK)
            c.setFont("Helvetica", 10)
            c.drawString(cx + 18, lay.y - 2, opt)
            cx += 18 + c.stringWidth(opt, "Helvetica", 10) + 18
        lay.y -= 12 - hint_h
    else:
        if ftype == "textarea":
            h = 16 + 18 * int(f.get("rows", 3))
        else:
            h = 30
        lay.need(label_h + h + hint_h + 14)
        c.setFillColor(GRAY)
        c.setFont("Helvetica-Bold", 9)
        c.drawString(x, lay.y - 10, label.upper())
        if req:
            c.setFillColor(ACCENT)
            c.drawString(x + c.stringWidth(label.upper(), "Helvetica-Bold", 9) + 3,
                         lay.y - 10, "*")
        lay.y -= 16
        if ftype == "dropdown":
            # reportlab bug: choice() with options but empty value crashes
            # (lbextras unbound) — pass first option as the default value.
            c.acroForm.choice(name=f["name"], value=f["options"][0],
                              options=f["options"], tooltip=tip,
                              x=x, y=lay.y - h, width=w, height=h,
                              fontSize=10, borderWidth=1,
                              borderStyle="solid",
                              borderColor=BOX_BORDER, fillColor=BOX_FILL,
                              textColor=INK, forceBorder=True,
                              fieldFlags="required" if req else "")
        else:
            # Native AcroForm text widget: appearance stream renders the
            # Notion gray fill + border; typed text uses the widget font.
            c.acroForm.textfield(name=f["name"], tooltip=tip, x=x, y=lay.y - h,
                                 width=w, height=h, fontSize=10,
                                 borderWidth=1, borderStyle="solid",
                                 fillColor=BOX_FILL, borderColor=BOX_BORDER,
                                 textColor=INK, forceBorder=True,
                                 fieldFlags=("multiline" if ftype == "textarea" else "")
                                 + (" required" if req else ""))
        if ftype == "date":  # format hint on the label line, right-aligned
            c.setFillColor(GRAY)
            c.setFont("Helvetica", 8)
            c.drawRightString(x + w, lay.y + 16, "YYYY-MM-DD")
        lay.y -= h + 8  # hint space reserved below the box (not inside it)
    # hint text under the field
    if hint_lines:
        c.setFillColor(GRAY)
        c.setFont("Helvetica", 8)
        for line in hint_lines:
            c.drawString(x + 2, lay.y - 6, line)
            lay.y -= 10
        lay.y -= 4
    lay.y -= 10


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()
    with open(args.spec, encoding="utf-8") as fh:
        spec = json.load(fh)
    # icons are no longer supported; strip them gracefully
    for key in ("icon",):
        if spec.pop(key, None):
            print("NOTE: 'icon' is no longer supported; ignored.", file=sys.stderr)
    for sec in spec.get("sections", []):
        sec.pop("icon", None)
    result = build(spec, args.out)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
