from pathlib import Path
import numpy as np
import pyvista as pv

# OBJ dosyamız
DOSYA = Path(__file__).resolve().parent / "bina_3d.obj"

# Görünüm renkleri
RENKLER = {
    "KatYuzeyi": "#BFC7CF",      # dış/taşıyıcı yüzeyler - orta gri
    "KatAlani": "#D9DEE3",       # zemin yüzeyi - açık gri
    "OdaYuzeyi": "#F4EFE6",      # duvar/iç hacim - sıcak açık ton
    "KapiYuzeyi": "#A96F3C",     # kapılar - daha net ahşap tonu
    "PencereYuzeyi": "#4FA3D9",  # pencereler - canlı mavi
    "OdaIcYapi": "#7E8C99",      # iç detaylar - koyu gri mavi
    "BalkonYuzeyi": "#8FBFA3",   # balkon - yumuşak yeşil
}

# OBJ verilerini oku
noktalar = []
gruplar = {}
aktif_grup = "Default"

with open(DOSYA, "r", encoding="utf-8", errors="replace") as f:
    for satir in f:
        p = satir.strip().split()

        if not p:
            continue

        if p[0] == "v":
            noktalar.append([
                float(p[1]),
                float(p[2]),
                float(p[3])
            ])

        elif p[0] in ("g", "o") and len(p) > 1:
            aktif_grup = p[1]
            gruplar.setdefault(aktif_grup, [])

        elif p[0] == "f":
            yuzey = []

            for parca in p[1:]:
                indeks = int(parca.split("/")[0])

                if indeks > 0:
                    yuzey.append(indeks - 1)
                else:
                    yuzey.append(len(noktalar) + indeks)

            gruplar.setdefault(aktif_grup, []).append(yuzey)

noktalar = np.asarray(noktalar, dtype=float)

# KAT YUKSEKLIKLERINI 3.30 METREYE AYARLA

YENI_KAT_YUKSEKLIGI = 3.3
ESKI_KAT_YUKSEKLIGI = 3.0

# Tum modelin Z koordinatlarini guncelle
noktalar[:, 2] = noktalar[:, 2] * (
    YENI_KAT_YUKSEKLIGI / ESKI_KAT_YUKSEKLIGI
)

print("OBJ okundu!")
print("Nokta sayisi:", len(noktalar))
print("Bulunan gruplar:", list(gruplar))


# Katlara ait geometrileri oluştur
def kat_modeli(kat):
    sonuc = {}

    for kategori, renk in RENKLER.items():
        grup = f"{kat}_{kategori}"
        yuzeyler = gruplar.get(grup, [])

        if not yuzeyler:
            continue

        # Katın üst kapağını mümkün olduğunca gizle
        faces = []
        for yuzey in yuzeyler:
            z = noktalar[yuzey, 2]

            if kategori in ("KatYuzeyi", "OdaYuzeyi"):
                if np.all(np.abs(z - kat * 3.3) < 0.03):
                    continue

            faces.extend([len(yuzey), *yuzey])

        if not faces:
            continue

        mesh = pv.PolyData(
            noktalar,
            np.asarray(faces, dtype=np.int64)
        ).clean(point_merging=False)

        sonuc[kategori] = mesh

    return sonuc


# Kat modellerini hazırla
katlar = {
    1: kat_modeli(1),
    2: kat_modeli(2),
    3: kat_modeli(3),
    4: kat_modeli(4)
}

# BLUETOOTH MESH DUGUM KONUMLARI
# Simdilik ornek konumlar kullaniyoruz.

BLUETOOTH_KONUMLARI = {
       1: [  # Zemin Kat
        (0.40, 0.23),  # Z1
        (0.45, 0.66),  # Z2
        (0.62, 0.23),  # Z3
        (0.35, 0.45),  # Z4
        (0.68, 0.45),  # Z5
        (0.52, 0.23),  # Z6
        (0.56, 0.66),  # Z7
    ],

    2: [  # Kat 1
        (0.35, 0.53),  # K1-1
        (0.45, 0.66),  # K1-2
        (0.68, 0.53),  # K1-3
        (0.35, 0.33),  # K1-4
        (0.68, 0.33)   # K1-5
    ],

    3: [],  # Kat 2 - Henuz Bluetooth yok

    4: []   # Kat 3 - Henuz Bluetooth yok
}

# Görüntüleme penceresi
plotter = pv.Plotter(window_size=(1400, 900))
plotter.set_background("white")

aktif_kat = 1
gorunum = "3B"
KAT_ISIMLERI = {
    1: "Zemin Kat",
    2: "Kat 1",
    3: "Kat 2",
    4: "Kat 3"
}


# ===================================
# BLUETOOTH NOKTALARINI GOSTER
# ===================================

def bluetooth_ekle(kat, modeller):

    if not modeller:
        return

    # Kat modelinin sinirlarini bul
    sinirlar = [m.bounds for m in modeller.values()]

    xmin = min(b[0] for b in sinirlar)
    xmax = max(b[1] for b in sinirlar)
    ymin = min(b[2] for b in sinirlar)
    ymax = max(b[3] for b in sinirlar)
    zmax = max(b[5] for b in sinirlar)

    genislik = xmax - xmin
    derinlik = ymax - ymin

    yaricap = max(genislik, derinlik) * 0.012

    for i, (rx, ry) in enumerate(
        BLUETOOTH_KONUMLARI[kat], start=1
    ):

        x = xmin + rx * genislik
        y = ymin + ry * derinlik
        z = zmax + yaricap * 2

        # Bluetooth dugum kimligi
        if kat == 1:
            kimlik = f"Z{i}"
        else:
            kimlik = f"K{kat-1}-{i}"

        # Mavi Bluetooth noktasi
        kure = pv.Sphere(
            radius=yaricap,
            center=(x, y, z)
        )

        plotter.add_mesh(
            kure,
            color="#087BEE",
            smooth_shading=True,
            ambient=0.5
        )

        # Bluetooth isim etiketi
        plotter.add_point_labels(
            [(x, y, z + yaricap * 2)],
            [kimlik],
            font_size=13,
            text_color="white",
            fill_shape=True,
            shape_color="#174667",
            show_points=False,
            always_visible=True
        )

def goster():
    plotter.clear()
    plotter.set_background("white")

    modeller = katlar[aktif_kat]

    for kategori, mesh in modeller.items():
        plotter.add_mesh(
            mesh,
            color=RENKLER[kategori],
            opacity=1.0,
            show_edges=False,
            lighting=True,
            ambient=0.35,
            diffuse=0.75,
            specular=0.08
        )

    # ince kenar çizgileri
    for kategori, mesh in modeller.items():
        plotter.add_mesh(
            mesh,
            style="wireframe",
            color="#5C6770",
            line_width=0.8,
            opacity=0.18,
            lighting=False
        )

    # Bluetooth dugumlerini 3B modelde goster
    bluetooth_ekle(aktif_kat, modeller)

    plotter.add_text(
    f"{KAT_ISIMLERI[aktif_kat]} | {gorunum}",
    font_size=18,
    color="#19354A"
    )

    plotter.add_text(
        "1-4: Kat degistir | T: Ustten | I: 3B",
        position="lower_left",
        font_size=11,
        color="#19354A"
    )

    plotter.add_axes()

    if gorunum == "Ustten":
        plotter.view_xy()
    else:
        plotter.view_isometric()

    plotter.reset_camera()
    plotter.camera.zoom(1.45)
    plotter.render()


def kat_sec(k):
    global aktif_kat
    aktif_kat = k
    goster()


def gorunum_sec(tur):
    global gorunum
    gorunum = tur
    goster()


for k in (1, 2, 3, 4):
    plotter.add_key_event(
        str(k),
        lambda kat=k: kat_sec(kat)
    )

plotter.add_key_event(
    "t", lambda: gorunum_sec("Ustten")
)

plotter.add_key_event(
    "i", lambda: gorunum_sec("3B")
)

goster()
plotter.show()
