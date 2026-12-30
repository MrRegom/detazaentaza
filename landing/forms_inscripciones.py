"""Formularios de inscripciones (público y panel)."""
import re
from io import BytesIO
from pathlib import Path

from django import forms
from django.core.files.base import ContentFile
from django.utils import timezone
from PIL import Image, ImageOps

from .forms import _foto, _validate_image_upload
from .models import Encuentro, Inscripcion, Integrante, SiteConfiguration, Workshop


def normaliza_whatsapp(valor: str) -> str:
    """Deja el número chileno en formato 569XXXXXXXX; de otros países, con su código."""
    numero = re.sub(r"\D", "", valor)
    if len(numero) == 9 and numero.startswith("9"):
        numero = "56" + numero
    chileno = len(numero) == 11 and numero.startswith("569")
    extranjero = valor.strip().startswith("+") and not numero.startswith("56") and 10 <= len(numero) <= 15
    if not (chileno or extranjero):
        raise forms.ValidationError("Revisa el número. Ejemplo: +56 9 1234 5678")
    return numero


def completa_whatsapp(valor: str) -> str:
    """El formulario ya muestra "+56 9": con 8 dígitos se completa solo."""
    if re.fullmatch(r"(\s*\d){8}\s*", valor):
        valor = "569" + valor
    return normaliza_whatsapp(valor)


MAX_ACOMPANANTES = 5


class AcompananteForm(forms.Form):
    nombre = forms.CharField(
        max_length=120, error_messages={"required": "Escribe su nombre."},
        widget=forms.TextInput(attrs={"autocomplete": "off", "placeholder": "Nombre y apellido"}),
    )
    whatsapp = forms.CharField(
        max_length=20, error_messages={"required": "Escribe su número."},
        widget=forms.TextInput(attrs={"type": "tel", "inputmode": "tel", "autocomplete": "off", "placeholder": "1234 5678"}),
    )
    email = forms.EmailField(
        required=False, error_messages={"invalid": "Revisa el correo."},
        widget=forms.EmailInput(attrs={"autocomplete": "off", "placeholder": "Opcional"}),
    )

    def __init__(self, *args, encuentro=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.encuentro = encuentro

    def clean_whatsapp(self):
        numero = completa_whatsapp(self.cleaned_data["whatsapp"])
        if self.encuentro and self.encuentro.inscripciones.filter(
            whatsapp=numero, estado__in=[Inscripcion.Estado.PENDIENTE, Inscripcion.Estado.PAGADA]
        ).exists():
            raise forms.ValidationError("Ese número ya está inscrito en este encuentro.")
        return numero

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if email and self.encuentro and self.encuentro.inscripciones.filter(email__iexact=email).exclude(
            estado=Inscripcion.Estado.CANCELADA
        ).exists():
            raise forms.ValidationError("Ese correo ya está inscrito en este encuentro.")
        return email


AcompanantesFormSet = forms.formset_factory(
    AcompananteForm, extra=0, max_num=MAX_ACOMPANANTES, validate_max=True
)


class InscripcionForm(forms.ModelForm):
    acepta_condiciones = forms.BooleanField(
        label="He leído y acepto las condiciones de reserva y asistencia.",
        error_messages={"required": "Para inscribirte debes aceptar las condiciones."},
    )
    # Trampa para robots: una persona no ve este campo.
    sitio_web = forms.CharField(required=False)

    class Meta:
        model = Inscripcion
        fields = ["nombre", "email", "whatsapp", "acepta_grupo"]
        widgets = {
            "nombre": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "nombre@correo.cl"}),
            "whatsapp": forms.TextInput(
                attrs={"type": "tel", "autocomplete": "tel", "inputmode": "tel", "placeholder": "1234 5678"}
            ),
        }
        labels = {"acepta_grupo": "Autorizo que me agreguen al grupo del Club Journal de Tecitos."}
        error_messages = {"email": {"invalid": "Revisa el correo. Ejemplo: nombre@correo.cl"}}

    def __init__(self, *args, encuentro, en_espera=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.encuentro = encuentro
        self.en_espera = en_espera
        self.fields["email"].required = True
        if en_espera:  # la lista de espera solo pide nombre y correo
            for campo in ("whatsapp", "acepta_grupo", "acepta_condiciones"):
                del self.fields[campo]
            return
        self.fields["whatsapp"].required = True

    def clean_whatsapp(self):
        valor = self.cleaned_data["whatsapp"]
        return completa_whatsapp(self.cleaned_data["whatsapp"])

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        previas = self.encuentro.inscripciones.filter(email__iexact=email).exclude(
            estado=Inscripcion.Estado.CANCELADA
        )
        en_lista = previas.filter(estado=Inscripcion.Estado.ESPERA).first()
        if en_lista and not self.en_espera:
            # Ya estaba en la lista de espera: se completa esa misma inscripción.
            self.instance.pk, self.instance.creada = en_lista.pk, en_lista.creada
            self.instance.token = en_lista.token
            self.instance._state.adding = False
        elif previas.exists():
            raise forms.ValidationError(
                "Ya hay una inscripción con este correo. Revisa tu correo o escríbenos por WhatsApp."
            )
        return email


def leer_integrantes(texto: str) -> tuple[int, list[str]]:
    """Una persona por línea, con su nombre y número o correo en cualquier orden."""
    nuevas, malas = 0, []
    for linea in filter(None, (l.strip() for l in texto.splitlines())):
        correo = re.search(r"[^\s,;<>]+@[^\s,;<>]+\.[A-Za-z]{2,}", linea)
        resto = linea.replace(correo.group(), " ") if correo else linea
        telefono = re.search(r"\+?\d[\d ().-]{6,}\d", resto)
        numero = ""
        if telefono:
            try:
                numero = completa_whatsapp(telefono.group())
                resto = resto.replace(telefono.group(), " ")
            except forms.ValidationError:
                pass
        email = correo.group().lower() if correo else ""
        if not (numero or email):
            malas.append(linea[:40])
            continue
        nombre = " ".join(re.sub(r"[,;:\t|]+", " ", resto).split()).strip(" -")[:120]
        ya = Integrante.objects.filter(whatsapp=numero) if numero else Integrante.objects.filter(email=email)
        if not ya.exists():
            Integrante.objects.create(nombre=nombre, whatsapp=numero, email=email)
            nuevas += 1
    return nuevas, malas


def _fecha_hora():
    return forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


class EncuentroForm(forms.ModelForm):
    class Meta:
        model = Encuentro
        fields = [
            "taller", "titulo", "descripcion", "fecha_hora", "lugar", "precio_nueva", "precio_antigua",
            "cupos", "umbral_ultimos", "cierre", "publicado", "info_previa", "cafe_opciones",
            "acompanamiento_opciones",
            "momento_pregunta", "momento_opciones",
            "texto_nota", "cafe_cierre",
        ]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 3}),
            "info_previa": forms.Textarea(attrs={"rows": 4}),
            "cafe_opciones": forms.Textarea(attrs={"rows": 4}),
            "acompanamiento_opciones": forms.Textarea(attrs={"rows": 4}),
            "momento_opciones": forms.Textarea(attrs={"rows": 3}),
            "fecha_hora": _fecha_hora(),
            "cierre": _fecha_hora(),
            "cafe_cierre": _fecha_hora(),
        }

    def clean(self):
        datos = super().clean()
        inicio, cierre = datos.get("fecha_hora"), datos.get("cierre")
        taller = datos.get("taller")
        proximo = taller and taller.status == Workshop.Status.UPCOMING
        if datos.get("publicado") and not inicio and not proximo:
            self.add_error("fecha_hora", "Escribe la fecha para poder mostrarlo en la página.")
        if inicio and datos.get("publicado") and inicio <= timezone.now():
            self.add_error(
                "fecha_hora",
                "Esta fecha y hora ya pasaron, así que no aparecería en la página. "
                "Elige una futura o apaga «Visible en la página».",
            )
        if inicio and cierre and cierre > inicio:
            self.add_error("cierre", "El cierre no puede ser después de que comience el encuentro.")
        return datos


class DatosTransferenciaForm(forms.ModelForm):
    class Meta:
        model = SiteConfiguration
        fields = ["transfer_data", "booking_terms"]
        widgets = {
            "transfer_data": forms.Textarea(attrs={"rows": 7}),
            "booking_terms": forms.Textarea(attrs={"rows": 8}),
        }


class PlazosForm(forms.ModelForm):
    horas_reserva = forms.IntegerField(
        label=SiteConfiguration._meta.get_field("horas_reserva").verbose_name,
        help_text=SiteConfiguration._meta.get_field("horas_reserva").help_text,
        min_value=1, max_value=720,
    )

    class Meta:
        model = SiteConfiguration
        fields = ["horas_reserva", "horas_recordatorio_1", "horas_recordatorio_2"]

    def clean(self):
        datos = super().clean()
        plazo = datos.get("horas_reserva")
        for campo in ("horas_recordatorio_1", "horas_recordatorio_2"):
            if plazo and (datos.get(campo) or 0) >= plazo:
                self.add_error(campo, "Debe ser menor que las horas que se guarda el cupo.")
        return datos


class CafeForm(forms.Form):
    eleccion = forms.ChoiceField(label="¿Qué te preparamos?", widget=forms.RadioSelect)
    acompanamiento = forms.ChoiceField(label="¿Y para acompañar?", widget=forms.RadioSelect)
    momento = forms.ChoiceField(label="¿En qué momento?", widget=forms.RadioSelect)
    nota = forms.CharField(
        label="Algo que debamos saber (opcional)", required=False, max_length=200,
    )

    def __init__(self, *args, opciones, acompanamientos, texto_nota="", momentos=(), pregunta="", **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nota"].help_text = texto_nota
        if pregunta:
            self.fields["momento"].label = pregunta
        for campo, lista in (("eleccion", opciones), ("acompanamiento", acompanamientos), ("momento", momentos)):
            if lista:
                self.fields[campo].choices = [(o[:80], o[:80]) for o in lista]
            else:
                del self.fields[campo]


def _texto(campo, filas, **extra):
    """Campo de texto con el mismo nombre y ayuda que en el modelo."""
    original = Encuentro._meta.get_field(campo)
    return forms.CharField(
        label=original.verbose_name, help_text=original.help_text, required=False,
        widget=forms.Textarea(attrs={"rows": filas}), **extra,
    )


def _recortar_portada(archivo):
    """Deja la foto en el formato del encabezado; los correos no saben recortar."""
    with Image.open(archivo) as original:
        foto = ImageOps.fit(ImageOps.exif_transpose(original).convert("RGB"), (1120, 440))
    salida = BytesIO()
    foto.save(salida, "JPEG", quality=84, optimize=True)
    return ContentFile(salida.getvalue(), name=f"{Path(archivo.name).stem}.jpg")


class InscripcionTallerForm(forms.Form):
    """Datos de inscripción en línea dentro del formulario de un taller (Agenda)."""

    fecha_hora = forms.DateTimeField(
        label="Fecha y hora del encuentro", required=False, widget=_fecha_hora(),
        help_text="Con esto aparece el botón «Inscribirme» cuando el taller está abierto.",
    )
    cupos = forms.IntegerField(label="Cupos", min_value=0, max_value=1000, required=False)
    precio_nueva = forms.IntegerField(label="Valor participante nueva", min_value=0, required=False)
    precio_antigua = forms.IntegerField(label="Valor integrante del Club", min_value=0, required=False)
    cierre = forms.DateTimeField(
        label="Cierre de inscripciones (opcional)", required=False, widget=_fecha_hora()
    )
    info_previa = _texto("info_previa", 7, max_length=1200)
    cafe_opciones = _texto("cafe_opciones", 4)
    acompanamiento_opciones = _texto("acompanamiento_opciones", 4)
    momento_pregunta = forms.CharField(label="Pregunta del momento (encuesta)", required=False, max_length=160)
    momento_opciones = _texto("momento_opciones", 3)
    texto_nota = forms.CharField(
        label=Encuentro._meta.get_field("texto_nota").verbose_name,
        help_text=Encuentro._meta.get_field("texto_nota").help_text,
        required=False, max_length=200, widget=forms.Textarea(attrs={"rows": 3}),
    )
    foto_correo = forms.ImageField(
        label=Encuentro._meta.get_field("foto_correo").verbose_name,
        help_text=Encuentro._meta.get_field("foto_correo").help_text,
        required=False, widget=_foto("img/real/correo-portada.jpg"),
    )

    def __init__(self, *args, taller, **kwargs):
        previo = taller.encuentros.filter(eliminado__isnull=True).order_by("-pk").first() if taller.pk else None
        self.actual = None if previo and previo.ya_paso else previo
        base = previo or Encuentro()
        inicial = {c: getattr(base, c) for c in (
            "cupos", "precio_nueva", "precio_antigua",
            "info_previa", "cafe_opciones", "acompanamiento_opciones", "foto_correo",
            "momento_pregunta", "momento_opciones",
            "texto_nota",
        )}
        if self.actual:
            for campo in ("fecha_hora", "cierre"):
                valor = getattr(self.actual, campo)
                inicial[campo] = timezone.localtime(valor) if valor else None
        super().__init__(*args, initial=inicial, prefix="insc", **kwargs)

    def clean_foto_correo(self):
        foto = self.cleaned_data.get("foto_correo")
        if foto is False:  # marcó «quitar»: vuelve la foto de las tazas
            return ""
        nombre = self.add_prefix("foto_correo")
        if nombre in self.files:
            return _recortar_portada(_validate_image_upload(foto))
        return foto or None

    def clean(self):
        datos = super().clean()
        if not datos.get("momento_pregunta"):
            datos["momento_pregunta"] = Encuentro._meta.get_field("momento_pregunta").default
        inicio, cierre = datos.get("fecha_hora"), datos.get("cierre")
        if inicio and inicio <= timezone.now():
            self.add_error("fecha_hora", "Esta fecha y hora ya pasaron. Elige una futura.")
        if inicio and cierre and cierre > inicio:
            self.add_error("cierre", "El cierre no puede ser después de que comience el encuentro.")
        return datos
