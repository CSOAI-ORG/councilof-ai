"""Effect-aware entry points layered on the original pinned SDK dispatch gates."""
from dataclasses import replace

import rfc8785

from .core import AuthorityDenied, strict_arguments
from .effect import invocation
from .openai_adapter import with_host_authority
from .strands_adapter import StrandsAuthorityMiddleware


def with_effect_authority(tool, *, gate, version):
    """Only enter the invocation context inside the host-approved callback."""
    name = tool.name
    invoke = tool.on_invoke_tool
    schema = rfc8785.dumps(tool.params_json_schema)

    async def bound(context, canonical):
        if (tool.name != name or tool.on_invoke_tool is not invoke
                or rfc8785.dumps(tool.params_json_schema) != schema):
            raise AuthorityDenied("tool changed before effect handler")
        scope = gate.scope(name, version, context.tool_call_id, strict_arguments(canonical))
        with invocation(gate, scope):
            return await invoke(context, canonical)

    return with_host_authority(replace(tool, on_invoke_tool=bound), gate=gate, version=version)


class StrandsEffectMiddleware(StrandsAuthorityMiddleware):
    """Carry the approved snapshot into the tool without leaking it to consumers."""

    async def __call__(self, context, next_fn):
        async def bound(approved):
            call = approved.tool_use
            _, version = self.tools[call["name"]]
            scope = self.gate.scope(call["name"], version, call["toolUseId"], call["input"])
            with invocation(self.gate, scope):
                events = aiter(next_fn(approved))
            try:
                while True:
                    with invocation(self.gate, scope):
                        try:
                            event = await anext(events)
                        except StopAsyncIteration:
                            break
                    yield event
            finally:
                if hasattr(events, "aclose"):
                    await events.aclose()

        async for event in super().__call__(context, bound):
            yield event
