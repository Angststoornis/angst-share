#!/usr/bin/env python3
"""Test voor de indeling in modules: een ontbrekende map src/ geeft een duidelijke melding en de bestanden in src/ doen
niets als ze los worden opgevraagd. Gebruik: python3 splitstest.py /pad/naar/index.php
Draait op een kopie in een tijdelijke map; er wordt nooit iets van je echte server aangeraakt."""
import os, pathlib, re, shutil, socket, subprocess, sys, tempfile, time
import requests

bron_map = pathlib.Path(sys.argv[1]).resolve().parent
fouten = 0
def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)
def start(met_src, ontbrekend=None):
    m = pathlib.Path(tempfile.mkdtemp())
    shutil.copy(bron_map / "index.php", m / "index.php")
    (m / "config.php").write_text("<?php return 'testwachtwoord';")
    if met_src:
        shutil.copytree(bron_map / "src", m / "src")
        if ontbrekend: (m / "src" / ontbrekend).unlink()
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0)); poort = sk.getsockname()[1]
    srv = subprocess.Popen(["php", "-S", f"127.0.0.1:{poort}", "-t", str(m)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    time.sleep(1)
    return m, f"http://127.0.0.1:{poort}/", srv

m, R, srv = start(False)
try:
    r = requests.get(R)
    ok("Zonder map src/: duidelijke melding, geen foutpagina", r.status_code == 500 and "src/" in r.text and "Fatal" not in r.text)
finally: srv.terminate()
m, R, srv = start(True, ontbrekend="start.php")
try:
    r = requests.get(R)
    ok("Met onvolledige src/ (start.php weg): melding met de naam van het ontbrekende bestand", r.status_code == 500 and "src/start.php" in r.text)
finally: srv.terminate()
m, R, srv = start(True)
try:
    ok("Met volledige src/ werkt de site", requests.get(R).status_code == 200 and "Wachtwoord" in requests.get(R).text)
    namen = sorted(p.name for p in (m / "src").glob("*.php"))
    ok(f"Alle {len(namen)} bestanden in src/ doen niets als ze los worden opgevraagd", all(requests.get(R + "src/" + n).text.strip() == "" for n in namen))
    ok("…ook niet met POST of een querystring", all(requests.post(R + "src/" + n + "?x=1", data={"actie": "login"}).text.strip() == "" for n in namen))
    ok("Elk bestand in src/ begint met de beveiliging", all("defined('ANGSTDROP') or exit;" in (m / "src" / n).read_text()[:300] for n in namen))
    ok("src/.htaccess weigert toegang (voor Apache)", (m / "src" / ".htaccess").read_text().strip() == "Require all denied")
finally: srv.terminate()
print("\nKlaar:", "alles goed" if not fouten else f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
