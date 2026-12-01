# Televersement Wi-Fi par HTTP (POST /api/update) au lieu d'espota.
# espota demande a la carte de se reconnecter au PC, ce que le pare-feu Windows bloque ;
# ici seul le PC ouvre la connexion.
#   pio run -t upload -e ota                         -> http://baguette.local
#   pio run -t upload -e ota --upload-port 192.168.1.32
# Mot de passe d'administration : variable d'environnement BAGUETTE_PASS.
Import("env")  # noqa: F821

import base64
import os
import time
import urllib.request
import uuid


def http_upload(source, target, env):
    host = env.subst("$UPLOAD_PORT") or "baguette.local"
    url = host if host.startswith("http") else f"http://{host}"
    firmware = str(source[0])
    with open(firmware, "rb") as f:
        data = f.read()
    boundary = uuid.uuid4().hex
    body = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"firmware.bin\"\r\n"
            "Content-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(url + "/api/update", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    pw = os.environ.get("BAGUETTE_PASS")
    if pw:
        req.add_header("Authorization", "Basic " + base64.b64encode(f"admin:{pw}".encode()).decode())
    print(f"Envoi de {len(data)} octets vers {url} (baguette reveillee ?)")
    t = time.time()
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            print(r.read().decode(errors="replace"))
    except Exception as e:  # noqa: BLE001
        print(f"Echec : {e}")
        return 1
    print(f"Termine en {time.time() - t:.1f} s, la baguette redemarre.")
    return 0


env.Replace(UPLOADCMD=http_upload)  # noqa: F821
