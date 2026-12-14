
import asyncio
from bleak import BleakClient
from datetime import datetime

ADRES = "00:13:AA:00:09:C4"
UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


def veri_geldi(sender, data):
    saat = datetime.now().strftime("%H:%M:%S")
    print(f"[{saat}] Gelen veri: {data.hex()}")


def baglanti_koptu(client):
    saat = datetime.now().strftime("%H:%M:%S")
    print(f"[{saat}] Bluetooth baglantisi kesildi!")


async def main():
    try:
        async with BleakClient(
            ADRES,
            timeout=30.0,
            disconnected_callback=baglanti_koptu
        ) as client:

            print("Baglanti basarili!")

            veri = await client.read_gatt_char(UUID)
            print("Ilk okunan veri:", veri.hex())

            await client.start_notify(UUID, veri_geldi)
            print("Bildirimler aktif.")

            for i in range(20):
                if not client.is_connected:
                    print("Baglanti erken koptu.")
                    break

                print(f"{i+1}. saniye: Baglanti aktif")
                await asyncio.sleep(1)

            if client.is_connected:
                await client.stop_notify(UUID)
                print("Test basariyla tamamlandi.")

    except Exception as e:
        print("Hata:", e)


if __name__ == "__main__":
    asyncio.run(main())
