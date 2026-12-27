"""The optional device patch renews PointerRoot only on permitted motion."""

import subprocess
import sys
import unittest
from pathlib import Path


class Route(unittest.TestCase):
    def test_focus_and_revoked_motion(self):
        script = """
import runpy,subprocess,tempfile
from pathlib import Path
from types import SimpleNamespace
from Xlib import display,X
from desktop_actions import parse,perform
from desktop_dayview import fingerprint
from desktop_input import TextInput, Permit
from desktop_lab import Screen
here=Path.cwd()
with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
    p=Path(tmp)
    hashes={
        'desktop_actions.py':'b2137fcace9975127044e4a1a102febc7c54425292c60f07c84153c09deb995a',
        'desktop_tandem.py':'033d073bfd175f0ef620621011c23c346cedc636f22c7df12272830369af2b83',
    }
    for name in hashes:
        (p/name).write_bytes((here/name).read_bytes())
    subprocess.run(['git','apply','--no-index','-'],cwd=p,check=True,input=(here/'desktop_recovery_route.patch').read_bytes())
    assert all(fingerprint(p/name)==want for name,want in hashes.items())
    routed=runpy.run_path(str(p/'desktop_actions.py'))['perform']
    Pointer=runpy.run_path(str(p/'desktop_tandem.py'))['Pointer']
    d=display.Display()
    device=display.Display()
    root=d.screen().root
    left,right=[root.create_window(x,0,390,500,0,X.CopyFromParent,event_mask=X.KeyPressMask) for x in (0,400)]
    left.map();right.map();d.sync()
    sc=Screen(d)
    sc.actor=Screen(device)
    pointer=Pointer(sc)
    actor=pointer.actor
    assert actor.pointer_root_on_motion
    raw=Screen(device)
    def steal():
        left.set_input_focus(X.RevertToParent,X.CurrentTime)
        d.sync()
        assert d.get_input_focus().focus.id==left.id
    def run(op, performer=routed, which=actor):
        performer(which,parse(op,(800,600)))
        device.sync()
        d.sync()
    def key_on(w):
        run("KEY A")
        press=[]
        while d.pending_events():
            e=d.next_event()
            if e.type==X.KeyPress:
                press.append(e.window.id)
        assert press==[w.id],(press,w.id)
    for i in range(10):
        steal()
        run("MOVE 530 211",perform)
        key_on(left)
        run("MOVE 550 222",routed,raw)
        key_on(left)
        run("MOVE 560 250")
        assert d.get_input_focus().focus==X.PointerRoot
        key_on(right)
        run("MOVE 25 50")
        key_on(left)
    steal()
    channel=TextInput()
    now=channel.submit("commit","go")
    blocked=Permit(channel,now.seq,lambda:True)
    channel.stop()
    assert not routed(actor,parse("CLICK 610 110",(800,600)),blocked)
    assert blocked.count==0 and d.get_input_focus().focus.id==left.id
    # Lose the authorization between the initial check and dispatch.
    ch=TextInput()
    seq=ch.submit("commit","start").seq
    status=iter([True,False,False,False])
    revoke=Permit(ch,seq,lambda:next(status,False))
    assert not routed(actor,parse("MOVE 630 130",(800,600)),revoke)
    assert revoke.count==0 and d.get_input_focus().focus.id==left.id
    assert root.query_pointer().root_x==25
    calls=[]
    original=device.set_input_focus
    def logged(*args):
        calls.append(args)
        return original(*args)
    device.set_input_focus=logged
    permit=Permit(ch,seq,lambda:True)
    assert routed(actor,parse("DRAG 55 220 630 215",(800,600)),permit)
    assert len(calls)==1 and permit.count==22,(calls,permit.count)
    assert d.get_input_focus().focus==X.PointerRoot
    key_on(right)
    assert len(calls)==1
    device.close();d.close()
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
