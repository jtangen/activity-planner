"""Flask web server with SSE streaming."""

from __future__ import annotations

import json
import queue
import threading
import uuid
from dataclasses import dataclass, field

from flask import Flask, Response, jsonify, request, send_from_directory

from actplan.models import RunSheet
from actplan.pdf import extract_text, is_allowed
from actplan.pipeline import run_pipeline
from actplan.presentation import render_presentation
from actplan.runsheet import render_runsheet

app = Flask(
    __name__,
    static_folder=str(__import__("pathlib").Path(__file__).parent / "static"),
    template_folder=str(__import__("pathlib").Path(__file__).parent / "templates"),
)
app.config["MAX_CONTENT_LENGTH"] = 50 * 1024 * 1024  # 50 MB


@dataclass
class Job:
    job_id: str
    event_queue: queue.Queue = field(default_factory=queue.Queue)
    events: list = field(default_factory=list)  # replay buffer
    status: str = "running"
    runsheet: RunSheet | None = None
    runsheet_html: str | None = None
    presentations: dict[int, str] = field(default_factory=dict)  # activity_num → rendered HTML


jobs: dict[str, Job] = {}


@app.route("/")
def index():
    return send_from_directory(app.template_folder, "index.html")


@app.route("/upload", methods=["POST"])
def upload():
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    uploaded = request.files["file"]
    if not uploaded.filename or not is_allowed(uploaded.filename):
        return jsonify({"error": "Supported formats: PDF, TXT, MD"}), 400

    file_bytes = uploaded.read()
    reading_text = extract_text(file_bytes, uploaded.filename)

    if not reading_text.strip():
        return jsonify({"error": "Could not extract text from PDF"}), 400

    past_weeks = request.form.get("past_weeks", "").strip() or None
    priority_dimension = request.form.get("priority_dimension", "balanced").strip()

    job_id = str(uuid.uuid4())[:8]
    job = Job(job_id=job_id)
    jobs[job_id] = job

    def _run():
        try:
            runsheet, debate_log, presentations = run_pipeline(
                reading_text,
                job.event_queue,
                past_weeks=past_weeks,
                priority_dimension=priority_dimension,
            )
            job.runsheet = runsheet
            job.runsheet_html = render_runsheet(runsheet, debate_log)
            for act_num, page in presentations.items():
                job.presentations[act_num] = render_presentation(page, act_num)
            job.status = "complete"
        except Exception as e:
            job.status = "error"
            # Error event already emitted by pipeline

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/stream/<job_id>")
def stream(job_id):
    job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Job not found"}), 404

    def generate():
        event_id = 0

        # Replay any events we missed
        for evt in list(job.events):
            event_id += 1
            yield f"id: {event_id}\nevent: {evt.event_type}\ndata: {json.dumps(evt.data)}\n\n"

        # Stream new events
        while True:
            try:
                event = job.event_queue.get(timeout=60)
                job.events.append(event)
                event_id += 1
                yield f"id: {event_id}\nevent: {event.event_type}\ndata: {json.dumps(event.data)}\n\n"
                if event.event_type in ("done", "error"):
                    break
            except queue.Empty:
                yield f"event: heartbeat\ndata: {{}}\n\n"

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@app.route("/runsheet/<job_id>")
def runsheet_view(job_id):
    job = jobs.get(job_id)
    if not job or not job.runsheet_html:
        return jsonify({"error": "Run sheet not ready"}), 404
    return job.runsheet_html


@app.route("/download/<job_id>")
def download(job_id):
    job = jobs.get(job_id)
    if not job or not job.runsheet_html:
        return jsonify({"error": "Run sheet not ready"}), 404

    filename = f"runsheet-{job_id}.html"
    return Response(
        job.runsheet_html,
        mimetype="text/html",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.route("/presentation/<job_id>/<int:activity_num>")
def presentation_view(job_id, activity_num):
    job = jobs.get(job_id)
    if not job or activity_num not in job.presentations:
        return jsonify({"error": "Presentation not available"}), 404
    return job.presentations[activity_num]


@app.route("/download/presentation/<job_id>/<int:activity_num>")
def download_presentation(job_id, activity_num):
    job = jobs.get(job_id)
    if not job or activity_num not in job.presentations:
        return jsonify({"error": "Presentation not available"}), 404

    filename = f"presentation-{job_id}-activity-{activity_num}.html"
    return Response(
        job.presentations[activity_num],
        mimetype="text/html",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.route("/download/all/<job_id>")
def download_all(job_id):
    import io
    import zipfile

    job = jobs.get(job_id)
    if not job or not job.runsheet_html:
        return jsonify({"error": "Not ready"}), 404

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"runsheet-{job_id}.html", job.runsheet_html)
        for act_num, html in sorted(job.presentations.items()):
            zf.writestr(f"presentation-activity-{act_num}.html", html)
    buf.seek(0)

    return Response(
        buf.getvalue(),
        mimetype="application/zip",
        headers={"Content-Disposition": f"attachment; filename=activity-pack-{job_id}.zip"},
    )
