"""Serve the Wavcore storefront and store contact requests in a private SQLite database and CSV."""
import argparse
import csv
from contextlib import closing
import json
import os
from pathlib import Path
import re
import sqlite3
import threading
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
DATA = Path(os.environ.get("WAVCORE_DATA_DIR", ROOT / "private")).resolve()
DATABASE = DATA / "submissions.db"
CSV_FILE = DATA / "submissions.csv"
CSV_LOCK = threading.Lock()
CSV_COLUMNS = ("name", "email", "subject", "message")
# This section continues the implementation and keeps the related operations grouped.
SCHEMA = """CREATE TABLE IF NOT EXISTS submissions (
    id TEXT PRIMARY KEY, received_at TEXT NOT NULL, name TEXT NOT NULL,
    email TEXT NOT NULL, subject TEXT NOT NULL, message TEXT NOT NULL
);
"""
# Early access subjects unlock a download once the form is submitted.
DOWNLOADS = {
    "808er early access": ROOT / "downloads" / "808er-Mac.zip",
    "Death To Us early access": ROOT / "downloads" / "Death-To-Us-Mac.zip",
}
SUBJECTS = {"General inquiry", "Liquid EQ+ release", *DOWNLOADS}
PUBLIC = {ROOT / name for name in ("index.html", "app.js", "style.css")}
PUBLIC.update(p.resolve() for p in (ROOT / "assets").iterdir() if p.is_file())


# Function: save_contact - Handles save contact behavior.
def save_contact(fields):
    DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
    DATABASE.touch(mode=0o600)
    values = (str(uuid4()), datetime.now(timezone.utc).isoformat(), *fields)
    with closing(sqlite3.connect(DATABASE, timeout=10)) as db, db:
        db.execute(SCHEMA)
        db.execute(
# This section continues the implementation and keeps the related operations grouped.
            "INSERT INTO submissions (id, received_at, name, email, subject, message)"
            " VALUES (?, ?, ?, ?, ?, ?)", values)
    return values[0]


# Function: find_download - Handles find download behavior.
def find_download(submission_id):
    """Return the file unlocked by a saved early access request, or None."""
    if not DATABASE.exists():
        return None
    with closing(sqlite3.connect(DATABASE, timeout=10)) as db:
        row = db.execute("SELECT subject FROM submissions WHERE id = ?", (submission_id,)).fetchone()
    return DOWNLOADS.get(row[0]) if row else None


def csv_cell(value):
    # Stop spreadsheet apps from running visitor text as a formula.
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


# Function: export_csv - Handles export csv behavior.
def export_csv():
    """Rewrite the CSV from the database, with only what the visitor entered."""
    with CSV_LOCK:
# This section continues the implementation and keeps the related operations grouped.
        if not DATABASE.exists():
            return
        with closing(sqlite3.connect(DATABASE, timeout=10)) as db:
            db.execute(SCHEMA)
            rows = db.execute(f"SELECT {', '.join(CSV_COLUMNS)} FROM submissions ORDER BY received_at").fetchall()
        temporary = CSV_FILE.with_suffix(".csv.tmp")
        temporary.touch(mode=0o600)
        # utf-8-sig lets Excel recognise accented characters.
        with temporary.open("w", newline="", encoding="utf-8-sig") as output:
            writer = csv.writer(output)
            writer.writerow(name.capitalize() for name in CSV_COLUMNS)
            writer.writerows([csv_cell(value) for value in row] for row in rows)
        temporary.replace(CSV_FILE)


class Handler(SimpleHTTPRequestHandler):
# Function: __init__ - Handles   init   behavior.
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

# Function: send_download - Handles send download behavior.
    def send_download(self, submission_id):
        self.range_length = None
        try:
# This section continues the implementation and keeps the related operations grouped.
            path = find_download(submission_id)
            stream = path.open("rb") if path else None
        except (OSError, sqlite3.Error) as error:
            self.log_error("Could not open download: %s", error)
            stream = None
        if stream is None:
            self.send_error(404)
            return None
        self.send_response(200)
        self.send_header("Content-Type", "application/zip")
        self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.send_header("Content-Length", str(path.stat().st_size))
        self.end_headers()
        return stream

# Function: send_head - Handles send head behavior.
    def send_head(self):
        download = re.fullmatch(r"/download/([0-9a-f-]{36})", urlsplit(self.path).path)
        if download:
            return self.send_download(download[1])
        path = Path(self.translate_path(self.path)).resolve()
        if path == ROOT:
            path = ROOT / "index.html"
# This section continues the implementation and keeps the related operations grouped.
            self.path = "/index.html"
        if path not in PUBLIC:
            self.send_error(404)
            return None
        self.range_length = None
        if path.suffix == ".mp4" and "Range" in self.headers:
            size = path.stat().st_size
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers["Range"])
            if match and any(match.groups()):
                first, last = match.groups()
                start = int(first) if first else max(0, size - int(last))
                end = min(int(last), size - 1) if first and last else size - 1
                if start <= end:
                    stream = path.open("rb")
                    stream.seek(start)
                    self.range_length = end - start + 1
                    self.send_response(206)
                    self.send_header("Content-Type", "video/mp4")
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                    self.send_header("Content-Length", str(self.range_length))
                    self.end_headers()
# This section continues the implementation and keeps the related operations grouped.
                    return stream
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        return super().send_head()

# Function: copyfile - Handles copyfile behavior.
    def copyfile(self, source, outputfile):
        try:
            remaining = self.range_length
            if remaining is None:
                return super().copyfile(source, outputfile)
            while remaining:
                chunk = source.read(min(65536, remaining))
                if not chunk:
                    break
                outputfile.write(chunk)
                remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

# Function: do_POST - Handles do POST behavior.
    def do_POST(self):
# This section continues the implementation and keeps the related operations grouped.
        if urlsplit(self.path).path != "/api/contact":
            return self.send_error(404)
        if self.headers.get_content_type() != "application/json":
            return self.send_error(415)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 32768:
                return self.send_error(413)
            data = json.loads(self.rfile.read(length))
            fields = []
            for key, limit in (("name", 100), ("email", 254), ("subject", 60), ("message", 4000)):
                value = data[key].strip()
                optional = key == "message" and fields[2] != "General inquiry"
                if not (value or optional) or len(value) > limit or "\x00" in value:
                    raise ValueError()
                value.encode("utf-8")
                fields.append(value)
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", fields[1]) or fields[2] not in SUBJECTS:
                raise ValueError()
        except (KeyError, TypeError, AttributeError, ValueError):
            return self.send_error(400, "Invalid submission")
        try:
# This section continues the implementation and keeps the related operations grouped.
            submission_id = save_contact(fields)
        except (OSError, sqlite3.Error) as error:
            self.log_error("Could not save submission: %s", error)
            return self.send_error(503, "Unable to save submission")
        try:
            export_csv()
        except (OSError, sqlite3.Error) as error:
            # Already safe in the database; the next export will include it.
            self.log_error("Could not update submissions.csv: %s", error)
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        result = {"saved": True}
        if fields[2] in DOWNLOADS:
            result["download"] = f"/download/{submission_id}"
        self.wfile.write(json.dumps(result).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--host", default="127.0.0.1")
# This section continues the implementation and keeps the related operations grouped.
    args = parser.parse_args()
    try:
        export_csv()
    except (OSError, sqlite3.Error) as error:
        print(f"Could not update submissions.csv: {error}")
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()
