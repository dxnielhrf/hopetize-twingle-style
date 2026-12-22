# Baut die Spendenbestätigung neu: Seite 1 aus seite1.html (Chrome-Druck), Seiten 2+3 aus original-3-seiten.pdf, auf Seite 2 nur der Einleitungsabsatz neu (seite2-absatz.html)
# (dort liegt der ausfüllbare Rückmeldebogen). Aufruf: uv run -q --with websocket-client --with pypdf python3 -I build-pdf.py
import re, os, json, subprocess, time, urllib.request, base64, socket, tempfile, shutil, io
import websocket
from pypdf import PdfReader, PdfWriter
from pypdf.generic import StreamObject, NameObject

D = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(D, 'Hopetize_Spendenbestaetigung_Weihnachtsaktion_2026.pdf')
CH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
prof = tempfile.mkdtemp(prefix="pdfprof-")
p = subprocess.Popen([CH, "--headless=new", "--disable-gpu", "--allow-file-access-from-files", f"--remote-debugging-port={port}", f"--user-data-dir={prof}", "about:blank"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(50):
        try: tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json")); break
        except Exception: time.sleep(0.2)
    ws = websocket.create_connection([t for t in tabs if t["type"] == "page"][0]["webSocketDebuggerUrl"], timeout=60)
    n = [0]
    def cmd(m, **pa):
        n[0] += 1; ws.send(json.dumps({"id": n[0], "method": m, "params": pa}))
        while True:
            r = json.loads(ws.recv())
            if r.get("id") == n[0]: return r.get("result", r)
    def druck(name):
        cmd("Page.navigate", url="file://" + os.path.join(D, name)); time.sleep(3)
        cmd("Runtime.evaluate", expression="document.fonts.ready.then(()=>1)", awaitPromise=True)
        r = PdfReader(io.BytesIO(base64.b64decode(cmd("Page.printToPDF", printBackground=True, preferCSSPageSize=True, marginTop=0, marginBottom=0, marginLeft=0, marginRight=0)["data"])))
        assert len(r.pages) == 1, "%s läuft über: %d Seiten" % (name, len(r.pages))
        return r.pages[0]
    p1, p2 = druck("seite1.html"), druck("seite2-absatz.html")
finally:
    p.kill(); shutil.rmtree(prof, ignore_errors=True)

w = PdfWriter(clone_from=os.path.join(D, "original-3-seiten.pdf"))  # behält Formularfelder (AcroForm) der Seite 3
w.insert_page(p1, 0)
w.remove_page(1)  # alte Seite 1
s2 = w.pages[1]
# die 5 Textblöcke des alten Absatzes (14 px, Grundlinien 1352 bis 1411) entfernen
alt, n2 = re.subn(rb"BT\n/F1[12] 14 Tf\n1 0 0 -1 [\d.]+ (?:1352|1372|1392|1411) Tm\n.*?\nET\n", b"", s2.get_contents().get_data(), flags=re.S)
assert n2 == 5, "Seite 2: %d statt 5 Textblöcke gefunden" % n2
st = StreamObject(); st.set_data(alt)
s2[NameObject("/Contents")] = w._add_object(st.flate_encode())
s2.merge_page(p2)
w.add_metadata({"/Title": "Hopetize · Spendenbestätigung Weihnachtsaktion 2026", "/Author": "Hopetize Kinderkrebshilfe e. V."})
with open(OUT, "wb") as f: w.write(f)
r = PdfReader(OUT)
print(OUT, "Seiten", len(r.pages), "Felder", len(r.get_fields() or {}))
