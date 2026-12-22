"""
Servidor de reconocimiento facial para el SCADA (Reto Final SCADA UNAL 2026-2)
-----------------------------------------------------------------------------
Detección: YOLOv8-face (yolov8n-face.pt)  ·  Identificación: FaceNet (keras-facenet, 512-D)
Node-RED envía la foto del operador (base64) y recibe si es un operador autorizado.

  POST /procesar_base64   {"imagen_base64": "data:image/jpeg;base64,..."}
       -> {"match": true, "nombre": "David", "distancia": 0.62, "rostros": 1, "mensaje": "..."}
  GET  /estado            -> modelos cargados y operadores registrados
  POST /recargar          -> vuelve a leer la carpeta conocidos/

Banco de rostros: carpeta  conocidos/  con fotos  Nombre_Apellido.jpg  (una o varias por persona:
David_1.jpg, David_2.jpg -> "David"). No hay que reentrenar nada: basta agregar fotos.

Instalación (Python 3.10 – 3.12 recomendado):
    pip install flask flask-cors opencv-python numpy ultralytics keras-facenet
Uso:
    python servidor_rostros.py            (puerto 5000)
"""
import base64, os, re, sys, time, threading
from pathlib import Path

import cv2
import numpy as np
from flask import Flask, jsonify, request
from flask_cors import CORS

BASE = Path(__file__).resolve().parent
MODELO_YOLO = BASE / "yolov8n-face.pt"
CARPETA = BASE / "conocidos"
UMBRAL = float(os.environ.get("UMBRAL_ROSTRO", "1.0"))   # distancia euclidiana máxima (FaceNet, embeddings L2-normalizados ~0.6–1.1)
CONF_MIN = 0.6                                           # confianza mínima de detección YOLO

app = Flask(__name__)
CORS(app)
_lock = threading.Lock()
yolo = None
facenet = None
banco = []          # [(nombre, embedding)]


def cargar_modelos():
    global yolo, facenet
    from ultralytics import YOLO
    if not MODELO_YOLO.exists():
        sys.exit(f"No se encontró {MODELO_YOLO}. Copie yolov8n-face.pt junto a este script.")
    yolo = YOLO(str(MODELO_YOLO))
    from keras_facenet import FaceNet
    facenet = FaceNet()
    print("[OK] YOLOv8-face y FaceNet cargados")


def detectar(img_rgb):
    """Devuelve cajas [x1, y1, x2, y2, conf] de rostros con confianza >= CONF_MIN."""
    r = yolo.predict(img_rgb, conf=CONF_MIN, verbose=False)[0]
    cajas = []
    for b in r.boxes:
        x1, y1, x2, y2 = [int(v) for v in b.xyxy[0].tolist()]
        cajas.append([x1, y1, x2, y2, float(b.conf[0])])
    return sorted(cajas, key=lambda c: (c[2] - c[0]) * (c[3] - c[1]), reverse=True)


def recortar(img_rgb, caja, margen=0.15):
    h, w = img_rgb.shape[:2]
    x1, y1, x2, y2 = caja[:4]
    mx, my = int((x2 - x1) * margen), int((y2 - y1) * margen)
    x1, y1, x2, y2 = max(0, x1 - mx), max(0, y1 - my), min(w, x2 + mx), min(h, y2 + my)
    return cv2.resize(img_rgb[y1:y2, x1:x2], (160, 160))


def embedding(cara_rgb):
    e = facenet.embeddings(np.expand_dims(cara_rgb, 0))[0]
    return e / (np.linalg.norm(e) + 1e-9)


def cargar_banco():
    global banco
    nuevo = []
    CARPETA.mkdir(exist_ok=True)
    for f in sorted(CARPETA.iterdir()):
        if f.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        img = cv2.imread(str(f))
        if img is None:
            continue
        rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        cajas = detectar(rgb)
        if not cajas:
            print(f"[AVISO] sin rostro en {f.name}")
            continue
        nombre = re.sub(r"[_\-\s]*\d+$", "", f.stem).replace("_", " ").strip() or f.stem
        nuevo.append((nombre, embedding(recortar(rgb, cajas[0]))))
    with _lock:
        banco = nuevo
    print(f"[OK] {len(banco)} foto(s) de {len({n for n, _ in banco})} operador(es) autorizados")


def decodificar(b64):
    if "," in b64[:100]:
        b64 = b64.split(",", 1)[1]
    arr = np.frombuffer(base64.b64decode(b64), np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("imagen inválida")
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


@app.post("/procesar_base64")
def procesar():
    t0 = time.time()
    datos = request.get_json(silent=True) or {}
    try:
        rgb = decodificar(datos.get("imagen_base64", ""))
    except Exception as e:
        return jsonify(match=False, rostros=0, mensaje=f"Imagen inválida: {e}"), 400
    cajas = detectar(rgb)
    if not cajas:
        return jsonify(match=False, rostros=0, mensaje="No se detectó ningún rostro")
    if len(cajas) > 1:
        # por seguridad solo se autentica si hay una sola persona frente a la cámara
        return jsonify(match=False, rostros=len(cajas), mensaje="Hay más de un rostro frente a la cámara")
    e = embedding(recortar(rgb, cajas[0]))
    with _lock:
        b = list(banco)
    if not b:
        return jsonify(match=False, rostros=1, mensaje="No hay operadores registrados en conocidos/")
    dist = [(float(np.linalg.norm(e - ek)), n) for n, ek in b]
    d, nombre = min(dist)
    ok = d <= UMBRAL
    return jsonify(match=ok, nombre=nombre if ok else None, distancia=round(d, 3), rostros=1,
                   confianza_deteccion=round(cajas[0][4], 3), ms=int((time.time() - t0) * 1000),
                   mensaje=f"Operador {nombre} reconocido" if ok else f"Rostro no autorizado (distancia {d:.2f} > {UMBRAL})")


@app.get("/estado")
def estado():
    return jsonify(modelos=yolo is not None and facenet is not None, umbral=UMBRAL,
                   operadores=sorted({n for n, _ in banco}), fotos=len(banco))


@app.post("/recargar")
def recargar():
    cargar_banco()
    return estado()


if __name__ == "__main__":
    cargar_modelos()
    cargar_banco()
    app.run(host="0.0.0.0", port=5000, threaded=True)
