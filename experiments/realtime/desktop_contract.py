"""Optional descriptions of the input device. No access to the task or the pixels.

The same turn, history, grammar, sampler and physical operator can instead use
the legacy contract. The mode is selected for a whole session by the local
operator, never inferred from a document, application or model output.
"""

from desktop_policy import SYSTEM

FORM = "Return ONE line, starting with an operation:"
WRAPPED = (
    'Return exactly one JSON object with only the field "action". '
    "Its string value is ONE physical input line, starting with an operation:"
)
DEVICE = (
    "\nPhysical keyboard: a TYPE event can send an entire line of printable "
    "ASCII (including digits, spaces and punctuation) in one action. It does not "
    "press Enter. Use the keyboard directly rather than clicking individual symbols. "
    "Use KEY for a single key or a chord joined with +, including modifiers. "
    "No strings of commands. The screenshot shows the state after the previous "
    "input, not a prediction. Inputs in the history are what was sent, not proof "
    "of success. Complete every requested part before reporting DONE."
)
NAMES = ("envelope", "device")
AVAILABLE = (*NAMES, "reflect", "keys", "map", "aim", "cursor", "proof")


def capacity(mode):
    """Bounded opt-in headroom, orthogonal to the input device description."""
    name, sep, value = mode.rpartition("-room")
    if not sep:
        return mode, 0
    _, route = select(name)
    if (
        route not in ("reason", "reason-minimal", "journal2-anchor-minimal")
        or not value.isascii()
        or not value.isdecimal()
        or len(value) > 3
        or not 1 <= int(value) <= 384
        or str(int(value)) != value
    ):
        raise ValueError("invalid headroom mode")
    return name, int(value)


def select(mode):
    """Accept only opt-in experimental modes on the local native runner."""
    from desktop_precision import LEVELS

    prefix, _, name = mode.partition("-")
    if prefix not in AVAILABLE:
        return "", mode
    if name not in LEVELS and name not in (
        "reason-minimal",
        "reason-none",
        "journal2-anchor-minimal",
        "reason-minimal-cap256",
        "journal2-anchor-minimal-cap256",
    ):
        raise ValueError("unsupported input contract")
    return prefix, name


def guide(name):
    if name not in AVAILABLE or SYSTEM.count(FORM) != 1:
        raise ValueError("unsupported device description")
    if name == "aim":
        from desktop_reflect import POINTER

        return POINTER
    if name == "keys":
        from desktop_reflect import KEYBOARD

        return KEYBOARD
    if name in ("reflect", "map", "cursor", "proof"):
        from desktop_reflect import GUIDE

        return SYSTEM.replace(FORM, WRAPPED) + GUIDE
    return SYSTEM.replace(FORM, WRAPPED) + (DEVICE if name == "device" else "")
