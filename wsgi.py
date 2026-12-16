"""WSGI and local development entrypoint for CloudChat."""

from app import create_app
from app.extensions import socketio

app = create_app()

if __name__ == "__main__":
    socketio.run(
        app,
        host=app.config["APP_HOST"],
        port=app.config["APP_PORT"],
        allow_unsafe_werkzeug=True,
    )
