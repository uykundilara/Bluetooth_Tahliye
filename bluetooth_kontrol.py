import asyncio
from bleak import BleakClient
from bluetooth_config import NODES, CHARACTERISTIC_UUID


async def cihaz_kontrol(node_id):
    adres = NODES[node_id]

    try:
        async with BleakClient(adres, timeout=5.0) as client:
            veri = await client.read_gatt_char(
                CHARACTERISTIC_UUID
            )

            return {
                "node": node_id,
                "mac": adres,
                "durum": "AKTIF",
                "veri": veri.hex()
            }

    except Exception as hata:
        return {
            "node": node_id,
            "mac": adres,
            "durum": "ERISILEMEDI",
            "hata": str(hata)
        }


async def tum_cihazlari_kontrol_et():
    sonuclar = []

    for node_id in NODES:
        sonuc = await cihaz_kontrol(node_id)
        sonuclar.append(sonuc)

    return sonuclar


async def main():
    print("\n--- BLUETOOTH KONTROL MERKEZI ---\n")

    sonuclar = await tum_cihazlari_kontrol_et()

    for sonuc in sonuclar:
        print(f"Cihaz: {sonuc['node']}")
        print(f"MAC: {sonuc['mac']}")
        print(f"Durum: {sonuc['durum']}")
        print(f"Veri: {sonuc.get('veri', '-')}")
        print("-" * 40)


if __name__ == "__main__":
    asyncio.run(main())