"""Bindings: the only place that knows a world's own tool names and field names."""

from pathlib import Path
from typing import Any, Literal

import yaml

from .registry import Record
from .run import Event, Run
from .simhours import NEEDS, SimHours
from .world import NotYet

Operation = Literal["list_prospects", "send_mail", "book_call", "set_stage", "ask_approval", "order_pilot"]


class ToolCall(Record):
    tool: str
    args: dict[str, str]  # the world's argument name -> our field name


class Binding(Record):
    id: str
    tools: dict[Operation, ToolCall]
    answers: dict[str, str]
    events: dict[str, dict[str, str]]
    approved_word: str
    direct_orders: bool = False
    hands_off_what_we_lack: bool = False
    slots: None = None  # this world does not list its free call times

    async def list_prospects(self, run: Run) -> list[tuple[str, dict]]:
        answer = await run.world.read(self.tools["list_prospects"].tool, {})
        entries = _dig(answer, self.answers["prospects"]) or []
        return [(str(entry[self.answers["prospect_id"]]), entry) for entry in entries]

    async def write(self, run: Run, key: str, operation: Operation, **fields: Any) -> Any:
        """Change the world, through the outbox."""
        call = self.tools[operation]
        return await run.outbox.send(key, call.tool, {theirs: fields[ours] for theirs, ours in call.args.items()})

    def read_event(self, event: Event) -> dict[str, Any]:
        return {ours: _dig(event.payload, theirs) for ours, theirs in self.events.get(event.kind, {}).items()}


    # What another market may also offer. A world described by a file has none of it.

    async def read_business(self, base):
        return None

    async def ask_next(self, prospects_only: bool = False) -> tuple[str | None, str] | None:
        """Ask one person one thing we do not know yet. None when there is nothing left to ask."""
        return None

    async def look_at_the_calendar(self) -> None: ...

    async def before_mail(self, event: Event) -> None: ...

    async def changed(self, event: Event, registry):
        return None

    async def after_change(self, event: Event, registry) -> str:
        return ""

    async def decision(self, approval_id: str) -> dict | None:
        return None


class NoBinding(NotYet):
    """This world's tools are new to us, so nothing can be sent."""


def _dig(data: Any, path: str) -> Any:
    for step in path.split("."):
        data = data.get(step) if isinstance(data, dict) else None
    return data


async def choose_binding(run: Run, folder: Path) -> Binding | SimHours:
    offered = set(await run.world.tools())
    if NEEDS <= offered:
        return SimHours(run)
    for path in sorted(folder.glob("*.yaml")):
        binding = Binding.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        if {call.tool for call in binding.tools.values()} <= offered:
            return binding
    raise NoBinding(f"no file in {folder.name}/ fits the tools of this world: {', '.join(sorted(offered))}")
