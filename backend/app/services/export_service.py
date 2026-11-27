"""Export service: full story export as TXT or PDF (reportlab)."""
from __future__ import annotations

import io
from datetime import datetime
from typing import List

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Chapter, Character, Story, UserDecision


def gather_story_payload(db: Session, story: Story) -> dict:
    chapters = (
        db.execute(
            select(Chapter)
            .where(Chapter.story_id == story.id)
            .order_by(Chapter.branch_id.is_(None).desc(), Chapter.chapter_number)
        )
        .scalars()
        .all()
    )
    characters = db.execute(select(Character).where(Character.story_id == story.id)).scalars().all()
    decisions = (
        db.execute(select(UserDecision).where(UserDecision.story_id == story.id).order_by(UserDecision.id))
        .scalars()
        .all()
    )
    return {"story": story, "chapters": chapters, "characters": characters, "decisions": decisions}


def export_txt(db: Session, story: Story) -> bytes:
    payload = gather_story_payload(db, story)
    s = payload["story"]
    lines: List[str] = [
        "=" * 70,
        s.title.upper(),
        "=" * 70,
        f"Theme: {s.theme}",
        f"Genre: {s.genre} | Tone: {s.tone or '-'} | Style: {s.writing_style or '-'}",
        f"Chapters: {s.current_chapter_number} | Status: {s.status}",
        "",
    ]
    if s.premise:
        lines += ["PREMISE", "-" * 70, s.premise, ""]
    if payload["characters"]:
        lines += ["CHARACTERS", "-" * 70]
        for c in payload["characters"]:
            state = "deceased" if not c.is_alive else (c.current_status or "alive")
            lines.append(f"• {c.name} ({c.role or 'unknown'}) — {state}; {c.current_location or 'location unknown'}")
        lines.append("")
    lines += ["", "THE STORY", "=" * 70, ""]
    current_branch = None
    for ch in payload["chapters"]:
        if ch.branch_id != current_branch:
            current_branch = ch.branch_id
            branch_label = " (branch)" if ch.branch_id else ""
            lines.append(f"--- Branch {ch.branch_id or 'main'}{branch_label} ---")
        lines += [f"Chapter {ch.chapter_number}: {ch.title}", "-" * 70, ch.content, ""]
        if ch.summary:
            lines += [f"[Summary] {ch.summary}", ""]
    if payload["decisions"]:
        lines += ["", "READER DECISIONS", "-" * 70]
        for d in payload["decisions"]:
            action = d.selected_choice or d.custom_action or "-"
            lines.append(f"• {action}" + (f"  →  {d.interpretation}" if d.interpretation else ""))
    lines += ["", f"Exported {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} — StoryVerse AI", ""]
    return "\n".join(lines).encode("utf-8")


def export_pdf(db: Session, story: Story) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.lib.enums import TA_LEFT
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak

    payload = gather_story_payload(db, story)
    s = payload["story"]

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        leftMargin=25 * mm, rightMargin=25 * mm, topMargin=22 * mm, bottomMargin=22 * mm,
        title=s.title, author="StoryVerse AI",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("SVTitle", parent=styles["Title"], fontSize=26, leading=32)
    heading = ParagraphStyle("SVHeading", parent=styles["Heading2"], fontSize=15, leading=20, spaceBefore=14)
    chapter_style = ParagraphStyle("SVChapter", parent=styles["Heading3"], fontSize=13, leading=17, spaceBefore=16)
    body = ParagraphStyle("SVBody", parent=styles["BodyText"], fontSize=10.5, leading=16, alignment=TA_LEFT)
    meta = ParagraphStyle("SVMeta", parent=styles["Italic"], fontSize=9.5, leading=13)

    def esc(t: str) -> str:
        return (t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    story_flow: List = [Paragraph(esc(s.title), title_style), Spacer(1, 4)]
    story_flow.append(Paragraph(
        f"Theme: {esc(s.theme)} · Genre: {esc(s.genre)} · Tone: {esc(s.tone or '—')} · "
        f"Style: {esc(s.writing_style or '—')}", meta))
    story_flow.append(Spacer(1, 8))
    if s.premise:
        story_flow.append(Paragraph("Premise", heading))
        story_flow.append(Paragraph(esc(s.premise), body))
    if payload["characters"]:
        story_flow.append(Paragraph("Characters", heading))
        for c in payload["characters"]:
            state = "deceased" if not c.is_alive else (c.current_status or "alive")
            story_flow.append(Paragraph(
                f"<b>{esc(c.name)}</b> ({esc(c.role or 'unknown')}) — {esc(state)} · {esc(c.current_location or '')}",
                body))
    story_flow.append(Spacer(1, 10))
    for ch in payload["chapters"]:
        story_flow.append(Paragraph(f"Chapter {ch.chapter_number}: {esc(ch.title)}", chapter_style))
        for para in (ch.content or "").split("\n"):
            para = para.strip()
            if para:
                story_flow.append(Paragraph(esc(para), body))
        if ch.summary:
            story_flow.append(Paragraph(f"<i>Summary: {esc(ch.summary)}</i>", meta))
    if payload["decisions"]:
        story_flow.append(PageBreak())
        story_flow.append(Paragraph("Reader Decisions", heading))
        for d in payload["decisions"]:
            action = d.selected_choice or d.custom_action or "-"
            line = f"• {esc(action)}"
            if d.interpretation:
                line += f" — {esc(d.interpretation)}"
            story_flow.append(Paragraph(line, body))

    doc.build(story_flow)
    return buffer.getvalue()
