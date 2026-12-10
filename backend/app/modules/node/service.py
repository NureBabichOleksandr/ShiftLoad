import logging
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

from app.core.schemas import PageParams
from app.core.security import generate_node_key, hash_node_key
from app.modules.audit.enums import AuditAction
from app.modules.audit.service import AuditService
from app.modules.device.repository import DeviceRepository
from app.modules.node.enums import NodeStatus
from app.modules.node.exceptions import (
    InvalidDeviceKeyError,
    NodeNotFoundError,
    SerialNumberTakenError,
    StatusNotSettableError,
)
from app.modules.node.models import Node
from app.modules.node.repository import NodeRepository
from app.modules.node.schemas import NodeCreate, NodeUpdate
from app.modules.site.service import SiteService

logger = logging.getLogger("shiftload.node")

USER_SETTABLE_STATUSES = frozenset({NodeStatus.REGISTERED, NodeStatus.DECOMMISSIONED})


class NodeService:
    """Registry of IoT nodes and their keys (AD-5).

    A bound node is available to members of its site; an unbound one to any
    authenticated user (a technician binds it after installation).
    """

    def __init__(
        self,
        node_repo: NodeRepository,
        device_repo: DeviceRepository,
        site_service: SiteService,
        audit_service: AuditService,
    ) -> None:
        self.audit_service = audit_service
        self.node_repo = node_repo
        self.device_repo = device_repo
        self.site_service = site_service

    async def register(self, user_id: uuid.UUID, data: NodeCreate) -> tuple[Node, str]:
        if data.site_id is not None:
            await self.site_service.require_access(user_id, data.site_id)
        if await self.node_repo.get_by_serial(data.serial_number) is not None:
            raise SerialNumberTakenError()
        api_key = await generate_node_key()
        node = await self.node_repo.create(
            **data.model_dump(), api_key_hash=await hash_node_key(api_key)
        )
        logger.info("node registered", extra={"node_id": str(node.node_id)})
        return node, api_key

    async def get(self, user_id: uuid.UUID, node_id: uuid.UUID, *, owner: bool = False) -> Node:
        node = await self.node_repo.get_by_id(node_id)
        if node is None:
            raise NodeNotFoundError()
        if node.site_id is not None:
            await self.site_service.require_access(user_id, node.site_id, owner=owner)
        return node

    async def list_for_site(
        self, user_id: uuid.UUID, site_id: uuid.UUID, params: PageParams
    ) -> tuple[Sequence[Node], int]:
        await self.site_service.require_access(user_id, site_id)
        return await self.node_repo.list_for_site(site_id, offset=params.offset, limit=params.limit)

    async def update(self, user_id: uuid.UUID, node_id: uuid.UUID, data: NodeUpdate) -> Node:
        node = await self.get(user_id, node_id)
        changes = data.model_dump(exclude_unset=True, exclude={"site_id"}, exclude_none=True)
        if "status" in changes and changes["status"] not in USER_SETTABLE_STATUSES:
            raise StatusNotSettableError()
        if "site_id" in data.model_fields_set and data.site_id != node.site_id:
            if data.site_id is not None:
                await self.site_service.require_access(user_id, data.site_id)
            # devices stay on the old site, so they lose their channel
            await self.device_repo.release_node(node.node_id)
            node = await self.node_repo.update(node, exclude_none=False, site_id=data.site_id)
        return await self.node_repo.update(node, **changes)

    async def rotate_key(self, user_id: uuid.UUID, node_id: uuid.UUID) -> tuple[Node, str]:
        """A new key; the old one stops working immediately."""
        node = await self.get(user_id, node_id)
        api_key = await generate_node_key()
        node = await self.node_repo.update(node, api_key_hash=await hash_node_key(api_key))
        await self.audit_service.record(
            AuditAction.NODE_KEY_ROTATED,
            actor_user_id=user_id,
            entity_type="node",
            entity_id=node.node_id,
        )
        return node, api_key

    async def list_all(
        self, *, status: NodeStatus | None, params: PageParams
    ) -> tuple[Sequence[Node], int]:
        return await self.node_repo.list_all(
            status=status, offset=params.offset, limit=params.limit
        )

    async def revoke(self, admin_id: uuid.UUID, node_id: uuid.UUID) -> Node:
        """Administrator decommissions a node: its key stops working at once."""
        node = await self.node_repo.get_by_id(node_id)
        if node is None:
            raise NodeNotFoundError()
        node = await self.node_repo.update(node, status=NodeStatus.DECOMMISSIONED)
        await self.audit_service.record(
            AuditAction.NODE_KEY_REVOKED,
            actor_user_id=admin_id,
            entity_type="node",
            entity_id=node.node_id,
        )
        return node

    async def delete(self, user_id: uuid.UUID, node_id: uuid.UUID) -> None:
        node = await self.get(user_id, node_id, owner=True)
        # ON DELETE SET NULL would clear only node_id and violate CHECK ck_devices_channel;
        # the node telemetry is deleted (ON DELETE CASCADE)
        await self.device_repo.release_node(node.node_id)
        await self.node_repo.delete(node)

    async def authenticate(self, api_key: str) -> Node:
        """Node by the X-Device-Key; every request updates last_seen_at (AD-6)."""
        node = await self.node_repo.get_by_key_hash(await hash_node_key(api_key))
        if node is None or node.status == NodeStatus.DECOMMISSIONED:
            raise InvalidDeviceKeyError()
        return await self.node_repo.update(
            node, last_seen_at=datetime.now(UTC), status=NodeStatus.ONLINE
        )
