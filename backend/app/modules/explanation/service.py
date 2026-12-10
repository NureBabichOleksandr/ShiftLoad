import uuid
from collections.abc import Sequence
from zoneinfo import ZoneInfo

from app.clients.claude.client import ClaudeClient, LLMUnavailableError
from app.core.exceptions import NotFoundException
from app.modules.explanation.models import Explanation
from app.modules.explanation.repository import ExplanationRepository
from app.modules.explanation.schemas import ExplanationCreate
from app.modules.planning.enums import PlanStrategy, SlotState
from app.modules.planning.models import Plan
from app.modules.planning.service import PlanningService

SYSTEM_PROMPT = (
    "You explain an energy load plan to the owner of a small home or business microgrid. "
    "The plan was already decided by a deterministic rule controller. You only retell it: "
    "never suggest changes to the schedule, never promise savings beyond the given figures, "
    "and use only the numbers from the data. Write 3-5 short sentences in plain language "
    "in the requested language: the goal of the strategy, which devices run when and why, "
    "and the main figures (grid import, self-consumed solar energy, cost)."
)

REASON_MEANING = {
    "window_required": "the device is allowed to run only inside its time window",
    "priority": "critical device (priority 1) that always runs inside its window",
    "surplus": "solar surplus is available",
    "cheap_tariff": "the price is not above the daily average",
}

STRATEGY_GOAL = {
    PlanStrategy.BASELINE: "No planning: every device runs whenever its time window allows.",
    PlanStrategy.SELF_CONSUMPTION: (
        "Deferrable devices run only while solar surplus is available; "
        "critical devices (priority 1) always run inside their window."
    ),
    PlanStrategy.TARIFF: (
        "Deferrable devices run in the hours where the price is not above the daily "
        "average; critical devices (priority 1) always run inside their window."
    ),
}


class ExplanationService:
    """Plan explanations. A leaf of the DAG: planning does not depend on it.

    The LLM only retells a plan that the rule controller has already produced. The request
    carries figures and anonymous device labels: no names, emails or ids.
    """

    def __init__(
        self,
        explanation_repo: ExplanationRepository,
        planning_service: PlanningService,
        claude: ClaudeClient,
    ) -> None:
        self.explanation_repo = explanation_repo
        self.planning_service = planning_service
        self.claude = claude

    async def create(self, user_id: uuid.UUID, data: ExplanationCreate) -> Explanation:
        await self.planning_service.get_with_site(user_id, data.plan_id, owner=True)
        return await self.explanation_repo.create(**data.model_dump())

    async def generate(
        self, user_id: uuid.UUID, plan_id: uuid.UUID, language: str = "uk"
    ) -> Explanation:
        plan, site = await self.planning_service.get_with_site(user_id, plan_id, owner=True)
        try:
            text = await self.claude.chat_completion(
                SYSTEM_PROMPT, self._facts(plan, site.timezone, language)
            )
        except LLMUnavailableError:
            # no key or the API failed: the plan stays explained, by a template
            return await self.explanation_repo.create(
                plan_id=plan_id, text=self._template(plan, site.name), language="en"
            )
        return await self.explanation_repo.create(plan_id=plan_id, text=text, language=language)

    @staticmethod
    def _facts(plan: Plan, timezone: str, language: str) -> str:
        """Anonymous summary of the plan: figures and per-device ON hours with reasons."""
        tz = ZoneInfo(timezone)
        devices: dict[uuid.UUID, str] = {}
        lines: list[str] = []
        for slot in plan.slots:
            label = devices.setdefault(slot.device_id, f"Device {len(devices) + 1}")
            start = slot.start_at.astimezone(tz).strftime("%H:%M")
            end = slot.end_at.astimezone(tz).strftime("%H:%M")
            meaning = REASON_MEANING.get(slot.reason.value, slot.reason.value)
            lines.append(f"- {label}: {slot.state.value.upper()} {start}-{end} ({meaning})")
        header = [
            f"Language of the answer: {language}",
            f"Strategy: {plan.strategy.value}. {STRATEGY_GOAL[plan.strategy]}",
            f"Grid import: {plan.grid_import_wh} Wh",
            f"Self-consumed solar energy: {plan.self_consumption_wh} Wh",
            f"Cost: {plan.cost}",
            "Slots (site local time):",
        ]
        return "\n".join([*header, *lines])

    @staticmethod
    def _template(plan: Plan, site_name: str) -> str:
        on_slots = sum(1 for s in plan.slots if s.state == SlotState.ON)
        return (
            f"Plan '{plan.strategy}' for site '{site_name}'. {STRATEGY_GOAL[plan.strategy]} "
            f"The plan has {len(plan.slots)} slots, {on_slots} of them switch a device on. "
            f"Expected grid import: {plan.grid_import_wh} Wh, self-consumed solar energy: "
            f"{plan.self_consumption_wh} Wh, cost: {plan.cost}."
        )

    async def list_for_plan(self, user_id: uuid.UUID, plan_id: uuid.UUID) -> Sequence[Explanation]:
        await self.planning_service.get_with_site(user_id, plan_id)
        return await self.explanation_repo.list_for_plan(plan_id)

    async def get(
        self, user_id: uuid.UUID, explanation_id: uuid.UUID, *, owner: bool = False
    ) -> Explanation:
        explanation = await self.explanation_repo.get_by_id(explanation_id)
        if explanation is None:
            raise NotFoundException("Explanation not found")
        await self.planning_service.get_with_site(user_id, explanation.plan_id, owner=owner)
        return explanation

    async def delete(self, user_id: uuid.UUID, explanation_id: uuid.UUID) -> None:
        explanation = await self.get(user_id, explanation_id, owner=True)
        await self.explanation_repo.delete(explanation)
