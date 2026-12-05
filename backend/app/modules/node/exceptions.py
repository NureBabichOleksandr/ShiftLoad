from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    NotFoundException,
    UnauthorizedException,
)


class NodeNotFoundError(NotFoundException):
    default_detail = "Node not found"


class SerialNumberTakenError(ConflictException):
    default_detail = "A node with this serial number is already registered"


class InvalidDeviceKeyError(UnauthorizedException):
    default_detail = "Invalid or revoked device key"


class StatusNotSettableError(BadRequestException):
    default_detail = (
        "Only 'registered' or 'decommissioned' can be set; online/offline are set by the system"
    )
