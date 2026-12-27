"""Exercise a disappearing X11 splash on a dedicated synthetic 800x600 display."""

import subprocess
import sys
import unittest
from pathlib import Path


class Startup(unittest.TestCase):
    def test_vanishing_window(self):
        script = """
import runpy,subprocess,tempfile
from pathlib import Path
from types import SimpleNamespace
from Xlib import X,display,error
import desktop_lab
from desktop_dayview import fingerprint
here=Path.cwd()
with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
    p=Path(tmp)/'desktop_lab.py'
    source=here/p.name
    assert fingerprint(source)=='2a5fe7b04a4c81b9cd7f7a9a247d1fd418337b3e4499f678f5728adfd090c719'
    p.write_bytes(source.read_bytes())
    subprocess.run(['git','apply','--no-index','-'],input=(here/'desktop_recovery_startup.patch').read_bytes(),cwd=tmp,check=True)
    assert fingerprint(p)=='4dc8a5dbe8ba5dcd9aa435e90a3111257304fd32d7aa838bb10bcd1ef632f673'
    Screen=runpy.run_path(str(p))['Screen']
    d=display.Display()
    root=d.screen().root
    for n in range(20):
        target=root.create_window(1,1,310,200,0,X.CopyFromParent)
        splash=root.create_window(3,3,210,150,0,X.CopyFromParent)
        target.map()
        splash.map()
        d.sync()
        snapshot=root.query_tree()
        assert target.id in [w.id for w in snapshot.children] and splash.id in [w.id for w in snapshot.children]
        splash.destroy()
        d.sync()
        stale=SimpleNamespace(query_tree=lambda: snapshot)
        old=desktop_lab.Screen(d)
        old.root=stale
        try:
            old.setup()
        except error.BadDrawable:
            pass
        else:
            raise AssertionError('failure not reproduced')
        current=Screen(d)
        current.root=stale
        assert current.setup() and d.get_input_focus().focus.id==target.id
        target.destroy()
        d.sync()
        assert not current.setup()
    d.close()
"""
        subprocess.run(
            [
                "xvfb-run",
                "-a",
                "-s",
                "-screen 0 800x600x24 -nolisten tcp -noreset",
                sys.executable,
                "-B",
                "-c",
                script,
            ],
            cwd=Path(__file__).resolve().parent,
            check=True,
        )
