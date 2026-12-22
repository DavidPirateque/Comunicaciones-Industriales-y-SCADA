"""
Control por gestos para el SCADA (MediaPipe Hands)
--------------------------------------------------
Cuenta los dedos levantados y, cuando el gesto se mantiene estable ~1 s, lo envía a Node-RED.
Node-RED solo lo ejecuta si el operador habilitó "Control por gestos" en el SCADA
(y, para START/RESET, si hay un operador autenticado por rostro).

   ✊ 0 dedos = STOP   🖐 5 = START   ✌ 2 = RESET   ☝ 1 = reconocer alarmas

Instalación (Python 3.9 – 3.12):  pip install opencv-python mediapipe==0.10.14 requests
Uso:                               python vision_dedos.py --cam 0
"""
import argparse, time
import cv2
import mediapipe as mp
import requests

ap = argparse.ArgumentParser()
ap.add_argument("--cam", type=int, default=0)
ap.add_argument("--nodered", default="http://localhost:1880")
ap.add_argument("--estable", type=float, default=1.0, help="segundos que debe mantenerse el gesto")
a = ap.parse_args()
URL = a.nodered + "/api/dedos"

manos = mp.solutions.hands.Hands(max_num_hands=1, min_detection_confidence=0.7, min_tracking_confidence=0.6)
dibujo = mp.solutions.drawing_utils
cam = cv2.VideoCapture(a.cam)
COMANDO = {0: "STOP", 5: "START", 2: "RESET", 1: "RECONOCER"}
ultimo_envio, gesto_prev, desde, enviado = 0, None, time.time(), False


def contar(lm, lado):
    """Dedos levantados [pulgar, índice, medio, anular, meñique] (1 = levantado)."""
    p = lm.landmark
    d = [0] * 5
    # Pulgar: compara x de la punta (4) con la articulación (3) según la mano (imagen espejada)
    d[0] = int(p[4].x < p[3].x) if lado == "Right" else int(p[4].x > p[3].x)
    # Resto: la punta está por encima (y menor) de la articulación PIP
    for i, (punta, pip) in enumerate([(8, 6), (12, 10), (16, 14), (20, 18)], 1):
        d[i] = int(p[punta].y < p[pip].y)
    return d


while True:
    ok, img = cam.read()
    if not ok:
        print("No hay imagen de la cámara", a.cam); break
    img = cv2.flip(img, 1)
    r = manos.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    dedos, hay_mano = [0, 0, 0, 0, 0], False
    if r.multi_hand_landmarks:
        hay_mano = True
        lm = r.multi_hand_landmarks[0]
        lado = r.multi_handedness[0].classification[0].label
        dedos = contar(lm, lado)
        dibujo.draw_landmarks(img, lm, mp.solutions.hands.HAND_CONNECTIONS)
    n = sum(dedos)
    gesto = n if hay_mano else None
    if gesto != gesto_prev:
        gesto_prev, desde, enviado = gesto, time.time(), False
    estable = hay_mano and time.time() - desde >= a.estable
    # envía 3 veces por segundo; marca "estable" una sola vez por gesto
    if time.time() - ultimo_envio > 0.33 or (estable and not enviado):
        try:
            requests.post(URL, json={"dedos": dedos, "n": n, "mano": hay_mano, "estable": bool(estable and not enviado)}, timeout=0.5)
            if estable and not enviado:
                enviado = True
                print(f"Gesto estable: {n} dedo(s) -> {COMANDO.get(n, 'sin acción')}")
        except requests.RequestException:
            pass
        ultimo_envio = time.time()
    color = (0, 200, 0) if estable else (0, 200, 255)
    cv2.putText(img, f"{dedos}  {n} dedos  {COMANDO.get(n, '') if hay_mano else 'sin mano'}", (10, 30), 0, 0.8, color, 2)
    if hay_mano and not estable:
        cv2.rectangle(img, (10, 45), (10 + int(200 * min(1, (time.time() - desde) / a.estable)), 55), color, -1)
    cv2.imshow("Gestos SCADA (q para salir)", img)
    if cv2.waitKey(1) & 0xFF == ord("q"):
        break
cam.release()
cv2.destroyAllWindows()
