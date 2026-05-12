"""
SERVIDOR BACKEND — SISTEMA BLOCKCHAIN TRANSACCIONAL
====================================================

BASE DE DATOS 1 → SQLite  (db_envios.sqlite)      ← Registro de ENVÍOS
BASE DE DATOS 2 → MongoDB (blockchain_db)          ← Registro de RECEPCIONES

Por qué dos tecnologías distintas:
  • SQLite   = base de datos RELACIONAL (tablas, filas, SQL estándar)
  • MongoDB  = base de datos NoSQL      (documentos JSON, sin esquema fijo)

Requisitos:
  pip install flask flask-cors pymongo
  MongoDB Community Server corriendo en localhost:27017

Ejecutar: python server.py
URL:      http://localhost:5000
"""

from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import sqlite3, unicodedata, re
from datetime import datetime

# ── Importar PyMongo (cliente de MongoDB) ──────────────────────
from pymongo import MongoClient
from bson import ObjectId

app = Flask(__name__, static_folder="static")
CORS(app)


# ═══════════════════════════════════════════════════════════════
# BASE DE DATOS 1: SQLite — Registro de Envíos
# Archivo local: db_envios.sqlite
# Tecnología: Relacional (SQL)
# ═══════════════════════════════════════════════════════════════

DB_SQLITE = "db_envios.sqlite"

def sqlite_conn():
    conn = sqlite3.connect(DB_SQLITE)
    conn.row_factory = sqlite3.Row   # permite acceder por nombre de columna
    return conn

def init_sqlite():
    """Crea la tabla 'envios' si no existe."""
    conn = sqlite3.connect(DB_SQLITE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS envios (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            primer_nombre    TEXT    NOT NULL,
            segundo_nombre   TEXT,
            primer_apellido  TEXT    NOT NULL,
            segundo_apellido TEXT,
            pais             TEXT    NOT NULL,
            monto            REAL    NOT NULL,
            bitcoin_id       TEXT    NOT NULL UNIQUE,
            timestamp        TEXT    NOT NULL
        );
    """)
    conn.commit()
    conn.close()
    print(f"  [SQLite]   ✓ {DB_SQLITE} — tabla 'envios' lista")


# ═══════════════════════════════════════════════════════════════
# BASE DE DATOS 2: MongoDB — Registro de Recepciones
# Servidor: localhost:27017
# Base: blockchain_db   Colección: recepciones
# Tecnología: NoSQL (documentos BSON/JSON)
# ═══════════════════════════════════════════════════════════════

MONGO_URI        = "mongodb://localhost:27017/"
MONGO_DB         = "blockchain_db"
MONGO_COLLECTION = "recepciones"

_mongo_client = None

def mongo_col():
    """
    Retorna la colección 'recepciones' de MongoDB.
    Crea la conexión una sola vez (singleton).
    """
    global _mongo_client
    if _mongo_client is None:
        _mongo_client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    return _mongo_client[MONGO_DB][MONGO_COLLECTION]

def init_mongo():
    """Verifica que MongoDB esté accesible."""
    try:
        mongo_col().database.client.admin.command("ping")
        print(f"  [MongoDB]  ✓ {MONGO_URI}{MONGO_DB} — colección '{MONGO_COLLECTION}' lista")
    except Exception as e:
        print(f"  [MongoDB]  ✗ No se pudo conectar: {e}")
        print("             Asegúrate de que MongoDB esté corriendo (mongod).")


# ═══════════════════════════════════════════════════════════════
# HELPERS: Codificación / Decodificación del paquete blockchain
# ═══════════════════════════════════════════════════════════════

def construir_iniciales(n1, n2, a1, a2) -> str:
    """
    4 iniciales según las reglas del enunciado:
      Posición 1: primer nombre     (0 si no existe)
      Posición 2: segundo nombre    (0 si no existe)
      Posición 3: primer apellido   (0 si no existe)
      Posición 4: segundo apellido  (0 si no existe)
    """
    return (
        (n1[0].upper() if n1 else "0") +
        (n2[0].upper() if n2 else "0") +
        (a1[0].upper() if a1 else "0") +
        (a2[0].upper() if a2 else "0")
    )

def codigo_pais(pais: str) -> str:
    """Primeras 3 letras del país en mayúscula, sin tildes."""
    norm = unicodedata.normalize("NFD", pais)
    limpio = "".join(c for c in norm if unicodedata.category(c) != "Mn")
    return limpio[:3].upper()

def decodificar_paquete(bid: str) -> dict:
    """
    Decodifica el paquete con formato:
      [3 dígitos aleatorios][4 iniciales][monto variable][3 letras país]
    """
    if len(bid) < 10:
        return {"error": "Paquete demasiado corto (mínimo 10 caracteres)"}

    nnn      = bid[:3]
    iniciales = bid[3:7]
    ccc      = bid[-3:]
    monto_str = bid[7:-3]

    if not nnn.isdigit():
        return {"error": f"Los primeros 3 caracteres deben ser dígitos, se recibió: '{nnn}'"}
    if not re.match(r"^[A-Z0]{4}$", iniciales):
        return {"error": f"Las 4 iniciales deben ser letras mayúsculas o 0, se recibió: '{iniciales}'"}
    if not ccc.isalpha():
        return {"error": f"Las últimas 3 letras deben ser el código de país, se recibió: '{ccc}'"}
    if not re.match(r"^\d+(\.\d+)?$", monto_str):
        return {"error": f"El monto extraído no es numérico: '{monto_str}'"}

    return {
        "nnn":       nnn,
        "iniciales": iniciales,
        "monto":     float(monto_str),
        "ccc":       ccc.upper()
    }

def validar_paquete(bid: str) -> dict:
    """
    Busca el paquete en SQLite (DB1) y verifica que los datos
    decodificados coincidan con los datos originales.
    Validaciones:
      1. Existencia del paquete
      2. Integridad de iniciales
      3. Coincidencia de monto
      4. Coincidencia de país
    """
    dec = decodificar_paquete(bid)
    if "error" in dec:
        return {"valido": False, "mensaje": dec["error"], "datos": None}

    # Buscar en DB1 (SQLite)
    conn = sqlite_conn()
    row  = conn.execute("SELECT * FROM envios WHERE bitcoin_id = ?", (bid,)).fetchone()
    conn.close()

    if not row:
        return {
            "valido":  False,
            "mensaje": "Paquete no encontrado en la base de datos de envíos (DB1 SQLite)",
            "datos":   None
        }

    row = dict(row)

    # Verificar los 3 componentes
    inic_esp = construir_iniciales(
        row["primer_nombre"], row["segundo_nombre"],
        row["primer_apellido"], row["segundo_apellido"]
    )
    ccc_esp = codigo_pais(row["pais"])
    errores = []

    if dec["iniciales"] != inic_esp:
        errores.append(f"Iniciales: paquete='{dec['iniciales']}' esperado='{inic_esp}'")
    if abs(dec["monto"] - float(row["monto"])) > 0.001:
        errores.append(f"Monto: paquete={dec['monto']} esperado={row['monto']}")
    if dec["ccc"] != ccc_esp:
        errores.append(f"País: paquete='{dec['ccc']}' esperado='{ccc_esp}'")

    if errores:
        return {"valido": False, "mensaje": " | ".join(errores), "datos": row}

    nombre_completo = " ".join(filter(None, [
        row["primer_nombre"], row["segundo_nombre"],
        row["primer_apellido"], row["segundo_apellido"]
    ]))

    return {
        "valido":  True,
        "mensaje": "Transacción recibida correctamente",
        "datos":   {**row, "nombre_completo": nombre_completo,
                    "iniciales": inic_esp, "ccc": ccc_esp}
    }


# ═══════════════════════════════════════════════════════════════
# RUTAS ESTÁTICAS
# ═══════════════════════════════════════════════════════════════

@app.route("/")
def index():
    return send_from_directory("static", "index.html")


# ═══════════════════════════════════════════════════════════════
# API — REGISTRAR ENVÍO → guarda en SQLite (DB1)
# POST /api/enviar
# ═══════════════════════════════════════════════════════════════

@app.route("/api/enviar", methods=["POST"])
def api_enviar():
    d = request.get_json() or {}

    for campo in ["primer_nombre", "primer_apellido", "pais", "monto", "bitcoin_id"]:
        if not d.get(campo):
            return jsonify({"error": f"Campo requerido faltante: {campo}"}), 400

    try:
        conn = sqlite_conn()
        conn.execute("""
            INSERT INTO envios
                (primer_nombre, segundo_nombre, primer_apellido, segundo_apellido,
                 pais, monto, bitcoin_id, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            d["primer_nombre"],
            d.get("segundo_nombre") or None,
            d["primer_apellido"],
            d.get("segundo_apellido") or None,
            d["pais"],
            float(d["monto"]),
            d["bitcoin_id"],
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()
        conn.close()
        return jsonify({
            "ok":      True,
            "mensaje": "Registrado en DB1 — SQLite (db_envios.sqlite)",
            "db":      "SQLite"
        }), 201

    except sqlite3.IntegrityError:
        return jsonify({"error": "Este paquete ya fue registrado (bitcoin_id duplicado)"}), 409


# ═══════════════════════════════════════════════════════════════
# API — REGISTRAR RECEPCIÓN → guarda en MongoDB (DB2)
# POST /api/recibir
# ═══════════════════════════════════════════════════════════════

@app.route("/api/recibir", methods=["POST"])
def api_recibir():
    bid = (request.get_json() or {}).get("bitcoin_id", "").strip()
    if not bid:
        return jsonify({"error": "Se requiere el campo bitcoin_id"}), 400

    # Validar contra DB1 (SQLite)
    resultado = validar_paquete(bid)

    # Construir documento para MongoDB
    d = resultado.get("datos") or {}
    documento = {
        "bitcoin_id":     bid,
        "nombre_emisor":  d.get("nombre_completo") or d.get("primer_nombre", "Desconocido"),
        "pais_origen":    d.get("pais", "Desconocido"),
        "monto_recibido": float(d.get("monto", 0)),
        "iniciales":      d.get("iniciales", "----"),
        "codigo_pais":    d.get("ccc", "---"),
        "validacion":     "OK" if resultado["valido"] else resultado["mensaje"],
        "valido":         resultado["valido"],
        "timestamp":      datetime.now().isoformat()
    }

    try:
        col = mongo_col()
        insert_result = col.insert_one(documento)
        mongo_id = str(insert_result.inserted_id)
    except Exception as e:
        return jsonify({"error": f"Error al guardar en MongoDB: {str(e)}"}), 500

    status = 200 if resultado["valido"] else 422
    return jsonify({**resultado, "mongo_id": mongo_id, "db": "MongoDB"}), status


# ═══════════════════════════════════════════════════════════════
# API — SOLO VALIDAR (sin guardar)
# GET /api/validar/<bitcoin_id>
# ═══════════════════════════════════════════════════════════════

@app.route("/api/validar/<bid>", methods=["GET"])
def api_validar(bid):
    return jsonify(validar_paquete(bid))


# ═══════════════════════════════════════════════════════════════
# API — LEER DB1: todos los envíos (SQLite)
# GET /api/envios
# ═══════════════════════════════════════════════════════════════

@app.route("/api/envios", methods=["GET"])
def api_envios():
    conn = sqlite_conn()
    rows = conn.execute("SELECT * FROM envios ORDER BY id DESC").fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


# ═══════════════════════════════════════════════════════════════
# API — LEER DB2: todos los recepciones (MongoDB)
# GET /api/recepciones
# ═══════════════════════════════════════════════════════════════

@app.route("/api/recepciones", methods=["GET"])
def api_recepciones():
    try:
        col  = mongo_col()
        docs = list(col.find({}, {"_id": 0}).sort("timestamp", -1))
        return jsonify(docs)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ═══════════════════════════════════════════════════════════════
# API — ESTADO DE AMBAS BASES DE DATOS
# GET /api/estado
# ═══════════════════════════════════════════════════════════════

@app.route("/api/estado", methods=["GET"])
def api_estado():
    estado = {}

    # SQLite
    try:
        conn = sqlite_conn()
        total_sqlite = conn.execute("SELECT COUNT(*) FROM envios").fetchone()[0]
        conn.close()
        estado["db1_sqlite"] = {"ok": True, "registros": total_sqlite, "archivo": DB_SQLITE}
    except Exception as e:
        estado["db1_sqlite"] = {"ok": False, "error": str(e)}

    # MongoDB
    try:
        col = mongo_col()
        total_mongo = col.count_documents({})
        estado["db2_mongodb"] = {"ok": True, "registros": total_mongo,
                                  "uri": MONGO_URI, "db": MONGO_DB}
    except Exception as e:
        estado["db2_mongodb"] = {"ok": False, "error": str(e)}

    return jsonify(estado)


# ═══════════════════════════════════════════════════════════════
# INICIO DEL SERVIDOR
# ═══════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("\n📦 Sistema Blockchain Transaccional")
    print("=" * 45)
    print("Inicializando bases de datos...\n")
    init_sqlite()
    init_mongo()
    print("\n🔗 Servidor en http://localhost:5000\n")
    app.run(debug=True, port=5000)
