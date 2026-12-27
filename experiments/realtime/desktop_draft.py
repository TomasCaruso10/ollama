"""Speculative *input* only. No action or generated token is allowed for a draft.

The front end sends a replacement snapshot, not edits to the user's real
keyboard stream. This capability is explicit on the local MLX adapter only.
"""

from desktop_feed import FeedLead
from desktop_session import lead_prefix
from incremental import incremental


def draft_prefix(question, q):
    text = q["goal"]
    prompt = question(q)
    if not text.strip() or text not in prompt:
        raise ValueError("missing draft")
    # Incremental input can change BPE boundaries. Stage only the exact
    # bytes through the last typed character. No synthetic end of turn.
    # The draft can be a single letter also present in the suffix. Locate
    # its slot from the template, never by searching the formatted message.
    before, slot, after = question(dict(q, goal="\0")).partition("\0")
    if not slot or "\0" in after or before + text + after != prompt:
        raise ValueError("ambiguous draft boundary")
    through = len(before) + len(text)
    full = lead_prefix(incremental([""], prompt))["Prompt"]
    begin = full.index("<|message_user|><|content_text|>") + len(
        "<|message_user|><|content_text|>"
    )
    if full[begin : begin + len(prompt)] != prompt:
        raise ValueError("noncontiguous draft")
    return {
        "prepare_only": True,
        "text_prefix": True,
        "Prompt": full[: begin + through],
    }


class WriteAhead(FeedLead):
    def prime(self, q, live):
        rows = self.link.exchange(draft_prefix(self.question, q), live)
        if not live() or not rows:
            return {"reason": "cancelled", "text": None}
        stats = rows[0]
        if (
            len(rows) != 1
            or not stats.get("text_prefix")
            or not stats.get("tokens")
            or {"token", "message", "text", "finish"}.intersection(stats)
        ):
            raise ValueError("unexpected generation in text prefill")
        return {
            "reason": "prepared",
            "text": None,
            "stage": dict(stats, ticket=self.link.ticket),
        }
