from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "service": "interest-service"})

@app.route("/api/v1/calculate-interest", methods=["POST"])
def calculate_interest():
    data = request.get_json() or {}
    amount = float(data.get("amount", 0))
    rate = float(data.get("annual_rate", 0))
    months = int(data.get("months", 0))
    if amount <= 0 or rate < 0 or months <= 0:
        return jsonify({"error": "Invalid input"}), 400
    profit = round(amount * (rate / 100.0) * (months / 12.0), 2)
    return jsonify({
        "amount": amount,
        "annual_rate": rate,
        "months": months,
        "profit": profit,
        "total": round(amount + profit, 2)
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8001)
