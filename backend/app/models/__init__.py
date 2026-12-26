"""Import every mapped class before configuring relationships or Alembic."""

from app.models.ai_recommendations import AIRecommendation
from app.models.assignments import Assignment
from app.models.audit_logs import AuditLog
from app.models.booking_events import BookingEvent
from app.models.bookings import Booking
from app.models.carriers import Carrier
from app.models.companies import Company
from app.models.company_members import CompanyMember
from app.models.driver_documents import DriverDocument
from app.models.drivers import Driver
from app.models.expenses import Expense
from app.models.idempotency_keys import IdempotencyKey
from app.models.internal_jobs import InternalJob
from app.models.load_images import LoadImage
from app.models.loads import Load
from app.models.locations import Location
from app.models.notifications import Notification
from app.models.offers import Offer
from app.models.outbox_events import OutboxEvent
from app.models.personal_services import PersonalService
from app.models.personal_vehicle_documents import PersonalVehicleDocument
from app.models.personal_vehicles import PersonalVehicle
from app.models.planning_runs import PlanningRun
from app.models.resource_blocks import ResourceBlock
from app.models.review_cases import ReviewCase
from app.models.reviews import Review
from app.models.sessions import UserSession
from app.models.trip_events import TripEvent
from app.models.trips import Trip
from app.models.user_roles import UserRole
from app.models.users import User
from app.models.vehicle_category import VehicleCategory
from app.models.vehicle_documents import VehicleDocument
from app.models.vehicles import Vehicle

__all__ = [
    "AIRecommendation",
    "Assignment",
    "AuditLog",
    "Booking",
    "BookingEvent",
    "Carrier",
    "Company",
    "CompanyMember",
    "Driver",
    "DriverDocument",
    "Expense",
    "IdempotencyKey",
    "InternalJob",
    "Load",
    "LoadImage",
    "Location",
    "Notification",
    "Offer",
    "OutboxEvent",
    "PersonalService",
    "PersonalVehicle",
    "PersonalVehicleDocument",
    "PlanningRun",
    "ResourceBlock",
    "Review",
    "ReviewCase",
    "Trip",
    "TripEvent",
    "User",
    "UserRole",
    "UserSession",
    "Vehicle",
    "VehicleCategory",
    "VehicleDocument",
]
