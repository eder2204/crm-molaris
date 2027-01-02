// Asistente de la página pública. De momento da respuestas fijas.
// Para conectarlo con la IA basta con cambiar la función responder().
(() => {
  const RESPUESTAS = [
    [/horario|\bhoras?\b|abr[eí]|cerr/i, "Abrimos de lunes a viernes, de 9:00 a 14:00 y de 16:00 a 20:00. Sábados, domingos y festivos cerramos."],
    [/cita|reserv/i, "La primera visita es siempre una revisión gratuita de 30 minutos. Escríbenos a citas@molaris.example y el personal te buscará un hueco."],
    [/informaci|precio|cuesta|tratamiento/i, "Revisión (30 min, gratuita), limpieza dental (45 min, 50 €), empaste (45 min, 60 €) y blanqueamiento (60 min, 200 €)."],
  ];
  const SIN_RESPUESTA =
    "Todavía solo puedo informarte de horarios, citas y precios. Para lo demás, escribe a citas@molaris.example y te atenderá una persona.";

  async function responder(texto) {
    const encontrada = RESPUESTAS.find(([patron]) => patron.test(texto));
    return encontrada ? encontrada[1] : SIN_RESPUESTA;
  }

  const panel = document.getElementById("asistente");
  const abrir = document.getElementById("asistente-abrir");
  const cerrar = document.getElementById("asistente-cerrar");
  const charla = document.getElementById("asistente-charla");
  const formulario = document.getElementById("asistente-formulario");
  const entrada = document.getElementById("asistente-texto");

  function mostrar(abierto) {
    panel.hidden = !abierto;
    abrir.setAttribute("aria-expanded", String(abierto));
    abrir.setAttribute("aria-label", abierto ? "Cerrar el asistente" : "Abrir el asistente");
  }

  // textContent, nunca innerHTML: lo que se escribe no se interpreta como código.
  function anadir(texto, propio) {
    const mensaje = document.createElement("p");
    mensaje.className = propio ? "mensaje propio" : "mensaje";
    if (!propio) mensaje.append(charla.querySelector(".avatar").cloneNode(true));
    const globo = document.createElement("span");
    globo.className = "globo";
    globo.textContent = texto;
    mensaje.append(globo);
    charla.append(mensaje);
    charla.scrollTop = charla.scrollHeight;
  }

  async function enviar(texto) {
    const limpio = texto.trim();
    if (!limpio) return;
    anadir(limpio, true);
    anadir(await responder(limpio), false);
  }

  abrir.addEventListener("click", () => {
    mostrar(panel.hidden);
    if (!panel.hidden) entrada.focus();
  });
  cerrar.addEventListener("click", () => {
    mostrar(false);
    abrir.focus();
  });
  panel.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") cerrar.click();
  });
  charla.addEventListener("click", (evento) => {
    const boton = evento.target.closest(".rapidas button");
    if (boton) enviar(boton.textContent);
  });
  formulario.addEventListener("submit", (evento) => {
    evento.preventDefault();
    enviar(entrada.value);
    entrada.value = "";
  });

  // El menú del móvil se cierra al elegir una sección.
  const menu = document.querySelector(".menu");
  menu.addEventListener("click", (evento) => {
    if (evento.target.closest("nav a")) menu.open = false;
  });

  abrir.hidden = false;
  mostrar(window.matchMedia("(min-width: 1200px)").matches);
})();
