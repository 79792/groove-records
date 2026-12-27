import os
import sqlite3
from pathlib import Path

import requests
from flask import Flask, abort, jsonify, redirect, render_template, request, url_for
from werkzeug.middleware.proxy_fix import ProxyFix

PARTNER_API_URL = os.getenv(
    "PARTNER_API_URL",
    "https://travel-planner.nazarsupertest.win:8443/api/public/trips",
)
PARTNER_TIMEOUT = (2, 3)  # connect, read: about 5 seconds in total

# Railway sets this variable when a volume is attached
DATA_DIR = Path(os.getenv("RAILWAY_VOLUME_MOUNT_PATH", Path(__file__).parent))
DATABASE = DATA_DIR / "groove.db"

app = Flask(__name__)
app.json.sort_keys = False
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=0, x_proto=1)  # keep https in links


def query(sql, params=()):
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    try:
        with db:
            return db.execute(sql, params).fetchall()
    finally:
        db.close()


def init_db():
    if query("SELECT name FROM sqlite_master WHERE name = 'records'"):
        return
    query("""
        CREATE TABLE records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            artist TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL
        )
    """)
    for record in (
        ("Kind of Blue", "Miles Davis", "Modal jazz recorded in 1959", 139),
        ("Rumours", "Fleetwood Mac", "Classic rock album from 1977", 119.99),
        ("Discovery", "Daft Punk", "French house, double LP", 169),
        ("Astigmatic", "Krzysztof Komeda", "A landmark of Polish jazz", 149.5),
    ):
        add_record(record)


def add_record(values):
    query("INSERT INTO records (name, artist, description, price) VALUES (?, ?, ?, ?)", values)


def get_record(record_id):
    rows = query("SELECT * FROM records WHERE id = ?", (record_id,))
    return rows[0] if rows else abort(404)


def read_form():
    name = request.form.get("name", "").strip()[:120]
    artist = request.form.get("artist", "").strip()[:120]
    description = request.form.get("description", "").strip()[:300] or None
    try:
        price = round(float(request.form.get("price", "")), 2)
    except (ValueError, OverflowError):
        abort(400, "Price must be a number")
    if not name or not artist or not 0 <= price <= 100000:
        abort(400, "Name, artist and a price from 0 to 100000 are required")
    return name, artist, description, price


# Web interface

@app.get("/")
def index():
    records = query("SELECT * FROM records ORDER BY id")
    return render_template("index.html", records=records)


@app.post("/records")
def create_record():
    add_record(read_form())
    return redirect("/")


@app.route("/records/<int:record_id>/edit", methods=["GET", "POST"])
def edit_record(record_id):
    record = get_record(record_id)
    if request.method == "GET":
        return render_template("edit.html", record=record)
    query(
        "UPDATE records SET name = ?, artist = ?, description = ?, price = ? WHERE id = ?",
        (*read_form(), record_id),
    )
    return redirect("/")


@app.post("/records/<int:record_id>/delete")
def delete_record(record_id):
    query("DELETE FROM records WHERE id = ?", (record_id,))
    return redirect("/")


@app.get("/records/<int:record_id>/cover.svg")
def cover(record_id):
    get_record(record_id)
    svg = render_template("cover.svg", hue=record_id * 67 % 360)
    return app.response_class(svg, mimetype="image/svg+xml")


# Public API: only our own records, never the partner's trips

def to_public(record):
    details = [record["artist"], record["description"], f"{record['price']:.2f} PLN"]
    return {
        "id": str(record["id"]),
        "name": record["name"],
        "description": ". ".join(part for part in details if part),
        "image_url": url_for("cover", record_id=record["id"], _external=True),
        "url": url_for("index", _external=True, _anchor=f"record-{record['id']}"),
    }


@app.get("/api/public/records")
def api_records():
    return jsonify([to_public(row) for row in query("SELECT * FROM records ORDER BY id")])


@app.get("/api/public/records/<int:record_id>")
def api_record(record_id):
    return jsonify(to_public(get_record(record_id)))


# Partner integration

def safe_link(value):
    # Block "javascript:" and other unsafe links
    if isinstance(value, str) and value.lower().startswith(("http://", "https://")):
        return value
    return None


def fetch_partner_trips():
    response = requests.get(PARTNER_API_URL, timeout=PARTNER_TIMEOUT)
    response.raise_for_status()
    data = response.json()
    if not isinstance(data, list):
        raise ValueError("A JSON array is expected")
    return [
        {
            "name": str(item["name"]),
            "description": item.get("description"),
            "image_url": safe_link(item.get("image_url")),
            "url": safe_link(item.get("url")),
        }
        for item in data[:100]
        if isinstance(item, dict) and item.get("id") is not None and item.get("name")
    ]


@app.get("/partner-trips")
def partner_trips():
    try:
        trips = fetch_partner_trips()
    except (requests.RequestException, ValueError) as error:
        app.logger.warning("Partner API is unavailable: %s", error)
        trips = None
    return render_template("trips.html", trips=trips)


@app.errorhandler(404)
def not_found(error):
    if request.path.startswith("/api/"):
        return jsonify(detail="Not found"), 404
    return error


init_db()

if __name__ == "__main__":
    app.run(port=5001)
