/* Se carga en <head>: decide antes de pintar si la página se anima.
   Respeta "reducir movimiento" del equipo, salvo que la persona lo active con el botón (o ?animar=1). */
(function () {
  var raiz = document.documentElement;
  var reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;
  var elegido = null;
  try { elegido = localStorage.getItem("movimiento"); } catch (e) {}
  if (reducido) raiz.classList.add("reducido");
  if (/[?&]animar=1/.test(location.search) || elegido === "si" || (!reducido && elegido !== "no")) raiz.classList.add("motion");
})();
