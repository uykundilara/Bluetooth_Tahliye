
import asyncio
from bleak import BleakClient

CIHAZLAR = {
    "NODE_01": "00:13:AA:00:09:C4",
    "NODE_02": "00:13:AA:00:26:FC",
    "NODE_03": "00:13:AA:00:0A:3C"
}

UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


async def main():

    baglantilar = {}

    try:
        for isim, adres in CIHAZLAR.items():

            print(f"\n{isim} baglaniyor...")

            client = BleakClient(adres, timeout=30.0)

            try:
                await client.connect()
                baglantilar[isim] = client

                print(f"{isim}: Baglanti basarili!")

                veri = await client.read_gatt_char(UUID)
                print(f"{isim}: Okunan veri = {veri.hex()}")

            except Exception as e:
                print(f"{isim}: Hata = {e}")

        print("\n--- COKLU BAGLANTI TESTI ---")

        for i in range(20):

            print(f"\n{i+1}. saniye")

            for isim, client in baglantilar.items():

                if client.is_connected:
                    print(f"{isim}: AKTIF")
                else:
                    print(f"{isim}: BAGLANTI KOPTU")

            await asyncio.sleep(1)

    finally:
        for isim, client in baglantilar.items():
            if client.is_connected:
                await client.disconnect()

        print("\nTest tamamlandi.")


if __name__ == "__main__":
    asyncio.run(main())
