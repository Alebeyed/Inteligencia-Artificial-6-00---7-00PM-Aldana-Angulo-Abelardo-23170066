import cv2, os
import numpy as np
""""
Recorta los rostros de las fotos originales con un detector Haar Cascade
y los guarda en 'datos_caras/' (una carpeta por persona, 224x224 px).
Estas caras recortadas son las que se usan para entrenar la CNN.
"""

# Carpeta de entrada (fotos completas) y de salida (solo rostros)
origen, destino = "fotos_originales/fotos_originales", "datos_caras"
detector = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
extensiones = (".jpg", ".jpeg", ".png", ".webp")

# Recorre cada carpeta de persona
for persona in sorted(os.listdir(origen)):
    ruta = os.path.join(origen, persona)
    if not os.path.isdir(ruta):
        continue
    os.makedirs(os.path.join(destino, persona), exist_ok=True)
    n = 0
    for nombre in sorted(os.listdir(ruta)):
        if not nombre.lower().endswith(extensiones):
            continue
        # imdecode evita problemas con acentos en rutas de Windows
        img = cv2.imdecode(np.fromfile(os.path.join(ruta, nombre), dtype=np.uint8),
                           cv2.IMREAD_COLOR)
        if img is None:
            print(f"No se pudo leer: {persona}/{nombre}")
            continue
        gris = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        caras = detector.detectMultiScale(gris, 1.1, 5, minSize=(60, 60))
        if len(caras) == 0:
            print(f"Sin cara detectada: {persona}/{nombre}")
            continue
        # Si hay varias detecciones, se queda con la más grande
        x, y, w, h = max(caras, key=lambda c: c[2] * c[3])
        m = int(0.15 * w)  # margen alrededor del rostro
        x1, y1 = max(x - m, 0), max(y - m, 0)
        x2, y2 = min(x + w + m, img.shape[1]), min(y + h + m, img.shape[0])
        cara = cv2.resize(img[y1:y2, x1:x2], (224, 224))
        n += 1
        cv2.imwrite(os.path.join(destino, persona, f"{persona}_{n:02d}.jpg"), cara)
    print(f"{persona}: {n} caras guardadas")