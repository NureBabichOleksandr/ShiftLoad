from enum import StrEnum


class Strategy(StrEnum):
    SELF_CONSUMPTION = "self_consumption"
    TARIFF = "tariff"


class MemberRole(StrEnum):
    OWNER = "owner"
    TECHNICIAN = "technician"
