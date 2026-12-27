import os
import pathlib
import select
import subprocess
import sys
import unittest
from unittest.mock import patch

from desktop_guard import command


class Lifetime(unittest.TestCase):
    def test_commands(self):
        with (
            patch.object(pathlib.Path, "is_file", return_value=True),
            patch.object(pathlib.Path, "is_symlink", return_value=False),
        ):
            self.assertEqual(
                command("realtime22", "127.0.0.1:32091"),
                ["./ollama-realtime22", "serve"],
            )
            for host in (
                "127.0.0.1:11434",
                "0.0.0.0:52001",
                "127.0.0.1:0",
                "127.0.0.1:65601",
            ):
                self.assertRaises(ValueError, command, "realtime22", host)
            for binary in ("ollama", "../realtime22", "realtime22 serve"):
                self.assertRaises(ValueError, command, binary, "127.0.0.1:32091")

    def spawn(self, source):
        parent = 'from desktop_guard import launch;import sys;sys.exit(launch([sys.executable,"-c",sys.argv[1]],0))'
        p = subprocess.Popen(
            [sys.executable, "-c", parent, source],
            cwd=pathlib.Path(__file__).resolve().parent,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            start_new_session=True,
        )

        def close():
            if p.poll() is None:
                p.terminate()
                p.wait(12)
            p.stdout.close()
            p.stdin.close()

        self.addCleanup(close)
        return p

    def fake(self):
        job = self.spawn("import os,time;print(os.getpid(),flush=True);time.sleep(13)")
        self.assertTrue(select.select([job.stdout], [], [], 5)[0])
        pid = int(job.stdout.readline())
        self.assertNotEqual(os.getpgrp(), os.getpgid(pid))
        self.assertEqual(os.getpgid(pid), job.pid)
        return job, pid

    def gone(self, job, pid):
        self.assertEqual(job.wait(10), 0)
        with self.assertRaises(ProcessLookupError):
            os.kill(pid, 0)

    def test_owner_lost(self):
        job, pid = self.fake()
        job.stdin.close()
        self.gone(job, pid)

    def test_unexpected_data(self):
        job, pid = self.fake()
        job.stdin.write(b"x")
        job.stdin.flush()
        self.gone(job, pid)

    def test_stop(self):
        job, pid = self.fake()
        job.terminate()
        self.gone(job, pid)

    def test_child_failure(self):
        job = self.spawn("raise SystemExit(17)")
        self.assertEqual(job.wait(5), 17)

    def test_child_ok(self):
        job = self.spawn("pass")
        self.assertEqual(job.wait(5), 0)
