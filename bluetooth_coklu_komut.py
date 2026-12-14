
import asyncio
from bleak import BleakClient

CIHAZLAR = {
    "NODE_01": "00:13:AA:00:09:C4",
    "NODE_02": "00:13:AA:00:26:FC",
    "NODE_03": "00:13:AA:00:0A:3C"
}

UUID = "0000ffe1-0000-1000-8000-00805f9b34fb"


async def main():

    for isim, adres in CIHAZLAR.items():

        print(f"\n--- {isim} TESTI ---")

        try:
            async with BleakClient(adres, timeout=30.0) as client:

                print("Baglanti basarili!")

                veri = await client.read_gatt_char(UUID)
                print("Mevcut veri:", veri.hex())

                karakteristik = client.services.get_characteristic(UUID)

                await client.write_gatt_char(
                    UUID,
                    veri,
                    response="write" in karakteristik.properties
                )

                print("Veri yazma basarili!")

                sonuc = await client.read_gatt_char(UUID)
                print("Son okunan veri:", sonuc.hex())

                if veri == sonuc:
                    print(f"{isim}: TEST BASARILI")
                else:
                    print(f"{isim}: VERI FARKLI")

        except Exception as e:
            print(f"{isim}: HATA - {e}")

    print("\nTum cihazlarin testi tamamlandi.")


if __name__ == "__main__":
    asyncio.run(main())
