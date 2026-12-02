"""Run a synthetic offline browser smoke check with an installed Chrome binary."""

import html as html_module
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
if len(sys.argv) > 1:
    CHROME = Path(sys.argv[1])
if not CHROME.exists():
    raise SystemExit("Chrome not found; pass its path as the first argument")
fixture = {
    "assignment": "synthetic",
    "packet_sha256": "synthetic-fixture",
    "cards": [
        {
            "query_id": "synthetic-q",
            "card_id": f"synthetic-{i}",
            "text": "Synthetic craving " + "longword" * 35,
            "constraints": {"recipe_scope": "all"},
            "name": "Synthetic dish",
            "evidence": {
                "ingredients": [{"measure": "1 synthetic ingredient"}],
                "instructions": "Cook. " * 80,
            },
        }
        for i in range(2)
    ],
}
harness = r"""<script>
try {
  document.documentElement.style.fontSize='200%';
  $('reviewer').value='test-001'; $('start').click();
  if($('work').classList.contains('hidden')) throw Error('start');
  $('save').click();
  if(!$('notice').textContent.includes('Choose both')) throw Error('empty validation');
  document.querySelector('input[name=grades][value="unresolved"]').click();
  document.querySelector('input[name=contradictions][value="yes"]').click();
  $('save').click();
  if(!$('notice').textContent.includes('reason')) throw Error('reason validation');
  $('reason').value='Synthetic reason';
  $('reason').dispatchEvent(new Event('input')); $('save').click();
  if(state.index!==1 || state.records['synthetic-0'].grade!=='unresolved')
    throw Error('save and next');
  $('previous').click(); if(!$('reason').value.includes('Synthetic')) throw Error('resume draft');
  if(!JSON.parse(localStorage.getItem(key)).records['synthetic-0']) throw Error('autosave');
  const backup = {version:1, assignment:DATA.assignment, packet_sha256:DATA.packet_sha256,
    ...state, records:Object.values(state.records)};
  if(restoredProgress(backup).records['synthetic-0'].grade!=='unresolved') throw Error('restore');
  for(const change of [{grade:2.5}, {reason:''}, {seconds:-1}, {query_id:'unrelated'}]) {
    const invalid = {...backup, records:[{...backup.records[0], ...change}]};
    let rejected = false;
    try { restoredProgress(invalid); } catch { rejected = true; }
    if(!rejected) throw Error('accepted invalid saved judgment');
  }
  $('pause').click(); if(running) throw Error('pause');
  $('save').focus(); if(document.activeElement!==$('save')) throw Error('keyboard focus');
  if(document.documentElement.scrollWidth > document.documentElement.clientWidth+1) {
    const overflow=[...document.querySelectorAll('main *')].filter(el =>
      el.getBoundingClientRect().right > document.documentElement.clientWidth+1);
    throw Error('horizontal overflow: '+overflow.slice(0,6).map(el=>el.tagName+'#'+el.id));
  }
  document.body.dataset.viewport=String(window.innerWidth);
  document.body.dataset.smoke='PASS';
} catch(e){document.body.dataset.smoke='FAIL: '+e.message;}
</script>"""
if os.name == "nt":
    import ctypes

    # Keep a failed unattended test process from opening a Windows debugger dialog.
    kernel = ctypes.windll.kernel32
    kernel.SetErrorMode(kernel.GetErrorMode() | 0x0002)

with TemporaryDirectory(prefix="cravewise-review-smoke-") as directory:
    temp = Path(directory)
    html = (
        (HERE / "review.html")
        .read_text(encoding="utf-8-sig")
        .replace("/*ASSIGNMENT_DATA*/", json.dumps(fixture))
    )
    fixture_page = html.replace("</body>", harness + "</body>")
    for width in (320, 1024):
        # Current Chromium builds can clamp desktop windows to a minimum width.
        # A real iframe supplies a deterministic layout viewport at both sizes.
        page = temp / "fixture.html"
        page.write_text(
            '<!doctype html><body><iframe style="border:0;width:'
            + str(width)
            + 'px;height:860px" onload="Object.assign(document.body.dataset,'
            + 'this.contentDocument.body.dataset)" srcdoc="'
            + html_module.escape(fixture_page, quote=True)
            + '"></iframe></body>',
            encoding="utf-8",
        )
        cmd = [
            str(CHROME),
            "--headless=new",
            "--disable-gpu",
            "--disable-background-networking",
            "--disable-extensions",
            "--no-first-run",
            "--no-default-browser-check",
            "--host-resolver-rules=MAP * ~NOTFOUND",
            f"--user-data-dir={temp / ('profile' + str(width))}",
            "--window-size=1200,1000",
            "--dump-dom",
            page.as_uri(),
        ]
        p = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30
        )
        if p.returncode or 'data-smoke="PASS"' not in p.stdout:
            failure = re.search(r'data-smoke="([^"]*)"', p.stdout)
            print("FAILED", width, p.returncode, failure[1] if failure else "no test result")
            print(p.stderr[-1000:])
            raise SystemExit(1)
        match = re.search(r'data-viewport="(\d+)"', p.stdout)
        if not match or int(match.group(1)) != width:
            raise SystemExit(f"Expected a {width}px layout viewport")
        print(f"PASS: synthetic flow, viewport {match.group(1)}px, large text and focus")
