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

# ASANSOR REFERANS NOKTASI
ASANSOR_X = 208.832
ASANSOR_Y = -237.520
ASANSOR_Z = 0.007

# Yeni koordinat sistemine donustur
noktalar[:, 0] -= ASANSOR_X
noktalar[:, 1] -= ASANSOR_Y
noktalar[:, 2] -= ASANSOR_Z

print("Asansor referansli koordinat sistemi olusturuldu!")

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


# ==========================================
# TUM BINA 3B GORUNTULEME
# ==========================================

KAT_ISIMLERI = {
    1: "Zemin Kat",
    2: "Kat 1",
    3: "Kat 2",
    4: "Kat 3"
}

plotter = pv.Plotter(window_size=(1500, 950))
plotter.set_background("white")

# 0 = Tum bina
# 1-4 = Tek kat
aktif_gorunum = 5
gorunum_tipi = "3B"


def modeli_ciz(kat):
    modeller = katlar[kat]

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

        plotter.add_mesh(
            mesh,
            style="wireframe",
            color="#5C6770",
            line_width=0.8,
            opacity=0.18,
            lighting=False
        )

    # Bluetooth dugumleri varsa goster
    if callable(globals().get("bluetooth_ekle")):
         globals()["bluetooth_ekle"](kat, modeller)


# ==========================================
# ASANSOR REFERANSI VE KOORDINAT EKSenleri
# ==========================================

def koordinat_sistemi_ekle():

    # Asansorun yeni koordinati
    merkez = (0.0, 0.0, 0.0)

    # Mor referans noktasi
    kure = pv.Sphere(
        radius=0.22,
        center=merkez
    )

    plotter.add_mesh(
        kure,
        color="#A020F0",
        smooth_shading=True,
        pickable=False
    )

    plotter.add_point_labels(
        [merkez],
        ["ASANSOR (0,0,0)"],
        font_size=13,
        text_color="white",
        fill_shape=True,
        shape_color="#692A92",
        show_points=False,
        always_visible=True,
        pickable=False
    )

    # X, Y ve Z eksenleri
    eksenler = [
        ((8, 0, 0), "#E74C3C", "X"),
        ((0, 8, 0), "#27AE60", "Y"),
        ((0, 0, 6.6), "#2874A6", "Z")
    ]

    for bitis, renk, isim in eksenler:

        cizgi = pv.Line(merkez, bitis)

        plotter.add_mesh(
            cizgi,
            color=renk,
            line_width=5,
            pickable=False
        )

        plotter.add_point_labels(
            [bitis],
            [isim],
            font_size=15,
            text_color=renk,
            show_points=False,
            always_visible=True,
            pickable=False
        )


def goster():
    plotter.clear()
    plotter.set_background("white")

    if aktif_gorunum == 5:

        # Dort kati birlikte ciz
        for kat in (1, 2, 3, 4):
            modeli_ciz(kat)

        baslik = "TUM BINA | 4 KAT"

    else:
        # Sadece secilen kati ciz
        modeli_ciz(aktif_gorunum)
        baslik = KAT_ISIMLERI[aktif_gorunum]

    plotter.add_text(
        baslik,
        position="upper_left",
        font_size=18,
        color="#19354A"
    )

    plotter.add_text(
       "1: Zemin | 2: Kat 1 | 3: Kat 2 | "
       "4: Kat 3 | 5: Tum Bina | T: Ustten | I: 3B",
       position="lower_left",
       font_size=10,
       color="#19354A"
    )

    plotter.add_axes()

    koordinat_paneli_guncelle()
    koordinat_sistemi_ekle()

    if gorunum_tipi == "Ustten":
        plotter.view_xy()
    else:
        plotter.view_isometric()

    plotter.reset_camera()
    plotter.camera.zoom(1.35)
    plotter.render()


def kat_sec(kat):
    global aktif_gorunum
    aktif_gorunum = kat
    goster()


def gorunum_sec(tip):
    global gorunum_tipi
    gorunum_tipi = tip
    goster()


# Klavye kontrolleri
for k in range(1, 6):
    plotter.add_key_event(
        str(k),
        lambda secilen=k: kat_sec(secilen)
    )

plotter.add_key_event(
    "t",
    lambda: gorunum_sec("Ustten")
)

plotter.add_key_event(
    "i",
    lambda: gorunum_sec("3B")
)



# =====================================
# ASANSOR REFERANS NOKTASI SECIMI
# =====================================

# Son secilen noktanin koordinatlari
son_koordinat = None



def koordinat_paneli_guncelle():
    if son_koordinat is None:
        yazi = (
            "SECILEN NOKTA\n"
            "X: --\n"
            "Y: --\n"
            "Z: --"
        )
    else:
        x, y, z = son_koordinat

        yazi = (
            "SECILEN NOKTA\n"
            f"X: {x:.3f} m\n"
            f"Y: {y:.3f} m\n"
            f"Z: {z:.3f} m"
        )

    # Koordinatlari sag ust kosede goster
    plotter.add_text(
        yazi,
        position="upper_right",
        font_size=11,
        color="#19354A",
        name="koordinat_paneli"
    )



def asansor_koordinati(nokta):
    global son_koordinat

    if nokta is None:
        return

    son_koordinat = tuple(float(v) for v in nokta)

    x, y, z = son_koordinat

    print(
        f"Secilen nokta: "
        f"X={x:.3f}, Y={y:.3f}, Z={z:.3f}"
    )

    koordinat_paneli_guncelle()
    plotter.render()


# =====================================
# PROGRAMI BASLAT
# =====================================

goster()

# Fareyle koordinat secme
plotter.enable_surface_point_picking(
    callback=asansor_koordinati,
    left_clicking=True,
    show_point=True,
    point_size=12,
    color="red",
    pickable_window=False
)

# 3B pencereyi ac
plotter.show()
