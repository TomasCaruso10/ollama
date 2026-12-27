"""Offline delivery smoke test for the paired viewer. Use only in nested Xvfb."""

import os
import sys
from pathlib import Path

from desktop_webtest import Gdk, GLib, Gtk, WebKit2

VERIFY = """(()=>{
 const check=(s)=>{if(!s)throw Error("selector "+selected)};
 check(panels.length===2&&runs.length===2&&el("tabs").children.length===7);
 for(let i=0;i<=6;i++){
   el("tabs").children[i].click();check(selected===i&&clock===0);
   el("next").click();check(clock>0);
   el("last").click();check(clock===limit);
   for(let j=0;j<2;j++){
     let final=i===6?runs[j].frames.at(-1)[2]:runs[j].sections[i].sha;
     check(final===panels[j].hash);
     let btn=panels[j].log.querySelector("button");
     check(btn);btn.click();check(clock>=0&&clock<=limit);el("last").click();
   }
   el("start").click();check(clock===0);
   el("time").value=limit*0.7;el("time").oninput({target:el("time")});check(clock>limit/2);
 }
 panels[0].image.click();check(!el("full").hidden);el("full").click();check(el("full").hidden);
 el("tabs").children[1].click();el("play").click();
 return "started";
})()"""
END = """(()=>{
 const advanced=clock>0&&!!raf;el("last").click();
 return String(advanced&&clock===limit&&!raf&&document.documentElement.scrollWidth<=innerWidth+1);
})()"""
DECODE = """(()=> String(panels.every(q=>q.image.complete&&q.image.naturalWidth===800&&q.image.naturalHeight===600)&&performance.getEntriesByType("resource").every(e=>e.name.startsWith("data:"))))()"""


def check(path, width, picture, height="880"):
    if (
        os.environ.get("JARVIS_NESTED_DISPLAY") != "1"
        or os.environ.get("GDK_BACKEND") != "x11"
    ):
        raise RuntimeError("use isolated Xvfb")
    win = Gtk.Window()
    win.set_default_size(int(width), int(height))
    web = WebKit2.WebView.new_with_context(WebKit2.WebContext.new_ephemeral())
    web.get_settings().set_hardware_acceleration_policy(
        WebKit2.HardwareAccelerationPolicy.NEVER
    )
    win.add(web)
    win.show_all()
    status = []

    def done(msg):
        status.append(msg)
        Gtk.main_quit()
        return False

    def save():
        w, h = win.get_size()
        if (w, h) != (int(width), int(height)):
            return done("viewport changed")
        if not Gdk.pixbuf_get_from_window(win.get_window(), 0, 0, w, h).savev(
            str(picture), "png", [], []
        ):
            return done("no screenshot")
        return done("verified")

    def eval_js(script, expected, continuation):
        def result(view, response):
            try:
                answer = view.evaluate_javascript_finish(response).to_string()
                if answer != expected:
                    return done(script[:36] + ": " + answer)
                GLib.timeout_add(570, continuation)
            except GLib.Error as exc:
                done(str(exc))

        web.evaluate_javascript(script, -1, None, None, None, result)
        return False

    def loaded(view, event):
        if event == WebKit2.LoadEvent.FINISHED:
            GLib.timeout_add(
                450,
                eval_js,
                VERIFY,
                "started",
                lambda: eval_js(END, "true", lambda: eval_js(DECODE, "true", save)),
            )

    web.connect("load-changed", loaded)
    web.load_uri(Path(path).resolve().as_uri())
    GLib.timeout_add_seconds(28, done, "timeout")
    Gtk.main()
    win.destroy()
    if status != ["verified"]:
        raise RuntimeError(str(status))
    print(width, height, "ok")


if __name__ == "__main__":
    check(*sys.argv[1:])
