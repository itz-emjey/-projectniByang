import calendar as cal_mod
import csv
import io
import os
import shutil
from datetime import date, datetime
from pathlib import Path

from flask import (
    Flask,
    abort,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from werkzeug.utils import secure_filename

from organizer.config import ConfigError, load_config, parse_deadline
from organizer.deadlines import Work, _prune_empty_dirs, delete_work, scan_schoolwork
from organizer.state import (
    delete_note,
    forget_done,
    get_note,
    load_notes,
    mark_done,
    set_note,
    unmark_done,
)
from organizer.storage import list_moves, store_upload

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024
CONFIG = load_config()


@app.context_processor
def inject_config():
    return {"subjects": CONFIG.subjects, "work_types": CONFIG.work_types, "today": date.today()}


@app.route("/")
def index():
    works = scan_schoolwork(CONFIG.schoolwork_root)
    moves = list_moves()
    notes = load_notes()
    for w in works:
        w.note = notes.get(w.relpath, "")
    return render_template("index.html", works=works, moves=moves)


@app.route("/download/<path:relpath>")
def download(relpath):
    target = CONFIG.schoolwork_root / relpath
    if not target.exists() or not target.is_file():
        abort(404)
    return send_file(target, as_attachment=True)


@app.route("/preview/<path:relpath>")
def preview(relpath):
    target = CONFIG.schoolwork_root / relpath
    if not target.exists() or not target.is_file():
        abort(404)
    return send_file(target)


@app.route("/calendar")
def calendar_view():
    works = scan_schoolwork(CONFIG.schoolwork_root)
    today = date.today()
    month = request.args.get("month", today.month, type=int)
    year = request.args.get("year", today.year, type=int)
    if month < 1:
        month = 12
        year -= 1
    elif month > 12:
        month = 1
        year += 1
    events = {}
    for w in works:
        d = w.deadline
        if d.year == year and d.month == month:
            day = d.day
            if day not in events:
                events[day] = []
            events[day].append(w)
    days_in_month = cal_mod.monthrange(year, month)[1]
    first_weekday = date(year, month, 1).weekday()
    month_names = ["January","February","March","April","May","June","July","August","September","October","November","December"]
    return render_template(
        "calendar.html",
        events=events, month=month, year=year, works=works,
        days_in_month=days_in_month, first_weekday=first_weekday,
        month_names=month_names,
    )


@app.route("/upload", methods=["POST"])
def upload():
    files = request.files.getlist("files")
    subject = request.form.get("subject", "").strip()
    work_type = request.form.get("work_type", "").strip()
    deadline_raw = request.form.get("deadline", "").strip()

    try:
        deadline = parse_deadline(deadline_raw)
    except ConfigError as exc:
        abort(400, str(exc))

    if not CONFIG.has_subject(subject):
        abort(400, f"Unknown subject '{subject}'")
    if not CONFIG.has_work_type(work_type):
        abort(400, f"Unknown work type '{work_type}'")

    files = [f for f in files if f and f.filename]
    if not files:
        abort(400, "No files selected")

    size_limit = CONFIG.max_upload_mb * 1024 * 1024
    for f in files:
        f.stream.seek(0, 2)
        size = f.stream.tell()
        f.stream.seek(0)
        if size > size_limit:
            abort(400, f"{f.filename} exceeds the {CONFIG.max_upload_mb} MB limit")
        store_upload(CONFIG, f, subject, work_type, deadline)

    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True, "count": len(files)})
    return redirect(url_for("index", uploaded=len(files)))


@app.post("/done/<path:relpath>")
def done(relpath):
    if any(w.relpath == relpath for w in scan_schoolwork(CONFIG.schoolwork_root)):
        mark_done(relpath)
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True})
    return redirect(url_for("index"))


@app.post("/undone/<path:relpath>")
def undone(relpath):
    unmark_done(relpath)
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True})
    return redirect(url_for("index"))


@app.post("/delete/<path:relpath>")
def delete(relpath):
    for work in scan_schoolwork(CONFIG.schoolwork_root):
        if work.relpath == relpath:
            delete_work(work)
            forget_done(relpath)
            delete_note(relpath)
            break
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True})
    return redirect(url_for("index"))


@app.post("/edit-deadline/<path:relpath>")
def edit_deadline(relpath):
    new_deadline_raw = request.form.get("new_deadline", "").strip()
    if not new_deadline_raw:
        abort(400, "No deadline provided")
    try:
        new_deadline = parse_deadline(new_deadline_raw)
    except ConfigError as exc:
        abort(400, str(exc))
    for work in scan_schoolwork(CONFIG.schoolwork_root):
        if work.relpath == relpath:
            old_dir = work.path.parent
            new_dir = old_dir.parent / new_deadline.isoformat()
            new_dir.mkdir(parents=True, exist_ok=True)
            new_path = new_dir / work.path.name
            if new_path.exists():
                stem = new_path.stem
                suffix = new_path.suffix
                counter = 2
                while new_path.exists():
                    new_path = new_dir / f"{stem}_{counter}{suffix}"
                    counter += 1
            shutil.move(str(work.path), str(new_path))
            _prune_empty_dirs(old_dir)
            break
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True})
    return redirect(url_for("index"))


@app.post("/note/<path:relpath>")
def save_note(relpath):
    text = request.form.get("note", "").strip()
    set_note(relpath, text)
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True, "note": text})
    return redirect(url_for("index"))


@app.post("/bulk-action")
def bulk_action():
    action = request.form.get("action", "").strip()
    paths = request.form.getlist("selected")
    if not paths:
        abort(400, "No items selected")
    if action == "bulk_done":
        for p in paths:
            mark_done(p)
    elif action == "bulk_undone":
        for p in paths:
            unmark_done(p)
    elif action == "bulk_delete":
        all_works = scan_schoolwork(CONFIG.schoolwork_root)
        path_set = set(paths)
        for work in all_works:
            if work.relpath in path_set:
                delete_work(work)
                forget_done(work.relpath)
                delete_note(work.relpath)
    return redirect(url_for("index"))


@app.route("/export")
def export():
    works = scan_schoolwork(CONFIG.schoolwork_root)
    notes = load_notes()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Name", "Subject", "Type", "Deadline", "Days Left", "Status", "Done", "Note"])
    for w in works:
        writer.writerow([
            w.name,
            w.subject,
            w.work_type or "",
            w.deadline.isoformat(),
            w.days_left,
            w.status,
            "Yes" if w.done else "No",
            notes.get(w.relpath, ""),
        ])
    output.seek(0)
    buf = io.BytesIO(output.getvalue().encode("utf-8"))
    buf.seek(0)
    return send_file(
        buf,
        mimetype="text/csv",
        as_attachment=True,
        download_name=f"schoolwork_export_{date.today().isoformat()}.csv",
    )


@app.route("/api/works")
def api_works():
    works = scan_schoolwork(CONFIG.schoolwork_root)
    notes = load_notes()
    result = []
    for w in works:
        result.append({
            "name": w.name,
            "subject": w.subject,
            "work_type": w.work_type,
            "deadline": w.deadline.isoformat(),
            "days_left": w.days_left,
            "status": w.status,
            "done": w.done,
            "relpath": w.relpath,
            "note": notes.get(w.relpath, ""),
        })
    return jsonify(result)


if __name__ == "__main__":
    try:
        app.run(host="127.0.0.1", port=CONFIG.port, debug=False)
    except ConfigError as exc:
        print(f"Config error: {exc}")
        raise SystemExit(1)
