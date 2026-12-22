/* Helpers del panel movil (vista previa de imagen y agregar filas de fechas). */
(function () {
  "use strict";

  var fileInput = document.querySelector('input[type="file"][name="cover_image"]');
  var previewImg = document.getElementById("cover-preview-img");
  if (fileInput && previewImg) {
    fileInput.addEventListener("change", function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) {
        return;
      }
      var reader = new FileReader();
      reader.onload = function (event) {
        if (event.target && event.target.result) {
          previewImg.src = event.target.result;
        }
      };
      reader.readAsDataURL(file);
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
