// Formulario de inscripción: pocos toques, correo sugerido, acompañantes y valor de cada una.
(() => {
  const formulario = document.querySelector("form.tarjeta");
  if (!formulario) return;
  const DOMINIOS = ["gmail.com", "hotmail.com", "outlook.com", "yahoo.com", "icloud.com", "live.cl"];
  const esCorreo = (campo) => campo.type === "email";
  const esTelefono = (campo) => campo.type === "tel";

  const marcar = (campo, mensaje) => {
    campo.closest(".campo").querySelector(".error").textContent = mensaje;
    campo.setAttribute("aria-invalid", mensaje ? "true" : "false");
    return !mensaje;
  };

  // Un número de otro país empieza con "+" y se escribe completo.
  const ordenar = (telefono) => {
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

  const correoBien = (valor) => /^[^\s@]+@[^\s@]+\.[a-z]{2,}$/i.test(valor.trim());
  const telefonoBien = (valor) => {
    const digitos = valor.replace(/\D/g, "");
    return valor.startsWith("+") ? digitos.length >= 10 : digitos.length === 8;
  };
  const obligatorio = (campo) => !campo.closest(".acompanante") || !esCorreo(campo);

  const revisar = (campo) => {
    const valor = campo.value.trim();
    if (!valor && !obligatorio(campo)) return marcar(campo, "");
    if (esCorreo(campo)) return marcar(campo, correoBien(valor) ? "" : "Revisa el correo. Ejemplo: nombre@gmail.com");
    if (esTelefono(campo)) return marcar(campo, telefonoBien(valor) ? "" : "Faltan números: son 8 después del +56 9.");
    return marcar(campo, valor ? "" : "Escribe el nombre.");
  };

  // Terminaciones de correo para completar con un toque.
  const sugerir = (campo) => {
    let caja = campo.parentElement.querySelector(".sugerencias");
    if (!caja) {
      caja = document.createElement("span");
      caja.className = "sugerencias";
      campo.after(caja);
    }
    const [usuario, dominio = ""] = campo.value.trim().split("@");
    const opciones = usuario && !DOMINIOS.includes(dominio.toLowerCase())
      ? DOMINIOS.filter((d) => d.startsWith(dominio.toLowerCase())) : [];
    caja.replaceChildren(...opciones.map((d) => {
      const boton = document.createElement("button");
      boton.type = "button";
      boton.textContent = "@" + d;
      boton.addEventListener("click", (evento) => {
        evento.preventDefault();
        campo.value = usuario + "@" + d;
        caja.replaceChildren();
        marcar(campo, "");
        consultar(campo.closest("[data-persona]"));
      });
      return boton;
    }));
  };

  // ---------- valor de cada persona y total ----------
  const conGrupo = formulario.hasAttribute("data-grupo");
  const pesos = (n) => "$" + n.toLocaleString("es-CL");
  const personas = () => [...formulario.querySelectorAll("[data-persona]")];

  const resumir = () => {
    if (!conGrupo) return;
    const todas = personas();
    const enviar = formulario.querySelector("[data-enviar]");
    enviar.textContent = todas.length > 1 ? `Inscribirnos (${todas.length})` : "Inscribirme";
    const caja = formulario.querySelector(".resumen-pago");
    const listas = todas.filter((p) => p.dataset.valor);
    caja.hidden = !listas.length || listas.length < todas.length;
    if (caja.hidden) return;
    caja.querySelector("ul").replaceChildren(...todas.map((p, i) => {
      const fila = document.createElement("li");
      const nombre = p.querySelector('input[name$="nombre"]').value.trim();
      const quien = document.createElement("span");
      quien.textContent = (nombre || (i ? "Acompañante " + i : "Tú")) + (p.dataset.club === "no" ? " · con kit" : "");
      const valor = document.createElement("span");
      valor.textContent = pesos(Number(p.dataset.valor));
      fila.append(quien, valor);
      return fila;
    }));
    caja.querySelector("strong").textContent = pesos(todas.reduce((suma, p) => suma + Number(p.dataset.valor), 0));
  };

  function consultar(persona) {
    if (!conGrupo || !persona) return;
    const correo = persona.querySelector('input[type="email"]').value.trim();
    const telefono = persona.querySelector('input[type="tel"]').value.trim();
    const datos = new FormData();
    datos.set("email", correoBien(correo) ? correo : "");
    datos.set("whatsapp", telefonoBien(telefono) ? telefono : "");
    const clave = datos.get("email") + "|" + datos.get("whatsapp");
    if (persona.dataset.consultado === clave) return;
    persona.dataset.consultado = clave;
    const saludo = persona.querySelector(".saludo");
    const olvidar = () => { saludo.hidden = true; delete persona.dataset.valor; resumir(); };
    if (clave === "|") return olvidar();
    datos.set("csrfmiddlewaretoken", formulario.querySelector('[name="csrfmiddlewaretoken"]').value);
    fetch(formulario.dataset.club, { method: "POST", body: datos })
      .then((r) => (r.ok ? r.json() : {}))
      .then((r) => {
        if (persona.dataset.consultado !== clave) return;
        if (r.valor === undefined) return olvidar();
        persona.dataset.valor = r.valor;
        persona.dataset.club = r.club ? "si" : "no";
        const propia = !persona.classList.contains("acompanante");
        saludo.textContent = r.club
          ? (propia ? `☕ ¡Qué alegría tenerte de vuelta! Tu valor especial: ${pesos(r.valor)}`
                    : `☕ ¡Ya es parte del Club! Su valor: ${pesos(r.valor)}`)
          : (propia ? `🎁 ¡Bienvenida! Tu primera experiencia incluye kit: ${pesos(r.valor)}`
                    : `🎁 Primera vez: incluye kit de bienvenida, ${pesos(r.valor)}`);
        saludo.hidden = false;
        resumir();
      })
      .catch(olvidar);
  }

  let espera;
  formulario.addEventListener("input", (evento) => {
    const campo = evento.target;
    if (!campo.closest(".campo")) return;
    if (esTelefono(campo)) ordenar(campo);
    if (esCorreo(campo)) sugerir(campo);
    if (campo.getAttribute("aria-invalid") === "true") revisar(campo);
    if (campo.name.endsWith("nombre")) return resumir();
    clearTimeout(espera);
    espera = setTimeout(() => consultar(campo.closest("[data-persona]")), 600);
  });
  formulario.addEventListener("focusout", (evento) => {
    const campo = evento.target;
    if (!campo.closest(".campo") || !campo.value) return;
    revisar(campo);
    consultar(campo.closest("[data-persona]"));
  });

  // ---------- acompañantes ----------
  if (conGrupo) {
    const lista = formulario.querySelector("[data-lista]");
    const agregar = formulario.querySelector(".agregar");
    const total = formulario.querySelector('[name="a-TOTAL_FORMS"]');
    const maximo = Number(formulario.querySelector('[name="a-MAX_NUM_FORMS"]').value);
    const numerar = () => {
      lista.querySelectorAll("[data-numero]").forEach((n, i) => { n.textContent = i + 1; });
      agregar.hidden = lista.children.length >= maximo;
      resumir();
    };
    agregar.addEventListener("click", () => {
      const molde = formulario.querySelector("[data-molde]").innerHTML.replace(/__prefix__/g, total.value);
      total.value = Number(total.value) + 1;
      lista.insertAdjacentHTML("beforeend", molde);
      numerar();
      lista.lastElementChild.querySelector("input").focus();
    });
    lista.addEventListener("click", (evento) => {
      if (!evento.target.classList.contains("quitar")) return;
      // El número de formularios no baja: Django ignora los que ya no vienen.
      evento.target.closest(".acompanante").remove();
      numerar();
    });
    numerar();
  }

  formulario.querySelectorAll('input[type="tel"]').forEach((t) => t.value && ordenar(t));
  personas().forEach(consultar);

  formulario.addEventListener("submit", (evento) => {
    const campos = [...formulario.querySelectorAll('.campo input[type="email"], .campo input[type="tel"], .campo input[name$="nombre"]')];
    const malos = campos.filter((campo) => !revisar(campo));
    if (malos.length) {
      evento.preventDefault();
      malos[0].focus();
    }
  });
})();
