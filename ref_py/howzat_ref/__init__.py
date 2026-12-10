"""Independent Python reference implementation of the Howzat rules (README §10 rule 1).

Never import from, or generate from, the Lean code. Used only to cross-check the Lean kernel.
"""

from howzat_ref.rules import rule

__all__ = ["rule"]
