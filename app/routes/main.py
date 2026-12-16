"""Main web routes serving the CloudChat UI and room list."""

from __future__ import annotations

from flask import Blueprint, current_app, jsonify, render_template

main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def index() -> str:
    """Serve the CloudChat single-page real-time interface."""
    redis_manager = current_app.extensions["redis_manager"]
    default_rooms = current_app.config["DEFAULT_ROOMS"]
    rooms = redis_manager.list_rooms(fallback_rooms=default_rooms)
    return render_template(
        "index.html",
        rooms=rooms,
        max_message_length=current_app.config["MAX_MESSAGE_LENGTH"],
    )


@main_bp.get("/api/rooms")
def get_rooms():
    """Return the current list of known chat rooms."""
    redis_manager = current_app.extensions["redis_manager"]
    default_rooms = current_app.config["DEFAULT_ROOMS"]
    rooms = redis_manager.list_rooms(fallback_rooms=default_rooms)
    return jsonify({"rooms": rooms}), 200
