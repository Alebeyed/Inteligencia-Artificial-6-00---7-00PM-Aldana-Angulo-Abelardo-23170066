import cv2, json
import numpy as np
import tensorflow as tf
from collections import deque

"""
en_vivo.py
Reconocimiento facial en tiempo real con la cámara web.
Flujo: cámara -> detector Haar (aísla el rostro) -> CNN (clasifica) -> caja + nombre + confianza.
Presiona 'q' para salir.
"""

# --- Configuración ---
UMBRAL = 0.60      # por debajo de esto se muestra "Desconocido"
SUAVIZADO = 5      # promedia las últimas N predicciones para evitar parpadeo

# Carga el modelo entrenado en Colab y los nombres de las clases (mismo orden que en el entrenamiento)
model = tf.keras.models.load_model("modelo_final.keras")
clases = json.load(open("class_names.json"))
# Detector de rostros (el mismo que se usó para recortar el dataset)
detector = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
# Guarda las últimas predicciones para promediarlas
historial = deque(maxlen=SUAVIZADO)

cap = cv2.VideoCapture(0)  # si no abre, prueba con 1
while True:
    ok, frame = cap.read()  # lee un cuadro del video
    if not ok:              # si no hay imagen, termina
        break

 # Detecta rostros en el cuadro (en escala de grises)
    gris = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    caras = detector.detectMultiScale(gris, 1.1, 5, minSize=(80, 80))

    if len(caras) > 0:
        # Procesa el rostro más grande (el más cercano a la cámara)
        x, y, w, h = max(caras, key=lambda c: c[2] * c[3])
        m = int(0.15 * w)
        x1, y1 = max(x - m, 0), max(y - m, 0)
        x2, y2 = min(x + w + m, frame.shape[1]), min(y + h + m, frame.shape[0])

        # Preprocesamiento: OpenCV usa BGR y el modelo se entrenó en RGB
        roi = cv2.cvtColor(frame[y1:y2, x1:x2], cv2.COLOR_BGR2RGB)  # BGR -> RGB
        roi = cv2.resize(roi, (224, 224)).astype("float32")
         # Predicción: vector de probabilidades, una por persona
        pred = model(roi[None], training=False).numpy()[0]
# Promedia las últimas predicciones para que la etiqueta sea estable
        historial.append(pred)
        prom = np.mean(historial, axis=0)
        idx = int(np.argmax(prom))
        conf = float(prom[idx])
        # Verde si supera el umbral, rojo si no
        if conf >= UMBRAL:
            texto, color = f"{clases[idx]} {conf*100:.0f}%", (0, 200, 0)
        else:
            texto, color = f"Desconocido {conf*100:.0f}%", (0, 0, 255)

         # Dibuja la caja delimitadora y la etiqueta sobre el video
        cv2.rectangle(frame, (x, y), (x + w, y + h), color, 2)
        cv2.putText(frame, texto, (x, max(y - 10, 20)),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)
    else:
        historial.clear()

    cv2.imshow("Reconocimiento facial - presiona Q para salir", frame)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()