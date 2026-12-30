"""Pruebas automatizadas de la landing y el panel autogestionable."""
from io import BytesIO
import shutil
import tempfile
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import DatabaseError
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from landing.models import PastWorkshopAlbum, Testimonial, Workshop, WorkshopDate


def _make_test_image(name="test.png", color=(235, 161, 143)) -> SimpleUploadedFile:
    buf = BytesIO()
    Image.new("RGB", (200, 120), color=color).save(buf, format="PNG")
    buf.seek(0)
    return SimpleUploadedFile(name, buf.read(), content_type="image/png")


MEDIA_PRUEBAS = tempfile.mkdtemp()


def tearDownModule():
    shutil.rmtree(MEDIA_PRUEBAS, ignore_errors=True)


@override_settings(MEDIA_ROOT=MEDIA_PRUEBAS)
class LandingTests(TestCase):
    def setUp(self):
        call_command("seed_initial_data")

    def test_seed_is_idempotent(self):
        call_command("seed_initial_data")
        self.assertEqual(Workshop.objects.count(), 2)
        self.assertEqual(PastWorkshopAlbum.objects.count(), 1)
        self.assertEqual(PastWorkshopAlbum.objects.get().photos.count(), 13)
        self.assertEqual(Testimonial.objects.count(), 0)

    def test_landing_renders_brief_invariants(self):
        response = self.client.get(reverse("landing:home"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")

        self.assertIn("Talleres, encuentros y experiencias creativas en torno al té", html)
        self.assertIn("La hora del té,", html)
        self.assertIn("una pausa", html)
        self.assertIn("para el alma.", html)
        self.assertIn("detazaentazacl@gmail.com", html)
        self.assertIn("https://wa.me/56995234180?text=", html)
        self.assertIn("@detaza_entaza", html)
        self.assertIn("img/real/logo.webp", html)
        self.assertIn("img/real/founder-natali.jpg", html)
        self.assertIn("img/real/agenda-current.jpg", html)
        self.assertIn("img/real/exp-equipos.jpg", html)
        self.assertIn("img/real/exp-scrapbook.jpg", html)
        self.assertIn("Journaling creativo &amp; Scrapbook", html)
        self.assertIn("Últimos", html)
        self.assertIn("Degustación de tecitos", html)
        self.assertNotIn("Edición Florecer", html)
        self.assertNotIn("Aquí va el mensaje de una participante", html)
        self.assertIn("Experiencias de té &amp; Degustaciones", html)
        self.assertIn("Descubre nuevas variedades, conoce marcas colaboradoras", html)
        self.assertNotIn("Cada sesión propone una temática especial, degustaciones", html)  # la clienta pidió quitarlo por repetido

        # Criterio obligatorio del brief: eliminar completamente esta categoria
        self.assertNotIn("Manualidades &amp; Proyectos creativos", html)
        self.assertNotIn("Manualidades & Proyectos creativos", html)

        # Sin precios fijos por defecto ni estilos/scripts embebidos
        self.assertNotIn("$XX.XXX", html)
        self.assertNotIn("<style", html.lower())
        self.assertNotIn("<script>", html.lower())

    def test_price_is_hidden_unless_explicitly_enabled(self):
        workshop = Workshop.objects.first()
        workshop.price_text = "$25.000"
        workshop.show_price = False
        workshop.save()

        html_hidden = self.client.get(reverse("landing:home")).content.decode("utf-8")
        self.assertNotIn("$25.000", html_hidden)

        workshop.show_price = True
        workshop.save()
        html_visible = self.client.get(reverse("landing:home")).content.decode("utf-8")
        self.assertIn("$25.000", html_visible)

    def test_draft_workshop_is_not_public(self):
        Workshop.objects.create(
            title="Taller Secreto Borrador",
            summary="No debe salir publicado",
            status=Workshop.Status.DRAFT,
            is_featured_on_landing=True,
        )
        html = self.client.get(reverse("landing:home")).content.decode("utf-8")
        self.assertNotIn("Taller Secreto Borrador", html)

    def test_landing_survives_unmigrated_database_gracefully(self):
        with patch("landing.views.SiteConfiguration.get_solo", side_effect=DatabaseError("no table")):
            response = self.client.get(reverse("landing:home"))
        self.assertEqual(response.status_code, 200)
        html = response.content.decode("utf-8")
        self.assertIn("Club Journal de Tecitos", html)
        self.assertIn("Últimos", html)


@override_settings(MEDIA_ROOT=MEDIA_PRUEBAS)
class PanelTests(TestCase):
    def setUp(self):
        call_command("seed_initial_data")
        user_model = get_user_model()
        self.staff = user_model.objects.create_user(
            username="natali",
            password="SafePassword123!",
            is_staff=True,
        )
        self.regular = user_model.objects.create_user(
            username="visitante",
            password="SafePassword123!",
            is_staff=False,
        )

    def test_panel_requires_staff_login(self):
        resp = self.client.get(reverse("landing:panel_dashboard"))
        self.assertRedirects(resp, reverse("landing:panel_login"))

        self.client.force_login(self.regular)
        resp_regular = self.client.get(reverse("landing:panel_dashboard"))
        self.assertRedirects(resp_regular, reverse("landing:panel_login"))

    def test_staff_can_update_workshop_photo_and_dates(self):
        self.client.force_login(self.staff)
        workshop = Workshop.objects.order_by("order").first()
        first_date = workshop.dates.first()

        payload = {
            "title": "Tea Journal Botánico",
            "slot_role": Workshop.SlotRole.CURRENT,
            "status": Workshop.Status.OPEN,
            "summary": "Tarde de infusiones y collage natural.",
            "cover_image": _make_test_image("taller.png"),
            "cover_alt": "Ilustración del taller botánico",
            "placeholder_variant": "current",
            "duration_text": "2 h 30",
            "location_text": "Café La Pausa, Viña del Mar",
            "show_price": "",
            "price_text": "",
            "includes_text": "Materiales incluidos\nTé de cortesía",
            "is_featured_on_landing": "on",
            "order": "1",
            "dates-TOTAL_FORMS": "2",
            "dates-INITIAL_FORMS": "1",
            "dates-MIN_NUM_FORMS": "0",
            "dates-MAX_NUM_FORMS": "1000",
            "dates-0-id": str(first_date.pk),
            "dates-0-workshop": str(workshop.pk),
            "dates-0-display_date": "Sáb 16 ene",
            "dates-0-subtitle": "16:00 – 18:30",
            "dates-0-availability": WorkshopDate.Availability.AVAILABLE,
            "dates-0-spots_label": "Quedan 4 cupos",
            "dates-0-whatsapp_message": "",
            "dates-0-order": "1",
            "dates-1-id": "",
            "dates-1-workshop": str(workshop.pk),
            "dates-1-display_date": "",
            "dates-1-subtitle": "",
            "dates-1-availability": WorkshopDate.Availability.NOTIFY,
            "dates-1-spots_label": "",
            "dates-1-whatsapp_message": "",
            "dates-1-order": "1",
        }
        resp = self.client.post(
            reverse("landing:panel_workshop_edit", args=[workshop.pk]),
            data=payload,
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertRedirects(resp, reverse("landing:panel_dashboard"))
        workshop.refresh_from_db()
        self.assertEqual(workshop.title, "Tea Journal Botánico")
        self.assertTrue(bool(workshop.cover_image))

        landing_html = self.client.get(reverse("landing:home")).content.decode("utf-8")
        self.assertIn("Tea Journal Botánico", landing_html)
        self.assertIn("Sáb 16 ene", landing_html)
        self.assertIn("Quedan 4 cupos", landing_html)
        self.assertIn(workshop.cover_image.url, landing_html)

        # Limpiar archivo temporal creado en media/ durante el test
        workshop.cover_image.delete(save=False)
        workshop.refresh_from_db()
        self.assertEqual(workshop.location_text, "Café La Pausa, Viña del Mar")
        self.assertContains(self.client.get(reverse("landing:home")), "Café La Pausa, Viña del Mar")

    def test_invalid_file_extension_rejected(self):
        self.client.force_login(self.staff)
        workshop = Workshop.objects.order_by("order").first()
        bad_file = SimpleUploadedFile("script.txt", b"hello", content_type="text/plain")
        resp = self.client.post(
            reverse("landing:panel_workshop_edit", args=[workshop.pk]),
            data={
                "title": workshop.title,
                "slot_role": workshop.slot_role,
                "status": workshop.status,
                "summary": workshop.summary,
                "cover_image": bad_file,
                "placeholder_variant": "current",
                "includes_text": workshop.includes_text,
                "is_featured_on_landing": "on",
                "order": "1",
                "dates-TOTAL_FORMS": "0",
                "dates-INITIAL_FORMS": "0",
                "dates-MIN_NUM_FORMS": "0",
                "dates-MAX_NUM_FORMS": "1000",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("cover_image", resp.context["form"].errors)

    def test_saving_brand_keeps_photo_without_extension(self):
        from landing.models import SiteConfiguration

        SiteConfiguration.objects.filter(pk=1).update(hero_image="media/brand/foto_evzk26")
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse("landing:panel_brand"),
            {
                "whatsapp_display": "+56 9 9523 4180",
                "whatsapp_number": "56995234180",
                "instagram_handle": "@detaza_entaza",
                "email": "detazaentazacl@gmail.com",
            },
        )
        self.assertRedirects(resp, reverse("landing:panel_brand"))
        self.assertEqual(SiteConfiguration.get_solo().hero_image.name, "media/brand/foto_evzk26")

    def test_about_section_is_editable(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse("landing:panel_about"),
            {
                "about_greeting": "¡Hey!",
                "about_name": "Soy Nati.",
                "about_role": "Frase nueva",
                "about_text": "Primer párrafo.\n\nSegundo párrafo.",
                "about_signature": "Nati",
                "founder_image": _make_test_image("yo.png"),
            },
        )
        self.assertRedirects(resp, reverse("landing:panel_about"))
        html = self.client.get(reverse("landing:home")).content.decode()
        self.assertIn("Soy Nati.", html)
        self.assertIn("<p>Segundo párrafo.</p>", html)
        self.assertNotIn("detrás de cada taza", html.lower())

    def test_panel_has_no_admin_link(self):
        self.client.force_login(self.staff)
        resp = self.client.get(reverse("landing:panel_dashboard"))
        self.assertNotContains(resp, "Admin completo")

    def test_album_accepts_several_photos(self):
        self.client.force_login(self.staff)
        album = PastWorkshopAlbum.objects.get()
        antes = album.photos.count()
        datos = {
            "title": album.title,
            "tape_tone": album.tape_tone,
            "order": album.order,
            "is_published": "on",
            "photos-TOTAL_FORMS": "0",
            "photos-INITIAL_FORMS": "0",
            "nuevas": [_make_test_image("a.png"), _make_test_image("b.png")],
        }
        resp = self.client.post(reverse("landing:panel_album_edit", args=[album.pk]), datos)
        self.assertRedirects(resp, reverse("landing:panel_album_list"))
        self.assertEqual(album.photos.count(), antes + 2)

    def test_only_administrators_manage_users(self):
        self.client.force_login(self.staff)
        self.assertRedirects(
            self.client.get(reverse("landing:panel_user_new")), reverse("landing:panel_users")
        )
        self.staff.is_superuser = True
        self.staff.save()
        resp = self.client.post(
            reverse("landing:panel_user_new"),
            {"username": "ayudante", "password1": "Clave-Larga-2027", "password2": "Clave-Larga-2027"},
        )
        self.assertRedirects(resp, reverse("landing:panel_users"))
        nuevo = get_user_model().objects.get(username="ayudante")
        self.assertTrue(nuevo.is_staff)
        self.assertFalse(nuevo.is_superuser)
        self.assertEqual(self.client.get(reverse("landing:panel_user_edit", args=[nuevo.pk])).status_code, 200)

    def test_user_can_change_own_password(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse("landing:panel_users"),
            {
                "old_password": "SafePassword123!",
                "new_password1": "Otra-Clave-2027",
                "new_password2": "Otra-Clave-2027",
            },
        )
        self.assertRedirects(resp, reverse("landing:panel_users"))
        self.staff.refresh_from_db()
        self.assertTrue(self.staff.check_password("Otra-Clave-2027"))
        self.assertEqual(self.client.get(reverse("landing:panel_users")).status_code, 200)

    def test_whatsapp_messages_are_editable(self):
        from landing.forms import MensajesForm
        from landing.models import SiteConfiguration

        self.client.force_login(self.staff)
        datos = {campo: getattr(SiteConfiguration.get_solo(), campo) for campo in MensajesForm.Meta.fields}
        datos["wa_general"] = "Saludo nuevo"
        datos["wa_club"] = "Club nuevo"
        datos["wa_aviso"] = "Avisame de {taller}: {fecha}"
        resp = self.client.post(reverse("landing:panel_messages"), datos)
        self.assertRedirects(resp, reverse("landing:panel_messages"))
        html = self.client.get(reverse("landing:home")).content.decode()
        for esperado in ("text=Saludo%20nuevo", "text=Club%20nuevo", "text=Avisame%20de%20Club%20Journal"):
            self.assertIn(esperado, html)

    def test_testimonial_heading_is_editable(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse("landing:panel_testimonial_list"),
            {"testimonials_title": "Voces de la mesa", "testimonials_intro": "Bajada propia"},
        )
        self.assertRedirects(resp, reverse("landing:panel_testimonial_list"))
        html = self.client.get(reverse("landing:home")).content.decode()
        self.assertIn("Voces de la mesa", html)
        self.assertIn("Bajada propia", html)

    def test_gallery_text_is_editable(self):
        self.client.force_login(self.staff)
        url = reverse("landing:panel_album_list")
        resp = self.client.post(url, {"gallery_title": "Recuerdos de la mesa", "gallery_intro": "Uno\n\nDos"})
        self.assertRedirects(resp, url)
        html = self.client.get(reverse("landing:home")).content.decode()
        self.assertIn("Recuerdos de la mesa", html)
        self.assertIn("<p>Dos</p>", html)

    def test_every_page_photo_can_be_replaced(self):
        from landing.forms import SiteBrandImagesForm
        from landing.models import SiteConfiguration

        fotos = [c for c in SiteBrandImagesForm.Meta.fields if c.startswith("photo_")]
        site = SiteConfiguration.get_solo()
        for campo in fotos:
            setattr(site, campo, f"brand/propia-{campo}.jpg")
        site.save()
        html = self.client.get(reverse("landing:home")).content.decode()
        self.assertEqual(len(fotos), 13)
        for campo in fotos:
            self.assertIn(f"propia-{campo}.jpg", html)

    def test_own_domain_is_accepted(self):
        for host in ("detazaentaza.cl", "www.detazaentaza.cl"):
            self.assertEqual(self.client.get(reverse("landing:home"), HTTP_HOST=host).status_code, 200)


class FormularioVencidoTests(TestCase):
    def test_vuelve_al_ingreso_en_vez_de_403(self):
        client = self.client_class(enforce_csrf_checks=True)
        response = client.post(reverse("landing:panel_login"), {"csrfmiddlewaretoken": "vencido"})
        self.assertRedirects(response, "/panel/ingresar/?expirada=1")
        self.assertContains(client.get(response.url), "La página expiró")
