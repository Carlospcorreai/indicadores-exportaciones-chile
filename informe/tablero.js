/* Tablero de exportaciones. El cálculo está separado del dibujo para poder probarlo. */
const calculo = (() => {
  const suma = (filas, i) => filas.reduce((s, f) => s + f[i], 0);

  /* Serie de una selección de productos: valor FOB (nominal), IVU encadenado (Fisher) y
     valor deflactado (real), que es el valor FOB dividido por el IVU.
     Las cuatro sumas de cada producto se agregan antes de aplicar la fórmula.
     conAtipicos: usa todos los registros, también los atípicos. */
  function serie(datos, productos, conAtipicos, base) {
    const n = datos.anios.length;
    const nominal = datos.anios.map((_, t) => productos.reduce((s, p) => s + p.fob[t], 0));
    const previoFinal = productos.reduce((s, p) => s + p.previo_final, 0);
    const conCeldas = productos.filter((p) => p.con_indice);
    const bienes = datos.anios.map((_, t) => conCeldas.reduce((s, p) => s + p.fob[t], 0));
    const bienesPrevio = conCeldas.reduce((s, p) => s + p.previo_final, 0);
    const ivu = [1], marcados = [], dudas = new Set();
    let cobertura = 1;
    for (let t = 1; t < n; t++) {
      const filas = productos.map((p) => (conAtipicos ? p.todas : p.sumas)[t - 1]).filter(Boolean);
      const [v0, v1, v0r, v1r] = [0, 1, 2, 3].map((i) => suma(filas, i));
      if (ivu[t - 1] === null || !(v0 > 0)) { ivu.push(null); cobertura = 0; dudas.add(datos.anios[t]); continue; }
      const laspeyres = v0r / v0, paasche = v1 / v1r;
      ivu.push(ivu[t - 1] * Math.sqrt(laspeyres * paasche));
      const razon = laspeyres / paasche;
      if (razon < datos.limites[0] || razon > datos.limites[1]) { marcados.push(datos.anios[t]); dudas.add(datos.anios[t]); }
      const antes = t === n - 1 ? bienesPrevio : bienes[t - 1];
      const cubre = Math.min(v0 / antes, v1 / bienes[t]);
      if (cubre < datos.cobertura_min) dudas.add(datos.anios[t]);
      cobertura = Math.min(cobertura, cubre);
    }
    const b = datos.anios.indexOf(base), pb = ivu[b];
    const relativo = ivu.map((p) => (p === null || pb === null ? null : p / pb));
    const real = nominal.map((v, t) => (relativo[t] === null ? null : v / relativo[t]));
    /* El último año está incompleto: se compara con los mismos meses del anterior. */
    const u = n - 1;
    const parcialNominal = nominal[u] / previoFinal - 1;
    const parcialIvu = ivu[u] === null ? null : ivu[u] / ivu[u - 1] - 1;
    const parcialReal = parcialIvu === null ? null : (1 + parcialNominal) / (1 + parcialIvu) - 1;
    return { nominal, real, ivu: relativo.map((p) => (p === null ? null : 100 * p)),
      cobertura, marcados, dudas: [...dudas], parcialNominal, parcialReal, parcialIvu };
  }

  /* Series externas de la selección, si coincide con una comparable. Los servicios no cuentan. */
  function comparable(datos, nombres) {
    const servicios = datos.servicios;
    const elegidos = nombres.filter((p) => p !== servicios);
    return datos.comparables.find((c) => c.productos.length === elegidos.length &&
      c.productos.every((p) => elegidos.includes(p))) || null;
  }

  const indice = (valores, b) => valores.map((v) =>
    (v === null || v === undefined || !valores[b] ? null : 100 * v / valores[b]));
  return { serie, comparable, indice };
})();
if (typeof module !== "undefined") module.exports = calculo;

if (typeof document !== "undefined") (() => {
  const raiz = document.getElementById("tablero");
  const fuente = document.getElementById("tablero-datos");
  if (!raiz || !fuente) return;
  const D = JSON.parse(fuente.textContent);
  const COLOR = { nominal: "#6b6b6b", real: "#b87700", ivu: "#257de0",
    propio: "#191919", "Banco Central": "#7a4ff0", "Banco Mundial": "#00916f" };
  const ultimo = D.anios.length - 1, resp = D.anios.indexOf(D.respuesta);
  const porNombre = new Map(D.productos.map((p) => [p.nombre, p]));
  const orden = [...D.productos].sort((a, b) => b.fob[resp] - a.fob[resp]);
  const estado = { sel: new Set(), base: D.inicio, atipicos: false, vista: "evolucion",
    busca: "", todos: false, columna: "nominal", sentido: -1, cobre: Object.keys(D.cobre.productos)[0] };

  const num = (v, d = 0) => (v === null || !isFinite(v) ? "s/d" :
    (Math.abs(v) < 0.5 * 10 ** -d ? 0 : v).toLocaleString("es-CL",
      { minimumFractionDigits: d, maximumFractionDigits: d, useGrouping: "always" }).replace("-", "−"));
  const pct = (v) => (v === null || !isFinite(v) ? "s/d" : (v > 0.0005 ? "+" : "") +
    num(100 * v, Math.abs(v) < 0.1 ? 1 : 0) + "%");
  const pct1 = (v) => (v > 0.0005 ? "+" : "") + num(100 * v, 1) + "%";
  const esc = (t) => t.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const elegidos = () => (estado.sel.size ? orden.filter((p) => estado.sel.has(p.nombre)) : orden);
  const igual = (nombres) => estado.sel.size === nombres.length && nombres.every((n) => estado.sel.has(n));
  const grupo = (f) => D.productos.filter(f).map((p) => p.nombre);
  const cobre = grupo((p) => p.sector === "Cobre");
  const noCobre = grupo((p) => p.sector !== "Cobre");
  const sectores = [...new Set(orden.map((p) => p.sector))].filter((s) => s !== "Cobre" && s !== "Sin información");
  const parcial = `ene–${D.mes_corto} ${D.final}`;

  function titulo() {
    if (!estado.sel.size) return "Todas las exportaciones";
    if (igual(cobre)) return "Cobre";
    if (igual(noCobre)) return "No cobre";
    for (const s of sectores) if (igual(grupo((p) => p.sector === s))) return s;
    const c = D.comparables.find((x) => igual(x.productos));
    if (c) return c.nombre;
    const n = elegidos().map((p) => p.nombre);
    return n.length <= 3 ? n.join(" + ") : `${n.slice(0, 2).join(" + ")} y ${n.length - 2} más`;
  }

  raiz.innerHTML = `
  <div class="tb">
    <button type="button" class="tb-filtros" aria-expanded="false">Elegir productos y precios</button>
    <form class="tb-panel" aria-label="Filtros del tablero">
      <div class="tb-aviso"><p>Esta vista usa solo el cobre, mes a mes. Los filtros vuelven al elegir otra pestaña.</p>
        <p><b>Cómo se asigna la causa</b></p>
        <p>Una causa debe alcanzar para explicar al menos ${num(100 * D.cobre.reglas.parte_explicada_min)}% de la diferencia. Se aplica la primera que cumple:</p>
        <ol><li>Un registro anómalo: su valor por tonelada se aleja más de ${num(D.cobre.reglas.registro_veces)} veces del esperado.</li>
          <li>Precio provisorio: ${num(100 * D.cobre.reglas.parte_sin_ajuste_min)}% o más del valor sigue sin ajuste, y el precio del mes anterior se aleja en el mismo sentido.</li>
          <li>Precio de otro mes: el del mes anterior o el promedio de los ${num(D.cobre.reglas.meses_posteriores)} siguientes se aleja en el mismo sentido.</li></ol></div>
      <fieldset><legend>1 · Productos</legend>
        <div class="tb-chips" data-grupos></div>
        <label class="tb-campo">Sector <select data-sector><option value="">Elegir…</option>
          ${sectores.map((s) => `<option>${esc(s)}</option>`).join("")}</select></label>
        <input type="search" data-busca placeholder="Buscar producto" aria-label="Buscar producto">
        <div class="tb-lista" data-lista></div>
        <button type="button" class="tb-enlace" data-todos></button>
      </fieldset>
      <fieldset><legend>2 · Deflactar a precios de</legend><div class="tb-opciones" data-base></div></fieldset>
      <fieldset><legend>3 · Registros atípicos</legend><div class="tb-opciones" data-atipicos></div>
        <p class="tb-ayuda">Registros con un valor unitario muy lejos del habitual de su producto. Al excluirlos no entran al índice; el valor FOB los conserva.</p></fieldset>
    </form>
    <div class="tb-cuerpo">
      <div class="tb-pestanas" role="tablist"></div>
      <h3 class="tb-titulo" data-titulo aria-live="polite"></h3>
      <div class="tb-cifras" data-cifras></div>
      <div data-vista role="tabpanel"></div>
      <p class="tb-nota" data-confianza></p>
      <button type="button" class="tb-enlace" data-csv>Descargar estos datos (CSV)</button>
    </div>
    <div class="tb-globo" hidden></div>
  </div>`;
  const q = (s) => raiz.querySelector(s);
  const globo = q(".tb-globo");

  function opciones(nodo, lista, activa, elegir) {
    nodo.innerHTML = lista.map(([v, t]) =>
      `<button type="button" data-v="${esc(String(v))}" aria-pressed="${activa(v)}">${esc(t)}</button>`).join("");
    nodo.onclick = (e) => { const b = e.target.closest("button"); if (b) { elegir(b.dataset.v); pintar(); } };
  }

  function pintarFiltros() {
    const conjuntos = { todos: [], cobre, nocobre: noCobre };
    opciones(q("[data-grupos]"), [["todos", "Todos"], ["cobre", "Cobre"], ["nocobre", "No cobre"]],
      (v) => (v === "todos" ? !estado.sel.size : igual(conjuntos[v])),
      (v) => { estado.sel = new Set(conjuntos[v]); });
    const sector = sectores.find((s) => igual(grupo((p) => p.sector === s)));
    q("[data-sector]").value = sector || "";
    opciones(q("[data-base]"), D.bases.map((b) => [b, String(b)]), (v) => v === estado.base,
      (v) => { estado.base = +v; });
    opciones(q("[data-atipicos]"), [[0, "Excluir"], [1, "Incluir"]], (v) => !!v === estado.atipicos,
      (v) => { estado.atipicos = v === "1"; });
    const sinTilde = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const hallados = orden.filter((p) => sinTilde(p.nombre).includes(sinTilde(estado.busca)));
    const vistos = estado.todos || estado.busca ? hallados :
      hallados.filter((p, i) => i < 12 || estado.sel.has(p.nombre));
    const total = orden.reduce((s, p) => s + p.fob[resp], 0);
    q("[data-lista]").innerHTML = vistos.map((p) => `<label><input type="checkbox" value="${esc(p.nombre)}"
      ${estado.sel.has(p.nombre) ? "checked" : ""}><span>${esc(p.nombre)}</span>
      <small>${num(100 * p.fob[resp] / total, 1)}%</small></label>`).join("") ||
      "<p class='tb-ayuda'>Ningún producto con ese nombre.</p>";
    q("[data-todos]").textContent = estado.todos ? "Ver solo los más importantes" : `Ver los ${orden.length} productos`;
    q("[data-todos]").hidden = !!estado.busca;
  }

  const PESTANAS = [["evolucion", "Evolución"], ["productos", "Productos"], ["comparacion", "Comparación"], ["cobre", "Precio del cobre"]];
  function pintarPestanas() {
    q(".tb-pestanas").innerHTML = PESTANAS.map(([v, t]) =>
      `<button type="button" role="tab" data-v="${v}" aria-selected="${v === estado.vista}">${t === "Precio del cobre" ?
        `<span class="tb-largo">${t}</span><span class="tb-breve" aria-label="${t}">Precio Cu</span>` : t}</button>`).join("");
  }

  function ubicarGlobo(e) {
    globo.hidden = false;
    const marco = raiz.firstElementChild.getBoundingClientRect(), x = e.clientX - marco.left;
    globo.style.left = `${Math.max(4, x + 14 + globo.offsetWidth > marco.width ? x - globo.offsetWidth - 14 : x + 14)}px`;
    globo.style.top = `${e.clientY - marco.top + 12}px`;
  }

  /* Un rótulo en enero, cada tantos años. */
  const ejeMeses = (meses, X, alto, cada) => meses.map((t, i) => (i % (12 * cada) ? "" :
    `<text x="${X(i)}" y="${alto - 6}" text-anchor="middle">${t.slice(-4)}</text>`)).join("");

  /* Gráfico de líneas, anual o mensual (con meses). Los puntos parciales van sueltos y huecos. */
  function lineas(nodo, { series, unidad, alto = 260, decimales = 0, desdeCero = false, meses = null, descripcion }) {
    const ancho = Math.max(260, nodo.clientWidth), m = { a: 14, d: 30 + 7 * Math.max(...series.map((s) => (s.corto || s.nombre).length)), b: 26, i: 46 };
    const vivas = series.filter((s) => s.valores.some((v) => v !== null));
    if (!vivas.length) { nodo.innerHTML = "<p class='tb-ayuda'>No hay datos suficientes para este índice.</p>"; return; }
    const valores = vivas.flatMap((s) => s.valores.concat(s.parcial ?? null)).filter((v) => v !== null);
    const minimo = desdeCero ? 0 : Math.min(...valores), maximo = Math.max(...valores);
    const bruto = (maximo - minimo || 1) / 4, p10 = 10 ** Math.floor(Math.log10(bruto));
    const paso = [1, 2, 5, 10].map((k) => k * p10).find((k) => k >= bruto);
    const y0 = Math.floor(minimo / paso) * paso, y1 = Math.ceil(maximo / paso) * paso;
    const hayParcial = vivas.some((s) => s.parcial !== undefined && s.parcial !== null);
    const tope = meses ? meses.length - 1 : resp, nX = tope + (hayParcial ? 1 : 0);
    const X = (t) => m.i + (ancho - m.i - m.d) * t / nX;
    const Y = (v) => alto - m.b - (alto - m.a - m.b) * (v - y0) / (y1 - y0);
    let g = "";
    for (let v = y0; v <= y1 + paso / 2; v += paso)
      g += `<line x1="${m.i}" x2="${ancho - m.d}" y1="${Y(v)}" y2="${Y(v)}" class="tb-malla"/>` +
        `<text x="${m.i - 6}" y="${Y(v) + 4}" text-anchor="end">${num(v, paso < 1 ? 1 : 0)}</text>`;
    const cada = ancho < 520 ? 4 : 2;
    if (meses) g += ejeMeses(meses, X, alto, cada);
    else D.anios.forEach((a, t) => { if (t <= resp && (resp - t) % cada === 0 && !(hayParcial && ancho < 520 && t === resp))
      g += `<text x="${X(t)}" y="${alto - 6}" text-anchor="middle">${a}</text>`; });
    if (hayParcial) g += `<text x="${X(resp + 1)}" y="${alto - 6}" text-anchor="middle">${D.final}*</text>`;
    const rotulos = [];
    for (const s of vivas) {
      let camino = "", abierto = false;
      s.valores.forEach((v, t) => {
        if (v === null || t > tope) { abierto = false; return; }
        camino += `${abierto ? "L" : "M"}${X(t).toFixed(1)},${Y(v).toFixed(1)}`; abierto = true;
      });
      g += `<path d="${camino}" fill="none" stroke="${s.color}" stroke-width="${meses ? 1.6 : 2.2}" stroke-linejoin="round"/>`;
      if (s.parcial !== undefined && s.parcial !== null)
        g += `<circle cx="${X(resp + 1)}" cy="${Y(s.parcial)}" r="4" fill="#fff" stroke="${s.color}" stroke-width="2"/>`;
      const fin = s.parcial ?? s.valores[tope];
      if (fin !== null) rotulos.push({ y: Y(fin) + 4, s, fin });
    }
    rotulos.sort((a, b) => a.y - b.y);
    for (let i = 1; i < rotulos.length; i++) rotulos[i].y = Math.max(rotulos[i].y, rotulos[i - 1].y + 15);
    const sobra = rotulos.length ? rotulos[rotulos.length - 1].y - (alto - m.b + 4) : 0;
    if (sobra > 0) for (let i = rotulos.length - 1, limite = alto - m.b + 4; i >= 0; i--, limite -= 15)
      rotulos[i].y = Math.min(rotulos[i].y, limite);
    for (const r of rotulos) g += (r.s.parcial === undefined ? `<circle cx="${ancho - m.d + 13}" cy="${r.y - 4}" r="4" fill="${r.s.color}"/>` : "") +
      `<text x="${ancho - m.d + (r.s.parcial === undefined ? 21 : 10)}" y="${r.y}" class="tb-rotulo">${esc(r.s.corto || r.s.nombre)}</text>`;
    nodo.innerHTML = `<svg width="${ancho}" height="${alto}" viewBox="0 0 ${ancho} ${alto}" role="img"
      aria-label="${esc(descripcion)}">${g}<line class="tb-guia" y1="${m.a}" y2="${alto - m.b}" visibility="hidden"/></svg>`;
    const svg = nodo.firstElementChild, guia = svg.querySelector(".tb-guia");
    svg.onpointermove = (e) => {
      const caja = svg.getBoundingClientRect();
      const t = Math.max(0, Math.min(nX, Math.round((e.clientX - caja.left - m.i) / (ancho - m.i - m.d) * nX)));
      guia.setAttribute("x1", X(t)); guia.setAttribute("x2", X(t)); guia.setAttribute("visibility", "visible");
      const valor = (s) => (t > tope ? s.parcial : s.valores[t]);
      globo.innerHTML = `<b>${meses ? meses[t] : t > resp ? parcial : D.anios[t]}</b>` + vivas.filter((s) => valor(s) !== null && valor(s) !== undefined)
        .map((s) => `<div><i style="background:${s.color}"></i>${esc(s.nombre)}: <b>${num(valor(s), decimales)}</b> ${unidad}</div>`).join("");
      ubicarGlobo(e);
    };
    svg.onpointerleave = () => { globo.hidden = true; guia.setAttribute("visibility", "hidden"); };
  }

  const figura = (titulo_, unidad, id) => `<div class="tb-figura"><p class="fig-titulo">${titulo_}</p>
    <p class="fig-unidad">${unidad}</p><div data-g="${id}"></div></div>`;
  const tabla = (cabeza, filas) => `<div class="tb-tabla"><table><thead><tr>${cabeza.map((c) => `<th scope="col">${c}</th>`).join("")}
    </tr></thead><tbody>${filas.map((f) => `<tr>${f.map((c, i) => (i ? `<td>${c}</td>` : `<th scope="row">${c}</th>`)).join("")}</tr>`).join("")}</tbody></table></div>`;
  let exportar = [];

  function vistaEvolucion(s) {
    const nodo = q("[data-vista]"), t = titulo();
    nodo.innerHTML = figura("Valor FOB y valor deflactado", `Miles de millones de US$. El valor deflactado divide el valor FOB por el IVU, a precios de ${estado.base}`, "nivel") +
      figura("Índice de valor unitario (IVU)", `${estado.base} = 100. Fisher encadenado`, "ivu") +
      `<p class="fig-fuente">* ${D.final} cubre enero a ${D.mes} y no se compara con años completos. Fuente: elaboración propia con datos del Servicio Nacional de Aduanas</p>
      <details><summary>Ver los datos en una tabla</summary>${tabla(["Año", "FOB, US$ MM", `Deflactado, US$ MM a precios de ${estado.base}`, "IVU"],
        D.anios.map((a, i) => [i === ultimo ? `${a}*` : a, num(s.nominal[i]), num(s.real[i]), num(s.ivu[i], 1)]))}</details>`;
    const mil = (v) => v.map((x) => (x === null ? null : x / 1000));
    const nominal = mil(s.nominal), real = mil(s.real);
    const mayor = Math.max(...nominal), d = mayor < 1 ? 2 : 1;
    lineas(q('[data-g="nivel"]'), { unidad: "mil MM", decimales: d, desdeCero: true, descripcion: `${t}: valor FOB y valor deflactado por año`,
      series: [{ nombre: "FOB", color: COLOR.nominal, valores: nominal, parcial: nominal[ultimo] },
        { nombre: "Deflactado", color: COLOR.real, valores: real, parcial: real[ultimo] }] });
    lineas(q('[data-g="ivu"]'), { unidad: "", decimales: 1, alto: 200, descripcion: `${t}: índice de valor unitario por año`,
      series: [{ nombre: "IVU", color: COLOR.ivu, valores: s.ivu, parcial: s.ivu[ultimo] }] });
    exportar = [["anio", "meses", "fob_usd_mm", `deflactado_usd_mm_a_precios_de_${estado.base}`, `ivu_${estado.base}_100`],
      ...D.anios.map((a, i) => [a, i === ultimo ? D.meses : 12, s.nominal[i], s.real[i], s.ivu[i]])];
  }

  const COLUMNAS = [["nombre", "Producto"], ["nominal", `FOB ${D.respuesta}`], ["real", `Deflactado ${D.respuesta}`],
    ["dfob", "Cambio FOB"], ["dreal", "Cambio deflactado"], ["divu", "Cambio IVU"], ["duda", "Años con aviso"]];
  function vistaProductos() {
    const filas = elegidos().map((p) => {
      const s = calculo.serie(D, [p], estado.atipicos, estado.base);
      const cambio = (v) => (v[0] === null || v[resp] === null || !v[0] ? null : v[resp] / v[0] - 1);
      return { nombre: p.nombre, nominal: s.nominal[resp], real: s.real[resp], dfob: cambio(s.nominal), dreal: cambio(s.real), divu: cambio(s.ivu),
        duda: p.con_indice ? s.dudas.filter((a) => a <= D.respuesta).length : null };
    });
    const c = estado.columna;
    filas.sort((a, b) => (c === "nombre" ? estado.sentido * -a.nombre.localeCompare(b.nombre, "es") :
      a[c] === null ? 1 : b[c] === null ? -1 : estado.sentido * (a[c] - b[c])));
    const mayor = Math.max(...filas.map((f) => f.real || 0)) || 1;
    q("[data-vista]").innerHTML = `<p class="fig-titulo">Cada producto con su propio índice</p>
      <p class="fig-unidad">US$ millones; deflactado a precios de ${estado.base}. Cambios entre ${D.inicio} y ${D.respuesta}. Pulsa un producto para verlo solo</p>
      <div class="tb-tabla tb-ranking"><table><thead><tr>${COLUMNAS.map(([k, t]) => `<th scope="col"
        aria-sort="${k === c ? (estado.sentido < 0 ? "descending" : "ascending") : "none"}"><button type="button" data-orden="${k}">${t}${k === c ? (estado.sentido < 0 ? " ↓" : " ↑") : ""}</button></th>`).join("")}</tr></thead>
      <tbody>${filas.map((f) => `<tr><th scope="row"><button type="button" class="tb-enlace" data-solo="${esc(f.nombre)}">${esc(f.nombre)}</button></th>
        <td>${num(f.nominal)}</td><td class="tb-barra"><i style="--parte:${((f.real || 0) / mayor).toFixed(4)}"></i><span>${num(f.real)}</span></td>
        <td>${pct(f.dfob)}</td><td>${pct(f.dreal)}</td><td>${pct(f.divu)}</td><td>${f.duda === null ? "s/d" : f.duda}</td></tr>`).join("")}</tbody></table></div>
      <p class="fig-fuente">Años con aviso: de ${resp} comparaciones anuales, en cuántas las celdas comparables cubren menos de ${num(100 * D.cobertura_min)}% del valor o Laspeyres y Paasche se alejan más de 5%. Mientras más avisos, menos confiable es el índice. s/d: sin índice. Los valores deflactados de cada producto no suman el total deflactado, porque los índices encadenados no son aditivos.</p>`;
    exportar = [["producto", `fob_${D.respuesta}_usd_mm`, `deflactado_${D.respuesta}_usd_mm_a_precios_de_${estado.base}`, "cambio_fob", "cambio_deflactado", "cambio_ivu", "anios_con_aviso"],
      ...filas.map((f) => [f.nombre, f.nominal, f.real, f.dfob, f.dreal, f.divu, f.duda])];
  }

  function vistaComparacion() {
    const nodo = q("[data-vista]"), nombres = elegidos().map((p) => p.nombre);
    const c = calculo.comparable(D, nombres);
    const botones = `<div class="tb-chips tb-comparables">${D.comparables.map((x) =>
      `<button type="button" data-comparar="${esc(x.nombre)}" aria-pressed="${x === c}">${esc(x.nombre)}</button>`).join("")}</div>`;
    if (!c) {
      nodo.innerHTML = `<p>Esta selección no tiene una serie externa equivalente. Elige una de estas:</p>${botones}`;
      exportar = []; return;
    }
    const b = D.anios.indexOf(D.base_externa);
    const s = calculo.serie(D, c.productos.map((n) => porNombre.get(n)), estado.atipicos, D.base_externa);
    const hasta = (v) => v.map((x, t) => (t > resp ? null : x));
    const propio = { valor: calculo.indice(hasta(s.nominal), b), precio: hasta(s.ivu), real: calculo.indice(hasta(s.real), b) };
    const externas = {};
    for (const [fuente_, medidas] of Object.entries(c.series)) {
      const e = {};
      for (const [medida, v] of Object.entries(medidas)) e[medida] = calculo.indice(hasta(v), b);
      if (e.valor) e.real = e.valor.map((v, t) => (v === null || !e.precio[t] ? null : 100 * v / e.precio[t]));
      externas[fuente_] = e;
    }
    const paneles = [["real", "Valor deflactado", "Valor dividido por el índice de precio"],
      ["precio", "Precio", "Este informe usa valor unitario; el Banco Mundial, el precio internacional"],
      ["valor", "Valor en dólares", "Sirve para ver si ambas fuentes miden lo mismo"]]
      .filter(([k]) => k === "precio" || Object.values(externas).some((e) => e[k]));
    const series = (k) => [{ nombre: "Este informe", color: COLOR.propio, valores: propio[k] },
      ...Object.entries(externas).filter(([, e]) => e[k]).map(([f, e]) => ({ nombre: f, corto: f.replace("Banco ", "B. "), color: COLOR[f], valores: e[k] }))];
    const inicio = D.anios.indexOf(D.inicio_externa);
    const cambio = (v) => (v[inicio] === null || v[resp] === null ? null : v[resp] / v[inicio] - 1);
    nodo.innerHTML = botones + tabla([`Cambio ${D.inicio_externa}–${D.respuesta}`, "Este informe", ...Object.keys(externas)],
      paneles.map(([k, t]) => [t, pct(cambio(propio[k])), ...Object.values(externas).map((e) => (e[k] ? pct(cambio(e[k])) : "–"))])) +
      paneles.map(([k, t, u]) => figura(t, `${D.base_externa} = 100. ${u}`, k)).join("") +
      `<p class="fig-fuente">Fuentes: elaboración propia con datos del Servicio Nacional de Aduanas${externas["Banco Central"] ? "; Banco Central de Chile, Base de Datos Estadísticos. La información de origen es propiedad del Banco Central; el valor deflactado se calcula aquí y es responsabilidad de este informe" : ""}${externas["Banco Mundial"] ? "; Banco Mundial, Commodity Price Data (CC BY 4.0), promedio anual" : ""}. Las definiciones de producto son parecidas, no idénticas.${c.nombre === "Total de bienes" ? " Aquí el total no incluye servicios." : ""}</p>`;
    for (const [k, t] of paneles) lineas(q(`[data-g="${k}"]`), { series: series(k), unidad: "", decimales: 1, alto: 210, descripcion: `${c.nombre}: ${t}, comparación entre fuentes` });
    exportar = [["medida", "fuente", "anio", `indice_${D.base_externa}_100`]];
    for (const [k] of paneles) for (const x of series(k)) x.valores.forEach((v, t) => { if (v !== null) exportar.push([k, x.nombre, D.anios[t], v]); });
  }

  /* Diferencia de cada mes, con los meses de la tabla destacados. */
  function barras(nodo, { valores, meses, destacados, detalle, descripcion }) {
    const alto = 190, ancho = Math.max(260, nodo.clientWidth), m = { a: 12, d: 12, b: 26, i: 46 };
    const mayor = Math.max(...valores.map(Math.abs)), paso = mayor > 0.1 ? 0.1 : mayor > 0.05 ? 0.05 : 0.01;
    const y1 = Math.ceil(mayor / paso) * paso, n = valores.length;
    const X = (t) => m.i + (ancho - m.i - m.d) * (t + 0.5) / n, Y = (v) => m.a + (alto - m.a - m.b) * (y1 - v) / (2 * y1);
    let g = "";
    for (let k = -Math.round(y1 / paso); k <= Math.round(y1 / paso); k++)
      g += `<line x1="${m.i}" x2="${ancho - m.d}" y1="${Y(k * paso)}" y2="${Y(k * paso)}" class="tb-malla${k ? "" : " tb-cero"}"/>` +
        `<text x="${m.i - 6}" y="${Y(k * paso) + 4}" text-anchor="end">${k > 0 ? "+" : ""}${num(100 * k * paso)}%</text>`;
    const w = Math.max(1, (ancho - m.i - m.d) / n - 1);
    valores.forEach((v, t) => { g += `<rect x="${(X(t) - w / 2).toFixed(1)}" y="${Math.min(Y(0), Y(v)).toFixed(1)}" width="${w.toFixed(1)}"
      height="${Math.abs(Y(v) - Y(0)).toFixed(1)}" fill="${destacados.has(t) ? COLOR.propio : "#b5b5b5"}"/>`; });
    nodo.innerHTML = `<svg width="${ancho}" height="${alto}" viewBox="0 0 ${ancho} ${alto}" role="img" aria-label="${esc(descripcion)}">${g}${
      ejeMeses(meses, (t) => X(t), alto, ancho < 520 ? 4 : 2)}</svg>`;
    const svg = nodo.firstElementChild;
    svg.onpointermove = (e) => {
      const t = Math.max(0, Math.min(n - 1, Math.floor((e.clientX - svg.getBoundingClientRect().left - m.i) / (ancho - m.i - m.d) * n)));
      globo.innerHTML = `<b>${meses[t]}</b><div>Diferencia: <b>${pct1(valores[t])}</b></div><div>${esc(detalle(t))}</div>`;
      ubicarGlobo(e);
    };
    svg.onpointerleave = () => { globo.hidden = true; };
  }

  function vistaCobre() {
    const { meses, productos } = D.cobre, c = productos[estado.cobre], refinado = estado.cobre === "Cobre refinado";
    const orden_ = meses.map((_, t) => t).sort((a, b) => Math.abs(c.diferencia[b]) - Math.abs(c.diferencia[a]));
    const mayores = orden_.slice(0, D.cobre.destacados), ult = meses.length - 1;
    const respecto = (v) => `${num(Math.abs(100 * v), 1)}% más ${v > 0 ? "alto" : "bajo"}`;
    const siguientes = `el promedio de los ${num(D.cobre.reglas.meses_posteriores)} meses siguientes`;
    const causas = {
      "un registro": (t) => `Un registro de ${num(c.registro_peso_neto_t[t])} t a US$ ${num(c.registro_valor_unitario[t])} por tonelada. Sin él, la diferencia es ${pct1(c.diferencia_sin_registro[t])}`,
      "precio provisorio": (t) => `Precio provisorio en ${num(100 * c.parte_sin_ajuste[t])}% del valor. El precio del mes anterior era US$ ${num(c.precio_internacional[t - 1])}`,
      "precio posterior al embarque": (t) => `Precio posterior al embarque: ${siguientes} fue ${respecto(c.cambio_precio_posterior[t])}`,
      "precio anterior al embarque": (t) => `Precio anterior al embarque: el del mes previo fue ${respecto(c.cambio_precio_anterior[t])}`,
      "precio anterior o posterior al embarque": (t) => `Precio de otro mes: el del mes previo fue ${respecto(c.cambio_precio_anterior[t])} y ${siguientes}, ${respecto(c.cambio_precio_posterior[t])}`,
      "sin identificar": () => "Sin causa identificada",
      "diferencia menor": () => `Bajo ${num(100 * D.cobre.reglas.diferencia_min)}% no se busca causa`,
    };
    /* Los registros atípicos no entran al valor unitario: se avisa si cambian el mes. */
    const excluidos = (t) => (Math.abs(c.diferencia_con_todos[t] - c.diferencia[t]) < 0.005 ? "" :
      `. Con todos los registros sería ${pct1(c.diferencia_con_todos[t])}`);
    const detalle = (t) => causas[c.causa[t]](t) + excluidos(t);
    q("[data-titulo]").textContent = `${estado.cobre} y precio internacional`;
    q("[data-cifras]").innerHTML = [
      ["Diferencia media", num(100 * c.diferencia.reduce((s, v) => s + Math.abs(v), 0) / meses.length, 1) + "%", `${meses.length} meses, sin considerar el signo`],
      ["Meses con más de 5%", String(c.diferencia.filter((v) => Math.abs(v) > 0.05).length), `de ${meses.length}`],
      ["Mayor diferencia", pct1(c.diferencia[mayores[0]]), meses[mayores[0]]],
      ["Último mes", pct1(c.diferencia[ult]), `${meses[ult]}; ${num(100 * c.parte_sin_ajuste[ult])}% del valor sin ajuste`],
    ].map(([a, b, d]) => `<div><span>${a}</span><strong>${b}</strong><small>${d}</small></div>`).join("");
    /* El concentrado vale una fracción del metal: se compara como índice. */
    const promedio = (v) => { const x = v.filter((_, t) => meses[t].endsWith(String(D.base_externa))); return x.reduce((s, y) => s + y, 0) / x.length; };
    const escala = (v) => (refinado ? v : v.map((x) => 100 * x / promedio(v)));
    q("[data-vista]").innerHTML = `<div class="tb-chips tb-comparables">${Object.keys(productos).map((p) =>
      `<button type="button" data-cobre="${esc(p)}" aria-pressed="${p === estado.cobre}">${esc(p)}</button>`).join("")}</div>` +
      figura("Valor unitario y precio internacional", refinado ? "US$ por tonelada, por mes" : `Promedio de ${D.base_externa} = 100, por mes. El valor unitario es por tonelada de concentrado`, "precio") +
      figura("Diferencia de cada mes", `Valor unitario frente al precio internacional, según la relación habitual de ese año. En negro, los ${mayores.length} meses con mayor diferencia`, "diferencia") +
      `<p class="fig-titulo">Los ${mayores.length} meses con mayor diferencia</p><div class="tb-meses">${tabla(["Mes", "Valor unitario, US$/t", "Precio, US$/t", "Diferencia", "Causa probable"],
        mayores.map((t) => [meses[t], num(c.valor_unitario[t]), num(c.precio_internacional[t]), pct1(c.diferencia[t]), detalle(t)]))}</div>
      <p class="fig-fuente">El valor unitario excluye los registros atípicos. La relación habitual es la mediana anual entre valor unitario y precio. La causa sale de reglas fijas: es compatible con los datos y no está demostrada caso a caso. Fuentes: elaboración propia con datos del Servicio Nacional de Aduanas; Banco Mundial, Commodity Price Data (CC BY 4.0)</p>`;
    lineas(q('[data-g="precio"]'), { meses, unidad: refinado ? "US$/t" : "", decimales: refinado ? 0 : 1, alto: 270,
      descripcion: `${estado.cobre}: valor unitario y precio internacional por mes`,
      series: [{ nombre: "Precio internacional", corto: "Precio", color: COLOR["Banco Mundial"], valores: escala(c.precio_internacional) },
        { nombre: "Valor unitario", color: COLOR.propio, valores: escala(c.valor_unitario) }] });
    barras(q('[data-g="diferencia"]'), { valores: c.diferencia, meses, destacados: new Set(mayores), detalle,
      descripcion: `${estado.cobre}: diferencia mensual entre el valor unitario y el precio internacional` });
    exportar = [["mes", "valor_unitario_usd_t", "precio_internacional_usd_t", "diferencia", "diferencia_con_todos_los_registros", "registros_atipicos", "parte_sin_ajuste", "causa_probable"],
      ...meses.map((x, t) => [x, c.valor_unitario[t], c.precio_internacional[t], c.diferencia[t], c.diferencia_con_todos[t], c.registros_atipicos[t], c.parte_sin_ajuste[t], c.causa[t]])];
  }

  function pintar() {
    raiz.firstElementChild.classList.toggle("tb-cobre", estado.vista === "cobre");
    if (estado.vista === "cobre") {
      pintarPestanas(); vistaCobre();
      q("[data-confianza]").innerHTML = ""; q("[data-csv]").hidden = false; return;
    }
    const p = elegidos(), s = calculo.serie(D, p, estado.atipicos, estado.base);
    const otra = calculo.serie(D, p, !estado.atipicos, estado.base);
    const cambio = (v) => (v[resp] === null || !v[0] ? null : v[resp] / v[0] - 1);
    pintarFiltros(); pintarPestanas();
    q("[data-titulo]").textContent = titulo();
    const alterna = estado.atipicos ? "sin registros atípicos" : "con todos los registros";
    q("[data-cifras]").innerHTML = [
      [`Valor FOB ${D.respuesta}`, `US$\u00a0${num(s.nominal[resp])}\u00a0MM`, `${pct(cambio(s.nominal))} desde ${D.inicio}`],
      [`Valor deflactado ${D.respuesta}`, s.real[resp] === null ? "s/d" : `US$\u00a0${num(s.real[resp])}\u00a0MM`, `a precios de ${estado.base}`],
      [`Cambio deflactado ${D.inicio}–${D.respuesta}`, pct(cambio(s.real)), `${pct(cambio(otra.real))} ${alterna}`],
      [`Cambio deflactado ${parcial}`, pct(s.parcialReal), `frente a los mismos meses de ${D.respuesta}; ${pct(otra.parcialReal)} ${alterna}`],
    ].map(([a, b, c]) => `<div><span>${a}</span><strong>${b}</strong><small>${c}</small></div>`).join("");
    ({ evolucion: () => vistaEvolucion(s), productos: vistaProductos, comparacion: vistaComparacion })[estado.vista]();
    const sinIndice = p.every((x) => !x.con_indice);
    const dudas = [];
    if (s.cobertura < D.cobertura_min) dudas.push(`en algún año las celdas comparables cubren solo ${num(100 * Math.max(0, s.cobertura))}% del valor`);
    if (s.marcados.length) dudas.push(`Laspeyres y Paasche se alejan más de 5% en ${s.marcados.join(", ")}`);
    q("[data-confianza]").innerHTML = estado.vista === "productos" ? "" : sinIndice ?
      "<b>Sin índice.</b> Aduanas no registra cantidades comparables para esta selección." : dudas.length ?
      `<b>Lectura con cuidado:</b> ${dudas.join("; ")}.` :
      `<b>Índice estable:</b> las celdas comparables cubren al menos ${num(100 * s.cobertura)}% del valor cada año y las dos fórmulas del Fisher difieren menos de 5%.`;
    q("[data-csv]").hidden = !exportar.length;
  }

  q(".tb-filtros").onclick = (e) => e.target.setAttribute("aria-expanded", e.target.getAttribute("aria-expanded") !== "true");
  raiz.addEventListener("submit", (e) => e.preventDefault());
  q("[data-lista]").onchange = (e) => {
    if (e.target.checked) estado.sel.add(e.target.value); else estado.sel.delete(e.target.value);
    const nombre = e.target.value; pintar();
    [...raiz.querySelectorAll("[data-lista] input")].find((x) => x.value === nombre)?.focus({ preventScroll: true });
  };
  q("[data-busca]").oninput = (e) => { estado.busca = e.target.value.trim(); pintarFiltros(); };
  q("[data-sector]").onchange = (e) => { estado.sel = new Set(e.target.value ? grupo((p) => p.sector === e.target.value) : []); pintar(); };
  q("[data-todos]").onclick = () => { estado.todos = !estado.todos; pintarFiltros(); };
  q(".tb-pestanas").onclick = (e) => { const b = e.target.closest("button"); if (b) { estado.vista = b.dataset.v; pintar(); } };
  q("[data-vista]").onclick = (e) => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.dataset.orden) {
      estado.sentido = estado.columna === b.dataset.orden ? -estado.sentido : -1; estado.columna = b.dataset.orden;
    } else if (b.dataset.solo) { estado.sel = new Set([b.dataset.solo]); estado.vista = "evolucion"; }
    else if (b.dataset.cobre) estado.cobre = b.dataset.cobre;
    else if (b.dataset.comparar) estado.sel = new Set(D.comparables.find((c) => c.nombre === b.dataset.comparar).productos);
    pintar();
  };
  q("[data-csv]").onclick = () => {
    const celda = (v) => (v === null || v === undefined ? "" : typeof v === "number" ? String(+v.toFixed(6)) : /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v);
    const enlace = document.createElement("a");
    enlace.href = URL.createObjectURL(new Blob(["\ufeff" + exportar.map((f) => f.map(celda).join(",")).join("\n") + "\n"], { type: "text/csv" }));
    enlace.download = `exportaciones_${estado.vista}.csv`; enlace.click(); setTimeout(() => URL.revokeObjectURL(enlace.href), 1000);
  };
  let anchoPrevio = 0;
  new ResizeObserver(() => { const w = q("[data-vista]").clientWidth; if (w !== anchoPrevio) { anchoPrevio = w; pintar(); } }).observe(raiz);
})();
