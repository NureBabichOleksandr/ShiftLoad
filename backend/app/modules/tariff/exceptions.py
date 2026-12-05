from app.core.exceptions import BadRequestException, ConflictException, NotFoundException


class TariffNotFoundError(NotFoundException):
    default_detail = "Tariff zone not found"


class TariffOverlapError(ConflictException):
    default_detail = "Tariff zone overlaps an existing zone of this site"


class EmptyTariffZoneError(BadRequestException):
    default_detail = "end_time must differ from start_time"
