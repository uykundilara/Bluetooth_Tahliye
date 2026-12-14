import asyncio
import json
import threading
import time
import os
from pathlib import Path

from bleak import BleakClient, BleakScanner
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from bluetooth_config import NODES, CHARACTERISTIC_UUID

TEST_NODES = ["NODE_01", "NODE_02", "NODE_03", "NODE_04"]

durumlar = {}
bulunan_cihazlar = {}
sinyaller = {}

adresler = {NODES[n].upper(): n for n in TEST_NODES}

kilit = threading.Lock()


def durum_guncelle(node_id, durum, veri=None, hata=None):

    kayit = {
        "node": node_id,
        "mac": NODES[node_id],
        "durum": durum,
        "zaman": time.time()
    }

    if veri is not None:
        kayit["veri"] = veri

    if hata is not None:
        kayit["hata"] = hata

    with kilit:

        eski = durumlar.get(node_id, {})
        onceki = eski.get("durum")

        for alan in ("son_okuma", "son_baglanti", "son_kopma"):
            if alan in eski:
                kayit[alan] = eski[alan]

        if durum == "AKTIF":

            kayit["son_okuma"] = kayit["zaman"]

            if onceki != "AKTIF":
                kayit["son_baglanti"] = kayit["zaman"]

        elif durum == "ERISILEMEDI" and onceki == "AKTIF":

            kayit["son_kopma"] = kayit["zaman"]

        durumlar[node_id] = kayit

    if onceki != durum:

        saat = time.strftime("%H:%M:%S")

        print(
            f"[{saat}] {node_id} | {durum}",
            flush=True
        )


def cihaz_algilandi(cihaz, reklam):

    adres = cihaz.address.upper()
    node_id = adresler.get(adres)

    if node_id is None:
        return

    bulunan_cihazlar[adres] = (
        cihaz,
        time.monotonic()
    )

    with kilit:

        eski = sinyaller.get(node_id, {})

        sinyaller[node_id] = {
            "cihaz_adi": reklam.local_name
            or cihaz.name
            or eski.get("cihaz_adi"),

            "rssi": reklam.rssi,
            "rssi_zaman": time.time()
        }


async def kalici_baglanti(node_id):

    adres = NODES[node_id].upper()

    durum_guncelle(node_id, "KONTROL_EDILIYOR")

    while True:

        kayit = bulunan_cihazlar.get(adres)

        if (
            kayit is None
            or time.monotonic() - kayit[1] > 20
        ):

            durum_guncelle(
                node_id,
                "ERISILEMEDI",
                hata="Cihaz taramada bulunamadi"
            )

            await asyncio.sleep(2)
            continue

        cihaz = kayit[0]
        kopma = asyncio.Event()

        def baglanti_koptu(client):
            kopma.set()

        try:

            async with BleakClient(
                cihaz,
                timeout=5.0,
                disconnected_callback=baglanti_koptu
            ) as client:

                while (
                    client.is_connected
                    and not kopma.is_set()
                ):

                    veri = await asyncio.wait_for(
                        client.read_gatt_char(
                            CHARACTERISTIC_UUID
                        ),
                        timeout=3.0
                    )

                    durum_guncelle(
                        node_id,
                        "AKTIF",
                        veri=veri.hex()
                    )

                    try:

                        await asyncio.wait_for(
                            kopma.wait(),
                            timeout=1.0
                        )

                    except asyncio.TimeoutError:
                        pass

                durum_guncelle(
                    node_id,
                    "ERISILEMEDI",
                    hata="Bluetooth baglantisi koptu"
                )

        except Exception as hata:

            print(
                f"{node_id} | HATA: {type(hata).__name__}: {repr(hata)}",
                flush=True
            )

            durum_guncelle(
                node_id,
                "ERISILEMEDI",
                hata=f"{type(hata).__name__}: {hata}"
            )

        await asyncio.sleep(2)


async def bluetooth_takip():

    print("Bluetooth taramasi baslatiliyor...")

    async with BleakScanner(
        detection_callback=cihaz_algilandi
    ):

        await asyncio.sleep(15)

        print("Kalici baglanti sistemi baslatildi.")

        await asyncio.gather(
            *(
                kalici_baglanti(node_id)
                for node_id in TEST_NODES
            )
        )


class Sunucu(SimpleHTTPRequestHandler):

    def do_GET(self):

        if self.path == "/api/bluetooth":

            with kilit:

                sonuc = {
                    n: {
                        **d,
                        **sinyaller.get(n, {})
                    }
                    for n, d in durumlar.items()
                }

                veri = json.dumps(sonuc).encode("utf-8")

            self.send_response(200)

            self.send_header(
                "Content-Type",
                "application/json"
            )

            self.send_header(
                "Cache-Control",
                "no-store"
            )

            self.send_header(
                "Content-Length",
                str(len(veri))
            )

            self.end_headers()
            self.wfile.write(veri)

        else:

            super().do_GET()

    def log_message(self, format, *args):
        pass


def bluetooth_baslat():

    try:

        asyncio.run(bluetooth_takip())

    except Exception as hata:

        print(
            f"Bluetooth sistem hatasi: {hata}",
            flush=True
        )

        for node_id in TEST_NODES:

            durum_guncelle(
                node_id,
                "SISTEM_HATASI",
                hata=str(hata)
            )


if __name__ == "__main__":

    os.chdir(Path(__file__).resolve().parent)

    for node_id in TEST_NODES:

        durum_guncelle(
            node_id,
            "KONTROL_EDILIYOR"
        )

    sunucu = ThreadingHTTPServer(
        ("127.0.0.1", 8765),
        Sunucu
    )

    threading.Thread(
        target=bluetooth_baslat,
        daemon=True
    ).start()

    print("----------------------------------------")
    print("AFET VE ACIL DURUM KONTROL MERKEZI")
    print("Kalici Bluetooth baglanti sistemi")
    print("----------------------------------------")
    print("Sunucu: http://127.0.0.1:8765")
    print("API: http://127.0.0.1:8765/api/bluetooth")
    print("----------------------------------------")

    try:

        sunucu.serve_forever()

    except KeyboardInterrupt:

        print("Sunucu kapatildi.")

    finally:

        sunucu.server_close()