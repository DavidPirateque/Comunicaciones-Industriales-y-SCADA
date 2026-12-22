"""
Visión de máquina · conteo, clasificación por color y verificación de la marca de Abel
-------------------------------------------------------------------------------------
Cámara: Ugreen 2K (UVC) sobre la banda de salida de la celda Caín-Abel.
Para cada pieza que cruza la línea de conteo:
  1) la cuenta (seguimiento por centroide, una sola vez por pieza),
  2) clasifica su color (HSV),
  3) verifica si tiene la marca que hace Abel (trazo oscuro del marcador sobre la cara superior),
  4) envía el resultado a Node-RED (POST /api/vision) para supervisión y lógica del proceso
     (rechazo VIS_Rechazo, alarma V01, tasa de calidad, históricos).
También publica el video anotado en http://<pc>:5001/video para el Dashboard.

Instalación:  pip install opencv-python numpy flask requests
Uso:          python vision_piezas.py --cam 1
Teclas (ventana): q salir · b reaprender fondo (banda vacía) · r reiniciar conteo · s foto · m cambiar modo
"""
import argparse, json, queue, threading, time
from collections import OrderedDict
from pathlib import Path

import cv2
import numpy as np
import requests
from flask import Flask, Response

AQUI = Path(__file__).resolve().parent
CFG_POR_DEFECTO = {
    "roi": [0.05, 0.20, 0.95, 0.80],     # región de la banda (fracciones x1, y1, x2, y2 del cuadro)
    "linea": 0.55,                       # posición de la línea de conteo (fracción del ancho de la ROI)
    "direccion": "izq_der",              # sentido de avance de la banda: izq_der | der_izq | arr_aba | aba_arr
    "modo": "fondo",                     # fondo (resta de fondo) | color (piezas saturadas sobre banda gris)
    "umbral_fondo": 32, "s_min": 70, "v_min": 50,
    "area_min": 2500, "area_max": 250000,  # px² en el cuadro de proceso (ancho 960)
    "marca_v_rel": 0.55,                 # píxel "de tinta" si V < 0.55·V_mediana de la pieza
    "marca_ratio_min": 0.012,            # fracción mínima de píxeles de tinta para considerar la pieza marcada
    "ancho_proceso": 960,
}


class Seguidor:
    """Seguimiento simple por centroide (asigna IDs y detecta el cruce de la línea)."""
    def __init__(self, dist_max=120, perdida_max=12):
        self.sig, self.obj, self.perd, self.dist_max, self.perdida_max = 0, OrderedDict(), {}, dist_max, perdida_max

    def actualizar(self, dets):
        usados, salida = set(), {}
        for oid, o in list(self.obj.items()):
            mejor, dmin = None, self.dist_max
            for i, d in enumerate(dets):
                if i in usados:
                    continue
                dd = np.hypot(d["c"][0] - o["c"][0], d["c"][1] - o["c"][1])
                if dd < dmin:
                    mejor, dmin = i, dd
            if mejor is None:
                self.perd[oid] = self.perd.get(oid, 0) + 1
                if self.perd[oid] > self.perdida_max:
                    del self.obj[oid]; self.perd.pop(oid, None)
                continue
            usados.add(mejor); self.perd[oid] = 0
            d = dets[mejor]; d["prev"] = o["c"]; d["contada"] = o.get("contada", False); d["id"] = oid
            self.obj[oid] = d; salida[oid] = d
        for i, d in enumerate(dets):
            if i not in usados:
                d["id"] = self.sig; d["prev"] = d["c"]; d["contada"] = False
                self.obj[self.sig] = d; salida[self.sig] = d; self.sig += 1
        return salida


def nombre_color(h, s, v):
    if s < 45:
        return "blanco" if v > 170 else ("negro" if v < 60 else "gris")
    if h < 8 or h >= 170: return "rojo"
    if h < 22: return "naranja"
    if h < 35: return "amarillo"
    if h < 85: return "verde"
    if h < 130: return "azul"
    return "morado"


class Inspector:
    def __init__(self, args, cfg):
        self.a, self.c = args, cfg
        self.fondo = None; self.n_fondo = 0; self.acum = None
        self.seg = Seguidor()
        self.total = 0; self.marcadas = 0; self.conteo = {}
        self.cuadro = None; self.lock = threading.Lock()
        self.cola = queue.Queue(maxsize=50)
        self.fps = 0.0
        threading.Thread(target=self._enviar, daemon=True).start()

    # ---------- comunicación con Node-RED ----------
    def _enviar(self):
        while True:
            d = self.cola.get()
            try:
                requests.post(self.a.nodered + "/api/vision", json=d, timeout=1.5)
            except requests.RequestException as e:
                print("[AVISO] Node-RED no responde:", e.__class__.__name__)

    def publicar(self, d):
        try:
            self.cola.put_nowait(d)
        except queue.Full:
            pass

    # ---------- segmentación ----------
    def mascara(self, img, roi):
        x1, y1, x2, y2 = roi
        zona = img[y1:y2, x1:x2]
        if self.c["modo"] == "color":
            hsv = cv2.cvtColor(zona, cv2.COLOR_BGR2HSV)
            m = cv2.inRange(hsv, (0, self.c["s_min"], self.c["v_min"]), (180, 255, 255))
        else:
            g = cv2.GaussianBlur(zona, (7, 7), 0)          # diferencia en color (BGR), no solo en gris:
            if self.fondo is None or self.fondo.shape != g.shape:   # un bloque azul o rojo puede tener el mismo gris que la banda
                self.acum = g.astype(np.float32) if self.acum is None or self.acum.shape != g.shape else self.acum
                cv2.accumulateWeighted(g, self.acum, 0.2); self.n_fondo += 1
                if self.n_fondo >= 25:
                    self.fondo = cv2.convertScaleAbs(self.acum); print("[OK] fondo aprendido (banda vacía)")
                return None
            d = cv2.absdiff(g, self.fondo).max(axis=2)
            m = cv2.threshold(d, self.c["umbral_fondo"], 255, cv2.THRESH_BINARY)[1]
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, k, iterations=1)
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, k, iterations=3)
        return m

    def analizar_pieza(self, img, cnt, off):
        """Color dominante y verificación de la marca dentro del contorno."""
        m = np.zeros(img.shape[:2], np.uint8)
        cv2.drawContours(m, [cnt + np.array(off)], -1, 255, -1)
        interior = cv2.erode(m, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)), iterations=1)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        px = hsv[interior > 0]
        if len(px) < 50:
            return "desconocido", False, 0.0
        vmed = float(np.median(px[:, 2]))
        tinta = px[:, 2] < self.c["marca_v_rel"] * vmed
        claros = px[~tinta]
        h = float(np.median(claros[:, 0])) if len(claros) else 0
        s = float(np.median(claros[:, 1])) if len(claros) else 0
        if len(claros) and (h < 8 or h >= 170):          # el rojo cruza 0: usar media circular
            ang = claros[:, 0].astype(np.float32) * np.pi / 90
            h = (np.degrees(np.arctan2(np.sin(ang).mean(), np.cos(ang).mean())) / 2) % 180
        ratio = float(tinta.mean())
        return nombre_color(h, s, vmed), ratio >= self.c["marca_ratio_min"], ratio

    # ---------- ciclo principal ----------
    def procesar(self, frame):
        H0, W0 = frame.shape[:2]
        esc = self.c["ancho_proceso"] / W0
        img = cv2.resize(frame, (self.c["ancho_proceso"], int(H0 * esc)))
        H, W = img.shape[:2]
        r = self.c["roi"]; roi = (int(r[0] * W), int(r[1] * H), int(r[2] * W), int(r[3] * H))
        x1, y1, x2, y2 = roi
        horiz = self.c["direccion"] in ("izq_der", "der_izq")
        lx = int(x1 + self.c["linea"] * (x2 - x1)) if horiz else None
        ly = int(y1 + self.c["linea"] * (y2 - y1)) if not horiz else None
        vis = img.copy()
        m = self.mascara(img, roi)
        dets = []
        if m is not None:
            cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for c in cnts:
                a = cv2.contourArea(c)
                if self.c["area_min"] <= a <= self.c["area_max"]:
                    M = cv2.moments(c)
                    dets.append({"cnt": c, "a": a, "c": (M["m10"] / M["m00"] + x1, M["m01"] / M["m00"] + y1)})
        for oid, d in self.seg.actualizar(dets).items():
            px, py = d["prev"]; cx, cy = d["c"]
            dr = self.c["direccion"]
            cruza = (px < lx <= cx) if dr == "izq_der" else (px > lx >= cx) if dr == "der_izq" else (py < ly <= cy) if dr == "arr_aba" else (py > ly >= cy)
            if cruza and not d["contada"]:
                d["contada"] = True; self.seg.obj[oid]["contada"] = True
                color, marcada, ratio = self.analizar_pieza(img, d["cnt"], (x1, y1))
                self.total += 1; self.marcadas += int(marcada); self.conteo[color] = self.conteo.get(color, 0) + 1
                d["res"] = (color, marcada)
                self.seg.obj[oid]["res"] = d["res"]
                self.publicar({"evento": "pieza", "id": self.total, "color": color, "marcada": bool(marcada),
                               "area": int(d["a"] / esc / esc), "ratio_marca": round(ratio, 4), "confianza": 0.9, "fuente": "vision_piezas.py"})
                print(f"[PIEZA {self.total}] color={color} marca={'SI' if marcada else 'NO'} ratio={ratio:.3f}")
            res = self.seg.obj.get(oid, {}).get("res")
            bx, by, bw, bh = cv2.boundingRect(d["cnt"] + np.array([x1, y1]))
            col = (60, 60, 60) if not res else ((40, 160, 40) if res[1] else (0, 0, 220))
            cv2.rectangle(vis, (bx, by), (bx + bw, by + bh), col, 2)
            etiqueta = f"#{oid}" + (f" {res[0]} {'MARCADA' if res[1] else 'SIN MARCA'}" if res else "")
            cv2.putText(vis, etiqueta, (bx, max(15, by - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, col, 2)
        # overlay
        cv2.rectangle(vis, (x1, y1), (x2, y2), (200, 200, 200), 1)
        if horiz: cv2.line(vis, (lx, y1), (lx, y2), (0, 200, 255), 2)
        else: cv2.line(vis, (x1, ly), (x2, ly), (0, 200, 255), 2)
        q = (self.marcadas / self.total * 100) if self.total else 0
        txt = f"Piezas {self.total} | marcadas {self.marcadas} | calidad {q:.1f}% | {self.fps:.1f} fps | modo {self.c['modo']}"
        if self.c["modo"] == "fondo" and self.fondo is None: txt = "Aprendiendo fondo: deje la banda vacia..."
        cv2.rectangle(vis, (0, 0), (W, 26), (40, 40, 40), -1)
        cv2.putText(vis, txt, (8, 18), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (240, 240, 240), 1)
        with self.lock:
            self.cuadro = vis
        return vis


def abrir_camara(idx, ancho, alto):
    cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW) if hasattr(cv2, "CAP_DSHOW") else cv2.VideoCapture(idx)
    if not cap.isOpened():
        cap = cv2.VideoCapture(idx)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # la Ugreen 2K entrega MJPG a alta resolución
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, ancho); cap.set(cv2.CAP_PROP_FRAME_HEIGHT, alto)
    cap.set(cv2.CAP_PROP_FPS, 30)
    return cap


def main():
    ap = argparse.ArgumentParser(description="Inspección de piezas para el SCADA")
    ap.add_argument("--cam", type=int, default=1, help="índice de la cámara (0 = integrada, 1 = Ugreen USB)")
    ap.add_argument("--ancho", type=int, default=1920); ap.add_argument("--alto", type=int, default=1080)
    ap.add_argument("--nodered", default="http://localhost:1880")
    ap.add_argument("--puerto", type=int, default=5001, help="puerto del video MJPEG")
    ap.add_argument("--config", default=str(AQUI / "piezas_config.json"))
    ap.add_argument("--sin-ventana", action="store_true")
    a = ap.parse_args()

    cfg = dict(CFG_POR_DEFECTO)
    p = Path(a.config)
    if p.exists():
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    else:
        p.write_text(json.dumps(cfg, indent=2), encoding="utf-8"); print("[OK] configuración creada en", p)

    ins = Inspector(a, cfg)
    app = Flask(__name__)

    @app.get("/video")
    def video():
        def gen():
            while True:
                with ins.lock:
                    f = None if ins.cuadro is None else ins.cuadro.copy()
                if f is not None:
                    ok, jpg = cv2.imencode(".jpg", f, [cv2.IMWRITE_JPEG_QUALITY, 75])
                    if ok:
                        yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg.tobytes() + b"\r\n"
                time.sleep(0.07)
        return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=frame", headers={"Access-Control-Allow-Origin": "*"})

    threading.Thread(target=lambda: app.run(host="0.0.0.0", port=a.puerto, threaded=True, use_reloader=False), daemon=True).start()

    cap = None
    for idx in [a.cam] + [i for i in (0, 1, 2) if i != a.cam]:
        cap = abrir_camara(idx, a.ancho, a.alto)
        if cap.isOpened() and cap.read()[0]:
            print(f"[OK] usando la cámara {idx}"); break
        cap.release(); cap = None
    if cap is None:
        raise SystemExit("No se encontró ninguna cámara (probé 0, 1 y 2). Conecte la Ugreen y vuelva a ejecutar.")
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    nombre_cam = f"Ugreen 2K cam{a.cam} ({w}x{h})"
    print(f"[OK] {nombre_cam} · video en http://localhost:{a.puerto}/video · Node-RED {a.nodered}")
    t_hb, t_fps, n = 0, time.time(), 0
    t_malo = None                                   # vigilancia: cámara congelada, desconectada o en negro
    def reabrir(motivo):
        nonlocal cap, t_malo
        print(f"[AVISO] {motivo}: reabriendo la cámara...")
        try: cap.release()
        except Exception: pass
        time.sleep(1.0)
        for idx2 in [a.cam] + [i for i in (0, 1, 2) if i != a.cam]:
            c2 = abrir_camara(idx2, a.ancho, a.alto)
            if c2.isOpened() and c2.read()[0]:
                cap = c2; print(f"[OK] cámara {idx2} restablecida"); break
            c2.release()
        ins.fondo, ins.acum, ins.n_fondo = None, None, 0   # reaprender el fondo con la banda vacía
        t_malo = None
    while True:
        ok, frame = cap.read()
        negro = ok and frame is not None and float(frame[::16, ::16].mean()) < 4
        if not ok or negro:
            t_malo = t_malo or time.time()
            if time.time() - t_malo > 3:
                reabrir("sin imagen" if not ok else "imagen en negro"); continue
            if not ok: time.sleep(0.1); continue
        else:
            t_malo = None
        vis = ins.procesar(frame)
        n += 1
        if time.time() - t_fps >= 1:
            ins.fps = n / (time.time() - t_fps); n, t_fps = 0, time.time()
        if time.time() - t_hb > 2:
            t_hb = time.time(); ins.publicar({"evento": "estado", "fps": round(ins.fps, 1), "camara": nombre_cam})
        if not a.sin_ventana:
            cv2.imshow("Inspeccion de piezas (q para salir)", vis)
            k = cv2.waitKey(1) & 0xFF
            if k == ord("q"): break
            if k == ord("b"): ins.fondo, ins.acum, ins.n_fondo = None, None, 0
            if k == ord("r"): ins.total, ins.marcadas, ins.conteo = 0, 0, {}
            if k == ord("s"): cv2.imwrite(str(AQUI / f"foto_{int(time.time())}.jpg"), frame)
            if k == ord("m"): cfg["modo"] = "color" if cfg["modo"] == "fondo" else "fondo"
            if k == ord("c"): reabrir("reinicio manual (tecla c)")
    cap.release(); cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
