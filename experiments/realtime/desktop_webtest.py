"""Run under disposable Xvfb only. Exercise the offline report with installed WebKitGTK."""

import json
import os
import sys
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gdk, GLib, Gtk, WebKit2


def check(path, width, picture, height="880"):
    if (
        os.environ.get("JARVIS_NESTED_DISPLAY") != "1"
        or os.environ.get("GDK_BACKEND") != "x11"
    ):
        raise RuntimeError("start in a private Xvfb display")
    errors = []
    context = WebKit2.WebContext.new_ephemeral()
    win = Gtk.Window()
    win.set_default_size(int(width), int(height))
    web = WebKit2.WebView.new_with_context(context)
    web.get_settings().set_hardware_acceleration_policy(
        WebKit2.HardwareAccelerationPolicy.NEVER
    )
    win.add(web)
    win.show_all()

    def done(reason=None):
        if reason:
            errors.append(str(reason))
        Gtk.main_quit()
        return False

    def run(code, cb):
        def result(view, response):
            try:
                obj = view.evaluate_javascript_finish(response).to_string()
                cb(json.loads(obj))
            except (
                GLib.Error,
                ValueError,
                RuntimeError,
                TypeError,
                KeyError,
                AttributeError,
            ) as e:
                done(e)

        web.evaluate_javascript(code, -1, None, None, None, result)
        return False

    def shot():
        w, h = win.get_size()
        pix = Gdk.pixbuf_get_from_window(win.get_window(), 0, 0, w, h)
        pix.savev(str(picture), "png", [], [])
        return done()

    def inspect_image(x):
        if x["advanced"] <= 0 or x["playing"]:
            return done("playback failed")
        GLib.timeout_add(
            250,
            run,
            """JSON.stringify({decoded:el("frame").naturalWidth,
            complete:el("frame").complete,
            bottom:Math.ceil(el("play").getBoundingClientRect().bottom-innerHeight),
            overflow:document.documentElement.scrollWidth-innerWidth})""",
            lambda y: verify(x | y),
        )

    def verify(x):
        print("Reproduction", x)
        if (
            x["advanced"] <= 0
            or x["decoded"] < 640
            or not x["complete"]
            or x["playing"]
            or x["overflow"] > 1
            or int(width) > 920
            and int(height) >= 768
            and x["bottom"] > 0
        ):
            return done("playback failed")
        GLib.timeout_add(250, shot)

    def exercise(x):
        print("Navigation", x)
        if not x["all"] or x["cases"] < 2 or x["hover"] < 0:
            return done("bad navigation")
        GLib.timeout_add(
            550,
            run,
            """(()=>{
            let advanced=moment; pause();
            el("catalog").value="0"; el("catalog").onchange();
            seek(Math.min(trial.duration-20,trial.duration*.78));
            return JSON.stringify({advanced,playing:!!raf})
        })()""",
            inspect_image,
        )

    def on_load(view, event):
        if event == WebKit2.LoadEvent.FINISHED:
            GLib.timeout_add(
                300,
                run,
                """(()=>{
              let all=true,hover=-1,memories=0;
              for(const button of el("chapters").children){
                button.click();
                if(button.getAttribute("aria-current")!=="true"||trial.chapter!==button.dataset.chapter||data.cases[el("catalog").value]!==trial)all=false;
              }
              for(let i=0;i<data.cases.length;i++){
                el("catalog").value=String(i); el("catalog").onchange();
                if(trial.cue){
                  el("target").click();
                  if(moment!==trial.cue[0]||el("view").value!=="live"||el("target").hidden)all=false;
                  seek(0);
                }
                el("next").click(); el("prev").click();
                let n=events.findIndex(e=>e[1]==="first");
                if(n<0){all=false;continue}
                el("eventlist").children[n].click();
                el("view").value="input";el("view").onchange();
                if(!el("obs").textContent.startsWith("Consulta"))all=false;
                hover=n;
                const stamp=moment, hash=imageHash;
                el("zoom").click();
                if(el("pan").scrollWidth<800||el("pan").scrollWidth<=el("pan").clientWidth)all=false;
                el("pan").scrollLeft=25;
                if(el("pan").scrollLeft===0||moment!==stamp||imageHash!==hash)all=false;
                el("zoom").click();
                if(el("pan").scrollLeft!==0||el("pan").scrollWidth>el("pan").clientWidth+1)all=false;
                if(!el("recall").hidden){
                  seek(0);el("recall").click();let now=moment;
                  const strip=el("strip");
                  if(el("film").hidden||strip.children.length<2)all=false;
                  for(const button of strip.children){
                    button.click();
                    const img=images.get(Number(button.dataset.frame));
                    if(!img||imageHash!==img[2]||moment!==now||button.getAttribute("aria-pressed")!=="true")all=false;
                  }
                  if(document.documentElement.scrollWidth>window.innerWidth+1)all=false;
                  memories++;
                }
                el("jump").click();
                el("final").click();
                if(moment!==trial.duration)all=false;
                el("view").value="live";el("view").onchange();
                el("progress").value=trial.duration;el("progress").oninput({target:el("progress")});
                if(active<events.length-1)all=false;
              }
              seek(0); el("play").click();
              return JSON.stringify({cases:data.cases.length,all,hover,memories})
            })()""",
                exercise,
            )

    web.connect("load-changed", on_load)
    web.load_uri(Path(path).resolve().as_uri())
    GLib.timeout_add_seconds(25, done, "timeout")
    Gtk.main()
    win.destroy()
    if errors:
        raise RuntimeError(errors)


if __name__ == "__main__":
    check(*sys.argv[1:])
