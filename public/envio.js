// Desactiva el botón al enviar para evitar envíos dobles. El servidor también los contempla.
document.addEventListener("submit", (evento) => {
  const boton = evento.target.querySelector("button[type=submit]");
  if (boton) {
    boton.disabled = true;
    boton.setAttribute("aria-busy", "true");
  }
});

// Al volver atrás, el navegador puede restaurar la página con el botón desactivado.
window.addEventListener("pageshow", (evento) => {
  if (!evento.persisted) return;
  document.querySelectorAll("button[aria-busy=true]").forEach((boton) => {
    boton.disabled = false;
    boton.removeAttribute("aria-busy");
  });
});
