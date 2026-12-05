from app.core.exceptions import BadRequestException, ConflictException, NotFoundException


class DeviceNotFoundError(NotFoundException):
    default_detail = "Device not found"


class ChannelTakenError(ConflictException):
    default_detail = "This node channel is already assigned to another device"


class NodeNotOnSiteError(BadRequestException):
    default_detail = "The node is not bound to this site"


class InvalidDeviceConfigError(BadRequestException):
    default_detail = "Invalid device configuration"
