---
name: pdf-acroform
description: Use when creating fillable AcroForm PDFs from a JSON spec — plain native PDF form styling, no theme, no icons.
version: 3.1.0
author: David Liew
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [pdf, acroform, forms, native-widgets]
    category: productivity
    related_skills: [pdf, docx]
---

# AcroForm PDF Builder (Native Template)

Generate fillable PDF forms (text fields, textareas, checkboxes, radios, dropdowns) using a **plain native PDF form template** — black Helvetica text, white field backgrounds, simple gray widget borders. All field visuals come from the AcroForm widget's own appearance stream. No theme tokens, no icons, no decoration.

## When to Use

- Any "make me a fillable PDF" request: applications, intake, feedback, request, checklist forms.
- When a neutral, standards-looking PDF form is wanted (prints cleanly, looks like a classic government/enterprise form).
- NOT for non-form documents (use the generic `pdf` skill).

## Styling

| Element | Value |
|---|---|
| Text | black Helvetica; title 18pt bold, section headers 12pt bold, labels 9pt bold uppercase |
| Field fill | none (white — widget default) |
| Field border | neutral gray (`Color(0.55,0.55,0.55)`), 1pt solid |
| Required marker | asterisk in black after the label |
| Divider | light gray rule under the header |

Icons: not used. Spec `icon` keys are ignored with a note.

## How to Run

```bash
python3 scripts/notion_form.py spec.json -o form.pdf
```

(The script filename keeps its historical name; the skill directory was renamed to `pdf-acroform`.)

Verify with the generic `pdf` skill scripts:

```bash
python3 <pdf-skill>/scripts/pdf_read.py form.pdf --fields
python3 <pdf-skill>/scripts/pdf_page_image.py form.pdf --pages 1 --dpi 120 --out-dir imgs/
```

## Spec Format

```json
{
  "title": "Leave Request Form",
  "subtitle": "HR · Internal use only",
  "page_size": "A4",
  "margin": 56,
  "sections": [
    {
      "title": "Employee Details",
      "fields": [
        {"type": "text", "name": "full_name", "label": "Full name", "required": true, "hint": "As per NRIC"},
        {"type": "textarea", "name": "address", "label": "Home address", "rows": 3},
        {"type": "checkbox", "name": "remote", "label": "Work-from-home role"},
        {"type": "radio", "name": "employment", "label": "Employment type", "options": ["Full-time", "Part-time", "Contract"]},
        {"type": "dropdown", "name": "dept", "label": "Department", "options": ["Engineering", "Sales", "Finance"]},
        {"type": "date", "name": "start", "label": "Start date"}
      ]
    }
  ],
  "footer": "Acme Corp · rev 1.0"
}
```

Field types: `text`, `textarea` (`rows`), `checkbox`, `radio` (≥2 options, horizontal), `dropdown`, `date` (text field, `YYYY-MM-DD` hint beside label). Per-field: `required` (real `/Ff` bit + asterisk + tooltip suffix), `hint`, `width: "half"`.

## Procedure

1. Write the spec with `write_file`.
2. Build with the script; it validates (unknown types, duplicate names, missing options) and exits non-zero on error.
3. Verify with `--fields`; render page 1 and inspect via `vision_analyze`.
4. If save fidelity matters, pikepdf round-trip: set a checkbox `/Yes` + radio export value, save, reopen, confirm.
5. Deliver with `MEDIA:` prefix.

## Best Practices Applied (WebAIM / Adobe 508 / PDF spec)

- **Tooltips (`/TU`)**: auto = label + "(required)" + hint; radio groups carry it at group level.
- **Required flag**: real `/Ff` bit 2 on all widget types.
- **Readable radio export values**: sanitized option text (`MacBook_Pro_14_`), read aloud by screen readers.
- **Tab order**: widgets created in visual order → correct tabbing.
- **Native appearance streams only**: widget `fillColor`/`borderColor`/`borderStyle` render the field; viewers draw state consistently.
- Tagged PDF structure tree out of scope (reportlab cannot emit tags; PDF/UA needs Acrobat post-processing).

## Pitfalls

### Widget corruption / save errors
- **Radio values never start with `/`** — reportlab writes them as AP name keys; a leading slash creates a malformed empty-name key → Acrobat save error 135 and dead radio/checkboxes. Symptom: "There was a problem reading this document (135)" on save, or radios/checkboxes that won't toggle. Fix: slash-free export values (already handled by the script).
- **`choice()` with empty value crashes** (reportlab `lbextras` unbound) — pass the first option as the default (handled).
- **Never rewrite the built PDF with pypdf** — it silently drops the AcroForm. Symptom: `--fields` returns `field_count: 0` after a rewrite. Fix: draw everything (footers, stamps) in-canvas before `showPage`.
- **Checkbox export value** is `"Yes"` — fill with `true`, not `"true"`.
- **Radio tooltips** live on the parent group field, not the kids — kids showing no `/TU` in an inspection is correct per spec.

### Layout overlap bugs (both fixed in v3.0.2 — regression watch)
- **Hint text drawn inside the field box**: the cursor advance once subtracted `hint_h`, pulling the cursor back up so hint lines rendered on top of the input box (seen on WORK EMAIL: "Format: …" overlapping the box). Rule: hint height is reserved *below* the box — the cursor must advance by the full box height before hints are drawn. If hints overlap boxes again, check the `lay.y -= h + 8` line has no `- hint_h`.
- **Date format hint overlapping the box border**: the `YYYY-MM-DD` hint must be drawn on the label line (`lay.y + 16`, right-aligned via `drawRightString(x + w, ...)`), never near the field's top edge. If moved, keep it on the label baseline.
- Any future layout change: verify with a rendered PNG + `vision_analyze` asking specifically about hint/label/box overlap — pypdf text extraction does NOT reveal overlaps.

### Content limits
- **Non-Latin values** may render blank (Helvetica widget font) despite correct UTF-16 storage — verify with `--fields`, not visually.
- Single field taller than a page is rejected — split it.
- `wrap_text` needs the canvas font metrics — call before any `setFont` changes if reused.

### Debug recipe (when a field misbehaves)
1. `pdf_read.py --fields` — is the field present with the right type/value?
2. pikepdf inspection — check `/AP` keys are well-formed names (no empty `/`, no `QPDFFake`), `/TU` present, widget in page `/Annots`.
3. Toggle + save + reopen round-trip with pikepdf — if values persist, the document is structurally sound and the issue is viewer-specific.
4. Render page PNG + `vision_analyze` for anything visual.

## Verification

- Script exits 0 printing `{"pages": N, "fields": M, "structure_ok": true}` — the built-in pikepdf check has already validated AP keys and tooltips; a non-zero exit with "malformed appearance-state keys" means the PDF is corrupt and must not be delivered.
- `--fields` lists exactly the spec fields with correct types/options.
- Rendered PNG: plain black/white/gray, no theme colors, no overlaps (ask vision_analyze specifically about hint/label/box overlap).
- pikepdf round-trip: toggle + save + reopen keeps values; all AP keys well-formed.
