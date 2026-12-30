"""Pruebas del módulo de inscripciones."""
import json
import tempfile
from datetime import datetime, timedelta
from io import BytesIO
from unittest.mock import Mock, patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook
from PIL import Image
from pywebpush import WebPushException

from landing.avisos import avisar
from landing.correos import aviso_plazo, enviar_encuesta, enviar_encuestas_de_manana, procesar_pagos_pendientes
from landing.forms_inscripciones import InscripcionForm, leer_integrantes, normaliza_whatsapp
from landing.models import (
    AVISO_PLAZO,
    Dispositivo,
    Encuentro,
    Inscripcion,
    Integrante,
    SiteConfiguration,
    Workshop,
    sincronizar_encuentro,
)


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
        self.assertEqual(self.e.disponibles, 0)  # pendiente, pero con el cupo reservado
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
        # El plazo de Ana vence y todavía no pasa la tarea: su cupo ya está libre.
        Inscripcion.objects.update(vence=timezone.now() - timedelta(minutes=1))
        self._inscribir("bea@example.com")
        ana, bea = Inscripcion.objects.order_by("pk")
        self.assertEqual(bea.estado, "pendiente")
        self._admin()
        self._cambiar(bea, "pagada")
        self._cambiar(ana, "pagada")
        ana.refresh_from_db()
        self.assertEqual(ana.estado, "pendiente")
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

    def _taller(self, estado):
        return Workshop.objects.create(title="Taller Disney", summary="x", status=estado)

    def test_adelanto_con_lista_de_espera_y_luego_inscripcion(self):
        taller = self._taller("upcoming")
        home = self.client.get(reverse("landing:home"))
        self.assertContains(home, reverse("landing:inscribir_taller", args=[taller.pk]))
        self.client.get(reverse("landing:inscribir_taller", args=[taller.pk]))
        enc = taller.encuentros.get()
        url = reverse("landing:inscribirse", args=[enc.pk])
        self.client.post(url, {"nombre": "Eva", "email": "eva@example.com"})
        p = enc.inscripciones.get()
        self.assertEqual((p.estado, p.whatsapp, p.monto), ("espera", "", 0))
        self.assertIn("lista de espera", mail.outbox[-1].subject)

        # La administradora abre el taller y pone la fecha: aparecen los botones solos.
        taller.status = "open"
        taller.save()
        sincronizar_encuentro(taller, {"fecha_hora": timezone.now() + timedelta(days=5)})
        self.assertContains(self.client.get(reverse("landing:home")), url)
        self.client.post(url, {
            "nombre": "Eva", "email": "eva@example.com", "whatsapp": "912345678",
            "tipo": "nueva", "acepta_condiciones": "on",
        })
        p = enc.inscripciones.get()
        self.assertEqual((p.estado, p.monto), ("pendiente", 25000))

    def test_guardar_taller_en_agenda_crea_la_inscripcion(self):
        self._admin()
        taller = self._taller("open")
        cuando = (timezone.localtime() + timedelta(days=8)).strftime("%Y-%m-%dT%H:%M")
        datos = {
            "title": taller.title, "slot_role": "current", "status": "open", "summary": "x",
            "placeholder_variant": "current", "order": 1, "is_featured_on_landing": "on",
            "dates-TOTAL_FORMS": 0, "dates-INITIAL_FORMS": 0,
            "insc-fecha_hora": cuando, "insc-cupos": 6,
        }
        url = reverse("landing:panel_workshop_edit", args=[taller.pk])
        self.assertContains(self.client.get(url), "Inscripción en línea")
        self.client.post(url, datos)
        enc = taller.encuentros.get()
        self.assertEqual((enc.cupos, enc.titulo, enc.publicado), (6, "Taller Disney", True))

        # Cuando ya pasó, se conserva como historial y la nueva fecha crea otro.
        Encuentro.objects.filter(pk=enc.pk).update(fecha_hora=timezone.now() - timedelta(days=1))
        self.client.post(url, datos)
        self.assertEqual(taller.encuentros.count(), 2)

    def test_tarjeta_agotada_ofrece_lista_de_espera_y_reabre_si_se_libera(self):
        taller = self._taller("open")
        enc = sincronizar_encuentro(taller, {"fecha_hora": timezone.now() + timedelta(days=5), "cupos": 1})
        url = reverse("landing:inscribirse", args=[enc.pk])
        p = enc.inscripciones.create(nombre="Ana", email="ana@example.com", estado="pagada")
        home = self.client.get(reverse("landing:home"))
        self.assertContains(home, "Cupos agotados", count=2)  # etiqueta y detalle
        self.assertContains(home, f'href="{url}" class="btn btn--primary">Lista de espera')

        p.estado = "cancelada"
        p.save()
        home = self.client.get(reverse("landing:home"))
        self.assertNotContains(home, "Cupos agotados")
        self.assertContains(home, f'href="{url}" class="btn btn--primary">Inscribirme')

    def test_confirmacion_lleva_recordatorios_y_encuesta_con_acompanamiento(self):
        self.e.acompanamiento_opciones = "Kuchen\nGalleta"
        self.e.save()
        self._inscribir()
        p = Inscripcion.objects.get()
        self._admin()
        self._cambiar(p, "pagada")
        self.assertIn("Intercambio de tecitos", mail.outbox[-1].body)
        url = reverse("landing:cafe", args=[p.token])
        self.assertContains(self.client.get(url), "¿Y para acompañar?")
        self.client.post(url, {"eleccion": "Capuccino", "acompanamiento": "Kuchen"})
        p.refresh_from_db()
        self.assertEqual(p.pedido_cafe, "Capuccino + Kuchen")
        self.assertContains(self.client.get(reverse("landing:panel_encuentro", args=[self.e.pk])), "Para acompañar")

    def test_duplicar_taller_copia_la_configuracion_sin_fecha(self):
        self._admin()
        taller = self._taller("open")
        sincronizar_encuentro(taller, {
            "fecha_hora": timezone.now() + timedelta(days=5), "cupos": 7,
            "info_previa": "Trae tu taza", "acompanamiento_opciones": "Kuchen",
        })
        url = reverse("landing:panel_workshop_duplicate", args=[taller.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.client.post(url)
        copia = Workshop.objects.get(title="Taller Disney (copia)")
        enc = copia.encuentros.get()
        self.assertEqual(
            (copia.status, enc.fecha_hora, enc.cupos, enc.info_previa, enc.acompanamiento_opciones, enc.publicado),
            ("draft", None, 7, "Trae tu taza", "Kuchen", False),
        )
        self.assertContains(self.client.get(reverse("landing:panel_workshop_edit", args=[copia.pk])), "Trae tu taza")
        self.client.post(reverse("landing:panel_workshop_delete", args=[copia.pk]))
        self.assertEqual(Encuentro.objects.filter(titulo__contains="(copia)").count(), 0)

    def test_foto_de_correo_por_taller(self):
        self._admin()
        taller = self._taller("open")
        buffer = BytesIO()
        Image.new("RGB", (900, 900), "red").save(buffer, "PNG")
        datos = {
            "title": taller.title, "slot_role": "current", "status": "open", "summary": "x",
            "placeholder_variant": "current", "order": 1, "is_featured_on_landing": "on",
            "dates-TOTAL_FORMS": 0, "dates-INITIAL_FORMS": 0,
            "insc-fecha_hora": (timezone.localtime() + timedelta(days=8)).strftime("%Y-%m-%dT%H:%M"),
            "insc-foto_correo": SimpleUploadedFile("tema.png", buffer.getvalue(), "image/png"),
        }
        url = reverse("landing:panel_workshop_edit", args=[taller.pk])
        with tempfile.TemporaryDirectory() as carpeta, override_settings(MEDIA_ROOT=carpeta):
            self.client.post(url, datos)
            enc = taller.encuentros.get()
            with Image.open(enc.foto_correo.path) as foto:
                self.assertEqual(foto.size, (1120, 440))
            p = enc.inscripciones.create(nombre="Ana", email="ana@example.com", estado="pendiente")
            self._cambiar(p, "pagada")
            self.assertIn(enc.foto_correo.url, mail.outbox[-1].alternatives[0][0])

            # Guardar de nuevo sin elegir archivo la conserva; «quitar» vuelve a las tazas.
            del datos["insc-foto_correo"]
            self.client.post(url, datos)
            enc.refresh_from_db()
            self.assertTrue(enc.foto_correo)
            self.client.post(url, {**datos, "insc-foto_correo-clear": "on"})
            enc.refresh_from_db()
            self.assertFalse(enc.foto_correo)

    def test_formulario_completa_el_prefijo_y_revisa_el_correo(self):
        datos = {
            "nombre": "Eva", "email": "eva@correo", "whatsapp": "1234 5678",
            "tipo": "nueva", "acepta_condiciones": "on",
        }
        form = InscripcionForm(datos, encuentro=self.e)
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)
        form = InscripcionForm({**datos, "email": "eva@correo.cl"}, encuentro=self.e)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["whatsapp"], "56912345678")

    def test_texto_de_preferencias_y_formato_de_whatsapp(self):
        for escrito, guardado in (
            ("912345678", "56912345678"), ("+56 9 1234 5678", "56912345678"), ("+54 9 11 2345 6789", "5491123456789"),
        ):
            self.assertEqual(normaliza_whatsapp(escrito), guardado)
        for malo in ("12345678", "5612345678", "1234567890"):
            with self.assertRaises(ValidationError):
                normaliza_whatsapp(malo)
        self.e.texto_nota = "Avísanos si tomas leche vegetal"
        self.e.save()
        p = self.e.inscripciones.create(nombre="Ana", email="ana@example.com", estado="pagada")
        self.assertContains(
            self.client.get(reverse("landing:cafe", args=[p.token])), "Avísanos si tomas leche vegetal"
        )

    def test_pendiente_reserva_cupo_recuerda_y_vence(self):
        self.e.cupos = 1
        self.e.save()
        self._inscribir()
        ana = Inscripcion.objects.get()
        self.assertEqual(self.e.estado_publico, "agotado")
        self._inscribir("bea@example.com")
        self.assertEqual(Inscripcion.objects.get(email="bea@example.com").estado, "espera")

        def hace(horas):
            inicio = timezone.now() - timedelta(hours=horas)
            Inscripcion.objects.filter(pk=ana.pk).update(
                reservado_en=inicio, vence=inicio + timedelta(hours=48)
            )

        mail.outbox.clear()
        for horas, total in ((5, 0), (7, 1), (8, 1), (25, 2), (30, 2)):
            hace(horas)
            procesar_pagos_pendientes()
            self.assertEqual(len(mail.outbox), total, horas)
        self.assertIn("Último aviso", mail.outbox[-1].subject)

        hace(49)
        self.assertEqual(procesar_pagos_pendientes(), {"recordatorios": 0, "canceladas": 1})
        ana.refresh_from_db()
        self.assertEqual((ana.estado, self.e.disponibles), ("cancelada", 1))
        self.assertIn("venció", mail.outbox[-1].subject)

    def test_plazos_editables_desde_el_panel(self):
        self.client.force_login(get_user_model().objects.create_user("n", password="x", is_staff=True))
        url = reverse("landing:panel_encuentros")
        datos = {"guardar_plazos": "1", "horas_reserva": 3, "horas_recordatorio_1": 5, "horas_recordatorio_2": 0}
        self.assertContains(self.client.post(url, datos), "Debe ser menor")
        self.assertEqual(SiteConfiguration.get_solo().horas_reserva, 48)

        datos["horas_recordatorio_1"] = 1
        self.assertRedirects(self.client.post(url, datos), url)
        site = SiteConfiguration.get_solo()
        self.assertEqual((site.horas_reserva, site.horas_recordatorios), (3, [1]))

        p = Inscripcion(encuentro=Encuentro.objects.first(), nombre="Eva", email="eva@example.com")
        p.reservar()
        self.assertEqual(p.vence - p.reservado_en, timedelta(hours=3))

    def test_marcar_pagada_desde_el_panel_y_buscar(self):
        self.client.force_login(get_user_model().objects.create_user("n2", password="x", is_staff=True))
        p = self.e.inscripciones.create(nombre="Rosa Vidal", email="rosa@example.com", monto=25000)
        inicio = reverse("landing:panel_dashboard")
        self.assertContains(self.client.get(inicio), "Rosa Vidal")
        lista = reverse("landing:panel_encuentros")
        self.assertContains(self.client.get(lista, {"q": "rosa"}), "Marcar pagada")
        url = reverse("landing:panel_persona", args=[p.pk])
        datos = {"estado": "pagada", "tipo": "nueva", "volver": inicio}
        self.assertRedirects(self.client.post(url, datos), inicio)
        p.refresh_from_db()
        self.assertEqual(p.estado, "pagada")
        fuera = self.client.post(url, {**datos, "volver": "//otro.sitio/x"})
        self.assertRedirects(fuera, reverse("landing:panel_encuentro", args=[self.e.pk]))

    def test_app_instalable_y_alertas(self):
        self.assertEqual(self.client.get(reverse("landing:app_manifiesto")).json()["display"], "standalone")
        self.assertContains(self.client.get(reverse("landing:app_servicio")), "showNotification")
        url = reverse("landing:avisos_suscribir")
        datos = {"endpoint": "https://push.example/abc", "keys": {"p256dh": "x", "auth": "y"}}
        self.client.post(url, datos, content_type="application/json")
        self.assertEqual(Dispositivo.objects.count(), 0)  # sin sesión no se registra nadie

        self.client.force_login(get_user_model().objects.create_user("n3", password="x", is_staff=True))
        self.assertTrue(self.client.post(url, datos, content_type="application/json").json()["ok"])
        self.assertContains(self.client.get(reverse("landing:panel_dashboard")), "Activar alertas")
        with patch("landing.avisos.webpush") as envio:
            self._inscribir()
        self.assertIn("Nueva inscripci", json.loads(envio.call_args.args[1])["titulo"])

        with patch("landing.avisos.webpush", side_effect=WebPushException("ya no", response=Mock(status_code=410))):
            self.assertEqual(avisar("a", "b"), 0)
        self.assertEqual(Dispositivo.objects.count(), 0)

    def test_frena_pruebas_de_clave(self):
        get_user_model().objects.create_user("nat", password="Clave-segura-2026", is_staff=True)
        url = reverse("landing:panel_login")
        for _ in range(5):
            self.client.post(url, {"username": "nat", "password": "mala"})
        r = self.client.post(url, {"username": "nat", "password": "Clave-segura-2026"})
        self.assertContains(r, "demasiados intentos")
        # Desde otro lugar la dueña sí puede entrar, aunque se cuele un espacio al final.
        r = self.client.post(
            url, {"username": "nat", "password": "Clave-segura-2026 "}, HTTP_X_REAL_IP="10.0.0.9"
        )
        self.assertRedirects(r, reverse("landing:panel_dashboard"))

    def test_frena_inscripciones_en_cadena_y_cierra_el_admin(self):
        self.e.cupos = 50
        self.e.save()
        for n in range(10):
            self._inscribir(f"p{n}@example.com")
        self.assertEqual(Inscripcion.objects.count(), 8)
        self.assertEqual(self.client.get("/admin/").status_code, 404)
        with self.assertRaises(ValidationError):
            validate_password("con espacio 2026")

    def test_aviso_del_plazo_editable(self):
        vence = timezone.make_aware(datetime(2026, 12, 31, 19, 44))
        texto, html = aviso_plazo(AVISO_PLAZO, vence)
        self.assertIn("hasta el jueves 31 de diciembre a las 19:44 h.", texto)
        self.assertIn("<strong>jueves 31 de diciembre a las 19:44 h</strong>", html)
        self.assertIn("&lt;b&gt;", aviso_plazo("<b>", vence)[1])
        # El texto guardado antes, con la frase incluida, no la repite.
        self.assertEqual(aviso_plazo("Te lo guardamos hasta el {fecha} h. " + AVISO_PLAZO, vence)[0], texto)

    def _grupo(self, *otras):
        extra = {"a-TOTAL_FORMS": str(len(otras)), "a-INITIAL_FORMS": "0", "a-MAX_NUM_FORMS": "5"}
        for i, (nombre, numero) in enumerate(otras):
            extra[f"a-{i}-nombre"], extra[f"a-{i}-whatsapp"] = nombre, numero
        return self._inscribir(**extra)

    def test_grupo_con_un_solo_pago_y_valor_segun_si_ya_vino(self):
        self.e.cupos = 3
        self.e.save()
        leer_integrantes("Fran Soto 9 2222 2222\nsin datos")
        self.assertEqual(Integrante.objects.get().nombre, "Fran Soto")
        url = reverse("landing:consulta_club", args=[self.e.pk])
        self.assertEqual(self.client.post(url, {"whatsapp": "2222 2222"}).json(), {"club": True, "valor": self.e.precio_antigua})

        self.assertContains(self._grupo(("Camila", "3333 3333"), ("Fran", "2222 2222"), ("Sol", "4444 4444")), "Solo quedan 3 cupos")
        self.assertContains(self._grupo(("Camila", "1234 5678")), "propio número")
        self.assertEqual(Inscripcion.objects.count(), 0)
        self._grupo(("Camila", "3333 3333"), ("Fran", "2222 2222"))
        ana, camila, fran = Inscripcion.objects.order_by("pk")
        self.assertEqual((camila.titular, fran.titular), (ana, ana))
        self.assertEqual([p.tipo for p in (ana, camila, fran)], ["nueva", "nueva", "antigua"])
        total = f"{2 * self.e.precio_nueva + self.e.precio_antigua:,}".replace(",", ".")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(total, mail.outbox[0].body)

        # Un recordatorio y un vencimiento por grupo, siempre a quien inscribió.
        Inscripcion.objects.update(reservado_en=timezone.now() - timedelta(hours=7))
        self.assertEqual(procesar_pagos_pendientes()["recordatorios"], 1)
        self.assertEqual(mail.outbox[-1].to, ["ana@example.com"])

        self._admin()
        self.assertContains(self.client.get(reverse("landing:panel_dashboard")), "Marcar grupo pagado")
        self.assertContains(self.client.get(reverse("landing:panel_encuentro", args=[self.e.pk])), "Inscrita por")
        self.client.post(reverse("landing:panel_grupo", args=[ana.pk]))
        self.assertEqual(Inscripcion.objects.filter(estado="pagada").count(), 3)

        # La encuesta de quienes no dejaron correo llega a quien las inscribió.
        mail.outbox.clear()
        self.assertEqual(enviar_encuesta(self.e), 3)
        self.assertEqual(len(mail.outbox), 1)
        for p in (ana, camila, fran):
            self.assertIn(p.token, mail.outbox[0].body)

    def test_grupo_sin_pago_se_libera_completo(self):
        self.e.cupos = 5
        self.e.save()
        self._grupo(("Camila", "3333 3333"))
        Inscripcion.objects.update(vence=timezone.now() - timedelta(minutes=1))
        mail.outbox.clear()
        self.assertEqual(procesar_pagos_pendientes()["canceladas"], 2)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Camila", mail.outbox[0].body)

    def test_primer_y_ultimo_aviso_de_pago(self):
        self._inscribir()
        for horas, asunto in ((7, "Tu cupo te espera"), (25, "Último aviso")):
            Inscripcion.objects.update(reservado_en=timezone.now() - timedelta(hours=horas))
            procesar_pagos_pendientes()
            self.assertIn(asunto, mail.outbox[-1].subject)
        self.assertIn("continúa pendiente de pago", mail.outbox[-1].body)
        self.assertIn("Esperamos que puedas acompañarnos", mail.outbox[-1].body)
        SiteConfiguration.objects.update(correo_aviso_1="Texto propio de Natali <3")
        Inscripcion.objects.update(recordatorios=0, reservado_en=timezone.now() - timedelta(hours=7))
        procesar_pagos_pendientes()
        self.assertIn("Texto propio de Natali <3", mail.outbox[-1].body)
        self.assertIn("Texto propio de Natali &lt;3", mail.outbox[-1].alternatives[0][0])
        self.assertRegex(mail.outbox[-1].body, r"hasta el \S+ \d+ de \w+, a las \d\d:\d\d h")

    def test_momento_de_consumo_y_eliminados_recuperables(self):
        self.e.momento_opciones = "Al inicio\nA mitad"
        self.e.cafe_opciones = "Latte"
        self.e.save()
        self._inscribir()
        p = Inscripcion.objects.get()
        Inscripcion.objects.update(estado="pagada")
        url = reverse("landing:cafe", args=[p.token])
        self.assertContains(self.client.get(url), "En qué momento prefieres")
        self.client.post(url, {"eleccion": "Latte", "momento": "A mitad"})
        self.assertIn("A mitad", Inscripcion.objects.get().pedido_cafe)

        self._admin()
        Inscripcion.objects.update(estado="cancelada")
        lista = reverse("landing:panel_encuentro", args=[self.e.pk])
        self.client.post(reverse("landing:panel_quitar_canceladas", args=[self.e.pk]))
        self.assertNotContains(self.client.get(lista), "Ana Prueba")
        eliminados = reverse("landing:panel_eliminados")
        self.assertContains(self.client.get(eliminados), "Ana Prueba")
        self.client.post(eliminados, {"persona": p.pk})
        self.assertContains(self.client.get(lista), "Ana Prueba")

        self.client.post(reverse("landing:panel_encuentro_eliminar", args=[self.e.pk]))
        editar = reverse("landing:panel_encuentro_editar", args=[self.e.pk])
        self.assertNotContains(self.client.get(reverse("landing:panel_encuentros")), editar)
        self.assertContains(self.client.get(eliminados), "Club de prueba")
        self.client.post(eliminados, {"encuentro": self.e.pk})
        self.assertContains(self.client.get(reverse("landing:panel_encuentros")), editar)

    def test_estadisticas_ficha_de_clienta_y_entrega_de_kits(self):
        antes = Encuentro.objects.create(titulo="Encuentro pasado", fecha_hora=timezone.now() - timedelta(days=40))
        Inscripcion.objects.create(
            encuentro=antes, nombre="Ana Prueba", email="ana@example.com", estado="pagada", monto=25000,
        )
        self._inscribir()
        nueva = Inscripcion.objects.get(encuentro=self.e)
        url = reverse("landing:panel_estadisticas")
        self.assertEqual(self.client.get(url).status_code, 302)  # solo el equipo
        self._admin()
        por_invitar = self.client.get(url).context["d"]["por_invitar"]
        self.assertEqual(len(por_invitar), 0)  # ya está inscrita en lo que viene
        Inscripcion.objects.filter(pk=nueva.pk).update(estado="pagada", tipo="nueva")
        r = self.client.get(url)
        d = r.context["d"]
        self.assertEqual((d["recibido"], d["clientas"], d["vuelven"]), (45000, 1, 1))  # ya vino: esta vez paga como del Club
        self.assertContains(r, "Marcar kit entregado")
        kit = reverse("landing:panel_kit", args=[nueva.pk])
        self.client.post(kit, {"volver": url})
        self.assertIsNotNone(Inscripcion.objects.get(pk=nueva.pk).kit_entregado)
        r = self.client.post(kit, {"volver": "https://otro.example/"})
        self.assertTrue(r.url.startswith(url))
        self.assertIsNone(Inscripcion.objects.get(pk=nueva.pk).kit_entregado)
        self.assertContains(self.client.get(reverse("landing:panel_clientas"), {"q": "ana@"}), "Ana Prueba")
        self.assertContains(
            self.client.get(reverse("landing:panel_clienta", args=[nueva.pk])), "Encuentro pasado"
        )
        excel = self.client.get(reverse("landing:panel_estadisticas_excel"), {"periodo": "todo"})
        libro = load_workbook(BytesIO(excel.content))
        self.assertEqual(libro.sheetnames, ["Resumen", "Por mes", "Encuentros", "Clientas", "Inscripciones"])
        self.assertEqual(libro["Resumen"]["B4"].value, 45000)
        demo = self.client.get(url, {"ejemplo": "1"})
        self.assertContains(demo, "Datos de ejemplo")
        self.assertNotContains(demo, "Ana Prueba")
        antes.eliminado = timezone.now()
        antes.save()
        self.assertEqual(self.client.get(url, {"periodo": "todo"}).context["d"]["recibido"], 20000)

    def test_pago_confirmado_detiene_los_recordatorios(self):
        self._inscribir()
        p = Inscripcion.objects.get()
        self._admin()
        self._cambiar(p, "pagada")
        p.refresh_from_db()
        self.assertIsNone(p.vence)
        mail.outbox.clear()
        self.assertEqual(procesar_pagos_pendientes(), {"recordatorios": 0, "canceladas": 0})
        self._cambiar(p, "pendiente")  # si vuelve a pendiente, el plazo empieza de nuevo
        p.refresh_from_db()
        self.assertGreater(p.vence, timezone.now() + timedelta(hours=47))

    @override_settings(CRON_SECRET="abc")
    def test_tarea_de_pagos_protegida(self):
        url = reverse("landing:tarea_pagos")
        self.assertEqual(self.client.get(url).status_code, 403)
        ok = self.client.get(url, headers={"Authorization": "Bearer abc"})
        self.assertEqual(ok.json(), {"recordatorios": 0, "canceladas": 0})

    @override_settings(CRON_SECRET="abc")
    def test_tarea_diaria_protegida(self):
        url = reverse("landing:tarea_encuesta_cafe")
        self.assertEqual(self.client.get(url).status_code, 403)
        ok = self.client.get(url, headers={"Authorization": "Bearer abc"})
        self.assertEqual(ok.json(), {"enviados": 0})
