
import asyncio
from bleak import BleakScanner


async def bluetooth_tara():

    print("Bluetooth taramasi baslatildi...")
    print("30 saniye bekleyin...\n")

    cihazlar = await BleakScanner.discover(
        timeout=30.0,
        return_adv=True
    )

    print("\n--- TARAMA SONUCLARI ---\n")

    for adres, (cihaz, veri) in cihazlar.items():

        isim = veri.local_name or cihaz.name or "Isimsiz"

        print(f"Isim: {isim}")
        print(f"MAC Adresi: {adres}")
        print(f"RSSI: {veri.rssi} dBm")
        print("-" * 45)

    print(f"\nToplam {len(cihazlar)} farkli adres bulundu.")


if __name__ == "__main__":
    asyncio.run(bluetooth_tara())
