"""HTTP route blueprints for CloudChat."""

from app.routes.health import health_bp
from app.routes.main import main_bp

__all__ = ["health_bp", "main_bp"]
