from app.core.exceptions import ConflictException, ForbiddenException, NotFoundException


class SiteNotFoundError(NotFoundException):
    # the same for a missing site and for someone else's: the site's existence is not disclosed
    default_detail = "Site not found"


class OwnerRequiredError(ForbiddenException):
    default_detail = "Only a site owner can do this"


class MemberNotFoundError(NotFoundException):
    default_detail = "Member not found"


class AlreadyMemberError(ConflictException):
    default_detail = "User is already a member of this site"


class LastOwnerError(ConflictException):
    default_detail = "A site must keep at least one owner"
