"""Configuracion del Django Admin en espanol para De Taza en Taza."""
from django.contrib import admin
from django.utils.html import format_html

from .models import (
    PastWorkshopAlbum,
    PastWorkshopPhoto,
    SiteConfiguration,
    Testimonial,
    Workshop,
    WorkshopDate,
)


class WorkshopDateInline(admin.TabularInline):
    model = WorkshopDate
    extra = 1
    fields = (
        "display_date",
        "subtitle",
        "availability",
        "spots_label",
        "whatsapp_message",
        "order",
    )


@admin.register(Workshop)
class WorkshopAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "slot_role",
        "status",
        "is_featured_on_landing",
        "show_price",
        "order",
        "cover_preview",
        "updated_at",
    )
    list_filter = ("status", "slot_role", "is_featured_on_landing", "show_price")
    list_editable = ("status", "slot_role", "is_featured_on_landing", "order")
    search_fields = ("title", "summary")
    prepopulated_fields = {"slug": ("title",)}
    inlines = [WorkshopDateInline]

    @admin.display(description="Portada")
    def cover_preview(self, obj: Workshop):
        if obj.cover_image:
            return format_html(
                '<img src="{}" alt="" style="height:40px;width:60px;object-fit:cover;border-radius:6px;" />',
                obj.cover_image.url,
            )
        return "Ilustración"


class PastWorkshopPhotoInline(admin.TabularInline):
    model = PastWorkshopPhoto
    extra = 1
    fields = ("image", "caption", "order")


@admin.register(PastWorkshopAlbum)
class PastWorkshopAlbumAdmin(admin.ModelAdmin):
    list_display = ("title", "subtitle", "tape_tone", "is_published", "order", "updated_at")
    list_filter = ("is_published", "tape_tone")
    list_editable = ("is_published", "order")
    search_fields = ("title", "subtitle", "description")
    inlines = [PastWorkshopPhotoInline]


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("author_name", "context_label", "is_published", "order", "created_at")
    list_filter = ("is_published",)
    list_editable = ("is_published", "order")
    search_fields = ("quote", "author_name", "context_label")


@admin.register(SiteConfiguration)
class SiteConfigurationAdmin(admin.ModelAdmin):
    list_display = ("brand_name", "whatsapp_display", "instagram_handle", "email", "updated_at")

    def has_add_permission(self, request):
        return not SiteConfiguration.objects.exists()
