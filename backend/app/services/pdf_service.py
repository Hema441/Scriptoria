from datetime import datetime
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

PURPLE_DARK = colors.HexColor("#4c1d95")
PURPLE_ACCENT = colors.HexColor("#7c3aed")
PURPLE_LIGHT = colors.HexColor("#ede9fe")
SLATE_TEXT = colors.HexColor("#1f2937")
MUTED_TEXT = colors.HexColor("#6b7280")
BORDER_COLOR = colors.HexColor("#d1d5db")
ROW_ALT = colors.HexColor("#f9fafb")


def _register_unicode_fonts() -> tuple[str, str]:
    """Register Unicode TrueType fonts (for INR ₹ support) with safe fallback."""
    regular_path = Path("C:/Windows/Fonts/segoeui.ttf")
    bold_path = Path("C:/Windows/Fonts/segoeuib.ttf")

    if regular_path.exists() and bold_path.exists():
        if "ScriptoriaSans" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ScriptoriaSans", str(regular_path)))
        if "ScriptoriaSans-Bold" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ScriptoriaSans-Bold", str(bold_path)))
        return "ScriptoriaSans", "ScriptoriaSans-Bold"

    return "Helvetica", "Helvetica-Bold"


def _esc(text: str) -> str:
    """Escape untrusted text for ReportLab Paragraph and convert newlines to <br/>."""
    return escape(str(text or "")).replace("\n", "<br/>")


def _p(text: str, style: ParagraphStyle) -> Paragraph:
    """Safely escape plain text for ReportLab Paragraph."""
    return Paragraph(_esc(text), style)


def _pm(markup: str, style: ParagraphStyle) -> Paragraph:
    """Render trusted ReportLab markup (user values must be escaped with _esc)."""
    return Paragraph(markup, style)


def _draw_page_chrome(canvas, doc, project_title: str, font_reg: str):
    """Draw running header and page number on content pages (skip cover page)."""
    page_num = canvas.getPageNumber()
    if page_num == 1:
        return
    canvas.saveState()
    canvas.setFont(font_reg, 8.5)
    canvas.setFillColor(MUTED_TEXT)
    canvas.drawString(0.75 * inch, LETTER[1] - 0.5 * inch, f"SCRIPTORIA  |  {project_title}")
    canvas.drawRightString(
        LETTER[0] - 0.75 * inch,
        0.5 * inch,
        f"Page {page_num}",
    )
    canvas.restoreState()


def build_production_report_pdf(report: dict) -> bytes:
    """Build a printable Production Dossier PDF from structured report data."""
    font_reg, font_bold = _register_unicode_fonts()
    buffer = BytesIO()

    project = report.get("project") or {}
    story = report.get("story")
    screenplay = report.get("screenplay")
    characters = report.get("characters") or []
    analyses = report.get("sceneAnalyses") or []
    plan_record = report.get("productionPlan")
    plan = (plan_record or {}).get("plan") or {}

    project_title = project.get("title") or "Untitled Project"

    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=f"{project_title} - Production Report",
        author="Scriptoria",
    )

    base = getSampleStyleSheet()
    styles = {
        "brand": ParagraphStyle(
            "Brand",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=11,
            textColor=PURPLE_ACCENT,
            spaceAfter=12,
        ),
        "cover_title": ParagraphStyle(
            "CoverTitle",
            parent=base["Title"],
            fontName=font_bold,
            fontSize=26,
            leading=32,
            textColor=PURPLE_DARK,
            spaceAfter=10,
        ),
        "cover_sub": ParagraphStyle(
            "CoverSub",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=12,
            leading=18,
            textColor=MUTED_TEXT,
            spaceAfter=24,
        ),
        "h1": ParagraphStyle(
            "H1",
            parent=base["Heading1"],
            fontName=font_bold,
            fontSize=15,
            leading=20,
            textColor=PURPLE_DARK,
            spaceBefore=10,
            spaceAfter=8,
        ),
        "h2": ParagraphStyle(
            "H2",
            parent=base["Heading2"],
            fontName=font_bold,
            fontSize=11.5,
            leading=15,
            textColor=SLATE_TEXT,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=9.5,
            leading=14,
            textColor=SLATE_TEXT,
            spaceAfter=5,
        ),
        "muted": ParagraphStyle(
            "Muted",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=9,
            leading=13,
            textColor=MUTED_TEXT,
            spaceAfter=6,
        ),
        "cell": ParagraphStyle(
            "Cell",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=8.5,
            leading=11.5,
            textColor=SLATE_TEXT,
        ),
        "cell_bold": ParagraphStyle(
            "CellBold",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=8.5,
            leading=11.5,
            textColor=PURPLE_DARK,
        ),
    }

    elements = []

    # --- COVER PAGE ---
    elements.append(Spacer(1, 1.4 * inch))
    elements.append(_p("SCRIPTORIA  |  FILM PRE-PRODUCTION DOSSIER", styles["brand"]))
    elements.append(_p(project_title, styles["cover_title"]))
    elements.append(
        _p(
            f"{project.get('genre') or 'Film'}  ·  {project.get('format') or 'Production'}  ·  {project.get('stage') or 'Pre-Production'}",
            styles["cover_sub"],
        )
    )

    cover_rows = [
        [_p("Project Title", styles["cell_bold"]), _p(project_title, styles["cell"])],
        [_p("Genre & Format", styles["cell_bold"]), _p(f"{project.get('genre') or '-'} / {project.get('format') or '-'}", styles["cell"])],
        [_p("Selected Screenplay", styles["cell_bold"]), _p(screenplay.get("title") if screenplay else "Not selected", styles["cell"])],
        [_p("Production Plan", styles["cell_bold"]), _p(plan_record.get("title") if plan_record else "Not selected", styles["cell"])],
        [_p("Plan Currency", styles["cell_bold"]), _p((plan_record or {}).get("currency") or "N/A", styles["cell"])],
        [_p("Generated On", styles["cell_bold"]), _p(datetime.now().strftime("%Y-%m-%d %H:%M"), styles["cell"])],
    ]
    cover_table = Table(cover_rows, colWidths=[2.0 * inch, 4.8 * inch])
    cover_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), PURPLE_LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.75, PURPLE_ACCENT),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("PADDING", (0, 0), (-1, -1), 8),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(cover_table)
    elements.append(PageBreak())

    # --- TABLE OF CONTENTS ---
    elements.append(_p("Table of Contents", styles["h1"]))
    toc_rows = [
        [_p("Section", styles["cell_bold"]), _p("Status", styles["cell_bold"])],
        [_p("A. Project Overview", styles["cell"]), _p("Included", styles["cell"])],
        [_p("B. Story Summary", styles["cell"]), _p("Included" if story else "Not available", styles["cell"])],
        [_p("C. Screenplay", styles["cell"]), _p("Included" if screenplay else "Not available", styles["cell"])],
        [_p("D. Character Profiles", styles["cell"]), _p(f"{len(characters)} profiles" if characters else "Not available", styles["cell"])],
        [_p("E. Scene Analysis", styles["cell"]), _p(f"{len(analyses)} scenes" if analyses else "Not available", styles["cell"])],
        [_p("F. Shooting Schedule", styles["cell"]), _p(f"{len(plan.get('shootingSchedule') or [])} days" if plan.get("shootingSchedule") else "Not available", styles["cell"])],
        [_p("G. Production Breakdown", styles["cell"]), _p(f"{len(plan.get('breakdown') or [])} scenes" if plan.get("breakdown") else "Not available", styles["cell"])],
        [_p("H. Resources", styles["cell"]), _p("Included" if plan.get("resources") else "Not available", styles["cell"])],
        [_p("I. Budget Estimate", styles["cell"]), _p("Included" if plan.get("budget") else "Not available", styles["cell"])],
        [_p("J. Production Risks", styles["cell"]), _p(f"{len(plan.get('risks') or [])} risks" if plan.get("risks") else "Not available", styles["cell"])],
    ]
    toc_table = Table(toc_rows, colWidths=[4.8 * inch, 2.0 * inch], repeatRows=1)
    toc_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                ("PADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    elements.append(toc_table)
    elements.append(PageBreak())

    # --- A. PROJECT OVERVIEW ---
    elements.append(_p("A. Project Overview", styles["h1"]))
    for label, val in [
        ("Project Title", project.get("title")),
        ("Format", project.get("format")),
        ("Genre", project.get("genre")),
        ("Tone", project.get("tone")),
        ("Visual Style", project.get("visualStyle")),
        ("Description / Logline", project.get("logline")),
    ]:
        if val:
            elements.append(_pm(f"<b>{_esc(label)}:</b> {_esc(val)}", styles["body"]))

    # --- B. STORY SUMMARY ---
    elements.append(_p("B. Story Summary", styles["h1"]))
    if story:
        s_data = story.get("story") or {}
        elements.append(_p(story.get("title") or "Untitled Story", styles["h2"]))
        if s_data.get("premise") or story.get("premise"):
            elements.append(_pm(f"<b>Premise:</b> {_esc(s_data.get('premise') or story.get('premise'))}", styles["body"]))
        if s_data.get("synopsis") or story.get("synopsis"):
            elements.append(_pm(f"<b>Synopsis:</b> {_esc(s_data.get('synopsis') or story.get('synopsis'))}", styles["body"]))
        acts = s_data.get("acts") or {}
        for act_label, act_key in [("Beginning", "beginning"), ("Middle", "middle"), ("Ending", "ending")]:
            if acts.get(act_key):
                elements.append(_pm(f"<b>{_esc(act_label)}:</b> {_esc(acts[act_key])}", styles["body"]))
        if s_data.get("centralConflict"):
            elements.append(_pm(f"<b>Central Conflict:</b> {_esc(s_data['centralConflict'])}", styles["body"]))
        if s_data.get("themes"):
            elements.append(_pm(f"<b>Themes:</b> {_esc(', '.join(s_data['themes']))}", styles["body"]))
    else:
        elements.append(_p("No saved story found for this project.", styles["muted"]))

    # --- C. SCREENPLAY ---
    elements.append(_p("C. Screenplay", styles["h1"]))
    if screenplay:
        elements.append(_p(screenplay.get("title") or "Untitled Screenplay", styles["h2"]))
        for sc in screenplay.get("scenes") or []:
            elements.append(_p(f"Scene {sc.get('number', '')}: {sc.get('heading', '')}", styles["h2"]))
            desc = sc.get("description") or sc.get("summary")
            if desc:
                elements.append(_p(desc, styles["muted"]))
            for blk in sc.get("blocks") or []:
                b_type = str(blk.get("type") or "action").upper()
                b_text = str(blk.get("text") or "").strip()
                if b_text:
                    elements.append(_pm(f"<b>[{_esc(b_type)}]</b> {_esc(b_text)}", styles["body"]))
    else:
        elements.append(_p("No saved screenplay selected for this project.", styles["muted"]))

    # --- D. CHARACTER PROFILES ---
    elements.append(_p("D. Character Profiles", styles["h1"]))
    if characters:
        for ch in characters:
            elements.append(_p(f"{ch.get('name', 'Unnamed')} ({ch.get('role', 'Supporting')})", styles["h2"]))
            details = []
            if ch.get("age"):
                details.append(f"Age: {ch['age']}")
            if ch.get("gender"):
                details.append(f"Gender: {ch['gender']}")
            if ch.get("traits"):
                details.append(f"Traits: {', '.join(ch['traits'])}")
            if details:
                elements.append(_p(" · ".join(details), styles["muted"]))
            for lbl, key in [
                ("Appearance", "appearance"),
                ("Backstory", "backstory"),
                ("Motivation", "motivation"),
                ("Goals", "goals"),
                ("Relationships", "relationships"),
                ("Character Arc", "arc"),
            ]:
                if ch.get(key):
                    elements.append(_pm(f"<b>{_esc(lbl)}:</b> {_esc(ch[key])}", styles["body"]))
    else:
        elements.append(_p("No saved character profiles found for this project.", styles["muted"]))

    # --- E. SCENE ANALYSIS ---
    elements.append(_p("E. Scene Analysis", styles["h1"]))
    if analyses:
        for item in analyses:
            a = item.get("analysis") or {}
            elements.append(_p(f"Scene {item.get('sceneNumber', '')}: {item.get('sceneHeading', '')}", styles["h2"]))
            loc_time = " · ".join(x for x in [a.get("interiorExterior"), a.get("location"), a.get("timeOfDay")] if x)
            if loc_time:
                elements.append(_pm(f"<b>Location &amp; Time:</b> {_esc(loc_time)}", styles["body"]))
            if a.get("emotionalTone"):
                elements.append(_pm(f"<b>Emotional Tone:</b> {_esc(a['emotionalTone'])}", styles["body"]))
            for lbl, key in [
                ("Characters", "characters"),
                ("Props", "props"),
                ("Costumes", "costumes"),
                ("Set Requirements", "setRequirements"),
                ("Continuity Notes", "continuityNotes"),
                ("Production Requirements", "productionRequirements"),
            ]:
                vals = a.get(key) or []
                if vals:
                    elements.append(_pm(f"<b>{_esc(lbl)}:</b> {_esc(', '.join(vals))}", styles["body"]))
    else:
        elements.append(_p("No saved scene analyses found for the selected screenplay.", styles["muted"]))

    # --- F. SHOOTING SCHEDULE ---
    elements.append(_p("F. Shooting Schedule", styles["h1"]))
    schedule = plan.get("shootingSchedule") or []
    if schedule:
        sched_rows = [[
            _p("Day", styles["cell_bold"]),
            _p("Scenes", styles["cell_bold"]),
            _p("Location", styles["cell_bold"]),
            _p("Duration", styles["cell_bold"]),
            _p("Status", styles["cell_bold"]),
        ]]
        for day in schedule:
            sched_rows.append([
                _p(day.get("day", ""), styles["cell"]),
                _p(", ".join(day.get("scenes") or []), styles["cell"]),
                _p(day.get("location", ""), styles["cell"]),
                _p(day.get("estimatedDuration", ""), styles["cell"]),
                _p(day.get("status", "Scheduled"), styles["cell"]),
            ])
        sched_table = Table(
            sched_rows,
            colWidths=[0.8 * inch, 1.3 * inch, 2.5 * inch, 1.1 * inch, 1.1 * inch],
            repeatRows=1,
        )
        sched_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(sched_table)
    else:
        elements.append(_p("No shooting schedule available.", styles["muted"]))

    # --- G. PRODUCTION BREAKDOWN ---
    elements.append(_p("G. Production Breakdown", styles["h1"]))
    breakdown = plan.get("breakdown") or []
    if breakdown:
        bd_rows = [[
            _p("Scene", styles["cell_bold"]),
            _p("Heading", styles["cell_bold"]),
            _p("Location & Time", styles["cell_bold"]),
            _p("Cast", styles["cell_bold"]),
            _p("Props & Costumes", styles["cell_bold"]),
        ]]
        for b in breakdown:
            props_cost = ", ".join((b.get("props") or []) + (b.get("costumes") or [])) or "-"
            bd_rows.append([
                _p(f"SC {b.get('sceneNumber', '')}", styles["cell"]),
                _p(b.get("sceneHeading", ""), styles["cell"]),
                _p(f"{b.get('interiorExterior', '')} {b.get('location', '')} ({b.get('timeOfDay', '')})", styles["cell"]),
                _p(", ".join(b.get("characters") or []) or "-", styles["cell"]),
                _p(props_cost, styles["cell"]),
            ])
        bd_table = Table(
            bd_rows,
            colWidths=[0.7 * inch, 1.8 * inch, 1.6 * inch, 1.3 * inch, 1.4 * inch],
            repeatRows=1,
        )
        bd_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(bd_table)
    else:
        elements.append(_p("No production breakdown available.", styles["muted"]))

    # --- H. RESOURCES ---
    elements.append(_p("H. Resources", styles["h1"]))
    resources = plan.get("resources") or {}
    if resources:
        for lbl, key in [
            ("Required Locations", "locations"),
            ("Props Checklist", "propsChecklist"),
            ("Costumes Checklist", "costumesChecklist"),
            ("Equipment", "equipment"),
            ("Crew", "crew"),
        ]:
            vals = resources.get(key) or []
            if vals:
                elements.append(_pm(f"<b>{_esc(lbl)}:</b> {_esc(', '.join(vals))}", styles["body"]))
    else:
        elements.append(_p("No resource checklist available.", styles["muted"]))

    # --- I. BUDGET ESTIMATE ---
    elements.append(_p("I. Budget Estimate", styles["h1"]))
    budget = plan.get("budget") or {}
    if budget:
        cur = budget.get("currency") or (plan_record or {}).get("currency") or "USD"
        elements.append(_pm(f"<b>Currency:</b> {_esc(cur)}  |  <b>Estimated Total:</b> {_esc(budget.get('totalEstimated') or 'TBD')}", styles["body"]))
        if budget.get("targetBudget"):
            elements.append(_pm(f"<b>Target Budget:</b> {_esc(cur)} {_esc(budget['targetBudget'])}", styles["body"]))
        if budget.get("disclaimer"):
            elements.append(_p(budget["disclaimer"], styles["muted"]))

        cats = budget.get("categories") or {}
        cat_labels = [
            ("locationExpenses", "Location Expenses"),
            ("castExpenses", "Cast Expenses"),
            ("crewExpenses", "Crew Expenses"),
            ("equipment", "Equipment"),
            ("propsAndCostumes", "Props & Costumes"),
            ("transport", "Transport"),
            ("foodAndAccommodation", "Food & Accommodation"),
            ("postProduction", "Post-Production"),
            ("contingency", "Contingency"),
        ]
        b_rows = [[_p("Category", styles["cell_bold"]), _p(f"AI Estimate ({cur})", styles["cell_bold"])]]
        for key, label in cat_labels:
            b_rows.append([_p(label, styles["cell"]), _p(cats.get(key) or "TBD", styles["cell"])])
        b_table = Table(b_rows, colWidths=[3.8 * inch, 3.0 * inch], repeatRows=1)
        b_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(b_table)
    else:
        elements.append(_p("No budget estimate available.", styles["muted"]))

    # --- J. PRODUCTION RISKS ---
    elements.append(_p("J. Production Risks", styles["h1"]))
    risks = plan.get("risks") or []
    if risks:
        for r in risks:
            elements.append(
                _pm(
                    f"<b>[{_esc(r.get('riskLevel', 'Medium'))}] {_esc(r.get('category', 'Production'))}:</b> {_esc(r.get('issue', ''))}<br/><i>Mitigation:</i> {_esc(r.get('mitigation', ''))}",
                    styles["body"],
                )
            )
    else:
        elements.append(_p("No production risks recorded.", styles["muted"]))

    doc.build(
        elements,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, project_title, font_reg),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, project_title, font_reg),
    )
    return buffer.getvalue()


def _format_inr(amount) -> str:
    """Format an integer/float INR amount with the ₹ symbol."""
    try:
        val = int(round(float(amount or 0)))
    except (TypeError, ValueError):
        val = 0
    return f"₹{val:,}"


def build_vfx_report_pdf(report: dict) -> bytes:
    """Build a printable Scriptoria VFX Analysis Report PDF using ReportLab."""
    font_reg, font_bold = _register_unicode_fonts()
    buffer = BytesIO()

    project = report.get("project") or {}
    screenplay = report.get("screenplay") or {}
    video = report.get("video") or {}
    analysis = report.get("analysis") or {}

    project_title = project.get("title") or "Untitled Project"
    mode = analysis.get("analysis_mode") or "screenplay"
    model = analysis.get("model") or ""
    scenes = analysis.get("scenes") or []
    total_inr = analysis.get("estimated_total_budget_inr", 0)
    disclaimer = analysis.get("budget_disclaimer") or (
        "Indicative AI-generated planning figures in INR only — not actual vendor quotations."
    )

    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=f"{project_title} - VFX Analysis Report",
        author="Scriptoria",
    )

    base = getSampleStyleSheet()
    styles = {
        "brand": ParagraphStyle(
            "VfxBrand",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=11,
            textColor=PURPLE_ACCENT,
            spaceAfter=8,
        ),
        "title": ParagraphStyle(
            "VfxTitle",
            parent=base["Title"],
            fontName=font_bold,
            fontSize=22,
            leading=28,
            textColor=PURPLE_DARK,
            spaceAfter=8,
        ),
        "h1": ParagraphStyle(
            "VfxH1",
            parent=base["Heading1"],
            fontName=font_bold,
            fontSize=14,
            leading=18,
            textColor=PURPLE_DARK,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "VfxH2",
            parent=base["Heading2"],
            fontName=font_bold,
            fontSize=11,
            leading=14,
            textColor=SLATE_TEXT,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "VfxBody",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=9.5,
            leading=13.5,
            textColor=SLATE_TEXT,
            spaceAfter=5,
        ),
        "muted": ParagraphStyle(
            "VfxMuted",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=8.8,
            leading=12.5,
            textColor=MUTED_TEXT,
            spaceAfter=5,
        ),
        "cell": ParagraphStyle(
            "VfxCell",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=8.2,
            leading=11,
            textColor=SLATE_TEXT,
        ),
        "cell_bold": ParagraphStyle(
            "VfxCellBold",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=8.2,
            leading=11,
            textColor=PURPLE_DARK,
        ),
    }

    elements = []

    # 1. Title & Header
    elements.append(_p("SCRIPTORIA  |  VFX REQUIREMENT ANALYZER", styles["brand"]))
    elements.append(_p("Scriptoria VFX Analysis Report", styles["title"]))

    # 2 & 3. Project, Screenplay, Mode & Model Details
    meta_rows = [
        [_p("Project Title", styles["cell_bold"]), _p(project_title, styles["cell"])],
        [_p("Genre & Format", styles["cell_bold"]), _p(f"{project.get('genre') or '-'} / {project.get('format') or '-'}", styles["cell"])],
        [_p("Screenplay", styles["cell_bold"]), _p(screenplay.get("title") or "N/A (Video-only)", styles["cell"])],
        [_p("Analysis Mode", styles["cell_bold"]), _p(str(mode).upper(), styles["cell"])],
        [_p("AI Model", styles["cell_bold"]), _p(model or "qwen/qwen3.8-27b", styles["cell"])],
        [_p("Estimated Total (INR)", styles["cell_bold"]), _p(_format_inr(total_inr), styles["cell_bold"])],
        [_p("Generated On", styles["cell_bold"]), _p(datetime.now().strftime("%Y-%m-%d %H:%M"), styles["cell"])],
    ]
    if video:
        meta_rows.append([
            _p("Uploaded Video", styles["cell_bold"]),
            _p(
                f"{video.get('original_filename') or 'Clip'} ({video.get('duration_seconds', 0)}s, {video.get('width', '?')}x{video.get('height', '?')})",
                styles["cell"],
            ),
        ])

    meta_table = Table(meta_rows, colWidths=[2.0 * inch, 4.8 * inch])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), PURPLE_LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.75, PURPLE_ACCENT),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("PADDING", (0, 0), (-1, -1), 7),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(meta_table)

    # 4. Overall Summary
    elements.append(_p("Overall Summary", styles["h1"]))
    elements.append(
        _p(
            analysis.get("overall_summary") or "No overall summary provided.",
            styles["body"],
        )
    )

    # 5, 6, 7, 8, 9. Scene-Wise VFX Breakdown & INR Budget Table
    elements.append(_p("Scene-Wise VFX Breakdown & INR Budget", styles["h1"]))
    if scenes:
        tbl_rows = [[
            _p("Scene", styles["cell_bold"]),
            _p("VFX Types & Status", styles["cell_bold"]),
            _p("Complexity & Confidence", styles["cell_bold"]),
            _p("Timestamps", styles["cell_bold"]),
            _p("Est. Budget (INR)", styles["cell_bold"]),
        ]]
        for sc in scenes:
            vfx_types = ", ".join(sc.get("vfx_types") or []) or "-"
            ts_list = ", ".join(sc.get("evidence_timestamps") or []) or "-"
            tbl_rows.append([
                _p(f"SC {sc.get('scene_number', '')}: {sc.get('scene_heading', '')}", styles["cell"]),
                _p(f"[{sc.get('vfx_status', '')}] {vfx_types}", styles["cell"]),
                _p(f"{sc.get('complexity', 'Low')} / {sc.get('confidence', 'Medium')}", styles["cell"]),
                _p(ts_list, styles["cell"]),
                _p(_format_inr(sc.get("estimated_budget_inr", 0)), styles["cell"]),
            ])
        tbl_rows.append([
            _p("TOTAL ESTIMATED VFX BUDGET", styles["cell_bold"]),
            _p("", styles["cell"]),
            _p("", styles["cell"]),
            _p("", styles["cell"]),
            _p(_format_inr(total_inr), styles["cell_bold"]),
        ])

        vfx_table = Table(
            tbl_rows,
            colWidths=[1.7 * inch, 2.0 * inch, 1.15 * inch, 0.9 * inch, 1.05 * inch],
            repeatRows=1,
        )
        vfx_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                    ("BACKGROUND", (0, -1), (-1, -1), PURPLE_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, ROW_ALT]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(vfx_table)
    else:
        elements.append(_p("No scenes found in this VFX analysis.", styles["muted"]))

    # 10 & 11. Detailed Reasoning, Visual Evidence, Practical Alternatives & Recommendations
    elements.append(_p("Detailed Scene Notes, Alternatives & Recommendations", styles["h1"]))
    for sc in scenes:
        elements.append(
            _p(
                f"Scene {sc.get('scene_number', '')}: {sc.get('scene_heading', '')}",
                styles["h2"],
            )
        )
        if sc.get("reason"):
            elements.append(_pm(f"<b>Reason:</b> {_esc(sc['reason'])}", styles["body"]))
        if sc.get("visual_evidence"):
            elements.append(_pm(f"<b>Visual Evidence:</b> {_esc(sc['visual_evidence'])}", styles["body"]))
        if sc.get("screenplay_video_comparison"):
            elements.append(
                _pm(
                    f"<b>Screenplay vs. Video Comparison:</b> {_esc(sc['screenplay_video_comparison'])}",
                    styles["body"],
                )
            )
        if sc.get("budget_basis"):
            elements.append(_pm(f"<b>Budget Basis:</b> {_esc(sc['budget_basis'])}", styles["body"]))
        if sc.get("practical_alternatives"):
            elements.append(
                _pm(
                    f"<b>Practical Alternatives:</b> {_esc(sc['practical_alternatives'])}",
                    styles["body"],
                )
            )
        if sc.get("recommendations"):
            elements.append(
                _pm(f"<b>Recommendations:</b> {_esc(sc['recommendations'])}", styles["body"])
            )

    # 11 & 12. Limitations & Disclaimer
    elements.append(_p("Limitations & Budget Disclaimer", styles["h1"]))
    elements.append(
        _p(
            "Visual analysis evaluates up to 3 representative still keyframes per request rather than continuous motion or audio; rapid effects between sampled frames may not be captured.",
            styles["muted"],
        )
    )
    elements.append(_pm(f"<b>Budget Disclaimer:</b> {_esc(disclaimer)}", styles["muted"]))

    doc.build(
        elements,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (VFX)", font_reg),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (VFX)", font_reg),
    )
    return buffer.getvalue()


def _append_director_scene_block(elements: list, sc: dict, styles: dict) -> None:
    """Append a structured scene direction table and notes to ReportLab flowables."""
    heading_label = f"Scene {sc.get('scene_number', '')}: {sc.get('scene_heading', 'Untitled Scene')}"
    elements.append(_p(heading_label, styles["h2"]))

    if sc.get("scene_summary"):
        elements.append(_pm(f"<b>Scene Summary:</b> {_esc(sc['scene_summary'])}", styles["body"]))
    if sc.get("scene_mood"):
        elements.append(_pm(f"<b>Scene Mood:</b> {_esc(sc['scene_mood'])}", styles["body"]))

    rows = [
        [_p("Element", styles["cell_bold"]), _p("Director's Recommendation", styles["cell_bold"])],
        [_p("Camera Angles", styles["cell_bold"]), _p(sc.get("camera_angles", "-"), styles["cell"])],
        [_p("Camera Movements", styles["cell_bold"]), _p(sc.get("camera_movements", "-"), styles["cell"])],
        [_p("Shot Types & Sizes", styles["cell_bold"]), _p(sc.get("shot_types_and_sizes", "-"), styles["cell"])],
        [_p("Lighting Setup", styles["cell_bold"]), _p(sc.get("lighting_setup", "-"), styles["cell"])],
        [_p("Lighting Mood", styles["cell_bold"]), _p(sc.get("lighting_mood", "-"), styles["cell"])],
        [_p("Composition & Framing", styles["cell_bold"]), _p(sc.get("composition_and_framing", "-"), styles["cell"])],
        [_p("Background Music", styles["cell_bold"]), _p(sc.get("background_music", "-"), styles["cell"])],
        [_p("Sound Design & Ambience", styles["cell_bold"]), _p(sc.get("sound_design", "-"), styles["cell"])],
        [_p("Visual Storytelling", styles["cell_bold"]), _p(sc.get("visual_storytelling", "-"), styles["cell"])],
        [_p("Director's Notes", styles["cell_bold"]), _p(sc.get("directors_notes", "-"), styles["cell"])],
    ]

    tbl = Table(rows, colWidths=[1.8 * inch, 5.2 * inch], repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(tbl)
    elements.append(Spacer(1, 0.14 * inch))


def build_director_report_pdf(report_payload: dict) -> bytes:
    """Build a printable AI Director Assistant PDF for scene or complete screenplay mode."""
    font_reg, font_bold = _register_unicode_fonts()
    buffer = BytesIO()

    project = report_payload.get("project") or {}
    screenplay = report_payload.get("screenplay") or {}
    analysis = report_payload.get("analysis") or {}
    mode = analysis.get("analysis_mode") or report_payload.get("analysisMode") or "scene"
    project_title = project.get("title") or "Untitled Project"

    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=f"{project_title} - AI Director Report",
        author="Scriptoria",
    )

    base = getSampleStyleSheet()
    styles = {
        "brand": ParagraphStyle(
            "DirBrand",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=11,
            textColor=PURPLE_ACCENT,
            spaceAfter=10,
        ),
        "title": ParagraphStyle(
            "DirTitle",
            parent=base["Title"],
            fontName=font_bold,
            fontSize=22,
            leading=28,
            textColor=PURPLE_DARK,
            spaceAfter=8,
        ),
        "sub": ParagraphStyle(
            "DirSub",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=10.5,
            leading=15,
            textColor=MUTED_TEXT,
            spaceAfter=16,
        ),
        "h1": ParagraphStyle(
            "DirH1",
            parent=base["Heading1"],
            fontName=font_bold,
            fontSize=14,
            leading=18,
            textColor=PURPLE_DARK,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "DirH2",
            parent=base["Heading2"],
            fontName=font_bold,
            fontSize=11,
            leading=14,
            textColor=SLATE_TEXT,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "DirBody",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=9.5,
            leading=13.5,
            textColor=SLATE_TEXT,
            spaceAfter=5,
        ),
        "muted": ParagraphStyle(
            "DirMuted",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=8.8,
            leading=12.5,
            textColor=MUTED_TEXT,
            spaceAfter=5,
        ),
        "cell": ParagraphStyle(
            "DirCell",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=8.4,
            leading=11.5,
            textColor=SLATE_TEXT,
        ),
        "cell_bold": ParagraphStyle(
            "DirCellBold",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=8.4,
            leading=11.5,
            textColor=PURPLE_DARK,
        ),
    }

    elements = [
        _p("SCRIPTORIA  |  AI DIRECTOR ASSISTANT", styles["brand"]),
        _p(f"{project_title} — Director's Breakdown", styles["title"]),
        _p(
            f"Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}  ·  "
            f"Mode: {'Complete Screenplay' if mode == 'screenplay' else 'Individual Scene'}",
            styles["sub"],
        ),
    ]

    meta_rows = [
        [_p("Project", styles["cell_bold"]), _p(project_title, styles["cell"])],
        [_p("Genre / Format", styles["cell_bold"]), _p(f"{project.get('genre', '—')} · {project.get('format', '—')}", styles["cell"])],
        [_p("Screenplay", styles["cell_bold"]), _p(screenplay.get("title") or "—", styles["cell"])],
        [_p("AI Model", styles["cell_bold"]), _p(analysis.get("model") or "qwen/qwen3.8-27b", styles["cell"])],
    ]
    meta_tbl = Table(meta_rows, colWidths=[1.8 * inch, 5.2 * inch], repeatRows=1)
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, ROW_ALT]),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(meta_tbl)
    elements.append(Spacer(1, 0.16 * inch))

    if mode == "screenplay":
        elements.append(_p("Overall Directorial Vision & Visual Consistency", styles["h1"]))
        vision_rows = [
            [_p("Aspect", styles["cell_bold"]), _p("Direction", styles["cell_bold"])],
            [_p("Directorial Vision", styles["cell_bold"]), _p(analysis.get("overall_directorial_vision", "-"), styles["cell"])],
            [_p("Visual Consistency Guide", styles["cell_bold"]), _p(analysis.get("visual_consistency_guide", "-"), styles["cell"])],
            [_p("Color Palette", styles["cell_bold"]), _p(analysis.get("color_palette", "-"), styles["cell"])],
            [_p("Cinematography Style", styles["cell_bold"]), _p(analysis.get("cinematography_style", "-"), styles["cell"])],
            [_p("Lighting Continuity", styles["cell_bold"]), _p(analysis.get("lighting_continuity", "-"), styles["cell"])],
            [_p("Music & Sound Direction", styles["cell_bold"]), _p(analysis.get("music_and_sound_direction", "-"), styles["cell"])],
        ]
        vision_tbl = Table(vision_rows, colWidths=[1.8 * inch, 5.2 * inch], repeatRows=1)
        vision_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(vision_tbl)
        elements.append(PageBreak())

        elements.append(_p("Scene-by-Scene Director's Plan", styles["h1"]))
        plan_scenes = analysis.get("scene_by_scene_plan") or []
        if not plan_scenes:
            elements.append(_p("No scenes found in this director plan.", styles["muted"]))
        else:
            for sc in plan_scenes:
                _append_director_scene_block(elements, sc, styles)
    else:
        elements.append(_p("Individual Scene Direction", styles["h1"]))
        _append_director_scene_block(elements, analysis, styles)

    doc.build(
        elements,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Director)", font_reg),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Director)", font_reg),
    )
    return buffer.getvalue()


def build_emotion_report_pdf(report_payload: dict) -> bytes:
    """Build a printable Emotion Detector PDF supporting dialogue, scene, and screenplay modes."""
    font_reg, font_bold = _register_unicode_fonts()
    buffer = BytesIO()

    project = report_payload.get("project") or {}
    screenplay = report_payload.get("screenplay") or {}
    analysis = report_payload.get("analysis") or {}
    mode = analysis.get("analysis_mode") or report_payload.get("analysisMode") or "scene"
    project_title = project.get("title") or "Untitled Project"

    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=f"{project_title} - Emotion Analysis Report",
        author="Scriptoria",
    )

    base = getSampleStyleSheet()
    styles = {
        "brand": ParagraphStyle(
            "EmoBrand",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=11,
            textColor=PURPLE_ACCENT,
            spaceAfter=10,
        ),
        "title": ParagraphStyle(
            "EmoTitle",
            parent=base["Title"],
            fontName=font_bold,
            fontSize=22,
            leading=28,
            textColor=PURPLE_DARK,
            spaceAfter=8,
        ),
        "sub": ParagraphStyle(
            "EmoSub",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=10.5,
            leading=15,
            textColor=MUTED_TEXT,
            spaceAfter=16,
        ),
        "h1": ParagraphStyle(
            "EmoH1",
            parent=base["Heading1"],
            fontName=font_bold,
            fontSize=14,
            leading=18,
            textColor=PURPLE_DARK,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "EmoH2",
            parent=base["Heading2"],
            fontName=font_bold,
            fontSize=11,
            leading=14,
            textColor=SLATE_TEXT,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "EmoBody",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=9.5,
            leading=13.5,
            textColor=SLATE_TEXT,
            spaceAfter=5,
        ),
        "muted": ParagraphStyle(
            "EmoMuted",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=8.8,
            leading=12.5,
            textColor=MUTED_TEXT,
            spaceAfter=5,
        ),
        "cell": ParagraphStyle(
            "EmoCell",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=8.2,
            leading=11.2,
            textColor=SLATE_TEXT,
        ),
        "cell_bold": ParagraphStyle(
            "EmoCellBold",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=8.2,
            leading=11.2,
            textColor=PURPLE_DARK,
        ),
    }

    mode_label = {
        "dialogue": "Dialogue-Level Emotion Analysis",
        "scene": "Scene-Level Emotion Analysis",
        "screenplay": "Complete Screenplay Emotion Journey",
    }.get(mode, mode)

    elements = [
        _p("SCRIPTORIA  |  EMOTION DETECTOR", styles["brand"]),
        _p(f"{project_title} — Emotion Analysis Report", styles["title"]),
        _p(
            f"Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}  ·  Mode: {mode_label}",
            styles["sub"],
        ),
    ]

    meta_rows = [
        [_p("Project", styles["cell_bold"]), _p(project_title, styles["cell"])],
        [_p("Genre / Format", styles["cell_bold"]), _p(f"{project.get('genre', '—')} · {project.get('format', '—')}", styles["cell"])],
        [_p("Screenplay", styles["cell_bold"]), _p(screenplay.get("title") or "—", styles["cell"])],
        [_p("AI Model", styles["cell_bold"]), _p(analysis.get("model") or "qwen/qwen3.8-27b", styles["cell"])],
    ]
    meta_tbl = Table(meta_rows, colWidths=[1.8 * inch, 5.2 * inch], repeatRows=1)
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, ROW_ALT]),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(meta_tbl)
    elements.append(Spacer(1, 0.14 * inch))

    if mode == "screenplay":
        elements.append(_p("1. Screenplay Emotional Summary", styles["h1"]))
        elements.append(_p(analysis.get("screenplay_emotional_summary") or "-", styles["body"]))

        peaks = analysis.get("emotional_peaks") or []
        lows = analysis.get("emotional_low_points") or []
        if peaks:
            peak_text = "; ".join(
                f"Scene {p.get('scene_number', '')} ({p.get('overall_mood', '')} — {', '.join(p.get('dominant_emotions') or [])})"
                for p in peaks
            )
            elements.append(_pm(f"<b>Emotional Peaks:</b> {_esc(peak_text)}", styles["body"]))
        if lows:
            low_text = "; ".join(
                f"Scene {l.get('scene_number', '')} ({l.get('overall_mood', '')} — {', '.join(l.get('dominant_emotions') or [])})"
                for l in lows
            )
            elements.append(_pm(f"<b>Emotional Low Points:</b> {_esc(low_text)}", styles["body"]))

        # Emotion Timeline Table
        timeline = analysis.get("emotion_timeline") or []
        if timeline:
            elements.append(_p("2. Scene-by-Scene Emotion Timeline", styles["h1"]))
            tl_rows = [
                [
                    _p("Scene", styles["cell_bold"]),
                    _p("Mood", styles["cell_bold"]),
                    _p("Dominant Emotions", styles["cell_bold"]),
                    _p("Intensity / Tension", styles["cell_bold"]),
                ]
            ]
            for item in timeline:
                tl_rows.append([
                    _p(f"SC {item.get('scene_number', '')}: {item.get('scene_heading', '')}", styles["cell"]),
                    _p(item.get("overall_mood", "-"), styles["cell"]),
                    _p(", ".join(item.get("dominant_emotions") or []) or "-", styles["cell"]),
                    _p(f"{item.get('emotion_intensity', 'Medium')} / {item.get('tension_level', 'Medium')}", styles["cell"]),
                ])
            tl_tbl = Table(tl_rows, colWidths=[2.1 * inch, 1.5 * inch, 2.0 * inch, 1.4 * inch], repeatRows=1)
            tl_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                        ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                        ("PADDING", (0, 0), (-1, -1), 6),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            elements.append(tl_tbl)

        # Character-wise Emotion Progression
        chars = analysis.get("character_emotion_progression") or []
        if chars:
            elements.append(_p("3. Character-Wise Emotion Progression", styles["h1"]))
            ch_rows = [
                [
                    _p("Character", styles["cell_bold"]),
                    _p("Lines", styles["cell_bold"]),
                    _p("Dominant Emotions", styles["cell_bold"]),
                    _p("Peak Intensity", styles["cell_bold"]),
                    _p("Progression", styles["cell_bold"]),
                ]
            ]
            for ch in chars:
                arc_str = " → ".join(
                    f"SC{t.get('scene_number', '')}:{t.get('primary_emotion', '')}"
                    for t in (ch.get("timeline") or [])
                )
                ch_rows.append([
                    _p(ch.get("character_name", "Unknown Speaker"), styles["cell_bold"]),
                    _p(str(ch.get("total_lines", 0)), styles["cell"]),
                    _p(", ".join(ch.get("dominant_emotions") or []) or "-", styles["cell"]),
                    _p(ch.get("peak_intensity", "Medium"), styles["cell"]),
                    _p(arc_str or "-", styles["cell"]),
                ])
            ch_tbl = Table(ch_rows, colWidths=[1.4 * inch, 0.6 * inch, 1.5 * inch, 1.0 * inch, 2.5 * inch], repeatRows=1)
            ch_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                        ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                        ("PADDING", (0, 0), (-1, -1), 6),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            elements.append(ch_tbl)

        elements.append(PageBreak())
        elements.append(_p("4. Detailed Scene & Dialogue Breakdown", styles["h1"]))
        for sc in analysis.get("scene_results") or []:
            elements.append(_p(f"Scene {sc.get('scene_number', '')}: {sc.get('scene_heading', '')}", styles["h2"]))
            elements.append(_pm(f"<b>Mood:</b> {_esc(sc.get('overall_mood', '-'))} | <b>Atmosphere:</b> {_esc(sc.get('emotional_atmosphere', '-'))}", styles["body"]))
            elements.append(_pm(f"<b>Summary:</b> {_esc(sc.get('scene_summary', '-'))}", styles["body"]))
            if sc.get("emotional_turning_points"):
                elements.append(_pm(f"<b>Turning Points:</b> {_esc('; '.join(sc['emotional_turning_points']))}", styles["body"]))
            dlgs = sc.get("dialogues") or []
            if dlgs:
                d_rows = [[_p("#", styles["cell_bold"]), _p("Speaker", styles["cell_bold"]), _p("Dialogue", styles["cell_bold"]), _p("Emotion (Intensity)", styles["cell_bold"]), _p("Reason", styles["cell_bold"])]]
                for d in dlgs:
                    d_rows.append([
                        _p(str(d.get("dialogue_index", "")), styles["cell"]),
                        _p(d.get("speaker", "Unknown Speaker"), styles["cell_bold"]),
                        _p(d.get("dialogue_text", ""), styles["cell"]),
                        _p(f"{d.get('primary_emotion', '')} ({d.get('intensity', '')})", styles["cell"]),
                        _p(d.get("reason", ""), styles["cell"]),
                    ])
                d_tbl = Table(d_rows, colWidths=[0.4 * inch, 1.2 * inch, 2.2 * inch, 1.3 * inch, 1.9 * inch], repeatRows=1)
                d_tbl.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                            ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                            ("PADDING", (0, 0), (-1, -1), 5),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ]
                    )
                )
                elements.append(d_tbl)
            elements.append(Spacer(1, 0.12 * inch))

    elif mode == "scene":
        elements.append(_p(f"Scene {analysis.get('scene_number', '')}: {analysis.get('scene_heading', '')}", styles["h1"]))
        sc_rows = [
            [_p("Attribute", styles["cell_bold"]), _p("Analysis", styles["cell_bold"])],
            [_p("Scene Summary", styles["cell_bold"]), _p(analysis.get("scene_summary", "-"), styles["cell"])],
            [_p("Overall Mood", styles["cell_bold"]), _p(analysis.get("overall_mood", "-"), styles["cell"])],
            [_p("Emotional Atmosphere", styles["cell_bold"]), _p(analysis.get("emotional_atmosphere", "-"), styles["cell"])],
            [_p("Dominant Emotions", styles["cell_bold"]), _p(", ".join(analysis.get("dominant_emotions") or []) or "-", styles["cell"])],
            [_p("Intensity / Tension", styles["cell_bold"]), _p(f"{analysis.get('emotion_intensity', 'Medium')} / {analysis.get('tension_level', 'Medium')}", styles["cell"])],
            [_p("Turning Points", styles["cell_bold"]), _p("; ".join(analysis.get("emotional_turning_points") or []) or "-", styles["cell"])],
            [_p("Supporting Evidence", styles["cell_bold"]), _p(analysis.get("supporting_evidence", "-"), styles["cell"])],
        ]
        sc_tbl = Table(sc_rows, colWidths=[1.8 * inch, 5.2 * inch], repeatRows=1)
        sc_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(sc_tbl)

    else:
        elements.append(_p(f"Dialogue Emotion Analysis — Scene {analysis.get('scene_number', '')}: {analysis.get('scene_heading', '')}", styles["h1"]))
        dlgs = analysis.get("dialogues") or []
        if not dlgs:
            elements.append(_p("No dialogue blocks found in this scene.", styles["muted"]))
        else:
            d_rows = [[_p("#", styles["cell_bold"]), _p("Speaker", styles["cell_bold"]), _p("Dialogue", styles["cell_bold"]), _p("Emotions & Intensity", styles["cell_bold"]), _p("Reasoning", styles["cell_bold"])]]
            for d in dlgs:
                secs = ", ".join(d.get("secondary_emotions") or [])
                emo_str = f"{d.get('primary_emotion', '')} ({d.get('intensity', '')})" + (f" · {secs}" if secs else "")
                d_rows.append([
                    _p(str(d.get("dialogue_index", "")), styles["cell"]),
                    _p(d.get("speaker", "Unknown Speaker"), styles["cell_bold"]),
                    _p(d.get("dialogue_text", ""), styles["cell"]),
                    _p(emo_str, styles["cell"]),
                    _p(d.get("reason", ""), styles["cell"]),
                ])
            d_tbl = Table(d_rows, colWidths=[0.4 * inch, 1.2 * inch, 2.1 * inch, 1.4 * inch, 1.9 * inch], repeatRows=1)
            d_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                        ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                        ("PADDING", (0, 0), (-1, -1), 5),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ]
                )
            )
            elements.append(d_tbl)

    doc.build(
        elements,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Emotion)", font_reg),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Emotion)", font_reg),
    )
    return buffer.getvalue()


def build_relationship_report_pdf(report_payload: dict) -> bytes:
    """Build a printable Character Relationship Map PDF report."""
    font_reg, font_bold = _register_unicode_fonts()
    buffer = BytesIO()

    project = report_payload.get("project") or {}
    screenplay = report_payload.get("screenplay") or {}
    analysis = report_payload.get("analysis") or {}
    project_title = project.get("title") or "Untitled Project"

    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=f"{project_title} - Character Relationship Report",
        author="Scriptoria",
    )

    base = getSampleStyleSheet()
    styles = {
        "brand": ParagraphStyle(
            "RelBrand",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=11,
            textColor=PURPLE_ACCENT,
            spaceAfter=10,
        ),
        "title": ParagraphStyle(
            "RelTitle",
            parent=base["Title"],
            fontName=font_bold,
            fontSize=22,
            leading=28,
            textColor=PURPLE_DARK,
            spaceAfter=8,
        ),
        "sub": ParagraphStyle(
            "RelSub",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=10.5,
            leading=15,
            textColor=MUTED_TEXT,
            spaceAfter=16,
        ),
        "h1": ParagraphStyle(
            "RelH1",
            parent=base["Heading1"],
            fontName=font_bold,
            fontSize=14,
            leading=18,
            textColor=PURPLE_DARK,
            spaceBefore=12,
            spaceAfter=6,
        ),
        "h2": ParagraphStyle(
            "RelH2",
            parent=base["Heading2"],
            fontName=font_bold,
            fontSize=11,
            leading=14,
            textColor=SLATE_TEXT,
            spaceBefore=8,
            spaceAfter=4,
        ),
        "body": ParagraphStyle(
            "RelBody",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=9.5,
            leading=13.5,
            textColor=SLATE_TEXT,
            spaceAfter=5,
        ),
        "muted": ParagraphStyle(
            "RelMuted",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=8.8,
            leading=12.5,
            textColor=MUTED_TEXT,
            spaceAfter=5,
        ),
        "cell": ParagraphStyle(
            "RelCell",
            parent=base["Normal"],
            fontName=font_reg,
            fontSize=8.2,
            leading=11.2,
            textColor=SLATE_TEXT,
        ),
        "cell_bold": ParagraphStyle(
            "RelCellBold",
            parent=base["Normal"],
            fontName=font_bold,
            fontSize=8.2,
            leading=11.2,
            textColor=PURPLE_DARK,
        ),
    }

    elements = [
        _p("SCRIPTORIA  |  CHARACTER RELATIONSHIP MAP", styles["brand"]),
        _p(f"{project_title} — Relationship Network Report", styles["title"]),
        _p(
            f"Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}",
            styles["sub"],
        ),
    ]

    meta_rows = [
        [_p("Project", styles["cell_bold"]), _p(project_title, styles["cell"])],
        [_p("Genre / Format", styles["cell_bold"]), _p(f"{project.get('genre', '—')} · {project.get('format', '—')}", styles["cell"])],
        [_p("Screenplay", styles["cell_bold"]), _p(screenplay.get("title") or "—", styles["cell"])],
        [_p("AI Model", styles["cell_bold"]), _p(analysis.get("model") or "qwen/qwen3.8-27b", styles["cell"])],
    ]
    meta_tbl = Table(meta_rows, colWidths=[1.8 * inch, 5.2 * inch], repeatRows=1)
    meta_tbl.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, ROW_ALT]),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]
        )
    )
    elements.append(meta_tbl)
    elements.append(Spacer(1, 0.14 * inch))

    summary = analysis.get("summary") or {}
    elements.append(_p("1. Network Summary", styles["h1"]))
    elements.append(_p(analysis.get("network_summary") or "-", styles["body"]))
    elements.append(
        _pm(
            f"<b>Total Characters:</b> {summary.get('total_characters', 0)} &nbsp;|&nbsp; "
            f"<b>Total Relationships:</b> {summary.get('total_relationships', 0)}",
            styles["body"],
        )
    )

    chars = analysis.get("characters") or []
    if chars:
        elements.append(_p("2. Characters", styles["h1"]))
        c_rows = [[_p("Character", styles["cell_bold"]), _p("Role", styles["cell_bold"]), _p("Description", styles["cell_bold"])]]
        for ch in chars:
            c_rows.append([
                _p(ch.get("name", ""), styles["cell_bold"]),
                _p(ch.get("role", ""), styles["cell"]),
                _p(ch.get("description", "") or "-", styles["cell"]),
            ])
        c_tbl = Table(c_rows, colWidths=[1.6 * inch, 1.5 * inch, 3.9 * inch], repeatRows=1)
        c_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(c_tbl)

    rels = analysis.get("relationships") or []
    elements.append(_p("3. Relationship Matrix", styles["h1"]))
    if not rels:
        elements.append(_p("No evidence-backed relationships identified.", styles["muted"]))
    else:
        r_rows = [
            [
                _p("Characters", styles["cell_bold"]),
                _p("Type & Status", styles["cell_bold"]),
                _p("Strength", styles["cell_bold"]),
                _p("Description & Scenes", styles["cell_bold"]),
            ]
        ]
        for rel in rels:
            arrow = "→" if rel.get("is_directional") else "↔"
            pair = f"{rel.get('character_a_name', '')} {arrow} {rel.get('character_b_name', '')}"
            scenes_str = ", ".join(rel.get("scene_references") or []) or "-"
            r_rows.append([
                _p(pair, styles["cell_bold"]),
                _p(f"{rel.get('relationship_type', '')} ({rel.get('status', 'neutral')})", styles["cell"]),
                _p(f"{rel.get('strength', 5)}/10 ({rel.get('confidence', 'Medium')})", styles["cell"]),
                _p(f"{rel.get('description', '')} [Scenes: {scenes_str}]", styles["cell"]),
            ])
        r_tbl = Table(r_rows, colWidths=[1.7 * inch, 1.4 * inch, 1.0 * inch, 2.9 * inch], repeatRows=1)
        r_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
                    ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, ROW_ALT]),
                    ("PADDING", (0, 0), (-1, -1), 5),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(r_tbl)

        elements.append(PageBreak())
        elements.append(_p("4. Detailed Relationship Evidence & Development", styles["h1"]))
        for rel in rels:
            arrow = "→" if rel.get("is_directional") else "↔"
            elements.append(
                _p(
                    f"{rel.get('character_a_name', '')} {arrow} {rel.get('character_b_name', '')} — {rel.get('relationship_type', '')}",
                    styles["h2"],
                )
            )
            elements.append(_pm(f"<b>Description:</b> {_esc(rel.get('description', '-'))}", styles["body"]))
            elements.append(_pm(f"<b>Evidence:</b> {_esc(rel.get('evidence', '-'))}", styles["body"]))
            elements.append(_pm(f"<b>Emotional Dynamics:</b> {_esc(rel.get('emotional_dynamics', '-'))}", styles["body"]))
            elements.append(_pm(f"<b>Development:</b> {_esc(rel.get('development', '-'))}", styles["body"]))

    doc.build(
        elements,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Relationships)", font_reg),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Relationships)", font_reg),
    )
    return buffer.getvalue()


def build_costume_report_pdf(report_payload: dict) -> bytes:
    """Build a printable Costume Planner PDF report with INR budget & continuity tables."""
    font_reg, font_bold = _register_unicode_fonts()
    buffer = BytesIO()

    project = report_payload.get("project") or {}
    screenplay = report_payload.get("screenplay") or {}
    analysis = report_payload.get("analysis") or {}
    project_title = project.get("title") or "Untitled Project"

    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=f"{project_title} - Costume Plan Report",
        author="Scriptoria",
    )

    base = getSampleStyleSheet()
    styles = {
        "brand": ParagraphStyle("CosBrand", parent=base["Normal"], fontName=font_bold, fontSize=11, textColor=PURPLE_ACCENT, spaceAfter=10),
        "title": ParagraphStyle("CosTitle", parent=base["Title"], fontName=font_bold, fontSize=22, leading=28, textColor=PURPLE_DARK, spaceAfter=8),
        "sub": ParagraphStyle("CosSub", parent=base["Normal"], fontName=font_reg, fontSize=10.5, leading=15, textColor=MUTED_TEXT, spaceAfter=16),
        "h1": ParagraphStyle("CosH1", parent=base["Heading1"], fontName=font_bold, fontSize=14, leading=18, textColor=PURPLE_DARK, spaceBefore=12, spaceAfter=6),
        "h2": ParagraphStyle("CosH2", parent=base["Heading2"], fontName=font_bold, fontSize=11, leading=14, textColor=SLATE_TEXT, spaceBefore=8, spaceAfter=4),
        "body": ParagraphStyle("CosBody", parent=base["Normal"], fontName=font_reg, fontSize=9.5, leading=13.5, textColor=SLATE_TEXT, spaceAfter=5),
        "muted": ParagraphStyle("CosMuted", parent=base["Normal"], fontName=font_reg, fontSize=8.8, leading=12.5, textColor=MUTED_TEXT, spaceAfter=5),
        "cell": ParagraphStyle("CosCell", parent=base["Normal"], fontName=font_reg, fontSize=8.2, leading=11.2, textColor=SLATE_TEXT),
        "cell_bold": ParagraphStyle("CosCellBold", parent=base["Normal"], fontName=font_bold, fontSize=8.2, leading=11.2, textColor=PURPLE_DARK),
    }

    total_inr = analysis.get("total_estimated_budget_inr", 0)
    elements = [
        _p("SCRIPTORIA  |  COSTUME PLANNER", styles["brand"]),
        _p(f"{project_title} — Costume & Continuity Plan", styles["title"]),
        _p(f"Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}  ·  Currency: INR", styles["sub"]),
    ]

    meta_rows = [
        [_p("Project", styles["cell_bold"]), _p(project_title, styles["cell"])],
        [_p("Screenplay", styles["cell_bold"]), _p(screenplay.get("title") or "—", styles["cell"])],
        [_p("Total Est. Costume Budget", styles["cell_bold"]), _p(_format_inr(total_inr), styles["cell_bold"])],
        [_p("AI Model", styles["cell_bold"]), _p(analysis.get("model") or "qwen/qwen3.8-27b", styles["cell"])],
    ]
    meta_tbl = Table(meta_rows, colWidths=[2.0 * inch, 5.0 * inch], repeatRows=1)
    meta_tbl.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, ROW_ALT]),
        ("PADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    elements.append(meta_tbl)
    elements.append(Spacer(1, 0.14 * inch))

    elements.append(_p("1. Overall Costume Design Summary", styles["h1"]))
    elements.append(_p(analysis.get("overall_summary") or "-", styles["body"]))

    scene_wise = analysis.get("scene_wise_breakdown") or []
    elements.append(_p("2. Scene-Wise Costume Breakdown", styles["h1"]))
    tbl_rows = [[
        _p("Scene", styles["cell_bold"]),
        _p("Character", styles["cell_bold"]),
        _p("Costume & Condition", styles["cell_bold"]),
        _p("Continuity / Changes", styles["cell_bold"]),
        _p("Est. Cost (INR)", styles["cell_bold"]),
    ]]
    for sc in scene_wise:
        for c in sc.get("costumes") or []:
            tbl_rows.append([
                _p(f"SC {sc.get('scene_number', '')}: {sc.get('scene_heading', '')}", styles["cell"]),
                _p(c.get("character_name", ""), styles["cell_bold"]),
                _p(f"{c.get('costume_description', '')} [{c.get('costume_condition', 'clean')}]", styles["cell"]),
                _p(f"{c.get('costume_changes', '')} · {c.get('continuity_notes', '')}", styles["cell"]),
                _p(_format_inr(c.get("estimated_cost_inr", 0)), styles["cell"]),
            ])
    tbl_rows.append([
        _p("TOTAL ESTIMATED COSTUME BUDGET", styles["cell_bold"]),
        _p("", styles["cell"]),
        _p("", styles["cell"]),
        _p("", styles["cell"]),
        _p(_format_inr(total_inr), styles["cell_bold"]),
    ])
    c_tbl = Table(tbl_rows, colWidths=[1.4 * inch, 1.1 * inch, 1.9 * inch, 1.6 * inch, 1.0 * inch], repeatRows=1)
    c_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
        ("BACKGROUND", (0, -1), (-1, -1), PURPLE_LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, ROW_ALT]),
        ("PADDING", (0, 0), (-1, -1), 5),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    elements.append(c_tbl)

    cont_rows = analysis.get("continuity_report") or []
    if cont_rows:
        elements.append(PageBreak())
        elements.append(_p("3. Character Costume Continuity Report", styles["h1"]))
        for cr in cont_rows:
            elements.append(_p(f"{cr.get('character_name', '')} (Changes: {cr.get('total_changes', 0)})", styles["h2"]))
            elements.append(_p(cr.get("notes") or "-", styles["body"]))

    alts = analysis.get("low_budget_alternatives") or []
    recs = analysis.get("production_recommendations") or []
    if alts or recs:
        elements.append(_p("4. Alternatives & Production Recommendations", styles["h1"]))
        if alts:
            elements.append(_pm(f"<b>Low-Budget Alternatives:</b> {_esc('; '.join(alts))}", styles["body"]))
        if recs:
            elements.append(_pm(f"<b>Recommendations:</b> {_esc('; '.join(recs))}", styles["body"]))

    if analysis.get("budget_disclaimer"):
        elements.append(_pm(f"<b>Disclaimer:</b> {_esc(analysis['budget_disclaimer'])}", styles["muted"]))

    doc.build(
        elements,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Costumes)", font_reg),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Costumes)", font_reg),
    )
    return buffer.getvalue()


def build_prop_report_pdf(report_payload: dict) -> bytes:
    """Build a printable Prop Manager PDF report with reusable inventory & INR budgets."""
    font_reg, font_bold = _register_unicode_fonts()
    buffer = BytesIO()

    project = report_payload.get("project") or {}
    screenplay = report_payload.get("screenplay") or {}
    analysis = report_payload.get("analysis") or {}
    project_title = project.get("title") or "Untitled Project"

    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.8 * inch,
        bottomMargin=0.8 * inch,
        title=f"{project_title} - Prop Inventory Report",
        author="Scriptoria",
    )

    base = getSampleStyleSheet()
    styles = {
        "brand": ParagraphStyle("PropBrand", parent=base["Normal"], fontName=font_bold, fontSize=11, textColor=PURPLE_ACCENT, spaceAfter=10),
        "title": ParagraphStyle("PropTitle", parent=base["Title"], fontName=font_bold, fontSize=22, leading=28, textColor=PURPLE_DARK, spaceAfter=8),
        "sub": ParagraphStyle("PropSub", parent=base["Normal"], fontName=font_reg, fontSize=10.5, leading=15, textColor=MUTED_TEXT, spaceAfter=16),
        "h1": ParagraphStyle("PropH1", parent=base["Heading1"], fontName=font_bold, fontSize=14, leading=18, textColor=PURPLE_DARK, spaceBefore=12, spaceAfter=6),
        "h2": ParagraphStyle("PropH2", parent=base["Heading2"], fontName=font_bold, fontSize=11, leading=14, textColor=SLATE_TEXT, spaceBefore=8, spaceAfter=4),
        "body": ParagraphStyle("PropBody", parent=base["Normal"], fontName=font_reg, fontSize=9.5, leading=13.5, textColor=SLATE_TEXT, spaceAfter=5),
        "muted": ParagraphStyle("PropMuted", parent=base["Normal"], fontName=font_reg, fontSize=8.8, leading=12.5, textColor=MUTED_TEXT, spaceAfter=5),
        "cell": ParagraphStyle("PropCell", parent=base["Normal"], fontName=font_reg, fontSize=8.2, leading=11.2, textColor=SLATE_TEXT),
        "cell_bold": ParagraphStyle("PropCellBold", parent=base["Normal"], fontName=font_bold, fontSize=8.2, leading=11.2, textColor=PURPLE_DARK),
    }

    total_inr = analysis.get("total_estimated_budget_inr", 0)
    elements = [
        _p("SCRIPTORIA  |  PROP MANAGER", styles["brand"]),
        _p(f"{project_title} — Prop Breakdown & Reusable Inventory", styles["title"]),
        _p(f"Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}  ·  Currency: INR", styles["sub"]),
    ]

    meta_rows = [
        [_p("Project", styles["cell_bold"]), _p(project_title, styles["cell"])],
        [_p("Screenplay", styles["cell_bold"]), _p(screenplay.get("title") or "—", styles["cell"])],
        [_p("Unique Inventory Items", styles["cell_bold"]), _p(str(analysis.get("total_unique_inventory_items", 0)), styles["cell"])],
        [_p("Total Est. Prop Budget", styles["cell_bold"]), _p(_format_inr(total_inr), styles["cell_bold"])],
        [_p("AI Model", styles["cell_bold"]), _p(analysis.get("model") or "qwen/qwen3.8-27b", styles["cell"])],
    ]
    meta_tbl = Table(meta_rows, colWidths=[2.0 * inch, 5.0 * inch], repeatRows=1)
    meta_tbl.setStyle(TableStyle([
        ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
        ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, ROW_ALT]),
        ("PADDING", (0, 0), (-1, -1), 6),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
    ]))
    elements.append(meta_tbl)
    elements.append(Spacer(1, 0.14 * inch))

    elements.append(_p("1. Overall Prop Summary", styles["h1"]))
    elements.append(_p(analysis.get("overall_summary") or "-", styles["body"]))

    inventory = analysis.get("reusable_inventory") or []
    elements.append(_p("2. Consolidated Reusable Prop Inventory", styles["h1"]))
    if not inventory:
        elements.append(_p("No props identified.", styles["muted"]))
    else:
        inv_rows = [[
            _p("Prop Name", styles["cell_bold"]),
            _p("Class / Basis", styles["cell_bold"]),
            _p("Qty & Scenes", styles["cell_bold"]),
            _p("Acquisition", styles["cell_bold"]),
            _p("Est. Cost (INR)", styles["cell_bold"]),
        ]]
        for item in inventory:
            refs = ", ".join(item.get("scene_references") or [])
            inv_rows.append([
                _p(item.get("prop_name", ""), styles["cell_bold"]),
                _p(f"{item.get('prop_classification', '')} · {item.get('source_basis', '')} ({item.get('importance', '')})", styles["cell"]),
                _p(f"Qty {item.get('required_quantity', 1)} · Scenes: {refs}", styles["cell"]),
                _p(item.get("acquisition_recommendation", "purchase"), styles["cell"]),
                _p(_format_inr(item.get("estimated_cost_inr", 0)), styles["cell"]),
            ])
        inv_rows.append([
            _p("TOTAL ESTIMATED PROP BUDGET", styles["cell_bold"]),
            _p("", styles["cell"]),
            _p("", styles["cell"]),
            _p("", styles["cell"]),
            _p(_format_inr(total_inr), styles["cell_bold"]),
        ])
        i_tbl = Table(inv_rows, colWidths=[1.5 * inch, 1.6 * inch, 1.7 * inch, 1.1 * inch, 1.1 * inch], repeatRows=1)
        i_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PURPLE_LIGHT),
            ("BACKGROUND", (0, -1), (-1, -1), PURPLE_LIGHT),
            ("BOX", (0, 0), (-1, -1), 0.75, BORDER_COLOR),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER_COLOR),
            ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, ROW_ALT]),
            ("PADDING", (0, 0), (-1, -1), 5),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        elements.append(i_tbl)

    scene_wise = analysis.get("scene_wise_props") or []
    if scene_wise:
        elements.append(PageBreak())
        elements.append(_p("3. Scene-Wise Prop Breakdown", styles["h1"]))
        for sc in scene_wise:
            elements.append(_p(f"Scene {sc.get('scene_number', '')}: {sc.get('scene_heading', '')}", styles["h2"]))
            props_list = sc.get("props") or []
            if not props_list:
                elements.append(_p("No props required in this scene.", styles["muted"]))
            else:
                for p in props_list:
                    elements.append(
                        _pm(
                            f"<b>{_esc(p.get('prop_name', ''))}</b> (Qty {p.get('quantity', 1)}, "
                            f"{_esc(p.get('character_using', ''))}, {_esc(p.get('source_basis', ''))}) — "
                            f"{_esc(p.get('evidence', ''))}",
                            styles["body"],
                        )
                    )

    if analysis.get("budget_disclaimer"):
        elements.append(_pm(f"<b>Disclaimer:</b> {_esc(analysis['budget_disclaimer'])}", styles["muted"]))

    doc.build(
        elements,
        onFirstPage=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Props)", font_reg),
        onLaterPages=lambda c, d: _draw_page_chrome(c, d, f"{project_title} (Props)", font_reg),
    )
    return buffer.getvalue()
