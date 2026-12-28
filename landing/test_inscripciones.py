"""Pruebas del módulo de inscripciones."""
from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from landing.correos import enviar_encuestas_de_manana
from landing.models import Encuentro, Inscripcion


@override_settings(CORREO_ACTIVO=True)
class InscripcionTests(TestCase):
    def setUp(self):
        self.e = Encuentro.objects.create(
            titulo="Club de prueba", fecha_hora=timezone.now() + timedelta(days=10),
            cupos=1, publicado=True,
        )

    def _inscribir(self, email="ana@example.com", **extra):
        datos = {
            "nombre": "Ana Prueba", "email": email, "whatsapp": "9 1234 5678",
            "tipo": "nueva", "acepta_condiciones": "on", **extra,
        }
        return self.client.post(reverse("landing:inscribirse", args=[self.e.pk]), datos)

    def _admin(self):
        self.client.force_login(
            get_user_model().objects.create_user("panel", password="x", is_staff=True)
        )

    def _cambiar(self, p, estado, tipo="nueva"):
        return self.client.post(
            reverse("landing:panel_persona", args=[p.pk]), {"estado": estado, "tipo": tipo}
        )

    def test_inscripcion_queda_pendiente_y_envia_correo(self):
        self._inscribir()
        p = Inscripcion.objects.get()
        self.assertEqual((p.estado, p.monto, p.whatsapp), ("pendiente", 25000, "56912345678"))
        self.assertEqual(self.e.disponibles, 1)
        self.assertIn("PENDIENTE", mail.outbox[0].body)
        html = mail.outbox[0].alternatives[0][0]
        self.assertIn("Recibimos tu inscripción", html)
        self.assertIn("$25.000", html)
        gracias = self.client.get(reverse("landing:inscripcion_lista", args=[p.token]))
        self.assertContains(gracias, "25.000")

    def test_exige_condiciones_y_no_repite_correo(self):
        self._inscribir(acepta_condiciones="")
        self.assertEqual(Inscripcion.objects.count(), 0)
        self._inscribir()
        self.assertContains(self._inscribir("ANA@example.com"), "Ya hay una inscripción")
        self.assertEqual(Inscripcion.objects.count(), 1)

    def test_no_supera_aforo_y_pasa_a_lista_de_espera(self):
        self._inscribir()
        self._inscribir("bea@example.com")
        ana, bea = Inscripcion.objects.order_by("pk")
        self._admin()
        self._cambiar(ana, "pagada")
        self._cambiar(bea, "pagada")
        bea.refresh_from_db()
        self.assertEqual(bea.estado, "pendiente")
        self.assertEqual(self.e.estado_publico, "agotado")
        self._inscribir("cata@example.com")
        self.assertEqual(Inscripcion.objects.get(email="cata@example.com").estado, "espera")

    def test_cierre_por_fecha(self):
        self.e.cierre = timezone.now() - timedelta(minutes=1)
        self.e.save()
        self._inscribir()
        self.assertEqual(Inscripcion.objects.count(), 0)
        self.assertContains(self.client.get(reverse("landing:home")), "Inscripciones cerradas")

    def test_encuesta_de_cafe(self):
        self.e.fecha_hora = timezone.localtime() .replace(hour=12) + timedelta(days=1)
        self.e.save()
        self._inscribir()
        p = Inscripcion.objects.get()
        url = reverse("landing:cafe", args=[p.token])
        self.assertEqual(self.client.get(url).status_code, 404)  # sin pago no hay encuesta
        Inscripcion.objects.update(estado="pagada")
        mail.outbox.clear()
        self.assertEqual(enviar_encuestas_de_manana(), 1)
        self.assertIn(p.token, mail.outbox[0].body)
        self.assertEqual(enviar_encuestas_de_manana(), 0)
        self.client.post(url, {"eleccion": "Capuccino", "nota": "leche de avena"})
        p.refresh_from_db()
        self.assertEqual((p.cafe_eleccion, p.cafe_nota), ("Capuccino", "leche de avena"))

    def test_panel_excel_y_duplicar(self):
        self._inscribir(nombre='=HYPERLINK("x")')
        url = reverse("landing:panel_excel", args=[self.e.pk])
        self.assertEqual(self.client.get(url).status_code, 302)  # sin sesión
        self._admin()
        hoja = load_workbook(BytesIO(self.client.get(url).content)).active
        self.assertEqual(hoja["A2"].data_type, "s")
        for nombre in ("panel_encuentros", "panel_encuentro_nuevo"):
            self.assertEqual(self.client.get(reverse(f"landing:{nombre}")).status_code, 200)
        for nombre in ("panel_encuentro", "panel_encuentro_editar"):
            self.assertEqual(self.client.get(reverse(f"landing:{nombre}", args=[self.e.pk])).status_code, 200)
        self.client.post(reverse("landing:panel_encuentro_duplicar", args=[self.e.pk]))
        self.assertEqual(Encuentro.objects.filter(publicado=False).count(), 1)

    def test_panel_avisa_si_la_fecha_ya_paso(self):
        self._admin()
        ayer = timezone.localtime() - timedelta(days=1)
        datos = {
            "titulo": "Pasado", "fecha_hora": ayer.strftime("%Y-%m-%dT%H:%M"),
            "precio_nueva": 1, "precio_antigua": 1, "cupos": 1, "umbral_ultimos": 1,
            "publicado": "on",
        }
        respuesta = self.client.post(reverse("landing:panel_encuentro_nuevo"), datos)
        self.assertContains(respuesta, "ya pasaron")
        self.assertFalse(Encuentro.objects.filter(titulo="Pasado").exists())
        self.assertIn("no-store", self.client.get(reverse("landing:home"))["Cache-Control"])

    @override_settings(CRON_SECRET="abc")
    def test_tarea_diaria_protegida(self):
        url = reverse("landing:tarea_encuesta_cafe")
        self.assertEqual(self.client.get(url).status_code, 403)
        ok = self.client.get(url, headers={"Authorization": "Bearer abc"})
        self.assertEqual(ok.json(), {"enviados": 0})
