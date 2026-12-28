"""Formularios de inscripciones (público y panel)."""
import re

from django import forms
from django.utils import timezone

from .models import Encuentro, Inscripcion, SiteConfiguration


def normaliza_whatsapp(valor: str) -> str:
    """Deja el número en formato 569XXXXXXXX."""
    numero = re.sub(r"\D", "", valor)
    if len(numero) == 9 and numero.startswith("9"):
        numero = "56" + numero
    if not 10 <= len(numero) <= 15:
        raise forms.ValidationError("Revisa el número. Ejemplo: 9 1234 5678")
    return numero


class InscripcionForm(forms.ModelForm):
    acepta_condiciones = forms.BooleanField(
        label="He leído y acepto las condiciones de reserva y asistencia.",
        error_messages={"required": "Para inscribirte debes aceptar las condiciones."},
    )
    # Trampa para robots: una persona no ve este campo.
    sitio_web = forms.CharField(required=False)

    class Meta:
        model = Inscripcion
        fields = ["nombre", "email", "whatsapp", "tipo", "acepta_grupo"]
        widgets = {
            "nombre": forms.TextInput(attrs={"autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
            "whatsapp": forms.TextInput(attrs={"autocomplete": "tel", "inputmode": "tel"}),
            "tipo": forms.RadioSelect,
        }
        labels = {"acepta_grupo": "Autorizo que me agreguen al grupo del Club Journal de Tecitos."}

    def __init__(self, *args, encuentro, **kwargs):
        super().__init__(*args, **kwargs)
        self.encuentro = encuentro
        self.fields["tipo"].choices = [
            (Inscripcion.Tipo.NUEVA, f"Participante nueva · ${encuentro.precio_nueva:,}".replace(",", ".")),
            (Inscripcion.Tipo.ANTIGUA, f"Ya soy parte del Club · ${encuentro.precio_antigua:,}".replace(",", ".")),
        ]

    def clean_whatsapp(self):
        return normaliza_whatsapp(self.cleaned_data["whatsapp"])

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if (
            self.encuentro.inscripciones.filter(email__iexact=email)
            .exclude(estado=Inscripcion.Estado.CANCELADA)
            .exists()
        ):
            raise forms.ValidationError(
                "Ya hay una inscripción con este correo. Revisa tu correo o escríbenos por WhatsApp."
            )
        return email


def _fecha_hora():
    return forms.DateTimeInput(attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M")


class EncuentroForm(forms.ModelForm):
    class Meta:
        model = Encuentro
        fields = [
            "titulo", "descripcion", "fecha_hora", "lugar", "precio_nueva", "precio_antigua",
            "cupos", "umbral_ultimos", "cierre", "publicado", "info_previa", "cafe_opciones",
            "cafe_cierre",
        ]
        widgets = {
            "descripcion": forms.Textarea(attrs={"rows": 3}),
            "info_previa": forms.Textarea(attrs={"rows": 4}),
            "cafe_opciones": forms.Textarea(attrs={"rows": 4}),
            "fecha_hora": _fecha_hora(),
            "cierre": _fecha_hora(),
            "cafe_cierre": _fecha_hora(),
        }

    def clean(self):
        datos = super().clean()
        inicio, cierre = datos.get("fecha_hora"), datos.get("cierre")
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


class CafeForm(forms.Form):
    eleccion = forms.ChoiceField(label="¿Qué te preparamos?", widget=forms.RadioSelect)
    nota = forms.CharField(
        label="Algo que debamos saber (opcional)", required=False, max_length=200,
        help_text="Leche vegetal, alergias, sin azúcar…",
    )

    def __init__(self, *args, opciones, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["eleccion"].choices = [(o[:80], o[:80]) for o in opciones]
