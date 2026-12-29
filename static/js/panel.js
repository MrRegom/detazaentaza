/* Helpers del panel movil (vista previa de imagen y agregar filas de fechas). */
(function () {
  "use strict";

  /* Las fotos del celular pesan mucho y Vercel rechaza envíos grandes: se reducen antes de subir. */
  var pendientes = 0;
  var achica = function (file) {
    if (file.size < 700 * 1024 || !window.createImageBitmap || typeof DataTransfer === "undefined") {
      return Promise.resolve(file);
    }
    return createImageBitmap(file, { imageOrientation: "from-image" }).then(function (bmp) {
      var k = Math.min(1, 1800 / Math.max(bmp.width, bmp.height));
      var lienzo = document.createElement("canvas");
      lienzo.width = Math.round(bmp.width * k);
      lienzo.height = Math.round(bmp.height * k);
      lienzo.getContext("2d").drawImage(bmp, 0, 0, lienzo.width, lienzo.height);
      var tipo = file.type === "image/png" ? "image/webp" : "image/jpeg";
      return new Promise(function (ok) {
        lienzo.toBlob(function (blob) {
          if (!blob || blob.size >= file.size) { return ok(file); }
          var ext = blob.type === "image/webp" ? ".webp" : blob.type === "image/png" ? ".png" : ".jpg";
          ok(new File([blob], file.name.replace(/\.[^.]+$/, "") + ext, { type: blob.type }));
        }, tipo, 0.85);
      });
    }).catch(function () { return file; });
  };

  var prepara = function (input, listo) {
    var files = Array.prototype.slice.call(input.files || []);
    if (!files.length) { return; }
    pendientes += 1;
    Promise.all(files.map(achica)).then(function (nuevos) {
      if (typeof DataTransfer !== "undefined") {
        var caja = new DataTransfer();
        nuevos.forEach(function (f) { caja.items.add(f); });
        input.files = caja.files;
      }
      pendientes -= 1;
      listo(nuevos);
    });
  };

  document.addEventListener("change", function (event) {
    var input = event.target;
    if (input.type !== "file") { return; }
    var foto = input.closest("[data-foto]");
    if (foto) {
      prepara(input, function (files) {
        var img = foto.querySelector("[data-foto-img]");
        img.src = URL.createObjectURL(files[0]);
        img.hidden = false;
        foto.querySelector("[data-foto-vacia]").hidden = true;
        foto.querySelector("[data-foto-estado]").textContent = "Foto nueva: aprieta Guardar para publicarla";
      });
    }
    if (input.closest("[data-subir]")) {
      prepara(input, function (files) {
        var vista = document.querySelector("[data-subir-vista]");
        vista.textContent = "";
        files.forEach(function (f) {
          var img = document.createElement("img");
          img.src = URL.createObjectURL(f);
          img.alt = f.name;
          vista.appendChild(img);
        });
        document.querySelector("[data-subir-estado]").textContent =
          files.length + (files.length === 1 ? " foto lista" : " fotos listas") + ": aprieta Guardar para subirlas.";
      });
    }
  });

  document.addEventListener("submit", function (event) {
    var total = 0;
    event.target.querySelectorAll('input[type="file"]').forEach(function (input) {
      Array.prototype.forEach.call(input.files || [], function (f) { total += f.size; });
    });
    var aviso = pendientes ? "Espera un momento, las fotos se están preparando." :
      total > 4 * 1024 * 1024 ? "Son demasiadas fotos juntas. Sube menos a la vez." : "";
    if (aviso) {
      event.preventDefault();
      window.alert(aviso);
    }
  });

  /* Acciones que envían correo: se confirma una vez para evitar un toque por error. */
  document.addEventListener("submit", function (event) {
    var pregunta = event.target.getAttribute("data-confirma");
    if (pregunta && !window.confirm(pregunta)) { event.preventDefault(); }
  });

  /* Buscar mientras se escribe, sin apretar "Filtrar". */
  var buscar = document.querySelector("[data-buscar]");
  if (buscar) {
    var limpia = function (t) { return t.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""); };
    buscar.addEventListener("input", function () {
      var texto = limpia(buscar.value.trim());
      document.querySelectorAll("article.persona").forEach(function (a) {
        a.hidden = limpia(a.querySelector("strong").parentNode.textContent).indexOf(texto) === -1;
      });
    });
  }

  document.querySelectorAll("[data-add-formset]").forEach(function (button) {
    button.addEventListener("click", function () {
      var prefix = button.getAttribute("data-add-formset");
      var container = document.querySelector('[data-formset-container="' + prefix + '"]');
      var totalInput = document.querySelector('input[name="' + prefix + '-TOTAL_FORMS"]');
      var template = document.getElementById(prefix + "-empty-template");
      if (!container || !totalInput || !template) {
        return;
      }
      var idx = parseInt(totalInput.value, 10);
      var html = template.innerHTML.replace(/__prefix__/g, String(idx));
      var wrapper = document.createElement("div");
      wrapper.innerHTML = html.trim();
      var node = wrapper.firstElementChild;
      if (node) {
        container.appendChild(node);
        totalInput.value = String(idx + 1);
      }
    });
  });
})();
