"""Arc 12 - the DPDA-vs-NPDA choice-point layer, built entirely on Arc 9's
own frozen `find_nondeterminism`/`is_deterministic` (toc_pda_model.py) -
which already implements the CORRECT formal check (grouping transitions
by (state, required_top), flagging an epsilon transition competing with
anything or two same-symbol transitions), never a naive outdegree count.
No new determinism algorithm is invented here; this module only adds the
LOCAL, per-configuration view spec S34 explicitly requires kept distinct
from the GLOBAL formal classification:

    LOCAL choice point (one specific configuration, one specific next
    input symbol): "how many transitions actually apply RIGHT HERE?" -
    `local_choice_point`. A single applicable transition at one
    configuration is NOT evidence the whole machine is deterministic
    (other configurations, or the same configuration under a DIFFERENT
    next input symbol, might still branch) - conflating the two is
    exactly misconception S60.6 ("NPDA needs every branch to accept" is
    a different one; the relevant one here is treating "one outgoing
    arrow at this step" as the formal definition of determinism).

    GLOBAL formal classification (every reachable (state, top) pair,
    independent of which input actually shows up): `pm.is_deterministic`
    / `pm.find_nondeterminism`, reused as-is.
"""

from __future__ import annotations

from dataclasses import dataclass

from components.theory_of_computation import toc_pda_model as p


@dataclass(frozen=True)
class ChoicePoint:
    configuration: p.Configuration
    applicable: tuple[p.PDATransition, ...]

    @property
    def is_locally_unique(self) -> bool:
        return len(self.applicable) <= 1

    @property
    def is_locally_branching(self) -> bool:
        return len(self.applicable) > 1


def local_choice_point(pda: p.PDA, config: p.Configuration) -> ChoicePoint:
    return ChoicePoint(config, tuple(p.applicable_transitions(pda, config)))


def global_determinism_report(pda: p.PDA) -> tuple[bool, list[str]]:
    """Thin, explicit wrapper (never re-implementing the check) so
    call sites in Arc 12 components import this module's vocabulary
    rather than reaching into toc_pda_model directly - keeps the
    "which module owns which concept" boundary clean without adding any
    new algorithm."""
    issues = p.find_nondeterminism(pda)
    return len(issues) == 0, issues
