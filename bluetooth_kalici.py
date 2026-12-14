import asyncio
import time

from bleak import BleakClient, BleakScanner
from bluetooth_config import NODES, CHARACTERISTIC_UUID

TEST_NODES = ["NODE_01", "NODE_02"]


def log(node_id, mesaj):
    saat = time.strftime("%H:%M:%S")
    print(f"[{saat}] {node_id} | {mesaj}", flush=True)


async def kalici_baglanti(node_id, cihaz):

    while True:

        kopma = asyncio.Event()

        def baglanti_koptu(client):
            kopma.set()
            log(node_id, "BAGLANTI KOPTU - KIRMIZI")

        try:

            log(node_id, "Baglanti kuruluyor...")

            async with BleakClient(
                cihaz,
                timeout=5.0,
                disconnected_callback=baglanti_koptu
            ) as client:

                log(node_id, "BAGLANDI")

                while client.is_connected and not kopma.is_set():

                    veri = await asyncio.wait_for(
                        client.read_gatt_char(
                            CHARACTERISTIC_UUID
                        ),
                        timeout=3.0
                    )

                    log(
                        node_id,
                        f"AKTIF - YESIL | Veri: {veri.hex()}"
                    )

                    try:
                        await asyncio.wait_for(
                            kopma.wait(),
                            timeout=1.0
                        )
                    except asyncio.TimeoutError:
                        pass

        except Exception as hata:

            log(node_id, f"ERISILEMEDI - KIRMIZI | {hata}")

        log(node_id, "Yeniden baglanti denenecek")

        await asyncio.sleep(2)


async def main():

    print("\n--- KALICI BLUETOOTH BAGLANTI TESTI ---\n")

    cihazlar = await BleakScanner.discover(
    timeout=15.0
)

    gorevler = []

    for node_id in TEST_NODES:

        adres = NODES[node_id]

        cihaz = next(
            (
                c for c in cihazlar
                if c.address.upper() == adres.upper()
            ),
            None
        )

        if cihaz is None:
            log(node_id, "Tarama sirasinda bulunamadi")
            continue

        log(node_id, f"Cihaz bulundu: {adres}")

        gorevler.append(
            kalici_baglanti(node_id, cihaz)
        )

    if gorevler:
        await asyncio.gather(*gorevler)
    else:
        print("Test edilecek cihaz bulunamadi.")


if __name__ == "__main__":
    asyncio.run(main())