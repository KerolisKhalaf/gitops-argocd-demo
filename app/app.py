import os

from flask import Flask

app = Flask(__name__)


@app.get("/")
def home():
    return os.environ.get("APP_GREETING", "Hello v1") + "\n", 200, {
        "Content-Type": "text/plain; charset=utf-8"
    }


@app.get("/healthz")
def healthz():
    return "ok\n", 200, {"Content-Type": "text/plain; charset=utf-8"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
