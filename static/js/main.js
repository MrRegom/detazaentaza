/* Interacciones ligeras de la landing De Taza en Taza (sin scripts embebidos). */
(function () {
  "use strict";

  // 1. Menu hamburguesa accesible en movil
  var toggle = document.querySelector("[data-menu-toggle]");
  var nav = document.querySelector("[data-nav]");

  if (toggle && nav) {
    var closeMenu = function () {
      toggle.setAttribute("aria-expanded", "false");
      toggle.setAttribute("aria-label", "Abrir menú de navegación");
      nav.classList.remove("is-open");
    };

    toggle.addEventListener("click", function () {
      var isOpen = toggle.getAttribute("aria-expanded") === "true";
      if (isOpen) {
        closeMenu();
      } else {
        toggle.setAttribute("aria-expanded", "true");
        toggle.setAttribute("aria-label", "Cerrar menú de navegación");
        nav.classList.add("is-open");
      }
    });

    nav.querySelectorAll("a").forEach(function (link) {
      link.addEventListener("click", closeMenu);
    });

    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape" && nav.classList.contains("is-open")) {
        closeMenu();
        toggle.focus();
      }
    });
  }

  // 2. Resaltado sutil de seccion activa al hacer scroll
  var navLinks = Array.from(document.querySelectorAll('.site-nav a[href^="#"]'));
  if ("IntersectionObserver" in window && navLinks.length > 0) {
    var linkById = new Map();
    navLinks.forEach(function (link) {
      var id = link.getAttribute("href").slice(1);
      if (id) {
        linkById.set(id, link);
      }
    });

    var observer = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting && linkById.has(entry.target.id)) {
            navLinks.forEach(function (l) {
              l.classList.remove("is-active");
            });
            linkById.get(entry.target.id).classList.add("is-active");
          }
        });
      },
      { rootMargin: "-30% 0px -60% 0px" }
    );

    linkById.forEach(function (_, id) {
      var section = document.getElementById(id);
      if (section) {
        observer.observe(section);
      }
    });
  }

  // 3. Lightbox accesible para albumes de talleres anteriores
  var dataEl = document.getElementById("albums-data");
  var lightbox = document.getElementById("album-lightbox");
  if (!dataEl || !lightbox) {
    return;
  }

  var albums = [];
  try {
    albums = JSON.parse(dataEl.textContent || "[]");
  } catch (_err) {
    return;
  }

  var titleEl = document.getElementById("lightbox-title");
  var captionEl = document.getElementById("lightbox-caption");
  var frameEl = document.getElementById("lightbox-frame");
  var emptyEl = document.getElementById("lightbox-empty");
  var counterEl = document.getElementById("lightbox-counter");
  var prevBtn = lightbox.querySelector("[data-lightbox-prev]");
  var nextBtn = lightbox.querySelector("[data-lightbox-next]");

  var activeAlbum = null;
  var activeIndex = 0;
  var lastTrigger = null;

  var renderPhoto = function () {
    if (!activeAlbum) {
      return;
    }
    titleEl.textContent = activeAlbum.title;
    var photos = activeAlbum.photos || [];
    frameEl.textContent = "";
    if (photos.length === 0) {
      frameEl.hidden = true;
      emptyEl.hidden = false;
      captionEl.textContent = activeAlbum.subtitle || "";
      counterEl.textContent = "";
      prevBtn.hidden = true;
      nextBtn.hidden = true;
      return;
    }
    var photo = photos[activeIndex];
    emptyEl.hidden = true;
    frameEl.hidden = false;
    var img = document.createElement("img");
    img.src = photo.url;
    img.alt = photo.caption || activeAlbum.title;
    frameEl.appendChild(img);
    captionEl.textContent = photo.caption || activeAlbum.subtitle || "";
    counterEl.textContent = activeIndex + 1 + " / " + photos.length;
    var showNav = photos.length > 1;
    prevBtn.hidden = !showNav;
    nextBtn.hidden = !showNav;
  };

  var openAlbum = function (idx, trigger) {
    if (!albums[idx]) {
      return;
    }
    activeAlbum = albums[idx];
    activeIndex = 0;
    lastTrigger = trigger;
    lightbox.hidden = false;
    document.body.style.overflow = "hidden";
    renderPhoto();
    var closeBtn = lightbox.querySelector(".lightbox-close");
    if (closeBtn) {
      closeBtn.focus();
    }
  };

  var closeLightbox = function () {
    lightbox.hidden = true;
    document.body.style.overflow = "";
    activeAlbum = null;
    if (lastTrigger) {
      lastTrigger.focus();
    }
  };

  document.querySelectorAll("[data-album-open]").forEach(function (button) {
    button.addEventListener("click", function () {
      var idx = parseInt(button.getAttribute("data-album-open"), 10);
      openAlbum(idx, button);
    });
  });

  lightbox.querySelectorAll("[data-lightbox-close]").forEach(function (el) {
    el.addEventListener("click", closeLightbox);
  });

  if (prevBtn) {
    prevBtn.addEventListener("click", function () {
      if (!activeAlbum || !activeAlbum.photos.length) {
        return;
      }
      activeIndex = (activeIndex - 1 + activeAlbum.photos.length) % activeAlbum.photos.length;
      renderPhoto();
    });
  }

  if (nextBtn) {
    nextBtn.addEventListener("click", function () {
      if (!activeAlbum || !activeAlbum.photos.length) {
        return;
      }
      activeIndex = (activeIndex + 1) % activeAlbum.photos.length;
      renderPhoto();
    });
  }

  document.addEventListener("keydown", function (event) {
    if (lightbox.hidden) {
      return;
    }
    if (event.key === "Escape") {
      closeLightbox();
    } else if (event.key === "ArrowLeft" && prevBtn && !prevBtn.hidden) {
      prevBtn.click();
    } else if (event.key === "ArrowRight" && nextBtn && !nextBtn.hidden) {
      nextBtn.click();
    }
  });
})();

/* Avance por scroll: la portada que se abre, las experiencias y el cuaderno. */
(function () {
  "use strict";
  if (!document.documentElement.classList.contains("motion")) return;

  var limita = function (v) { return Math.min(1, Math.max(0, v)); };
  var suave = function (t) { return t * t * (3 - 2 * t); };
  var avanceDe = function (el) {
    var r = el.getBoundingClientRect();
    return limita(-r.top / (r.height - window.innerHeight));
  };
  /* Cada lámina sube durante el tramo central de su paso y luego se detiene. */
  var subida = function (s, i) { return i <= 0 ? 1 : suave(limita((s - (i - 1) - 0.2) / 0.65)); };

  var portada = document.querySelector("[data-portada]");
  var capas = Array.from(portada.querySelectorAll(".capa"));
  var escenas = Array.from(document.querySelectorAll("[data-escena]")).map(function (el) {
    return {
      el: el,
      pasos: Array.from(el.querySelectorAll(".paso")),
      botones: Array.from(el.querySelectorAll("[data-ir]")),
      marcas: Array.from(el.querySelectorAll(".avance i")),
    };
  });
  var cuaderno = document.querySelector("[data-cuaderno]");

  var mueve = function (el, s, i) {
    var u = subida(s, i);
    el.style.setProperty("--y", ((1 - u) * 100).toFixed(2) + "%");
    el.style.setProperty("--dentro", ((1 - u) * 9).toFixed(2) + "%");
    el.style.setProperty("--zoom", (1.02 + 0.08 * limita(s - i + 0.8)).toFixed(4));
    return u;
  };

  var pinta = function () {
    /* Portada: primer tramo, la foto se abre; después, una lámina por tramo. */
    var t = avanceDe(portada) * 3.2;
    var abre = suave(limita(t / 0.9));
    portada.style.setProperty("--e", abre.toFixed(4));
    var s = Math.max(0, t - 1);
    var activa = 0;
    capas.forEach(function (capa, i) {
      if (mueve(capa, s, i) > 0.5) activa = i;
    });
    capas.forEach(function (capa, i) {
      var luz = i === activa ? (i === 0 ? suave(limita((abre - 0.6) / 0.4)) : 1) : 0;
      capa.toggleAttribute("data-on", luz > 0);
      capa.style.setProperty("--luz", i === 0 && activa !== 0 ? "1" : luz.toFixed(3));
    });
    portada.querySelector(".intro").style.visibility = abre > 0.6 ? "hidden" : "visible";

    escenas.forEach(function (escena) {
      var p = avanceDe(escena.el) * (escena.pasos.length - 1);
      var activo = 0;
      escena.pasos.forEach(function (paso, i) {
        if (mueve(paso, p, i) > 0.45) activo = i;
      });
      escena.pasos.forEach(function (paso, i) {
        paso.toggleAttribute("data-on", i === activo);
        var abierto = i !== activo && paso.querySelector("details[open]");
        if (abierto) abierto.open = false;
      });
      escena.marcas.forEach(function (m, i) { m.toggleAttribute("data-on", i <= activo); });
      escena.botones.forEach(function (b, i) {
        if (i === activo) b.setAttribute("aria-current", "true");
        else b.removeAttribute("aria-current");
      });
    });

    if (cuaderno) {
      var alto = window.innerHeight;
      var c = cuaderno.getBoundingClientRect();
      var q = suave(limita((alto - c.top) / (alto * 0.8)));
      cuaderno.style.transform =
        "rotate(" + (-5 * (1 - q)).toFixed(2) + "deg) scale(" + (0.86 + 0.14 * q).toFixed(3) + ")";
    }
  };

  var pendiente = false;
  var pide = function () {
    if (pendiente) return;
    pendiente = true;
    requestAnimationFrame(function () { pendiente = false; pinta(); });
  };

  escenas.forEach(function (escena) {
    escena.botones.forEach(function (b) {
      b.addEventListener("click", function () {
        var recorrido = escena.el.offsetHeight - window.innerHeight;
        var arriba = escena.el.getBoundingClientRect().top + window.scrollY;
        window.scrollTo({ top: arriba + (recorrido * Number(b.dataset.ir)) / (escena.pasos.length - 1) });
      });
    });
  });

  window.addEventListener("scroll", pide, { passive: true });
  window.addEventListener("resize", pide);
  pinta();
})();
