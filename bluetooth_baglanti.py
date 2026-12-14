
import asyncio
from bleak import BleakClient

ADRES = "00:13:AA:00:09:C4"

FFE1_UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


async def main():

    print("Bluetooth cihazina baglaniliyor...")

    try:
        async with BleakClient(ADRES, timeout=30.0) as client:

            print("Baglanti basarili:", client.is_connected)

            print("\n--- CIHAZ SERVISLERI ---")

            for service in client.services:
                print(f"\nServis: {service.uuid}")

                for char in service.characteristics:
                    print(f"Karakteristik: {char.uuid}")
                    print(f"Ozellikler: {char.properties}")

            print("\n--- VERI OKUMA ---")

            char = client.services.get_characteristic(FFE1_UUID)

            if char and "read" in char.properties:
                veri = await client.read_gatt_char(char)
                print("HEX:", veri.hex())
                print("Byte:", list(veri))
            else:
                print("Okunabilir FFE1 bulunamadi.")

    except Exception as hata:
        print("Hata:", hata)


if __name__ == "__main__":
    asyncio.run(main())
