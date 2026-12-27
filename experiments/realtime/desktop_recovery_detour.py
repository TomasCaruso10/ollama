"""Evidence from the original unassisted detour, not a new trial."""

import json
import sys
from pathlib import Path

from desktop_audit import ensure
from desktop_evidence import src_hash
from desktop_recovery_box_check import encoded
from desktop_recovery_search_check import ORIGINAL, SEED, discovery

FILE = "Jarvis-Rectificacion.html"
ACTIONS = {
    23: "TYPE sur66.txt",
    25: "CLICK 590 27",
    27: "CLICK 320 110",
    28: "KEY F2",
    29: "KEY CTRL+A",
    30: "TYPE sur66.txt",
    31: "CLICK 405 262",
    32: "CLICK 405 297",
    33: "KEY ENTER",
}
SOURCE = "7193a9c370b636ad7334b6b51951e0cef1a6713f4327e9670d7c625c098936db"


def timeline(log):
    asks = {v["id"]: (t, v) for t, k, v in log if k == "ask"}
    answers = {v["id"]: v for _, k, v in log if k == "result"}
    sent = {v["id"]: v for _, k, v in log if k == "executed" and v["id"] >= 23}
    ensure(
        list(sent) == list(ACTIONS)
        and {i: answers[i]["text"] for i in sent} == ACTIONS,
        "different final inputs",
    )
    ensure(
        all(answers[k]["reason"] == "cancelled" for k in (24, 26)), "missing retirement"
    )
    ensure(
        all(
            answers[i]["reason"] == "stop" and sent[i]["physical_events"] > 0
            for i in sent
        ),
        "unexecuted gesture",
    )
    ensure(
        len({asks[i][1]["goal"] for i in asks}) == 1
        and all(v["seq"] == 1 for _, v in asks.values()),
        "unexpected intervention",
    )
    origin = next(t for t, k, _ in log if k == "ask")
    frames = {v["idx"]: (t, v["sha"]) for t, k, v in log if k == "frame"}
    output = []
    previous = origin
    for i in sent:
        seen, q = asks[i]
        ts, sha = frames[q["idx"]]
        first, last = sent[i]["first_press"], sent[i]["last_press"]
        ensure(
            q["idx"] == answers[i]["idx"]
            and sha == answers[i]["sha"]
            and previous <= ts <= seen <= first <= last,
            "different decision image or time",
        )
        output.append(
            {
                "id": i,
                "op": ACTIONS[i],
                "sha": sha,
                "t": round(ts - origin, 2),
                "act": round(last - origin, 2),
            }
        )
        previous = last
    final, sha = frames[max(frames)]
    ensure(
        final > previous and log[-1][1] == "end" and log[-1][2]["reason"] == "budget",
        "missing post-action view",
    )
    output.append(
        {
            "id": None,
            "op": "Sin otra orden",
            "sha": sha,
            "t": round(final - origin, 2),
            "act": None,
        }
    )
    return {
        "frames": output,
        "goal": asks[23][1]["goal"],
        "elapsed": round(previous - sent[23]["last_press"], 2),
    }


def build(base):
    result = discovery(base)
    ensure(result["hash"] == SOURCE and result["all"], "changed discovery")
    folder = base / ORIGINAL / SEED
    log = list(map(json.loads, (folder / "events.jsonl").read_text().splitlines()))
    data = timeline(log)
    for frame in data["frames"]:
        frame["jpeg"] = encoded(folder, frame["sha"])
    template = Path(__file__).with_suffix(".html").read_text()
    css = (
        Path(__file__)
        .with_name("desktop_recovery_box_check.html")
        .read_text()
        .split("<style>")[1]
        .split("</style>")[0]
    )
    js = template.split("<script>")[1].split("</script>")[0]
    return (
        template.replace("@CSS@", css)
        .replace("@SCRIPT@", src_hash(js.encode()))
        .replace("@DATA@", json.dumps(data, ensure_ascii=True).replace("<", "\\u003c"))
    ).encode()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    data = build(root)
    if sys.argv[2:] == ["export"]:
        with (root / FILE).open("xb") as stream:
            stream.write(data)
    ensure((root / FILE).read_bytes() == data, "different reconstruction")
    print(FILE, len(data))
