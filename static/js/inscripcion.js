// Formulario de inscripción: celular chileno con +56 9 fijo y correo revisado al escribir.
(() => {
  const formulario = document.querySelector("form.tarjeta");
  if (!formulario) return;
  const correo = formulario.querySelector('input[name="email"]');
  const telefono = formulario.querySelector('input[name="whatsapp"]');

  const marcar = (campo, mensaje) => {
    campo.closest(".campo").querySelector(".error").textContent = mensaje;
    campo.setAttribute("aria-invalid", mensaje ? "true" : "false");
    return !mensaje;
  };

  // Un número de otro país empieza con "+" y se escribe completo.
  const ordenar = () => {
    let digitos = telefono.value.replace(/\D/g, "");
    let otroPais = telefono.value.trim().startsWith("+");
    if (otroPais && digitos.startsWith("569")) {
      digitos = digitos.slice(3);
      otroPais = false;
    }
    if (!otroPais && digitos.length > 8 && digitos.startsWith("569")) digitos = digitos.slice(3);
    if (!otroPais && digitos.length === 9 && digitos.startsWith("9")) digitos = digitos.slice(1);
    telefono.value = otroPais
      ? "+" + digitos.slice(0, 15)
      : digitos.slice(0, 8).replace(/^(\d{4})(?=\d)/, "$1 ");
    telefono.closest(".telefono").classList.toggle("telefono--otro", otroPais);
  };

  const revisarCorreo = () =>
    marcar(correo, /^[^\s@]+@[^\s@]+\.[a-z]{2,}$/i.test(correo.value.trim())
      ? "" : "Revisa el correo. Ejemplo: nombre@correo.cl");

  const revisarTelefono = () => {
    const digitos = telefono.value.replace(/\D/g, "");
    const bien = telefono.value.startsWith("+") ? digitos.length >= 10 : digitos.length === 8;
    return marcar(telefono, bien ? "" : "Faltan números: son 8 después del +56 9.");
  };

  const campos = [[correo, revisarCorreo], [telefono, revisarTelefono]].filter(([campo]) => campo);
  campos.forEach(([campo, revisar]) => {
    campo.addEventListener("blur", () => campo.value && revisar());
    campo.addEventListener("input", () => {
      if (campo === telefono) ordenar();
      if (campo.getAttribute("aria-invalid") === "true") revisar();
    });
  });
  if (telefono && telefono.value) ordenar();

  formulario.addEventListener("submit", (evento) => {
    const malos = campos.filter(([, revisar]) => !revisar());
    if (malos.length) {
      evento.preventDefault();
      malos[0][0].focus();
    }
  });
})();
