import os, sqlite3, requests
from flask import Flask, request, jsonify

app = Flask(__name__)
DB_PATH = os.getenv("DB_PATH", "bank_deposits.db")
INTEREST_URL = os.getenv("INTEREST_SERVICE_URL", "http://localhost:8001/api/v1/calculate-interest")

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with get_db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS clients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            phone TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS tariff_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            annual_rate REAL NOT NULL,
            months INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS deposits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id INTEGER NOT NULL,
            tariff_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            calculated_profit REAL DEFAULT 0,
            FOREIGN KEY(client_id) REFERENCES clients(id),
            FOREIGN KEY(tariff_id) REFERENCES tariff_plans(id)
        );
        """)
        if conn.execute("SELECT COUNT(*) FROM tariff_plans").fetchone()[0] == 0:
            conn.execute("INSERT INTO tariff_plans (title, annual_rate, months) VALUES ('Standart 12', 22.0, 12)")

@app.route("/", methods=["GET"])
def index():
    return jsonify({"message": "Bank Deposit Monolith API", "status": "running"})

@app.route("/clients", methods=["GET", "POST"])
def clients():
    with get_db() as conn:
        if request.method == "POST":
            d = request.get_json() or {}
            if not d.get("full_name") or not d.get("phone"):
                return jsonify({"error": "Name and phone required"}), 400
            cur = conn.execute("INSERT INTO clients (full_name, phone) VALUES (?, ?)", (d["full_name"], d["phone"]))
            return jsonify({"id": cur.lastrowid, "full_name": d["full_name"]}), 201
        q = request.args.get("q", "")
        rows = conn.execute("SELECT * FROM clients WHERE full_name LIKE ?", (f"%{q}%",)).fetchall()
        return jsonify([dict(r) for r in rows])

@app.route("/deposits", methods=["GET", "POST"])
def deposits():
    with get_db() as conn:
        if request.method == "POST":
            d = request.get_json() or {}
            tariff = conn.execute("SELECT * FROM tariff_plans WHERE id=?", (d.get("tariff_id", 1),)).fetchone()
            if not tariff or float(d.get("amount", 0)) <= 0:
                return jsonify({"error": "Invalid tariff or amount"}), 400
            try:
                resp = requests.post(INTEREST_URL, json={
                    "amount": d["amount"],
                    "annual_rate": tariff["annual_rate"],
                    "months": tariff["months"]
                }, timeout=3).json()
                profit = resp.get("profit", 0)
            except Exception:
                profit = round(float(d["amount"]) * (tariff["annual_rate"] / 100.0) * (tariff["months"] / 12.0), 2)
            cur = conn.execute(
                "INSERT INTO deposits (client_id, tariff_id, amount, calculated_profit) VALUES (?, ?, ?, ?)",
                (d["client_id"], tariff["id"], d["amount"], profit)
            )
            return jsonify({"id": cur.lastrowid, "calculated_profit": profit}), 201
        rows = conn.execute("""
            SELECT deposits.id, clients.full_name, tariff_plans.title, deposits.amount, deposits.calculated_profit
            FROM deposits
            JOIN clients ON deposits.client_id = clients.id
            JOIN tariff_plans ON deposits.tariff_id = tariff_plans.id
        """).fetchall()
        return jsonify([dict(r) for r in rows])

@app.route("/deposits/<int:dep_id>", methods=["PUT", "DELETE"])
def deposit_detail(dep_id):
    with get_db() as conn:
        if request.method == "PUT":
            d = request.get_json() or {}
            conn.execute("UPDATE deposits SET amount=? WHERE id=?", (d.get("amount"), dep_id))
            return jsonify({"updated": dep_id})
        conn.execute("DELETE FROM deposits WHERE id=?", (dep_id,))
        return jsonify({"deleted": dep_id})

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
