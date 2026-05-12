const API = "http://localhost:5000/api";

const PAISES = [
  "Afganistán","Albania","Alemania","Andorra","Angola","Antigua y Barbuda","Arabia Saudita",
  "Argelia","Argentina","Armenia","Australia","Austria","Azerbaiyán","Bahamas","Baréin",
  "Bangladesh","Barbados","Bélgica","Belice","Benín","Bielorrusia","Bolivia",
  "Bosnia y Herzegovina","Botsuana","Brasil","Brunéi","Bulgaria","Burkina Faso","Burundi",
  "Bután","Cabo Verde","Camboya","Camerún","Canadá","Catar","Chad","Chile","China","Chipre",
  "Colombia","Comoras","Congo","Corea del Norte","Corea del Sur","Costa de Marfil",
  "Costa Rica","Croacia","Cuba","Dinamarca","Yibuti","Dominica","Ecuador","Egipto",
  "El Salvador","Emiratos Árabes Unidos","Eritrea","Eslovaquia","Eslovenia","España",
  "Estados Unidos","Estonia","Esuatini","Etiopía","Filipinas","Finlandia","Fiyi","Francia",
  "Gabón","Gambia","Georgia","Ghana","Granada","Grecia","Guatemala","Guinea","Guinea-Bisáu",
  "Guinea Ecuatorial","Guyana","Haití","Honduras","Hungría","India","Indonesia","Irak","Irán",
  "Irlanda","Islandia","Islas Marshall","Islas Salomón","Israel","Italia","Jamaica","Japón",
  "Jordania","Kazajistán","Kenia","Kirguistán","Kiribati","Kuwait","Laos","Lesoto","Letonia",
  "Líbano","Liberia","Libia","Liechtenstein","Lituania","Luxemburgo","Macedonia del Norte",
  "Madagascar","Malasia","Malaui","Maldivas","Malí","Malta","Marruecos","Mauricio",
  "Mauritania","México","Micronesia","Moldavia","Mónaco","Mongolia","Montenegro","Mozambique",
  "Myanmar","Namibia","Nauru","Nepal","Nicaragua","Níger","Nigeria","Noruega","Nueva Zelanda",
  "Omán","Países Bajos","Pakistán","Palaos","Panamá","Papúa Nueva Guinea","Paraguay","Perú",
  "Polonia","Portugal","Reino Unido","República Centroafricana","República Checa",
  "República Democrática del Congo","República Dominicana","Ruanda","Rumania","Rusia",
  "Samoa","San Cristóbal y Nieves","San Marino","San Vicente y las Granadinas","Santa Lucía",
  "Santo Tomé y Príncipe","Senegal","Serbia","Seychelles","Sierra Leona","Singapur","Siria",
  "Somalia","Sri Lanka","Sudáfrica","Sudán","Sudán del Sur","Suecia","Suiza","Surinam",
  "Tailandia","Tanzania","Tayikistán","Timor Oriental","Togo","Tonga","Trinidad y Tobago",
  "Túnez","Turkmenistán","Turquía","Tuvalu","Ucrania","Uganda","Uruguay","Uzbekistán",
  "Vanuatu","Vaticano","Venezuela","Vietnam","Yemen","Zambia","Zimbabue"
];

/* ── Llenar select de países ───────────────────────────────── */
const sel = document.getElementById("pais");
PAISES.forEach(p => {
  const o = document.createElement("option");
  o.value = p;
  o.textContent = p;
  sel.appendChild(o);
});
sel.value = "Colombia";

/* ── Variables de estado ───────────────────────────────────── */
let rnd        = null;   // número aleatorio actual
let pendingBid = null;   // paquete pendiente de confirmar

/* ── Utilidades ────────────────────────────────────────────── */
const g = id => document.getElementById(id);
const ts = () => new Date().toLocaleTimeString("es-CO");

// Primeras 3 letras del país sin tildes en mayúscula
function codPais(pais) {
  return pais
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .slice(0, 3)
    .toUpperCase();
}

// 4 iniciales: 0 si el campo está vacío
function inic(n1, n2, a1, a2) {
  return (n1 ? n1[0].toUpperCase() : "0") +
         (n2 ? n2[0].toUpperCase() : "0") +
         (a1 ? a1[0].toUpperCase() : "0") +
         (a2 ? a2[0].toUpperCase() : "0");
}

// Imprimir líneas en la terminal
function term(lines) {
  const t = g("term1");
  t.innerHTML = lines
    .map(l => `<span class="tl ${l.c || ""}">${l.t}</span>`)
    .join("");
  t.scrollTop = t.scrollHeight;
}

/* ── Vista previa del paquete en tiempo real ───────────────── */
function preview() {
  const n1 = g("n1").value.trim();
  const n2 = g("n2").value.trim();
  const a1 = g("a1").value.trim();
  const a2 = g("a2").value.trim();
  const m  = g("monto").value;
  const p  = g("pais").value;

  if (!n1 || !a1 || !m) {
    g("pkg-val").textContent = "— completa los campos —";
    rnd = null;
    return;
  }

  if (!rnd) rnd = Math.floor(Math.random() * 900) + 100;
  g("pkg-val").textContent = `${rnd}${inic(n1, n2, a1, a2)}${m}${codPais(p)}`;
}

/* ── ENVIAR transacción ────────────────────────────────────── */
async function enviar() {
  const n1 = g("n1").value.trim();
  const n2 = g("n2").value.trim();
  const a1 = g("a1").value.trim();
  const a2 = g("a2").value.trim();
  const m  = g("monto").value;
  const p  = g("pais").value;

  if (!n1) { term([{ t: "ERROR: Primer nombre requerido.", c: "cr" }]); return; }
  if (!a1) { term([{ t: "ERROR: Primer apellido requerido.", c: "cr" }]); return; }
  if (!m || Number(m) <= 0) { term([{ t: "ERROR: Monto inválido.", c: "cr" }]); return; }

  if (!rnd) rnd = Math.floor(Math.random() * 900) + 100;
  const btcId = `${rnd}${inic(n1, n2, a1, a2)}${m}${codPais(p)}`;

  term([
    { t: `[${ts()}] Generando paquete...`, c: "cb" },
    { t: `PAQUETE: ${btcId}`,              c: "cg" },
    { t: `Guardando en SQLite...`,          c: "cd" },
  ]);

  try {
    const res = await fetch(`${API}/enviar`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        primer_nombre:    n1,
        segundo_nombre:   n2 || null,
        primer_apellido:  a1,
        segundo_apellido: a2 || null,
        pais:             p,
        monto:            Number(m),
        bitcoin_id:       btcId
      })
    });
    const d = await res.json();
    if (!res.ok) throw new Error(d.error);

    term([
      { t: `[${ts()}] Transaccion enviada`, c: "cb" },
      { t: `PAQUETE: ${btcId}`,              c: "cg" },
      { t: `Registrado en DB1 (SQLite) ✓`,   c: "co" },
      { t: `Copia el paquete y pegalo en Interfaz 2`, c: "cd" },
    ]);

    rnd = null;
    loadDB1();

  } catch (e) {
    term([
      { t: `ERROR: ${e.message}`, c: "cr" },
      { t: `Verifica que server.py este corriendo.`, c: "cr" }
    ]);
  }
}

/* ── DECODIFICAR paquete ───────────────────────────────────── */
async function decodificar() {
  const bid = g("pkg-in").value.trim().toUpperCase();
  if (!bid) { alert("Ingresa un paquete."); return; }

  try {
    const res = await fetch(`${API}/validar/${encodeURIComponent(bid)}`);
    const d   = await res.json();
    const dat = d.datos || {};

    // Mostrar sección de resultado
    g("result").classList.remove("hidden");
    g("r-nombre").textContent = dat.nombre_completo || dat.primer_nombre || "No encontrado";
    g("r-monto").textContent  = (dat.monto || bid.slice(7, -3)) + " monedas";
    g("r-pais").textContent   = dat.pais || "Desconocido";
    g("r-pkg").textContent    = bid;

    const est = g("estado");
    if (d.valido) {
      est.className   = "estado e-ok";
      est.textContent = "Estado: Transaccion recibida correctamente";
      g("btn-ok").disabled = false;
      pendingBid = bid;
    } else {
      est.className   = "estado e-err";
      est.textContent = "Estado: " + d.mensaje;
      g("btn-ok").disabled = true;
      pendingBid = null;
    }

  } catch (e) {
    alert("Error de conexion: " + e.message);
  }
}

/* ── CONFIRMAR recepción ───────────────────────────────────── */
async function confirmar() {
  if (!pendingBid) return;
  g("btn-ok").disabled = true;

  try {
    await fetch(`${API}/recibir`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ bitcoin_id: pendingBid })
    });

    g("estado").className   = "estado e-ok";
    g("estado").textContent = "Confirmada y registrada en DB2 (MongoDB) ✓";
    pendingBid = null;
    loadDB2();

  } catch (e) {
    alert("Error: " + e.message);
    g("btn-ok").disabled = false;
  }
}

/* ── CARGAR tabla DB1 (SQLite — Envíos) ────────────────────── */
async function loadDB1() {
  try {
    const rows = await (await fetch(`${API}/envios`)).json();
    const el   = g("db1");

    if (!rows.length) {
      el.innerHTML = '<div class="empty">Sin registros.</div>';
      return;
    }

    el.innerHTML = `
      <table>
        <thead>
          <tr>
            <th style="width:20px">#</th>
            <th>Nombre</th>
            <th>Apellido</th>
            <th style="width:44px">País</th>
            <th style="width:38px">Monedas</th>
            <th>Paquete</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map(r => `
            <tr>
              <td>${r.id}</td>
              <td>${r.primer_nombre}${r.segundo_nombre ? " " + r.segundo_nombre : ""}</td>
              <td>${r.primer_apellido}${r.segundo_apellido ? " " + r.segundo_apellido : ""}</td>
              <td>${r.pais.slice(0, 6)}</td>
              <td>${r.monto}</td>
              <td class="mono">${r.bitcoin_id}</td>
            </tr>`).join("")}
        </tbody>
      </table>`;

  } catch {
    g("db1").innerHTML = '<div class="empty" style="color:red">Sin conexion.</div>';
  }
}

/* ── CARGAR tabla DB2 (MongoDB — Recepciones) ──────────────── */
async function loadDB2() {
  try {
    const rows = await (await fetch(`${API}/recepciones`)).json();
    const el   = g("db2");

    if (!rows.length) {
      el.innerHTML = '<div class="empty">Sin registros.</div>';
      return;
    }

    el.innerHTML = `
      <table>
        <thead>
          <tr>
            <th>Paquete</th>
            <th>Emisor</th>
            <th style="width:40px">Monto</th>
            <th style="width:45px">Estado</th>
          </tr>
        </thead>
        <tbody>
          ${rows.map(r => `
            <tr>
              <td class="mono">${r.bitcoin_id}</td>
              <td>${r.nombre_emisor}</td>
              <td>${r.monto_recibido}</td>
              <td class="${r.validacion === "OK" ? "ok" : "err"}">
                ${r.validacion === "OK" ? "✓ OK" : "✗ Err"}
              </td>
            </tr>`).join("")}
        </tbody>
      </table>`;

  } catch {
    g("db2").innerHTML = '<div class="empty" style="color:red">Sin conexion.</div>';
  }
}

/* ── Verificar conexión con el servidor al cargar ──────────── */
async function checkSrv() {
  try {
    await fetch(`${API}/envios`);
    g("srv").textContent    = "● Servidor conectado";
    g("srv").style.color    = "#7ee787";
    loadDB1();
    loadDB2();
  } catch {
    g("srv").textContent    = "● Sin conexion — inicia server.py";
    g("srv").style.color    = "#ff6b6b";
  }
}

checkSrv();