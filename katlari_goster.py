
from pathlib import Path
import numpy as np
import pyvista as pv

# 1. Bina modelini yükle
klasor = Path(__file__).resolve().parent
dosya = klasor / "bina_3d.obj"

bina = pv.read(str(dosya))

# 2. Geçici kat aralıkları
katlar = [
    ("Kat 1", 0, 3),
    ("Kat 2", 3, 6),
    ("Kat 3", 6, 9),
    ("Kat 4", 9, 12)
]

# 3. Her yüzeyin merkez yüksekliğini bul
merkezler = bina.cell_centers().points
z_degerleri = merkezler[:, 2]

# 4. Dört ayrı 3B görünüm oluştur
p = pv.Plotter(shape=(2, 2), window_size=(1400, 900))

renkler = [
    "lightblue",
    "lightgreen",
    "wheat",
    "plum"
]

for i, (kat_adi, z_min, z_max) in enumerate(katlar):

    # Kat aralığına ait yüzeyleri seç
    if i == len(katlar) - 1:
        secim = (z_degerleri >= z_min) & (z_degerleri <= z_max)
    else:
        secim = (z_degerleri >= z_min) & (z_degerleri < z_max)

    hucreler = np.where(secim)[0]
    kat_modeli = bina.extract_cells(hucreler)

    # Pencere konumu
    satir = i // 2
    sutun = i % 2
    p.subplot(satir, sutun)

    p.set_background("white")

    if kat_modeli.n_cells > 0:
        p.add_mesh(
            kat_modeli,
            color=renkler[i],
            opacity=0.85,
            show_edges=True,
            edge_color="gray",
            line_width=0.5
        )

    p.add_text(
        f"{kat_adi} | Z: {z_min}-{z_max}",
        font_size=12,
        color="black"
    )

    p.add_axes()
    p.view_isometric()
    p.reset_camera()

# 5. Görüntüleme penceresini aç
p.show()
