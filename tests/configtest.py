#!/usr/bin/env python3
"""Tests voor het laden van config.env. Gebruik: python3 -I configtest.py /pad/naar/bot-map"""
import os, pathlib, shutil, subprocess, sys, tempfile

bron = pathlib.Path(sys.argv[1])
fouten = 0
def ok(wat, klopt):
    global fouten
    fouten += not klopt
    print("OK  " if klopt else "FOUT", wat, flush=True)

def schoon(): return {k: v for k, v in os.environ.items() if not k.startswith(("DISCORD", "ANGSTDROP", "TOEGESTANE", "MAX_"))}

def nieuwe_map():
    m = pathlib.Path(tempfile.mkdtemp())
    for f in ("angstdrop_bot.py", "angstdrop_api.py", "lastfm.py", "wrapped.py"):
        shutil.copy(bron / f, m / f)
    shutil.copytree(bron / "fonts", m / "fonts", dirs_exist_ok=True)
    return m

def draai(m, cwd=None, omgeving=None):
    return subprocess.run([sys.executable, str(m / "angstdrop_bot.py")], cwd=cwd or tempfile.gettempdir(), capture_output=True, text=True, timeout=60,
                          env={**{k: v for k, v in os.environ.items() if not k.startswith(("DISCORD", "ANGSTDROP", "TOEGESTANE", "MAX_"))}, **(omgeving or {})})

TOKEN = "MTIzNDU2Nzg5.AbCdEf.ghijklmnopqrstuvwxyz0123456"
SL = "adk_" + "ab" * 24

m = nieuwe_map()
r = draai(m)
ok("Zonder config.env: duidelijke melding, geen crash", r.returncode != 0 and "Geen config.env" in r.stderr and "Traceback" not in r.stderr)

shutil.copy(bron / "config.voorbeeld.env", m / "config.env")
r = draai(m)
ok("Het meegeleverde config.voorbeeld.env vraagt eerst om invullen", r.returncode != 0 and "DISCORD_TOKEN" in r.stderr and "ANGSTDROP_KEY" in r.stderr and "Vul eerst" in r.stderr)

def schrijf(m, tekst): (m / "config.env").write_text(tekst, encoding="utf-8")
schrijf(m, f"DISCORD_TOKEN={TOKEN}\nANGSTDROP_URL=https://x.nl\n")
r = draai(m)
ok("Ontbrekende sleutel wordt genoemd", "ANGSTDROP_KEY" in r.stderr and "Ontbrekende" in r.stderr)
schrijf(m, f"DISCORD_TOKEN={TOKEN}\nANGSTDROP_KEY=geheim\nANGSTDROP_URL=https://x.nl\n")
ok("Sleutel zonder adk_ wordt afgekeurd", "adk_" in draai(m).stderr)
schrijf(m, f"DISCORD_TOKEN={TOKEN}\nANGSTDROP_KEY={SL}\nANGSTDROP_URL=img.x.nl\n")
ok("URL zonder https:// wordt afgekeurd", "https://" in draai(m).stderr)

# In-process: parser en prioriteit, met de map van het script (niet de huidige map)
code = r'''
import os, sys
sys.path.insert(0, sys.argv[1])
import angstdrop_bot as b
c = b.Instellingen()
print(c.token, c.basis, c.sleutel, sorted(c.gebruikers), sorted(c.rollen), c.max_mb)
'''
schrijf(m, f'# commentaar\n\nexport DISCORD_TOKEN="{TOKEN}"\n  ANGSTDROP_KEY = {SL}   # eigen sleutel\nANGSTDROP_URL=\'https://x.nl/\'\nTOEGESTANE_GEBRUIKERS=1, 2;3\nTOEGESTANE_ROLLEN=\nMAX_UPLOAD_MB=7\n')
r = subprocess.run([sys.executable, "-c", code, str(m)], cwd="/", capture_output=True, text=True, env=schoon())
ok("Parser: commentaar, export, spaties, aanhalingstekens, inline-commentaar", r.stdout.split() == [TOKEN, "https://x.nl", SL, "[1,", "2,", "3]", "[]", "7"])
r = subprocess.run([sys.executable, "-c", code, str(m)], cwd="/", capture_output=True, text=True, env={**schoon(), "ANGSTDROP_KEY": "adk_oud", "MAX_UPLOAD_MB": "1"})
ok("config.env wint van losse omgevingsvariabelen", SL in r.stdout and r.stdout.split()[-1] == "7")
schrijf(m, f"DISCORD_TOKEN={TOKEN}\nANGSTDROP_URL=https://x.nl\n")
r = subprocess.run([sys.executable, "-c", code, str(m)], cwd="/", capture_output=True, text=True, env={**schoon(), "ANGSTDROP_KEY": SL})
ok("Ontbrekende waarde valt terug op de omgeving", SL in r.stdout)
andere = m / "elders.env"; andere.write_text(f"DISCORD_TOKEN={TOKEN}\nANGSTDROP_KEY={SL}\nANGSTDROP_URL=https://y.nl\n")
r = subprocess.run([sys.executable, "-c", code, str(m)], cwd="/", capture_output=True, text=True, env={**schoon(), "ANGSTDROP_CONFIG": str(andere)})
ok("ANGSTDROP_CONFIG wijst naar een ander bestand", "https://y.nl" in r.stdout)

# Bestandsrechten
if os.name == "posix":
    schrijf(m, f"DISCORD_TOKEN={TOKEN}\nANGSTDROP_KEY={SL}\nANGSTDROP_URL=https://127.0.0.1:1\n"); os.chmod(m / "config.env", 0o644)
    r = draai(m)
    ok("Te ruime rechten geven een waarschuwing", "chmod 600" in r.stderr)

# Startscripts
ok("start.sh heeft geldige syntaxis", subprocess.run(["sh", "-n", str(bron / "start.sh")]).returncode == 0)
ok("Pakketten staan vastgepind", all("==" in l for l in (bron / "requirements.txt").read_text().splitlines() if l.strip()))
ok("config.voorbeeld.env bevat geen echte geheimen", "adk_" not in (bron / "config.voorbeeld.env").read_text().replace("begint met adk_", "") and "MT" not in "".join(l for l in (bron / "config.voorbeeld.env").read_text().splitlines() if l.startswith("DISCORD_TOKEN")))
print("\nKlaar:", "alles goed" if not fouten else f"{fouten} fout(en)")
sys.exit(1 if fouten else 0)
