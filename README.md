# pdf-acroform-builder

Generate fillable **AcroForm PDF forms** from a single JSON spec — plain native PDF styling, accessibility built in, zero non-stdlib-deps beyond reportlab.

```json
{"title": "Leave Request", "sections": [{"title": "Details", "fields": [
  {"type": "text", "name": "full_name", "label": "Full name", "required": true, "hint": "As per NRIC"},
  {"type": "radio", "name": "leave_type", "label": "Leave type", "options": ["Annual", "Sick"], "required": true}
]}]}
```
→ a 2-page fillable PDF with text fields, checkboxes, radios, dropdowns, multi-line areas.

## Why

Building AcroForm PDFs with reportlab works, but the library has sharp edges that produce **corrupt PDFs that Acrobat refuses to save** (error 135) and **layout overlaps** that text extraction can't detect. This builder wraps reportlab with every pitfall fixed and verified:

- ✅ Slash-free radio export values (the `/`-prefix bug that corrupts appearance dicts → Acrobat error 135)
- ✅ `choice()` empty-value crash workaround
- ✅ Footers drawn in-canvas (pypdf rewrites silently drop the AcroForm)
- ✅ Hint/date-label layout without box overlap
- ✅ **Built-in post-build pikepdf structural check** — every build validates appearance-state keys and tooltips before the PDF leaves the script

## Accessibility (WebAIM / Adobe 508 best practices)

- Every field carries a `/TU` tooltip = visible label + "(required)" + hint
- Real `/Ff` required bits (Acrobat submit-time validation)
- Readable radio export values (`MacBook_Pro_14_`, not `opt_1`) — read aloud by screen readers
- Tab order follows visual order

## Quick start

```bash
pip install reportlab pypdf pikepdf
python3 scripts/acroform_build.py spec.json -o form.pdf
# → {"pages": 2, "fields": 14, "structure_ok": true}
```

Verify (field listing + visual check):

```bash
python3 -c "from pypdf import PdfReader; print(PdfReader('form.pdf').get_fields())"
```

Full spec reference, pitfalls, and debug recipe: see [SKILL.md](SKILL.md). Example spec: [scripts/examples/onboarding_example.json](scripts/examples/onboarding_example.json).

## Layout

```
scripts/acroform_build.py          # the builder (JSON spec → fillable PDF)
scripts/examples/onboarding_example.json
SKILL.md                           # full spec format, pitfalls, verification
```

## Field types

`text` · `textarea` (rows) · `checkbox` · `radio` (≥2 options) · `dropdown` · `date` (YYYY-MM-DD hint)

## License

MIT
