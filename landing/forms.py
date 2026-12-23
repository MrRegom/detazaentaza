"""Formularios validados para el panel autogestionable movil."""
from django import forms
from django.core.exceptions import ValidationError
from django.forms import inlineformset_factory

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
    if not uploaded_file:
        return uploaded_file
    name = getattr(uploaded_file, "name", "").lower()
    if name and not name.endswith(ALLOWED_IMAGE_EXTENSIONS):
        raise ValidationError(
            "Formato no permitido. Sube una imagen JPG, JPEG, PNG o WebP."
        )
    if getattr(uploaded_file, "size", 0) > MAX_IMAGE_SIZE_BYTES:
        raise ValidationError("La imagen supera los 5 MB. Comprímela antes de subirla.")
    return uploaded_file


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
            "summary": forms.Textarea(attrs={"rows": 3}),
            "includes_text": forms.Textarea(attrs={"rows": 3}),
        }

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
            "description": forms.Textarea(attrs={"rows": 2}),
        }

    def clean_cover_image(self):
        return _validate_image_upload(self.cleaned_data.get("cover_image"))


class PastWorkshopPhotoForm(forms.ModelForm):
    class Meta:
        model = PastWorkshopPhoto
        fields = ["image", "caption", "order"]

    def clean_image(self):
        return _validate_image_upload(self.cleaned_data.get("image"))


PastWorkshopPhotoFormSet = inlineformset_factory(
    PastWorkshopAlbum,
    PastWorkshopPhoto,
    form=PastWorkshopPhotoForm,
    extra=2,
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
            "founder_image",
            "whatsapp_display",
            "whatsapp_number",
            "instagram_handle",
            "email",
        ]

    def clean_logo_image(self):
        return _validate_image_upload(self.cleaned_data.get("logo_image"))

    def clean_hero_image(self):
        return _validate_image_upload(self.cleaned_data.get("hero_image"))

    def clean_founder_image(self):
        return _validate_image_upload(self.cleaned_data.get("founder_image"))
