"""Claude CLI wrapper for structured output generation."""

import json
import os
import re
import subprocess

from pydantic import BaseModel


def claude_cli_structured(
    prompt: str,
    output_type: type[BaseModel],
    *,
    system_prompt: str = "",
    timeout: int = 600,
) -> BaseModel:
    """Call claude CLI and parse structured JSON output."""
    schema = output_type.model_json_schema()
    schema_str = json.dumps(schema, indent=2)

    full_prompt = ""
    if system_prompt:
        full_prompt += f"{system_prompt}\n\n---\n\n"
    full_prompt += (
        f"{prompt}\n\n"
        f"RESPOND WITH ONLY VALID JSON matching this schema (no markdown fences, no explanation):\n"
        f"{schema_str}"
    )

    env = os.environ.copy()
    env.pop("CLAUDECODE", None)

    result = subprocess.run(
        [
            "claude", "-p", "-",
            "--output-format", "text",
            "--no-session-persistence",
        ],
        input=full_prompt,
        capture_output=True,
        text=True,
        env=env,
        timeout=timeout,
    )

    if result.returncode != 0:
        raise RuntimeError(f"claude CLI failed: {result.stderr}")

    text = result.stdout.strip()

    # Strip markdown fences if present
    if text.startswith("```"):
        text = text.split("\n", 1)[1]
    if text.endswith("```"):
        text = text.rsplit("```", 1)[0]
    text = text.strip()

    # Try direct parse first
    try:
        return output_type.model_validate_json(text)
    except Exception:
        pass

    # Fallback: extract first JSON object
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return output_type.model_validate_json(match.group())

    raise ValueError(f"Could not parse response as {output_type.__name__}:\n{text[:500]}")
