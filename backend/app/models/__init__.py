"""Import mapped models here so Alembic discovers them."""

from app.models.vehicle_category import VehicleCategory

__all__ = ["VehicleCategory"]
