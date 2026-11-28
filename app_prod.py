"""Servicio productivo ligero (REST API + Web UI UPC) para el modelo ML entrenado.

Carga models/model.joblib y los datasets de referencia de outputs/ sin requerir
dependencias web adicionales (usa http.server de la biblioteca estándar de Python).

Endpoints:
    GET  /                  Interfaz interactiva UPC — Grupo 1
    GET  /assets/<archivo>  Logo UPC e imágenes de portada
    GET  /api/health        Estado operativo, metadatos del modelo y métricas oficiales
    GET  /api/samples       Registros reales del dataset consolidado para pruebas rápidas
    POST /api/predict       Predicción en vivo en toneladas a partir de las 12 features

Uso:
    python app_prod.py                # inicia en http://localhost:8501
    python app_prod.py --port 8501
"""
import argparse
import json
import mimetypes
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import joblib
import numpy as np
import pandas as pd

import config

ASSETS_DIR = config.BASE_DIR / "assets"


class ProductionModelService:
    def __init__(self):
        self.bundle = joblib.load(config.MODEL_PATH)
        self.model = self.bundle["model"]
        self.feature_columns = list(self.bundle["feature_columns"])
        self.target_col = self.bundle["target_col"]

        clean = pd.read_csv(config.clean_dataset_path())
        reg = pd.read_csv(config.regression_dataset_path())
        self.is_log_target = bool(
            not np.allclose(reg[self.target_col].to_numpy(dtype=float), clean[self.target_col].to_numpy(dtype=float))
            and np.allclose(reg[self.target_col].to_numpy(dtype=float), np.log1p(clean[self.target_col].to_numpy(dtype=float)))
        )

        self.metrics_df = pd.read_csv(config.METRICS_PATH) if config.METRICS_PATH.exists() else pd.DataFrame()
        self.fi_df = pd.read_csv(config.FEATURE_IMPORTANCE_PATH) if config.FEATURE_IMPORTANCE_PATH.exists() else pd.DataFrame()

        # Seleccionar ~18 muestras representativas (recientes por país y cultivos principales)
        combined = pd.concat([
            clean[["Pais", "Year", "Cultivo", "Agrupacion", self.target_col]].reset_index(drop=True),
            reg[self.feature_columns].reset_index(drop=True),
        ], axis=1)
        latest = combined[combined["Year"] >= 2022].sort_values(self.target_col, ascending=False)
        picks = []
        for pais, grp in latest.groupby("Pais"):
            picks.append(grp.head(3))
        sample_df = pd.concat(picks, ignore_index=True) if picks else combined.head(18)

        self.samples = []
        for idx, row in sample_df.iterrows():
            feats = {c: round(float(row[c]), 4) for c in self.feature_columns}
            self.samples.append({
                "id": int(idx),
                "label": f"{row['Pais']} | {row['Cultivo']} ({int(row['Year'])})",
                "pais": str(row["Pais"]),
                "anio": int(row["Year"]),
                "cultivo": str(row["Cultivo"]),
                "grupo": str(row["Agrupacion"]),
                "real_t": round(float(row[self.target_col]), 2),
                "features": feats,
            })

    def health(self) -> dict:
        holdout = {}
        if not self.metrics_df.empty:
            sub = self.metrics_df[self.metrics_df["Conjunto"] == "Validacion_holdout_seleccion"]
            if not sub.empty:
                r = sub.iloc[0]
                holdout = {
                    "r2": round(float(r["R2"]), 4),
                    "rmse_t": round(float(r["RMSE"]), 2),
                    "n_validacion": int(r["N_Registros"]),
                }
        top_fi = []
        if not self.fi_df.empty:
            for _, r in self.fi_df.head(6).iterrows():
                top_fi.append({"feature": str(r["Feature"]), "importancia": round(float(r["Importancia"]) * 100, 2)})
        return {
            "status": "online",
            "model_name": self.bundle.get("model_name"),
            "params": self.bundle.get("params"),
            "trained_at": self.bundle.get("trained_at"),
            "n_train_rows": self.bundle.get("n_train_rows"),
            "feature_columns": self.feature_columns,
            "target_scale": "log1p->expm1" if self.is_log_target else "toneladas",
            "versions": self.bundle.get("versions", {}),
            "holdout_metrics": holdout,
            "top_features": top_fi,
            "server_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def predict(self, features: dict) -> dict:
        row = {}
        for col in self.feature_columns:
            val = features.get(col, 0.0)
            row[col] = float(val) if val not in (None, "") else 0.0
        X = pd.DataFrame([row], columns=self.feature_columns)
        raw_pred = float(np.asarray(self.model.predict(X), dtype=float)[0])
        pred_t = float(np.expm1(raw_pred)) if self.is_log_target else raw_pred
        pred_t = max(0.0, pred_t)
        return {
            "produccion_predicha_t": round(pred_t, 2),
            "model_name": self.bundle.get("model_name"),
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "inputs_received": row,
        }


HTML_PAGE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>UPC — Predictor Productivo ML | BPA Grupo 1</title>
<style>
  :root {
    --upc-red: #D8261E;
    --upc-red-dark: #9E1B15;
    --charcoal: #171C23;
    --agro: #1E7A56;
    --bg: #F4F5F7;
    --card: #FFFFFF;
    --border: #DCE1E8;
    --muted: #5B6573;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: "Segoe UI", system-ui, sans-serif; background: var(--bg); color: #1E242B; }
  .top-bar { height: 6px; background: var(--upc-red); }
  header {
    background: var(--card); border-bottom: 1px solid var(--border);
    padding: 14px 28px; display: flex; align-items: center; justify-content: space-between; gap: 20px;
  }
  .brand { display: flex; align-items: center; gap: 18px; }
  .brand img { height: 48px; width: auto; }
  .brand h1 { margin: 0; font-family: Georgia, serif; font-size: 20px; color: var(--charcoal); }
  .brand p { margin: 2px 0 0; font-size: 12px; color: var(--muted); }
  .badge { background: #E7F5EE; color: var(--agro); border: 1px solid #B7E4CE; padding: 6px 12px; border-radius: 999px; font-weight: 600; font-size: 12px; }
  main { max-width: 1200px; margin: 22px auto; padding: 0 20px 40px; display: grid; grid-template-columns: 1.35fr 1fr; gap: 20px; }
  .card { background: var(--card); border: 1px solid var(--border); border-radius: 10px; padding: 18px 20px; box-shadow: 0 2px 8px rgba(23,28,35,0.05); }
  h2 { margin: 0 0 12px; font-size: 15px; color: var(--charcoal); border-left: 4px solid var(--upc-red); padding-left: 10px; }
  .controls { display: flex; gap: 10px; align-items: center; margin-bottom: 14px; flex-wrap: wrap; }
  select, input[type="number"] {
    padding: 8px 10px; border: 1px solid var(--border); border-radius: 6px; font-size: 13px; background: #fff;
  }
  select { flex: 1; min-width: 240px; }
  .grid-inputs { display: grid; grid-template-columns: 1fr 1fr; gap: 10px 14px; }
  .field label { display: block; font-size: 11.5px; font-weight: 600; color: var(--muted); margin-bottom: 4px; }
  .field input { width: 100%; }
  .btn {
    background: var(--upc-red); color: #fff; border: none; border-radius: 6px;
    padding: 10px 18px; font-weight: 600; font-size: 13.5px; cursor: pointer;
  }
  .btn:hover { background: var(--upc-red-dark); }
  .btn-sec { background: var(--charcoal); }
  .result-box {
    background: linear-gradient(135deg, #171C23 0%, #242E3B 100%);
    color: #fff; border-radius: 10px; padding: 20px; margin-bottom: 16px;
  }
  .result-label { font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: #CBD5E1; }
  .result-val { font-size: 34px; font-weight: 700; color: #4ADE80; margin: 6px 0; font-family: "DIN", "Segoe UI", sans-serif; }
  .meta-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; margin-top: 12px; }
  .kpi { background: #F8F9FB; border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px; }
  .kpi .k { font-size: 11px; color: var(--muted); font-weight: 600; }
  .kpi .v { font-size: 16px; font-weight: 700; color: var(--charcoal); margin-top: 3px; }
  pre { background: #0F172A; color: #E2E8F0; padding: 12px; border-radius: 8px; font-size: 11.5px; overflow: auto; max-height: 200px; }
  .team { margin-top: 14px; font-size: 12px; color: var(--muted); line-height: 1.55; }
  @media (max-width: 900px) { main { grid-template-columns: 1fr; } }
</style>
</head>
<body>
  <div class="top-bar"></div>
  <header>
    <div class="brand">
      <img src="/assets/logo_upc.png" alt="Logo UPC" />
      <div>
        <h1>Entorno Productivo ML — Predicción de Producción Agrícola</h1>
        <p>Universidad Peruana de Ciencias Aplicadas (UPC) • Business Predictive Analytics (SI709) • Grupo 1</p>
      </div>
    </div>
    <span class="badge" id="statusBadge">● Cargando modelo...</span>
  </header>

  <main>
    <section class="card">
      <h2>1. Simulación y Predicción en Vivo (12 Features del Modelo Ganador)</h2>
      <div class="controls">
        <select id="sampleSelect"></select>
        <button class="btn btn-sec" onclick="loadSelectedSample()">Cargar caso real</button>
        <button class="btn" onclick="runPredict()">Ejecutar Predicción ML</button>
      </div>
      <div class="grid-inputs" id="inputsGrid"></div>
    </section>

    <section class="card">
      <h2>2. Salida del Modelo en Producción</h2>
      <div class="result-box">
        <div class="result-label">Producción Agrícola Predicha (model.joblib)</div>
        <div class="result-val" id="predValue">— t</div>
        <div id="compareInfo" style="font-size:12.5px;color:#E2E8F0;">Selecciona un caso real o ingresa valores y pulsa "Ejecutar Predicción ML".</div>
      </div>

      <div class="meta-grid">
        <div class="kpi"><div class="k">MODELO ACTIVO</div><div class="v" id="kModel">—</div></div>
        <div class="kpi"><div class="k">R² HOLD-OUT OFICIAL</div><div class="v" id="kR2" style="color:var(--agro)">—</div></div>
        <div class="kpi"><div class="k">RMSE HOLD-OUT</div><div class="v" id="kRmse">—</div></div>
        <div class="kpi"><div class="k">ENTRENADO EN</div><div class="v" id="kDate">—</div></div>
      </div>

      <h2 style="margin-top:16px;">3. Contrato REST API (POST /api/predict)</h2>
      <pre id="apiLog">{ "status": "Listo para recibir solicitudes POST /api/predict" }</pre>

      <div class="team">
        <strong>Grupo 1 — UPC (NRC 9329):</strong> Aviles Sanchez C. • Curilla Vera J. • García Tina C. • Henostroza Ruiz M. • Quispe Ayllon Y.
      </div>
    </section>
  </main>

<script>
let HEALTH = null;
let SAMPLES = [];
let CURRENT_REAL = null;

function fmtNum(n) {
  return Number(n).toLocaleString('es-PE', { maximumFractionDigits: 2 });
}

async function init() {
  const [hRes, sRes] = await Promise.all([fetch('/api/health'), fetch('/api/samples')]);
  HEALTH = await hRes.json();
  SAMPLES = await sRes.json();

  document.getElementById('statusBadge').textContent = `● Online • ${HEALTH.model_name}`;
  document.getElementById('kModel').textContent = HEALTH.model_name.split(' ')[0];
  if (HEALTH.holdout_metrics && HEALTH.holdout_metrics.r2 != null) {
    document.getElementById('kR2').textContent = (HEALTH.holdout_metrics.r2 * 100).toFixed(2) + '%';
    document.getElementById('kRmse').textContent = fmtNum(HEALTH.holdout_metrics.rmse_t) + ' t';
  }
  document.getElementById('kDate').textContent = HEALTH.trained_at;

  const sel = document.getElementById('sampleSelect');
  SAMPLES.forEach((s, idx) => {
    const opt = document.createElement('option');
    opt.value = idx;
    opt.textContent = `${s.label} — Real: ${fmtNum(s.real_t)} t`;
    sel.appendChild(opt);
  });

  const grid = document.getElementById('inputsGrid');
  HEALTH.feature_columns.forEach((col, i) => {
    const div = document.createElement('div');
    div.className = 'field';
    div.innerHTML = `<label for="f_${i}">${col}</label><input id="f_${i}" data-col="${col}" type="number" step="any" value="0" />`;
    grid.appendChild(div);
  });

  if (SAMPLES.length > 0) {
    loadSelectedSample();
    runPredict();
  }
}

function loadSelectedSample() {
  const idx = Number(document.getElementById('sampleSelect').value || 0);
  const s = SAMPLES[idx];
  if (!s) return;
  CURRENT_REAL = s;
  document.querySelectorAll('#inputsGrid input').forEach(inp => {
    const col = inp.dataset.col;
    inp.value = s.features[col] ?? 0;
  });
}

async function runPredict() {
  const payload = {};
  document.querySelectorAll('#inputsGrid input').forEach(inp => {
    payload[inp.dataset.col] = parseFloat(inp.value || '0');
  });
  const res = await fetch('/api/predict', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ features: payload })
  });
  const data = await res.json();
  document.getElementById('predValue').textContent = fmtNum(data.produccion_predicha_t) + ' t';
  if (CURRENT_REAL) {
    const diff = data.produccion_predicha_t - CURRENT_REAL.real_t;
    const pct = CURRENT_REAL.real_t > 0 ? (diff / CURRENT_REAL.real_t * 100) : 0;
    document.getElementById('compareInfo').textContent =
      `Referencia (${CURRENT_REAL.label}): Real ${fmtNum(CURRENT_REAL.real_t)} t | Desviación: ${diff >= 0 ? '+' : ''}${fmtNum(diff)} t (${pct >= 0 ? '+' : ''}${pct.toFixed(1)}%)`;
  }
  document.getElementById('apiLog').textContent = JSON.stringify(data, null, 2);
}

init();
</script>
</body>
</html>
"""


def make_handler(service: ProductionModelService):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code: int, body: bytes, content_type: str):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, code: int, obj):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def do_OPTIONS(self):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.end_headers()

        def do_GET(self):
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                self._send(200, HTML_PAGE.encode("utf-8"), "text/html; charset=utf-8")
            elif path == "/api/health":
                self._send_json(200, service.health())
            elif path == "/api/samples":
                self._send_json(200, service.samples)
            elif path.startswith("/assets/"):
                fname = Path(path).name
                fpath = ASSETS_DIR / fname
                if fpath.exists() and fpath.is_file():
                    mime = mimetypes.guess_type(str(fpath))[0] or "application/octet-stream"
                    self._send(200, fpath.read_bytes(), mime)
                else:
                    self._send_json(404, {"error": "Asset no encontrado"})
            else:
                self._send_json(404, {"error": f"Ruta no encontrada: {path}"})

        def do_POST(self):
            path = urlparse(self.path).path
            if path == "/api/predict":
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                    raw = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
                    body = json.loads(raw)
                    feats = body.get("features", body)
                    self._send_json(200, service.predict(feats))
                except Exception as exc:
                    self._send_json(400, {"error": str(exc)})
            else:
                self._send_json(404, {"error": f"Ruta POST no encontrada: {path}"})

        def log_message(self, fmt, *args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser(description="Servicio productivo ML UPC — BPA Grupo 1")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8501)
    args = parser.parse_args()

    service = ProductionModelService()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(service))
    print(f"Predictor productivo UPC listo en http://{args.host}:{args.port} (modelo: {service.bundle.get('model_name')})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
