"""The live voice path uses no real microphone or model in these tests."""

import threading
import unittest
from dataclasses import dataclass
from types import SimpleNamespace
from unittest.mock import Mock, patch

from desktop_input import Permit, TextInput
from desktop_voice import Voice


@dataclass
class End:
    segment: int


@dataclass
class Clip:
    segment: int
    reason: str
    pcm: bytes = b"\x00\x00"


class Fragments:
    def __init__(self):
        self.text = ""

    def add(self, kind, text):
        combined = (self.text + " " + text).strip()
        if kind != "partial":
            self.text = combined
        return combined

    def finish(self):
        text, self.text = self.text, ""
        return text


class VoiceTest(unittest.TestCase):
    def test_onset_revokes_without_ui_or_decoder(self):
        channel = TextInput()
        grant = Permit(channel, channel.submit("commit", "a").seq, lambda: True)
        written = []
        voice = Voice(".", lambda: channel.submit("draft"))
        self.assertTrue(grant.emit(lambda: written.append("first")))
        voice.onset(1)
        self.assertFalse(grant.emit(lambda: written.append("late")))
        self.assertEqual(written, ["first"])
        voice.onset(2)
        self.assertFalse(voice.dispatch(1, self.fail))
        self.assertTrue(voice.dispatch(2, lambda: channel.submit("commit", "b")))
        self.assertFalse(voice.dispatch(2, self.fail))
        self.assertEqual([c.text for c in channel.changes()], ["a", "", "", "b"])
        voice.close()
        voice.onset(3)
        self.assertFalse(voice.dispatch(3, self.fail))
        self.assertEqual(channel.changes(), [])

    def decode(self, voice, transcribe):
        decoder = threading.Thread(
            target=voice.decode,
            args=(
                SimpleNamespace(TurnEnd=End),
                SimpleNamespace(decode=transcribe),
                Fragments(),
            ),
            daemon=True,
        )
        decoder.start()
        self.addCleanup(decoder.join, 2)
        self.addCleanup(voice.close)

    def test_earlier_segment_cannot_return_after_esc(self):
        voice = Voice(".", lambda: None)
        started, release = threading.Event(), threading.Event()

        def slow(samples):
            if not started.is_set():
                started.set()
                release.wait(2)
                return "retirado"
            return "nueva frase"

        self.decode(voice, slow)
        self.addCleanup(release.set)
        voice.onset(1)
        voice.clips.put(Clip(1, "silence"))
        self.assertTrue(started.wait(2))
        voice.cancel()
        voice.onset(2)
        release.set()
        voice.clips.put(Clip(2, "silence"))
        voice.clips.put(End(2))
        events = [voice.events.get(timeout=2) for _ in range(4)]
        self.assertEqual(
            [e[0] for e in events], ["speech", "speech", "preview", "final"]
        )
        self.assertEqual(events[-1], ("final", 2, "nueva frase"))

    def test_partials_are_not_commits_and_empty_turn_does_not_stop(self):
        voice = Voice(".", lambda: None)
        replies = iter(["  ", "texto parcial", "uno", "dos"])
        self.decode(voice, lambda samples: next(replies))
        voice.onset(1)
        voice.clips.put(Clip(1, "silence"))
        voice.clips.put(End(1))
        self.assertEqual(voice.events.get(timeout=2)[0], "speech")
        self.assertEqual(voice.events.get(timeout=2), ("final", 1, ""))
        voice.onset(2)
        voice.clips.put(Clip(2, "partial"))
        voice.clips.put(Clip(2, "limit"))
        self.assertEqual(
            [voice.events.get(timeout=2)[0] for _ in range(3)],
            ["speech", "preview", "preview"],
        )
        voice.onset(3)
        voice.clips.put(Clip(3, "silence"))
        voice.clips.put(End(3))
        self.assertEqual(
            [voice.events.get(timeout=2)[2] for _ in range(3)],
            ["", "uno dos", "uno dos"],
        )
        self.assertFalse(voice.stop.is_set())

    def test_close_during_startup_stops_worker(self):
        voice = Voice(".", self.fail)
        proc = Mock()
        voice.close()
        voice.attach(proc)
        proc.kill.assert_called_once()
        voice.onset(1)
        self.assertTrue(voice.events.empty())

    def test_error_never_publishes_exception(self):
        voice = Voice(".", self.fail)
        with patch("desktop_voice.load_audio", side_effect=ValueError("private")):
            voice.run()
        status, _, text = voice.events.get_nowait()
        self.assertEqual(status, "error")
        self.assertNotIn("private", text)
        self.assertTrue(voice.stop.is_set())
