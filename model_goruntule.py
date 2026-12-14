
from pathlib import Path
import pyvista as pv

# 1. OBJ dosyasını bul
klasor = Path(__file__).resolve().parent
dosya = klasor / "bina_3d.obj"

# 2. Üç boyutlu modeli oku
bina = pv.read(str(dosya))

# 3. Model bilgilerini yazdır
print("Model başarıyla yüklendi!")
print("Nokta sayısı:", bina.n_points)
print("Hücre sayısı:", bina.n_cells)
print("Koordinat sınırları:", bina.bounds)

# 4. Görselleştirme penceresi oluştur
p = pv.Plotter()

# Binayı çiz
p.add_mesh(
    bina,
    color="lightgray",
    opacity=0.8,
    show_edges=True,
    edge_color="gray",
    line_width=0.4
)

# Koordinatları göster
p.add_axes()
p.show_grid()

# Kamera
p.view_isometric()
p.reset_camera()

# Başlık
p.add_text(
    "Bluetooth Mesh - 3B Bina Modeli",
    font_size=12
)

# Pencereyi aç
p.show() 