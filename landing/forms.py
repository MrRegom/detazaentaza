"""Formularios validados para el panel autogestionable movil."""
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import UploadedFile
from django.forms import inlineformset_factory
from django.templatetags.static import static

from .templatetags.landing_tags import placeholder_static
from .models import (
    PastWorkshopAlbum,
    PastWorkshopPhoto,
    SiteConfiguration,
    Testimonial,
    Workshop,
    WorkshopDate,
)

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
ALLOWED_IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")


def _validate_image_upload(uploaded_file):
    # Solo se validan archivos nuevos: las fotos ya guardadas no traen extensión en Cloudinary.
    if not isinstance(uploaded_file, UploadedFile):
        return uploaded_file
    name = getattr(uploaded_file, "name", "").lower()
    if name and not name.endswith(ALLOWED_IMAGE_EXTENSIONS):
        raise ValidationError(
            "Formato no permitido. Sube una imagen JPG, JPEG, PNG o WebP."
        )
    if getattr(uploaded_file, "size", 0) > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError("La imagen supera los 5 MB. Comprímela antes de subirla.")
    return uploaded_file


class FotoInput(forms.ClearableFileInput):
    """Selector de foto con vista previa."""

    template_name = "panel/widgets/foto.html"
    base = ""

    def __init__(self, attrs=None):
        super().__init__({"accept": "image/jpeg,image/png,image/webp", **(attrs or {})})

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"]["base"] = static(self.base) if self.base else ""
        return context


def _foto(base=""):
    widget = FotoInput()
    widget.base = base
    return widget


class WorkshopForm(forms.ModelForm):
    class Meta:
        model = Workshop
        fields = [
            "title",
            "slot_role",
            "status",
            "summary",
            "cover_image",
            "cover_alt",
            "placeholder_variant",
            "duration_text",
            "location_text",
            "show_price",
            "price_text",
            "includes_text",
            "is_featured_on_landing",
            "order",
        ]
        widgets = {
            "cover_image": FotoInput(),
            "summary": forms.Textarea(attrs={"rows": 3}),
            "includes_text": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        variante = self.instance.placeholder_variant or "current"
        self.fields["cover_image"].widget.base = placeholder_static(variante)

    def clean_cover_image(self):
        return _validate_image_upload(self.cleaned_data.get("cover_image"))


class WorkshopDateForm(forms.ModelForm):
    class Meta:
        model = WorkshopDate
        fields = [
            "display_date",
            "subtitle",
            "availability",
            "spots_label",
            "whatsapp_message",
            "order",
        ]
        widgets = {
            "whatsapp_message": forms.TextInput(
                attrs={"placeholder": "Opcional: se genera automático si lo dejas vacío"}
            ),
        }


WorkshopDateFormSet = inlineformset_factory(
    Workshop,
    WorkshopDate,
    form=WorkshopDateForm,
    extra=1,
    can_delete=True,
)


class PastWorkshopAlbumForm(forms.ModelForm):
    class Meta:
        model = PastWorkshopAlbum
        fields = [
            "title",
            "subtitle",
            "description",
            "cover_image",
            "tape_tone",
            "is_published",
            "order",
        ]
        widgets = {
            "cover_image": FotoInput(),
            "description": forms.Textarea(attrs={"rows": 2}),
        }

    def clean_cover_image(self):
        return _validate_image_upload(self.cleaned_data.get("cover_image"))


class PastWorkshopPhotoForm(forms.ModelForm):
    class Meta:
        model = PastWorkshopPhoto
        fields = ["image", "caption", "order"]
        widgets = {"image": FotoInput()}

    def clean_image(self):
        return _validate_image_upload(self.cleaned_data.get("image"))


PastWorkshopPhotoFormSet = inlineformset_factory(
    PastWorkshopAlbum,
    PastWorkshopPhoto,
    form=PastWorkshopPhotoForm,
    extra=0,
    can_delete=True,
)


class TestimonialForm(forms.ModelForm):
    class Meta:
        model = Testimonial
        fields = ["quote", "author_name", "context_label", "is_published", "order"]
        widgets = {
            "quote": forms.Textarea(attrs={"rows": 3}),
        }


class SiteBrandImagesForm(forms.ModelForm):
    class Meta:
        model = SiteConfiguration
        fields = [
            "logo_image",
            "hero_image",
            "photo_cover_2",
            "photo_cover_3",
            "photo_card_club",
            "photo_card_parties",
            "photo_card_companies",
            "photo_collage_1",
            "photo_collage_2",
            "photo_collage_3",
            "photo_exp_themed",
            "photo_exp_tasting",
            "photo_exp_scrapbook",
            "photo_exp_parties",
            "photo_exp_companies",
            "whatsapp_display",
            "whatsapp_number",
            "instagram_handle",
            "email",
        ]
        labels = {"hero_image": "Portada 1"}
        widgets = {
            "logo_image": _foto("img/real/logo.webp"),
            "hero_image": _foto("img/real/exp-degustaciones.jpg"),
            "photo_cover_2": _foto("img/real/portada-mesa.jpg"),
            "photo_cover_3": _foto("img/real/portada-grupo.jpg"),
            "photo_card_club": _foto("img/real/exp-club.jpg"),
            "photo_card_parties": _foto("img/real/exp-celebraciones.jpg"),
            "photo_card_companies": _foto("img/real/exp-equipos.jpg"),
            "photo_collage_1": _foto("img/real/portada-journal.jpg"),
            "photo_collage_2": _foto("img/real/exp-club.jpg"),
            "photo_collage_3": _foto("img/real/portada-mesa.jpg"),
            "photo_exp_themed": _foto("img/real/exp-tematicos.jpg"),
            "photo_exp_tasting": _foto("img/real/exp-degustaciones.jpg"),
            "photo_exp_scrapbook": _foto("img/real/exp-scrapbook.jpg"),
            "photo_exp_parties": _foto("img/real/exp-celebraciones.jpg"),
            "photo_exp_companies": _foto("img/real/exp-equipos.jpg"),
        }

    def clean(self):
        datos = super().clean()
        for campo in [c for c in self.Meta.widgets if c in datos]:
            try:
                _validate_image_upload(datos[campo])
            except forms.ValidationError as error:
                self.add_error(campo, error)
        return datos


class AboutForm(forms.ModelForm):
    class Meta:
        model = SiteConfiguration
        fields = [
            "founder_image",
            "about_greeting",
            "about_name",
            "about_role",
            "about_text",
            "about_signature",
        ]
        labels = {"founder_image": "Tu foto"}
        widgets = {
            "founder_image": _foto("img/real/founder-natali.jpg"),
            "about_role": forms.Textarea(attrs={"rows": 2}),
            "about_text": forms.Textarea(attrs={"rows": 12}),
        }

    def clean_founder_image(self):
        return _validate_image_upload(self.cleaned_data.get("founder_image"))


PERMISO_USUARIOS = "Puede crear y administrar usuarios"


class NuevoUsuarioForm(UserCreationForm):
    is_superuser = forms.BooleanField(label=PERMISO_USUARIOS, required=False)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "first_name")
        labels = {"first_name": "Nombre (opcional)"}

    def save(self, commit=True):
        self.instance.is_staff = True
        self.instance.is_superuser = self.cleaned_data["is_superuser"]
        return super().save(commit)


class EditarUsuarioForm(forms.ModelForm):
    class Meta:
        model = get_user_model()
        fields = ["first_name", "is_active", "is_superuser"]
        labels = {
            "first_name": "Nombre (opcional)",
            "is_active": "Puede ingresar al panel",
            "is_superuser": PERMISO_USUARIOS,
        }
        help_texts = {"is_active": "", "is_superuser": ""}


class MensajesForm(forms.ModelForm):
    class Meta:
        model = SiteConfiguration
        fields = [
            "wa_general",
            "wa_club",
            "wa_degustaciones",
            "wa_journaling_scrapbook",
            "wa_celebraciones_privadas",
            "wa_experiencias_corporativas",
            "wa_integral",
            "wa_proximos",
            "wa_reserva",
            "wa_espera",
            "wa_aviso",
            "wa_arma",
            "correo_plazo",
        ]
        widgets = {campo: forms.Textarea(attrs={"rows": 3}) for campo in fields}
        widgets["correo_plazo"] = forms.Textarea(attrs={"rows": 5})

    def clean_correo_plazo(self):
        texto = self.cleaned_data["correo_plazo"]
        if "{fecha}" not in texto:
            raise ValidationError("Deja {fecha} en el texto, para que salgan el día y la hora.")
        return texto


class SeccionTestimoniosForm(forms.ModelForm):
    class Meta:
        model = SiteConfiguration
        fields = ["testimonials_title", "testimonials_intro"]
        widgets = {"testimonials_intro": forms.Textarea(attrs={"rows": 3})}


class SeccionGaleriaForm(forms.ModelForm):
    class Meta:
        model = SiteConfiguration
        fields = ["gallery_title", "gallery_intro"]
        widgets = {"gallery_intro": forms.Textarea(attrs={"rows": 7})}
