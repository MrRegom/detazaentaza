/* Estadísticas: cifras que suben, gráficos que crecen y detalle al tocar. */
(function () {
  var raiz = document.querySelector("[data-est]");
  if (!raiz) return;
  var quieto = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var tip = document.createElement("div");
  tip.className = "est-tip";
  tip.setAttribute("role", "status");
  tip.hidden = true;
  document.body.appendChild(tip);

  function mostrar(el) {
    tip.textContent = el.getAttribute("data-tip");
    tip.hidden = false;
    var r = el.getBoundingClientRect();
    var x = r.left + r.width / 2 - tip.offsetWidth / 2;
    x = Math.max(8, Math.min(x, document.documentElement.clientWidth - tip.offsetWidth - 8));
    tip.style.left = x + window.scrollX + "px";
    tip.style.top = r.top + window.scrollY - tip.offsetHeight - 8 + "px";
  }
  raiz.querySelectorAll("[data-tip]").forEach(function (el) {
    el.addEventListener("pointerenter", function () { mostrar(el); });
    el.addEventListener("focus", function () { mostrar(el); });
    el.addEventListener("click", function () { mostrar(el); });
    el.addEventListener("pointerleave", function () { tip.hidden = true; });
    el.addEventListener("blur", function () { tip.hidden = true; });
  });

  if (quieto || !("IntersectionObserver" in window)) return;

  function contar(el) {
    var fin = Number(el.getAttribute("data-contar"));
    var final = el.textContent;
    if (!fin) return;
    var inicio = null;
    function paso(t) {
      inicio = inicio || t;
      var v = Math.min((t - inicio) / 1100, 1);
      if (v === 1) { el.textContent = final; return; }
      var n = Math.round(fin * (1 - Math.pow(1 - v, 3)));
      el.textContent = (el.getAttribute("data-prefijo") || "") + n.toLocaleString("es-CL") + (el.getAttribute("data-sufijo") || "");
      requestAnimationFrame(paso);
    }
    requestAnimationFrame(paso);
  }

  var vigia = new IntersectionObserver(function (entradas) {
    entradas.forEach(function (e) {
      if (!e.isIntersecting) return;
      e.target.classList.add("visto");
      e.target.querySelectorAll("[data-contar]").forEach(contar);
      vigia.unobserve(e.target);
    });
  }, { threshold: 0.15 });

  raiz.classList.add("anima");
  raiz.querySelectorAll(".est-hero, .est-hallazgos, .panel-section-card").forEach(function (el) { vigia.observe(el); });
})();
