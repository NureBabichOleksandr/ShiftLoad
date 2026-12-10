from app.core.exceptions import (
    BadRequestException,
    ConflictException,
    ForbiddenException,
    NotFoundException,
    UnauthorizedException,
)


class EmailAlreadyRegisteredError(ConflictException):
    default_detail = "Email is already registered"


class InvalidCredentialsError(UnauthorizedException):
    default_detail = "Invalid email or password"


class InvalidTokenError(UnauthorizedException):
    default_detail = "Invalid or expired token"


class SoleSiteOwnerError(ConflictException):
    default_detail = "Transfer ownership of your shared sites before deleting the account"


class WrongCurrentPasswordError(BadRequestException):
    default_detail = "Current password is incorrect"


class UserBlockedError(ForbiddenException):
    default_detail = "Account is blocked"


class AdminRequiredError(ForbiddenException):
    default_detail = "Administrator role is required"


class UserNotFoundError(NotFoundException):
    default_detail = "User not found"


class SelfModificationError(BadRequestException):
    default_detail = "Administrators cannot block or demote themselves"
