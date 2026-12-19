"""Registry of the ORM models of all modules.

Without importing a model, Alembic autogenerate does not see its table and a ForeignKey
to a table of another module cannot be resolved. A new module is added here.
"""

from app.modules.audit.models import AuditLog
from app.modules.device.models import Device
from app.modules.explanation.models import Explanation
from app.modules.forecasting.models import Forecast, ForecastHour
from app.modules.node.models import Node
from app.modules.node_event.models import NodeEvent
from app.modules.notification.models import Notification
from app.modules.planning.models import Plan, PlanSlot
from app.modules.site.models import Site, UserSite
from app.modules.storage.models import Storage
from app.modules.tariff.models import Tariff
from app.modules.telemetry.models import ChannelMeasurement, Measurement
from app.modules.user.models import User

__all__ = [
    "AuditLog",
    "ChannelMeasurement",
    "Device",
    "Explanation",
    "Forecast",
    "ForecastHour",
    "Measurement",
    "Node",
    "NodeEvent",
    "Notification",
    "Plan",
    "PlanSlot",
    "Site",
    "Storage",
    "Tariff",
    "User",
    "UserSite",
]
