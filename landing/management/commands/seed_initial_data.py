"""Carga datos iniciales honestos y albumes reales de De Taza en Taza."""
from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand
from django.db import connection

from landing.models import (
    PastWorkshopAlbum,
    PastWorkshopPhoto,
    SiteConfiguration,
    Workshop,
    WorkshopDate,
)
from landing.views import DEFAULT_ALBUM_GALLERIES, INCLUYE


class Command(BaseCommand):
    help = "Crea configuracion base, dos talleres editables en agenda y albumes reales."

    def handle(self, *args, **options):
        SiteConfiguration.get_solo()

        if not Workshop.objects.exists():
            current = Workshop.objects.create(
                title="Club Journal de Tecitos",
                slug="club-journal-tecitos",
                slot_role=Workshop.SlotRole.CURRENT,
                status=Workshop.Status.OPEN,
                summary=(
                    "Un espacio de encuentros presenciales donde el té y el journaling "
                    "se unen para crear momentos de inspiración, creatividad y conexión."
                ),
                placeholder_variant="current",
                duration_text="",
                price_text="",
                show_price=False,
                includes_text="\n".join(INCLUYE),
                is_featured_on_landing=True,
                order=1,
            )
            WorkshopDate.objects.create(
                workshop=current,
                display_date="Próxima fecha por confirmar",
                subtitle="Consulta por cupos disponibles",
                availability=WorkshopDate.Availability.NOTIFY,
                spots_label="",
                order=1,
            )

            upcoming = Workshop.objects.create(
                title="Siguiente taller temático",
                slug="siguiente-taller-tematico",
                slot_role=Workshop.SlotRole.NEXT,
                status=Workshop.Status.UPCOMING,
                summary=(
                    "Tenemos nuevas temáticas y encuentros durante el año. Escríbenos "
                    "para enterarte antes de que se abran las inscripciones."
                ),
                placeholder_variant="upcoming",
                duration_text="",
                price_text="",
                show_price=False,
                includes_text="\n".join(INCLUYE),
                is_featured_on_landing=True,
                order=2,
            )
            WorkshopDate.objects.create(
                workshop=upcoming,
                display_date="Por confirmar",
                subtitle="Lista de aviso",
                availability=WorkshopDate.Availability.NOTIFY,
                spots_label="",
                order=1,
            )
            self.stdout.write(self.style.SUCCESS("Agenda inicial creada (2 talleres editables)."))
        else:
            self.stdout.write("Agenda existente detectada; no se duplicaron talleres.")

        if PastWorkshopAlbum.objects.exists():
            self.stdout.write("Galería existente detectada; no se duplicó.")
        elif connection.vendor != "sqlite" and not settings.USE_CLOUDINARY:
            self.stdout.write(self.style.WARNING(
                "Falta CLOUDINARY_URL: las fotos se perderían. Galería no creada."
            ))
        else:
            # Las fotos actuales quedan cargadas, para poder quitarlas o cambiarlas desde el panel.
            album = PastWorkshopAlbum.objects.create(title="Últimos encuentros")
            fotos = {}
            for galeria in DEFAULT_ALBUM_GALLERIES.values():
                fotos.update(dict(galeria["photos"]))
            for orden, (ruta, pie) in enumerate(fotos.items(), start=1):
                origen = settings.BASE_DIR / "static" / ruta
                with origen.open("rb") as archivo:
                    PastWorkshopPhoto.objects.create(
                        album=album, image=File(archivo, name=origen.name), caption=pie, order=orden
                    )
            self.stdout.write(self.style.SUCCESS(f"Galería creada ({len(fotos)} fotos)."))
