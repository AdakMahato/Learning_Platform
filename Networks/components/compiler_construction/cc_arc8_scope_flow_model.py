"""Arc 8 environment model: an IMMUTABLE, persistent environment (Part 12).

Every operation returns a NEW `Env`; nothing is ever mutated, so
`env_before_declaration` and `env_after_declaration` coexist as distinct
values and the learner can inspect the difference.

    Env
    |-- scope_id      identity of the scope this frame belongs to
    |-- symbols       this scope's symbols, in DECLARATION ORDER
    `-- parent        the enclosing Env (or None for the global frame)

`FlowSymbol` is Arc 8's OWN symbol record (deterministic id derived from the
declaration node), deliberately not Arc 7's `Symbol`: the attribute engine
derives it from rules, and the cross-check later compares it with Arc 7.

Duplicate policy (matches Arc 7's frozen contract): the FIRST declaration of a
name in a scope stays canonical; a later same-scope declaration produces a
symbol with status DUPLICATE that is NOT added to the environment.
Shadowing is recorded on the symbol (`shadows`) when a NESTED scope re-declares
a name already visible from an enclosing frame.
"""

from __future__ import annotations

from dataclasses import dataclass

CANONICAL = "CANONICAL"
DUPLICATE = "DUPLICATE"


@dataclass(frozen=True)
class FlowSymbol:
    flow_symbol_id: str
    name: str
    type: str
    scope_id: str
    declaration_node_id: str
    status: str = CANONICAL
    shadows: str | None = None          # flow_symbol_id of the outer symbol this one hides
    duplicate_of: str | None = None

    def label(self) -> str:
        return f"{self.flow_symbol_id}: {self.name} : {self.type}" + (" [DUPLICATE]" if self.status == DUPLICATE else "")


@dataclass(frozen=True)
class UnknownReference:
    """The value of `symbol` for a name that lookup could not resolve. Never a type."""
    name: str

    def label(self) -> str:
        return f"UNKNOWN_REFERENCE({self.name})"


@dataclass(frozen=True)
class Env:
    scope_id: str
    symbols: tuple[FlowSymbol, ...] = ()
    parent: "Env | None" = None

    @property
    def depth(self) -> int:
        return 0 if self.parent is None else self.parent.depth + 1


GLOBAL_SCOPE_ID = "FS:global"
EMPTY_ENV = Env(GLOBAL_SCOPE_ID)


def enter_scope(env: Env, node_id: str) -> Env:
    """A new, empty frame whose parent is `env` (block entry)."""
    return Env(f"FS:{node_id}", (), env)


def _find_in_frame(frame: Env, name: str) -> FlowSymbol | None:
    return next((s for s in frame.symbols if s.name == name), None)


def lookup(env: Env, name: str):
    """Nearest visible CANONICAL symbol, innermost frame outward; else UnknownReference."""
    frame: Env | None = env
    while frame is not None:
        found = _find_in_frame(frame, name)
        if found is not None:
            return found
        frame = frame.parent
    return UnknownReference(name)


def make_symbol(env: Env, name: str, type_: str, declaration_node_id: str) -> FlowSymbol:
    """The symbol a declaration creates, judged against the environment it is
    declared in (`env_in` - the declaration itself is NOT yet visible)."""
    sid = f"FSY:{declaration_node_id}"
    existing = _find_in_frame(env, name)
    if existing is not None:
        return FlowSymbol(sid, name, type_, env.scope_id, declaration_node_id, DUPLICATE, None, existing.flow_symbol_id)
    outer = lookup(env.parent, name) if env.parent is not None else None
    shadows = outer.flow_symbol_id if isinstance(outer, FlowSymbol) else None
    return FlowSymbol(sid, name, type_, env.scope_id, declaration_node_id, CANONICAL, shadows, None)


def declare(env: Env, symbol) -> Env:
    """Extend the current frame with `symbol` (canonical only). Returns a NEW Env."""
    if not isinstance(symbol, FlowSymbol) or symbol.status != CANONICAL:
        return env
    return Env(env.scope_id, env.symbols + (symbol,), env.parent)


def scope_of(env: Env) -> str:
    return env.scope_id


def frames(env: Env) -> list[Env]:
    """Innermost-first list of frames."""
    out, cur = [], env
    while cur is not None:
        out.append(cur)
        cur = cur.parent
    return out


def env_lines(env: Env) -> list[str]:
    """Text form: innermost frame first, e.g. `FS:N3 {bonus:int, ready:bool}`."""
    return [f"{f.scope_id} {{{', '.join(f'{s.name}:{s.type}' for s in f.symbols)}}}" for f in frames(env)]


def env_summary(env: Env) -> str:
    return " -> ".join(env_lines(env))


def visible(env: Env) -> list[FlowSymbol]:
    """Symbols a lookup can currently find (one per name, innermost wins)."""
    seen: dict[str, FlowSymbol] = {}
    for f in frames(env):
        for s in f.symbols:
            seen.setdefault(s.name, s)
    return list(seen.values())


def env_to_compact(env: Env) -> list:
    """JSON-safe compact form (for summaries; never persisted as truth)."""
    return [[f.scope_id, [[s.name, s.type, s.flow_symbol_id] for s in f.symbols]] for f in frames(env)]
