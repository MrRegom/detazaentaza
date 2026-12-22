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
      link.addEventListener("click", function () {
        if (window.innerWidth < 860) {
          closeMenu();
        }
      });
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
