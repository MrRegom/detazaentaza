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
    var inicio = Number(trigger.dataset.foto) || 0;
    if (!albums[idx]) {
      return;
    }
    activeAlbum = albums[idx];
    activeIndex = inicio;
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

/* Movimiento e interacción. */
(function () {
  "use strict";
  var conMovimiento = document.documentElement.classList.contains("motion");

  /* Arma tu encuentro: el mensaje de WhatsApp se escribe solo. */
  var arma = document.querySelector("[data-arma]");
  if (arma) {
    var personas = 6;
    var salida = arma.querySelector("output");
    var caja = arma.querySelector(".mensaje");
    var escribe = function () {
      var elegido = function (g) { return arma.querySelector('[data-grupo="' + g + '"] [aria-pressed="true"]').dataset.valor; };
      var texto = arma.dataset.plantilla
        .split("{ocasion}").join(elegido("ocasion"))
        .split("{actividad}").join(elegido("actividad"))
        .split("{personas}").join(personas + (personas === 1 ? " persona" : " personas"));
      salida.textContent = personas;
      caja.querySelector("p").textContent = texto;
      caja.querySelector("a").href = "https://wa.me/" + arma.dataset.telefono.replace(/\D/g, "") + "?text=" + encodeURIComponent(texto);
      caja.classList.remove("cambia");
      void caja.offsetWidth;
      caja.classList.add("cambia");
    };
    arma.addEventListener("click", function (e) {
      var chip = e.target.closest(".chip");
      var paso = e.target.closest("[data-paso]");
      if (chip) {
        chip.parentNode.querySelectorAll(".chip").forEach(function (c) { c.setAttribute("aria-pressed", String(c === chip)); });
      } else if (paso) {
        personas = Math.min(40, Math.max(1, personas + Number(paso.dataset.paso)));
      } else {
        return;
      }
      escribe();
    });
    escribe();
  }

  /* Deslizar con el dedo en el visor de fotos. */
  var visor = document.getElementById("album-lightbox");
  if (visor) {
    var desde = null;
    visor.addEventListener("touchstart", function (e) { desde = e.touches[0].clientX; }, { passive: true });
    visor.addEventListener("touchend", function (e) {
      var d = desde === null ? 0 : e.changedTouches[0].clientX - desde;
      var boton = visor.querySelector(d < 0 ? "[data-lightbox-next]" : "[data-lightbox-prev]");
      if (Math.abs(d) > 45 && !boton.hidden) boton.click();
    }, { passive: true });
  }

  /* En equipos con movimiento reducido, la persona decide si lo activa. */
  var mover = document.querySelector("[data-mover]");
  if (mover && document.documentElement.classList.contains("reducido")) {
    mover.hidden = false;
    mover.textContent = conMovimiento ? "Pausar animaciones" : "✿ Ver con animaciones";
    if (conMovimiento) document.querySelector("[data-nav]").appendChild(mover);
    mover.addEventListener("click", function () {
      try { localStorage.setItem("movimiento", conMovimiento ? "no" : "si"); } catch (e) {}
      location.href = location.pathname;
    });
  }

  if (!conMovimiento) return;

  /* Apariciones al entrar en pantalla. */
  var marca = function (selector, tipo) {
    document.querySelectorAll(selector).forEach(function (el, i) {
      el.dataset.aparece = tipo;
      el.style.transitionDelay = tipo === "sube" ? (i % 4) * 80 + "ms" : "";
    });
  };
  var n;
  var parte = function (nodo) {
    Array.from(nodo.childNodes).forEach(function (hijo) {
      if (hijo.nodeType === 1) return parte(hijo);
      if (hijo.nodeType !== 3) return;
      var trozos = document.createDocumentFragment();
      hijo.textContent.split(/(\s+)/).forEach(function (t) {
        if (!t.trim()) return trozos.appendChild(document.createTextNode(t));
        var s = document.createElement("span");
        s.className = "palabra";
        s.style.setProperty("--n", n++);
        s.textContent = t;
        trozos.appendChild(s);
      });
      nodo.replaceChild(trozos, hijo);
    });
  };
  if ("IntersectionObserver" in window) {
    var titulos = ".section h2, .integral h2, .arma h2, .cierre h2, .club-texto h2, .propuestas h2";
    document.querySelectorAll(titulos).forEach(function (h) { n = 0; parte(h); });
    marca(titulos, "titulo");
    marca(".workshop-media, .album-frame, .retrato img", "foto");
    marca(".steps-list li, .integral li, .club-texto p, .about-copy p, .contacto-datos > div", "sube");
    var vigia = new IntersectionObserver(function (entradas) {
      entradas.forEach(function (e) {
        if (!e.isIntersecting) return;
        e.target.classList.add("visto");
        vigia.unobserve(e.target);
      });
    }, { rootMargin: "0px 0px -8% 0px" });
    /* Las fotos recortadas se observan por su contenedor. */
    document.querySelectorAll("[data-aparece], .abanico, [data-firma]").forEach(function (el) { vigia.observe(el); });
  }

  /* Inclinación con brillo (solo con mouse). */
  if (matchMedia("(hover: hover) and (pointer: fine)").matches) {
    document.querySelectorAll(".workshop-media, .album-frame, .mensaje").forEach(function (el) {
      el.dataset.inclina = "";
      el.addEventListener("pointermove", function (e) {
        var r = el.getBoundingClientRect();
        var x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
        el.style.setProperty("--rx", ((0.5 - y) * 7).toFixed(2) + "deg");
        el.style.setProperty("--ry", ((x - 0.5) * 7).toFixed(2) + "deg");
        el.style.setProperty("--mx", (x * 100).toFixed(1) + "%");
        el.style.setProperty("--my", (y * 100).toFixed(1) + "%");
      });
      el.addEventListener("pointerleave", function () {
        el.style.removeProperty("--rx");
        el.style.removeProperty("--ry");
      });
    });
  }

  /* Pétalos al tocar. */
  document.addEventListener("click", function (e) {
    if (!e.clientX || !e.target.closest("a, button, summary") || e.target.closest(".lightbox")) return;
    for (var i = 0; i < 9; i++) {
      var p = document.createElement("i");
      p.className = "petalo";
      p.style.left = e.clientX + "px";
      p.style.top = e.clientY + "px";
      document.body.appendChild(p);
      var a = (Math.PI * 2 * i) / 9, d = 36 + Math.random() * 46;
      p.animate(
        [{ transform: "translate(-50%,-50%) scale(1)", opacity: 1 },
         { transform: "translate(" + Math.cos(a) * d + "px," + (Math.sin(a) * d + 34) + "px) rotate(" + (180 + Math.random() * 220) + "deg) scale(.3)", opacity: 0 }],
        { duration: 800, easing: "cubic-bezier(.16,1,.3,1)" }
      ).onfinish = p.remove.bind(p);
    }
  });

  /* Avance por scroll, con inercia para que se sienta fluido. */
  var limita = function (v) { return Math.min(1, Math.max(0, v)); };
  var suave = function (t) { return t * t * (3 - 2 * t); };
  var y = window.scrollY, alto = window.innerHeight;
  var portada = document.querySelector("[data-portada]");
  var intro = portada.querySelector(".intro");
  var capas = Array.from(portada.querySelectorAll(".capa"));
  var escenas = Array.from(document.querySelectorAll("[data-escena]")).map(function (el) {
    return { el: el, pasos: Array.from(el.querySelectorAll(".paso")),
      botones: Array.from(el.querySelectorAll("[data-ir]")), marcas: Array.from(el.querySelectorAll(".avance i")) };
  });
  var collage = document.querySelector("[data-collage]");
  var hilo = document.querySelector(".hilo");
  var anillo = document.querySelector(".wsp-avance circle");

  var arriba = function (el) { return el.getBoundingClientRect().top + window.scrollY; };
  var avanceDe = function (el) { return limita((y - arriba(el)) / (el.offsetHeight - alto)); };
  var subida = function (s, i) { return i <= 0 ? 1 : suave(limita((s - (i - 1) - 0.1) / 0.8)); };
  var mueve = function (el, foto, s, i, fondo) {
    var u = subida(s, i);
    el.style.setProperty("--y", ((1 - u) * 100).toFixed(3) + "%");
    foto.style.setProperty("--dentro", ((1 - u) * fondo).toFixed(3) + "%");
    foto.style.setProperty("--zoom", (1.02 + 0.1 * limita(s - i + 0.8)).toFixed(4));
    return u;
  };

  /* En el celular la foto parte justo debajo del texto, sea cual sea su largo. */
  var mide = function () {
    if (window.innerWidth >= 900) return portada.style.removeProperty("--alto-texto");
    var tope = Math.min(intro.offsetHeight + 16, window.innerHeight - 90);
    portada.style.setProperty("--alto-texto", tope + "px");
  };
  mide();
  window.addEventListener("resize", mide);
  if (document.fonts) document.fonts.ready.then(mide);

  var pinta = function () {
    var t = avanceDe(portada) * 3.2;
    var abre = suave(limita(t / 0.9));
    portada.style.setProperty("--e", abre.toFixed(4));
    var s = Math.max(0, t - 1), activa = 0;
    capas.forEach(function (capa, i) { if (mueve(capa, capa, s, i, -60) > 0.5) activa = i; });
    capas.forEach(function (capa, i) {
      var luz = i === activa ? (i === 0 ? suave(limita((abre - 0.6) / 0.4)) : 1) : 0;
      capa.toggleAttribute("data-on", luz > 0);
      capa.style.setProperty("--luz", i === 0 && activa !== 0 ? "1" : luz.toFixed(3));
    });
    intro.style.visibility = abre > 0.8 ? "hidden" : "visible";

    escenas.forEach(function (escena) {
      var p = avanceDe(escena.el) * (escena.pasos.length - 1), activo = 0;
      escena.pasos.forEach(function (paso, i) {
        var foto = paso.querySelector(".foto");
        if (mueve(foto, foto, p, i, 9) > 0.5) activo = i;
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

    if (collage) {
      var arma = suave(limita((alto - (arriba(collage) - y)) / (alto * 0.85)));
      collage.style.setProperty("--a", arma.toFixed(4));
    }
    if (hilo) {
      var todo = limita(y / (document.documentElement.scrollHeight - alto));
      var mece = Math.max(-16, Math.min(16, (window.scrollY - y) * 0.12));
      hilo.style.setProperty("--baja", todo.toFixed(4));
      hilo.style.setProperty("--mece", mece.toFixed(2) + "deg");
      hilo.style.setProperty("--ver", y > arriba(portada) + portada.offsetHeight - alto ? "1" : "0");
    }
    if (anillo) anillo.style.strokeDashoffset = (100 - 100 * limita(y / (document.documentElement.scrollHeight - alto))).toFixed(2);
  };

  var corriendo = false, antes = 0;
  var cuadro = function (ahora) {
    var k = 1 - Math.exp(-Math.min(64, ahora - antes) / 85);
    antes = ahora;
    y += (window.scrollY - y) * k;
    if (Math.abs(window.scrollY - y) < 0.4) y = window.scrollY;
    pinta();
    corriendo = y !== window.scrollY;
    if (corriendo) requestAnimationFrame(cuadro);
  };
  var pide = function () {
    alto = window.innerHeight;
    if (corriendo) return;
    corriendo = true;
    antes = performance.now();
    requestAnimationFrame(cuadro);
  };

  escenas.forEach(function (escena) {
    escena.botones.forEach(function (b) {
      b.addEventListener("click", function () {
        var recorrido = escena.el.offsetHeight - alto;
        window.scrollTo({ top: arriba(escena.el) + (recorrido * Number(b.dataset.ir)) / (escena.pasos.length - 1) });
      });
    });
  });

  window.addEventListener("scroll", pide, { passive: true });
  window.addEventListener("resize", pide);
  pinta();
})();

/* Carrusel de reseñas: la barra del punto activo marca el tiempo; al pausarla se pausa todo. */
(function () {
  "use strict";
  var caja = document.querySelector("[data-carrusel]");
  if (!caja) { return; }
  var slides = Array.prototype.slice.call(caja.querySelectorAll(".quote-card"));
  var mandos = caja.querySelector(".carrusel-mandos");
  if (slides.length < 2 || !mandos) { return; }
  var puntos = caja.querySelectorAll("[data-ver]");
  var pausa = caja.querySelector("[data-pausa]");
  var actual = 0;
  var motivos = { fuera: true };

  slides.forEach(function (slide) {
    var p = slide.querySelector("p");
    var palabras = p.textContent.trim().split(/\s+/);
    p.textContent = "";
    palabras.forEach(function (palabra, i) {
      var s = document.createElement("span");
      s.className = "p";
      s.style.setProperty("--i", Math.min(i, 40));
      s.textContent = palabra;
      p.appendChild(s);
      p.appendChild(document.createTextNode(" "));
    });
  });

  var muestra = function (n) {
    actual = (n + slides.length) % slides.length;
    slides.forEach(function (s, i) { s.toggleAttribute("data-activa", i === actual); });
    puntos.forEach(function (b, i) {
      if (i === actual) { b.setAttribute("aria-current", "true"); } else { b.removeAttribute("aria-current"); }
    });
  };
  var quieto = function (motivo, si) {
    motivos[motivo] = si;
    caja.toggleAttribute("data-quieto", Object.keys(motivos).some(function (k) { return motivos[k]; }));
  };

  caja.classList.add("js-carrusel");
  mandos.hidden = false;
  muestra(0);
  quieto("fuera", true);
  void caja.offsetWidth;
  caja.classList.add("listo");

  mandos.addEventListener("click", function (e) {
    var boton = e.target.closest("button");
    if (!boton) { return; }
    if (boton.dataset.moverA) { muestra(actual + Number(boton.dataset.moverA)); }
    else if (boton.dataset.ver) { muestra(Number(boton.dataset.ver)); }
    else {
      var si = boton.getAttribute("aria-pressed") !== "true";
      boton.setAttribute("aria-pressed", String(si));
      boton.textContent = si ? "Seguir" : "Pausar";
      quieto("boton", si);
    }
  });
  caja.addEventListener("animationend", function (e) {
    if (e.animationName === "llena") { muestra(actual + 1); }
  });
  caja.addEventListener("pointerenter", function (e) { if (e.pointerType === "mouse") { quieto("raton", true); } });
  caja.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse") { quieto("raton", false); } });
  caja.addEventListener("focusin", function (e) { if (e.target.matches(":focus-visible")) { quieto("foco", true); } });
  caja.addEventListener("focusout", function () { quieto("foco", false); });

  var x = null;
  caja.addEventListener("touchstart", function (e) { x = e.touches[0].clientX; }, { passive: true });
  caja.addEventListener("touchend", function (e) {
    if (x === null) { return; }
    var d = e.changedTouches[0].clientX - x;
    if (Math.abs(d) > 45) { muestra(actual + (d < 0 ? 1 : -1)); }
    x = null;
  });

  if ("IntersectionObserver" in window) {
    new IntersectionObserver(function (es) { quieto("fuera", !es[0].isIntersecting); }, { threshold: 0.4 }).observe(caja);
  } else {
    quieto("fuera", false);
  }
})();
