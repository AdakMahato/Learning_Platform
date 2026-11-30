"""Arc 10 runtime-storage domain model (pure data; no Streamlit, no global state).

The chain Arc 10 teaches, as four DIFFERENT things:

    semantic symbol  ->  storage object  ->  runtime location  ->  current value
    (identity)           (ownership)         (where)               (what)

and, separately, SCOPE (where a name can be used) is not LIFETIME (when its storage is active).

ForgeLang V1 uses ONE program frame F0 (stack-like) holding source-variable slots and abstract temporary storage. Locations are LOGICAL
(`F0.slot2`, `F0.temp7`): never physical addresses, never byte offsets. HEAP and STATIC exist only as conceptual regions for transfer examples.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

# ---- regions, kinds, owners, lifecycle ---------------------------------------------------------------------------------------------
STACK, HEAP, STATIC = "STACK", "HEAP", "STATIC"
REGIONS = (STACK, HEAP, STATIC)
V1_REGIONS = (STACK,)                      # ForgeLang V1 storage lives in the program frame only
SLOT, TEMP = "slot", "temp"                # kinds of location: a source-variable slot, an abstract temporary cell
KINDS = (SLOT, TEMP)
SYMBOL, TEMPORARY = "SYMBOL", "TEMPORARY"
OWNER_KINDS = (SYMBOL, TEMPORARY)
ROOT_FRAME = "F0"

UNALLOCATED, ALLOCATED_UNINITIALIZED, ACTIVE, INACTIVE = "UNALLOCATED", "ALLOCATED_UNINITIALIZED", "ACTIVE", "INACTIVE"
STATES = (UNALLOCATED, ALLOCATED_UNINITIALIZED, ACTIVE, INACTIVE)

ENTER_SCOPE, ALLOCATE, ACTIVATE, EXIT_SCOPE, DEACTIVATE = "ENTER_SCOPE", "ALLOCATE", "ACTIVATE", "EXIT_SCOPE", "DEACTIVATE"
READ_EVENT, WRITE_EVENT = "READ", "WRITE"
EVENT_KINDS = (ENTER_SCOPE, ALLOCATE, ACTIVATE, READ_EVENT, WRITE_EVENT, EXIT_SCOPE, DEACTIVATE)

# issue codes (closed vocabulary)
STORAGE_MAPPING_ERROR = "STORAGE_MAPPING_ERROR"
SLOT_COLLISION = "SLOT_COLLISION"
UNINITIALIZED_ACCESS = "UNINITIALIZED_ACCESS"
INACTIVE_ACCESS = "INACTIVE_ACCESS"
LIFETIME_ERROR = "LIFETIME_ERROR"
SHADOWING_STORAGE_ERROR = "SHADOWING_STORAGE_ERROR"
FRAME_LAYOUT_ERROR = "FRAME_LAYOUT_ERROR"
TEMP_STORAGE_ERROR = "TEMP_STORAGE_ERROR"
SYMBOL_RESOLUTION_ERROR = "SYMBOL_RESOLUTION_ERROR"
TYPE_STORAGE_ERROR = "TYPE_STORAGE_ERROR"
REGION_ERROR = "REGION_ERROR"
FRAME_OWNERSHIP_ERROR = "FRAME_OWNERSHIP_ERROR"
STALE_STORAGE_STATE = "STALE_STORAGE_STATE"
IR_STORAGE_MISMATCH = "IR_STORAGE_MISMATCH"

# the invariant each code states (what a learner should be able to say)
INVARIANTS = {
    STORAGE_MAPPING_ERROR: "every semantic symbol that needs storage has exactly one storage object, and every storage object belongs to a known owner",
    SLOT_COLLISION: "two storage objects never share one runtime location",
    UNINITIALIZED_ACCESS: "a location is read only after its storage object has been initialized",
    INACTIVE_ACCESS: "a location is accessed only while its storage object is active",
    LIFETIME_ERROR: "a storage object's lifetime begins and ends exactly where the runtime model says (scope entry to scope exit)",
    SHADOWING_STORAGE_ERROR: "symbols that share a spelling are different semantic entities and keep different storage objects",
    FRAME_LAYOUT_ERROR: "every location is a well-formed cell of the right kind inside its frame",
    TEMP_STORAGE_ERROR: "every temporary has its own temporary cell, never a source-variable slot",
    SYMBOL_RESOLUTION_ERROR: "every symbol an instruction names resolves to a declared semantic symbol",
    TYPE_STORAGE_ERROR: "a storage object has the type of the entity that owns it",
    REGION_ERROR: "an object lives in the region its lifetime discipline belongs to (ForgeLang V1: the program frame)",
    FRAME_OWNERSHIP_ERROR: "every storage object belongs to a frame that exists",
    STALE_STORAGE_STATE: "derived storage results describe the storage map they were computed from",
    IR_STORAGE_MISMATCH: "the symbol an instruction names is the symbol the semantic analysis bound, and it is the owner of the location it resolves to",
}
ALL_CODES = tuple(INVARIANTS)


@dataclass(frozen=True, order=True)
class Location:
    """A LOGICAL runtime location: region / frame / kind / index. `F0.slot2` means cell 2 of the source-variable area of frame F0."""
    region: str
    frame: str
    kind: str
    index: int

    @property
    def text(self) -> str:
        return f"{self.frame}.{self.kind}{self.index}"

    def __str__(self) -> str:
        return self.text


def loc(frame: str, kind: str, index: int, region: str = STACK) -> Location:
    return Location(region, frame, kind, index)


def parse_location(text: str, region: str = STACK) -> Location:
    frame, _, rest = text.partition(".")
    kind = SLOT if rest.startswith(SLOT) else TEMP
    return Location(region, frame, kind, int(rest[len(kind):]))


@dataclass(frozen=True)
class StorageObject:
    """Ownership made explicit: WHO owns WHICH location. Never a bare symbol -> string slot."""
    object_id: str
    owner_kind: str
    owner_id: str            # semantic symbol id (S_4) or temporary name (t3)
    type: str                # int | bool
    location: Location
    scope_id: str | None     # lexical scope of a symbol's declaration; None for temporaries
    node_id: str | None = None
    span: tuple[int, int] | None = None
    rule: str = ""           # allocation rule that placed it (canonical policy) or "learner"

    def moved(self, location: Location) -> "StorageObject":
        return replace(self, location=location, rule="learner")

    def retyped(self, type_: str) -> "StorageObject":
        return replace(self, type=type_, rule="learner")


@dataclass(frozen=True)
class StorageMap:
    objects: tuple[StorageObject, ...]
    frames: tuple[str, ...] = (ROOT_FRAME,)
    policy: str = "canonical"

    def by_owner(self, owner_id: str) -> StorageObject | None:
        return next((o for o in self.objects if o.owner_id == owner_id), None)

    def owners(self) -> tuple[str, ...]:
        return tuple(o.owner_id for o in self.objects)

    def at(self, location: Location) -> tuple[StorageObject, ...]:
        return tuple(o for o in self.objects if o.location == location)

    def symbols(self) -> tuple[StorageObject, ...]:
        return tuple(o for o in self.objects if o.owner_kind == SYMBOL)

    def temps(self) -> tuple[StorageObject, ...]:
        return tuple(o for o in self.objects if o.owner_kind == TEMPORARY)

    def with_object(self, obj: StorageObject) -> "StorageMap":
        rest = tuple(o for o in self.objects if o.owner_id != obj.owner_id)
        return replace(self, objects=tuple(sorted(rest + (obj,), key=lambda o: _owner_key(o.owner_id))), policy="learner")

    def without(self, owner_id: str) -> "StorageMap":
        return replace(self, objects=tuple(o for o in self.objects if o.owner_id != owner_id), policy="learner")

    def replacing(self, objects: tuple[StorageObject, ...]) -> "StorageMap":
        return replace(self, objects=tuple(objects), policy="learner")

    def rows(self) -> list[dict]:
        return [{"Owner": o.owner_id, "Kind": o.owner_kind.title(), "Type": o.type, "Location": o.location.text, "Scope": o.scope_id or "-"} for o in self.objects]


def _owner_key(owner_id: str) -> tuple:
    return (0, int(owner_id[2:])) if owner_id.startswith("S_") and owner_id[2:].isdigit() else (1, int(owner_id[1:])) if owner_id[1:].isdigit() else (2, 0)


@dataclass(frozen=True)
class Scope:
    id: str                      # SC0 = the program, SC1.. = blocks in source order
    node_id: str
    parent: str | None
    depth: int
    symbols: tuple[str, ...]     # semantic symbol ids declared directly in this scope


@dataclass(frozen=True)
class Event:
    step: int                    # execution step at which the event takes effect (n_steps = end of the run)
    kind: str
    scope: str | None = None
    owner: str | None = None
    location: str | None = None
    detail: str = ""

    def text(self) -> str:
        target = self.scope if self.kind in (ENTER_SCOPE, EXIT_SCOPE) else self.owner
        return f"{self.kind} {target}" if target else self.kind


@dataclass(frozen=True)
class Interval:
    """The lifetime of one storage object in execution steps: allocated at `enter`, initialized at `activate`, inactive from `exit`.
    None means the event never happens in the model."""
    owner: str
    enter: int | None
    activate: int | None
    exit: int | None


@dataclass(frozen=True)
class LifetimeModel:
    intervals: tuple[Interval, ...]
    n_steps: int = 0

    def of(self, owner: str) -> Interval | None:
        return next((i for i in self.intervals if i.owner == owner), None)

    def replacing(self, interval: Interval) -> "LifetimeModel":
        rest = tuple(i for i in self.intervals if i.owner != interval.owner)
        return LifetimeModel(tuple(sorted(rest + (interval,), key=lambda i: _owner_key(i.owner))), self.n_steps)


def state_at(interval: Interval | None, step: int) -> str:
    """Storage state of an object while step `step` EXECUTES (the activating WRITE executes in ALLOCATED_UNINITIALIZED state)."""
    if interval is None or interval.enter is None or step < interval.enter:
        return UNALLOCATED
    if interval.exit is not None and step >= interval.exit:
        return INACTIVE
    if interval.activate is None or step <= interval.activate:
        return ALLOCATED_UNINITIALIZED
    return ACTIVE


@dataclass(frozen=True)
class Access:
    """One IR instruction's storage effect, resolved through a StorageMap."""
    index: int                       # IR instruction index
    kind: str                        # READ | WRITE | CONST | BIN | UN | PRINT
    symbol: str | None = None
    symbol_location: str | None = None
    temp: str | None = None
    temp_location: str | None = None
    sources: tuple[tuple[str, str], ...] = ()   # (temp, location) operands consumed
    direction: str = ""              # load: symbol location -> temp ; store: temp -> symbol location


@dataclass(frozen=True)
class Issue:
    code: str
    owner: str | None
    message: str
    step: int | None = None

    @property
    def invariant(self) -> str:
        return INVARIANTS.get(self.code, "")


@dataclass(frozen=True)
class Report:
    status: str
    issues: tuple[Issue, ...]

    @property
    def valid(self) -> bool:
        return self.status == "VALID"

    def codes(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys(i.code for i in self.issues))

    def for_owner(self, owner: str) -> tuple[Issue, ...]:
        return tuple(i for i in self.issues if i.owner == owner)
