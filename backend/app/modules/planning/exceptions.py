from app.core.exceptions import BadRequestException, ConflictException, NotFoundException


class PlanNotFoundError(NotFoundException):
    default_detail = "Plan not found"


class PlanExistsError(ConflictException):
    default_detail = "This forecast already has a plan with this strategy"


class PlanNotProposedError(ConflictException):
    default_detail = "Only a proposed plan can be accepted or rejected"


class BaselineNotAcceptableError(BadRequestException):
    default_detail = "The baseline plan is for comparison only and cannot be accepted"


class InvalidSlotsError(BadRequestException):
    default_detail = "Invalid plan slots"
