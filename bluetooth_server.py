import asyncio
import json
import threading
import time

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from bluetooth_kontrol import cihaz_kontrol

NODES = ["NODE_01", "NODE_02", "NODE_03"]

durumlar = {}
kilit = threading.Lock()

hata_sayilari = {node: 0 for node in NODES}


async def tek_cihaz_takip(node_id):

    while True:

        try:
            sonuc = await cihaz_kontrol(node_id)

        except Exception as hata:
            sonuc = {
                "node": node_id,
                "durum": "ERISILEMEDI",
                "hata": str(hata)
            }

        sonuc["zaman"] = time.time()

        with kilit:

            if sonuc["durum"] == "AKTIF":

                hata_sayilari[node_id] = 0
                durumlar[node_id] = sonuc

            else:

                hata_sayilari[node_id] += 1

                if hata_sayilari[node_id] >= 2:

                    durumlar[node_id] = sonuc

                elif node_id not in durumlar:

                    durumlar[node_id] = {
                        "node": node_id,
                        "durum": "KONTROL_EDILIYOR",
                        "zaman": time.time()
                    }

            print(
                node_id,
                durumlar.get(node_id),
                "Hata sayisi:",
                hata_sayilari[node_id],
                flush=True
            )

        await asyncio.sleep(1)


async def bluetooth_takip():

    await asyncio.gather(
        *(tek_cihaz_takip(node_id) for node_id in NODES)
    )


class Sunucu(SimpleHTTPRequestHandler):

    def do_GET(self):

        if self.path == "/api/bluetooth":

            with kilit:
                veri = json.dumps(durumlar).encode("utf-8")

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(veri)))
            self.end_headers()
            self.wfile.write(veri)

        else:
            super().do_GET()

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":

    sunucu = ThreadingHTTPServer(
        ("127.0.0.1", 8765), Sunucu
    )

    threading.Thread(
        target=lambda: asyncio.run(bluetooth_takip()),
        daemon=True
    ).start()

    print("Bluetooth sunucusu baslatildi.")
    print("Es zamanli Bluetooth kontrolu aktif.")
    print("http://127.0.0.1:8765/api/bluetooth")

    sunucu.serve_forever()