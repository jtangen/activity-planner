"""Render PresentationPage model to standalone HTML."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from actplan.models import PresentationPage

TEMPLATE_DIR = Path(__file__).parent / "templates"


def render_presentation(page: PresentationPage, activity_num: int) -> str:
    """Render a PresentationPage to standalone HTML string."""
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=False)
    template = env.get_template("presentation.html.j2")
    return template.render(
        page=page,
        stages_json=[s.model_dump() for s in page.stages],
        activity_num=activity_num,
    )
