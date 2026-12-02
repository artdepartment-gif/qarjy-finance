"""Entry point: python run.py  →  http://127.0.0.1:5000"""
import os

from qarjy import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    print(f"\n  Qarjy запущен →  http://127.0.0.1:{port}\n")
    app.run(host="127.0.0.1", port=port, debug=debug)
