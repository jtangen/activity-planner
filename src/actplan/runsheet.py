"""Render RunSheet model to standalone HTML."""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from actplan.models import RunSheet

TEMPLATE_DIR = Path(__file__).parent / "templates"


def render_runsheet(runsheet: RunSheet, debate_log: dict | None = None) -> str:
    """Render a RunSheet to standalone HTML string."""
    env = Environment(loader=FileSystemLoader(str(TEMPLATE_DIR)), autoescape=True)
    template = env.get_template("runsheet.html.j2")
    return template.render(rs=runsheet, debate=debate_log)
