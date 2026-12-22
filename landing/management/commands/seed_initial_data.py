"""Carga datos iniciales honestos y albumes reales de De Taza en Taza."""
from django.core.management.base import BaseCommand

from landing.models import PastWorkshopAlbum, SiteConfiguration, Workshop, WorkshopDate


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
                includes_text=(
                    "Materiales incluidos\n"
                    "Té y algo dulce\n"
                    "Te llevas tu journal"
                ),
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
                includes_text=(
                    "Materiales incluidos\n"
                    "Té de bienvenida\n"
                    "Detalles preparados para cada sesión"
                ),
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

        if not PastWorkshopAlbum.objects.exists():
            seed_albums = [
                ("Edición Florecer", "Septiembre 2026", PastWorkshopAlbum.TapeTone.CORAL, 1),
                ("Encuentro de Octubre", "Octubre 2026", PastWorkshopAlbum.TapeTone.GOLD, 2),
                ("Edición Noviembre", "Noviembre 2026", PastWorkshopAlbum.TapeTone.SAGE, 3),
                ("Tardes de Club", "Club Journal", PastWorkshopAlbum.TapeTone.BEIGE, 4),
            ]
            for title, subtitle, tone, order in seed_albums:
                PastWorkshopAlbum.objects.create(
                    title=title,
                    subtitle=subtitle,
                    tape_tone=tone,
                    is_published=True,
                    order=order,
                )
            self.stdout.write(self.style.SUCCESS("Álbumes reales creados (4 recuerdos)."))
        else:
            self.stdout.write("Álbumes existentes detectados; no se duplicaron.")
