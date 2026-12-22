/* Se carga en <head>: activa el movimiento antes de pintar, salvo que el equipo pida reducirlo.
   ?animar=1 lo fuerza para revisar la página en equipos con las animaciones apagadas. */
if (/[?&]animar=1/.test(location.search) || !matchMedia("(prefers-reduced-motion: reduce)").matches) {
  document.documentElement.classList.add("motion");
}
