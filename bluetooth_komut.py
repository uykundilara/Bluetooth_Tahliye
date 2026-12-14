
import asyncio
from bleak import BleakClient

ADRES = "00:13:AA:00:09:C4"
UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


async def main():
    onay = input("Veri yazma testi baslatilsin mi? (e/h): ")

    if onay.lower() != "e":
        return

    try:
        async with BleakClient(ADRES, timeout=30.0) as client:

            print("Baglanti basarili!")

            veri = await client.read_gatt_char(UUID)
            print("Mevcut deger:", veri.hex())

            await client.write_gatt_char(
                UUID,
                veri,
                response=True
            )

            print("Veri yazma basarili!")

            yeni_veri = await client.read_gatt_char(UUID)
            print("Son okunan deger:", yeni_veri.hex())

    except Exception as e:
        print("Hata:", e)


if __name__ == "__main__":
    asyncio.run(main())
