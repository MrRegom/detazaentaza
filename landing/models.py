"""Modelos autogestionables para la landing de De Taza en Taza."""
import secrets
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.conf import settings
from django.db import models
from django.utils import timezone
from django.utils.text import slugify


CONDICIONES_RESERVA = (
    "Tu inscripción se confirma una vez realizado el pago del valor total de la experiencia.\n\n"
    "Como cada encuentro se prepara con materiales y regalitos pensados especialmente para cada "
    "participante, no se realizan devoluciones en caso de inasistencia.\n\n"
    "Si no puedes asistir, puedes transferir tu cupo a otra persona, avisándonos con anticipación."
)


# La frase con el día y la hora es fija; en el panel se edita lo que sigue.
FRASE_PLAZO = "Te lo guardamos hasta el {fecha} h."
AVISO_PLAZO = (
    "Si para entonces no se confirma el pago, la inscripción se cancelará automáticamente."
    "\n¡Esperamos verte pronto!"
)

# En los avisos de pago el saludo y la frase con la fecha son fijos; se edita lo que sigue.
TEXTO_AVISO_1 = (
    "Después de ese plazo, se liberará para otra persona.\n\n"
    "Si deseas participar de este encuentro, recuerda realizar tu transferencia para confirmar tu cupo.\n\n"
    "¡Nos encantará compartir esta experiencia contigo! 🌷"
)
TEXTO_AVISO_2 = (
    "Si el pago no se recibe dentro de este plazo, tu inscripción se cancelará y el cupo quedará "
    "disponible para otra persona.\n\n"
    "¡Esperamos que puedas acompañarnos en esta linda experiencia! 🌷"
)


class SiteConfiguration(models.Model):
    """Configuracion editable de contacto y portada (registro unico)."""

    brand_name = models.CharField("Nombre de marca", max_length=120, default="De Taza en Taza")
    descriptor = models.CharField(
        "Descriptor principal",
        max_length=180,
        default="Talleres, encuentros y experiencias creativas en torno al té",
    )
    tagline = models.CharField(
        "Frase de marca",
        max_length=160,
        default="La hora del té, una pausa para el alma.",
    )
    whatsapp_number = models.CharField(
        "WhatsApp (formato internacional sin +)",
        max_length=20,
        default="56995234180",
        help_text="Ejemplo: 56995234180",
    )
    whatsapp_display = models.CharField(
        "WhatsApp visible",
        max_length=30,
        default="+56 9 9523 4180",
    )
    instagram_handle = models.CharField(
        "Usuario de Instagram",
        max_length=60,
        default="@detaza_entaza",
    )
    instagram_url = models.URLField(
        "Enlace de Instagram",
        default="https://www.instagram.com/detaza_entaza/",
    )
    email = models.EmailField(
        "Correo electronico",
        default="detazaentazacl@gmail.com",
    )
    coverage_text = models.CharField(
        "Zona de cobertura",
        max_length=240,
        default="Realizamos experiencias en la Región de Valparaíso, en espacios coordinados por De Taza en Taza o en el lugar que disponga el cliente.",
    )
    location_label = models.CharField(
        "Ubicacion corta",
        max_length=120,
        default="Región de Valparaíso, Chile",
    )
    logo_image = models.ImageField(
        "Logo oficial (opcional)",
        upload_to="brand/",
        blank=True,
        null=True,
        help_text="Sube logo.webp o logo.png para reemplazar la ilustracion temporal.",
    )
    hero_image = models.ImageField(
        "Foto principal del hero (opcional)",
        upload_to="brand/",
        blank=True,
        null=True,
    )
    founder_image = models.ImageField(
        "Foto de Natali / Sobre mi (opcional)",
        upload_to="brand/",
        blank=True,
        null=True,
    )
    photo_cover_2 = models.ImageField(
        'Portada 2: La mesa ya está puesta',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_cover_3 = models.ImageField(
        'Portada 3: Solo trae ganas',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_card_club = models.ImageField(
        'Club Journal',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_card_parties = models.ImageField(
        'Celebraciones privadas',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_card_companies = models.ImageField(
        'Empresas',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_collage_1 = models.ImageField(
        'Collage 1',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_collage_2 = models.ImageField(
        'Collage 2',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_collage_3 = models.ImageField(
        'Collage 3',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_exp_themed = models.ImageField(
        'Talleres temáticos',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_exp_tasting = models.ImageField(
        'Té y degustaciones',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_exp_scrapbook = models.ImageField(
        'Journaling y scrapbook',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_exp_parties = models.ImageField(
        'Celebraciones privadas',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    photo_exp_companies = models.ImageField(
        'Experiencias para empresas',
        upload_to="brand/",
        blank=True,
        default="",
        db_default="",
    )
    about_greeting = models.CharField(
        "Saludo", max_length=60,
        default='¡Hola!',
        db_default='¡Hola!',
    )
    about_name = models.CharField(
        "Presentación", max_length=80,
        default='Soy Natali.',
        db_default='Soy Natali.',
    )
    about_role = models.CharField(
        "Frase destacada", max_length=220,
        default='Soy Trabajadora Social, creadora y facilitadora de experiencias en De Taza en Taza.',
        db_default='Soy Trabajadora Social, creadora y facilitadora de experiencias en De Taza en Taza.',
    )
    about_text = models.TextField(
        "Tu historia", help_text="Deja una línea en blanco entre párrafos.",
        default='Me apasiona crear espacios donde la creatividad, los pequeños rituales y los momentos compartidos se convierten en experiencias especiales.\n\nSoy metódica, organizada y detallista. Disfruto planificar cada encuentro, cuidar la estética visual, combinar colores, preparar materiales y dar vida a propuestas donde cada elemento tiene un lugar.\n\nCreo que la magia de una experiencia está también en esos pequeños detalles que hacen que alguien se sienta especial.\n\nA través de De Taza en Taza quiero compartir esa pasión, diseñando talleres y encuentros que inviten a crear, conectar y disfrutar.',
        db_default='Me apasiona crear espacios donde la creatividad, los pequeños rituales y los momentos compartidos se convierten en experiencias especiales.\n\nSoy metódica, organizada y detallista. Disfruto planificar cada encuentro, cuidar la estética visual, combinar colores, preparar materiales y dar vida a propuestas donde cada elemento tiene un lugar.\n\nCreo que la magia de una experiencia está también en esos pequeños detalles que hacen que alguien se sienta especial.\n\nA través de De Taza en Taza quiero compartir esa pasión, diseñando talleres y encuentros que inviten a crear, conectar y disfrutar.',
    )
    about_signature = models.CharField(
        "Firma", max_length=40, blank=True,
        default='Natali Carcey',
        db_default='Natali Carcey',
    )
    wa_general = models.CharField(
        'Botones "Cotiza"',
        max_length=300,
        help_text='Cotiza tu encuentro, Reserva tu lugar, contacto y el botón flotante.',
        default='Hola Natali! Vengo desde la página web de De Taza en Taza y me gustaría consultar fechas o cotizar una experiencia.',
        db_default='Hola Natali! Vengo desde la página web de De Taza en Taza y me gustaría consultar fechas o cotizar una experiencia.',
    )
    wa_club = models.CharField(
        'Club Journal',
        max_length=300,
        help_text='Botón "Consultar próximas fechas" del Club Journal.',
        default='Hola Natali! Me gustaría conocer las próximas fechas del Club Journal de Tecitos y consultar por mi lugar.',
        db_default='Hola Natali! Me gustaría conocer las próximas fechas del Club Journal de Tecitos y consultar por mi lugar.',
    )
    wa_degustaciones = models.CharField(
        'Experiencias de té & Degustaciones',
        max_length=300,
        help_text='Enlace "Consultar esta experiencia" de Experiencias de té & Degustaciones.',
        default='Hola Natali! Quiero consultar por las Experiencias de té y Degustaciones.',
        db_default='Hola Natali! Quiero consultar por las Experiencias de té y Degustaciones.',
    )
    wa_journaling_scrapbook = models.CharField(
        'Journaling creativo & Scrapbook',
        max_length=300,
        help_text='Enlace "Cotizar taller" de Journaling creativo & Scrapbook.',
        default='Hola Natali! Me interesa cotizar un taller de Journaling creativo y Scrapbook.',
        db_default='Hola Natali! Me interesa cotizar un taller de Journaling creativo y Scrapbook.',
    )
    wa_celebraciones_privadas = models.CharField(
        'Celebraciones privadas',
        max_length=300,
        help_text='Enlace "Cotizar mi celebración" de Celebraciones privadas.',
        default='Hola Natali! Estoy organizando una celebración privada y me gustaría cotizar una experiencia De Taza en Taza.',
        db_default='Hola Natali! Estoy organizando una celebración privada y me gustaría cotizar una experiencia De Taza en Taza.',
    )
    wa_experiencias_corporativas = models.CharField(
        'Experiencias corporativas',
        max_length=300,
        help_text='Enlace "Pedir propuesta" de Experiencias corporativas.',
        default='Hola Natali! Quisiera solicitar una propuesta de pausa creativa para mi equipo de trabajo.',
        db_default='Hola Natali! Quisiera solicitar una propuesta de pausa creativa para mi equipo de trabajo.',
    )
    wa_integral = models.CharField(
        'Servicio integral',
        max_length=300,
        help_text='Botón "Diseñemos tu experiencia".',
        default='Hola Natali! Quiero que diseñemos una experiencia completa.',
        db_default='Hola Natali! Quiero que diseñemos una experiencia completa.',
    )
    wa_proximos = models.CharField(
        'Sin fechas publicadas',
        max_length=300,
        help_text='Cuando no hay talleres o un taller no tiene fechas.',
        default='Hola Natali! Quiero consultar próximas fechas disponibles en De Taza en Taza.',
        db_default='Hola Natali! Quiero consultar próximas fechas disponibles en De Taza en Taza.',
    )
    wa_reserva = models.CharField(
        'Reservar una fecha',
        max_length=300,
        help_text='Fecha con cupos. Las palabras {taller}, {fecha} y {horario} se reemplazan solas.',
        default="Hola Natali! Me interesa reservar un lugar en '{taller}' para la fecha {fecha} {horario}.",
        db_default="Hola Natali! Me interesa reservar un lugar en '{taller}' para la fecha {fecha} {horario}.",
    )
    wa_espera = models.CharField(
        'Lista de espera',
        max_length=300,
        help_text='Fecha completa. Usa {taller} y {fecha}.',
        default="Hola Natali! Me gustaría anotarme en la lista de espera para '{taller}' ({fecha}).",
        db_default="Hola Natali! Me gustaría anotarme en la lista de espera para '{taller}' ({fecha}).",
    )
    wa_aviso = models.CharField(
        'Fecha por confirmar',
        max_length=300,
        help_text='Fecha sin confirmar. Usa {taller} y {fecha}.',
        default="Hola Natali! Quiero consultar por próximas fechas de '{taller}' ({fecha}).",
        db_default="Hola Natali! Quiero consultar por próximas fechas de '{taller}' ({fecha}).",
    )
    wa_arma = models.CharField(
        'Arma tu encuentro',
        max_length=300,
        help_text='Usa {ocasion}, {actividad} y {personas}.',
        default='Hola Natali! Quiero cotizar {ocasion} con {actividad}, para {personas}.',
        db_default='Hola Natali! Quiero cotizar {ocasion} con {actividad}, para {personas}.',
    )
    testimonials_title = models.CharField(
        "Título de la sección",
        max_length=80,
        default='Lo que dicen después de la pausa',
        db_default='Lo que dicen después de la pausa',
    )
    testimonials_intro = models.CharField(
        "Bajada (opcional)",
        max_length=300,
        blank=True,
        default='Cada experiencia deja algo especial. Estas son algunas palabras de quienes han compartido una pausa creativa junto a nosotras.',
        db_default='Cada experiencia deja algo especial. Estas son algunas palabras de quienes han compartido una pausa creativa junto a nosotras.',
    )
    gallery_title = models.CharField(
        "Título de la galería",
        max_length=80,
        default='Pequeños momentos, grandes recuerdos.',
        db_default='Pequeños momentos, grandes recuerdos.',
    )
    gallery_intro = models.TextField(
        "Texto de la galería (opcional)",
        max_length=600,
        blank=True,
        help_text="Deja una línea en blanco entre párrafos.",
        default='Un vistazo a lo que vivimos en cada encuentro: tecitos, inspiración, creatividad, detalles preparados con cariño y muchas páginas por crear.\n\nAsí se vive De Taza en Taza.\n\nExplora las imágenes y descubre un poquito más de cada experiencia.',
        db_default='Un vistazo a lo que vivimos en cada encuentro: tecitos, inspiración, creatividad, detalles preparados con cariño y muchas páginas por crear.\n\nAsí se vive De Taza en Taza.\n\nExplora las imágenes y descubre un poquito más de cada experiencia.',
    )
    transfer_data = models.TextField(
        "Datos para transferir", max_length=600, blank=True, default="", db_default="",
        help_text="Nombre, RUT, banco, tipo y número de cuenta, correo. Se muestran al inscribirse.",
    )
    booking_terms = models.TextField(
        "Condiciones de reserva", max_length=900,
        default=CONDICIONES_RESERVA, db_default=CONDICIONES_RESERVA,
    )
    correo_plazo = models.TextField(
        "Aviso del plazo para pagar", max_length=600,
        help_text="En el correo va después de «Te lo guardamos hasta el (día y hora)», que se pone solo.",
        default=AVISO_PLAZO, db_default=AVISO_PLAZO,
    )
    correo_aviso_1 = models.TextField(
        "Primer aviso de pago", max_length=800,
        help_text="Antes va, solo: el saludo, el taller y «Te guardamos tu cupo hasta el (día y hora)».",
        default=TEXTO_AVISO_1, db_default=TEXTO_AVISO_1,
    )
    correo_aviso_2 = models.TextField(
        "Último aviso de pago", max_length=800,
        help_text="Antes va, solo: el saludo, el taller y «Tienes hasta el (día y hora) para transferir».",
        default=TEXTO_AVISO_2, db_default=TEXTO_AVISO_2,
    )
    horas_reserva = models.PositiveSmallIntegerField(
        "Horas que se guarda el cupo", default=48, db_default=48,
        help_text="Si no marcas el pago en ese tiempo, la inscripción se cancela y el cupo se libera. "
        "El cambio vale para las inscripciones nuevas.",
    )
    horas_recordatorio_1 = models.PositiveSmallIntegerField(
        "Primer recordatorio (horas después de inscribirse)", default=6, db_default=6,
        help_text="Escribe 0 para no enviarlo.",
    )
    horas_recordatorio_2 = models.PositiveSmallIntegerField(
        "Segundo recordatorio (horas después de inscribirse)", default=24, db_default=24,
        help_text="Escribe 0 para no enviarlo.",
    )
    updated_at = models.DateTimeField("Ultima actualizacion", auto_now=True)

    @property
    def horas_recordatorios(self) -> list[int]:
        return sorted({h for h in (self.horas_recordatorio_1, self.horas_recordatorio_2) if h})

    class Meta:
        verbose_name = "Configuracion del sitio"
        verbose_name_plural = "Configuracion del sitio"

    def __str__(self) -> str:
        return self.brand_name

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_solo(cls) -> "SiteConfiguration":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Workshop(models.Model):
    """Talleres de la agenda autogestionable (actual y proximo)."""

    class Status(models.TextChoices):
        OPEN = "open", "Inscripciones abiertas"
        UPCOMING = "upcoming", "Próximamente"
        DRAFT = "draft", "Borrador (oculto)"

    class SlotRole(models.TextChoices):
        CURRENT = "current", "Taller actual"
        NEXT = "next", "Próximo taller"
        EXTRA = "extra", "Otro en agenda"

    title = models.CharField("Título del taller", max_length=140)
    slug = models.SlugField("Identificador URL", max_length=160, unique=True, blank=True)
    wa_consulta = models.CharField(
        "Mensaje de WhatsApp del botón «Consultar» (opcional)", max_length=220,
        blank=True, default="", db_default="",
        help_text="Si lo dejas vacío, se escribe solo con el nombre del taller.",
    )
    slot_role = models.CharField(
        "Ubicación en agenda",
        max_length=20,
        choices=SlotRole.choices,
        default=SlotRole.CURRENT,
    )
    status = models.CharField(
        "Estado",
        max_length=20,
        choices=Status.choices,
        default=Status.OPEN,
    )
    summary = models.TextField(
        "Descripción corta",
        max_length=420,
        help_text="Texto breve y cálido que aparece bajo el título.",
    )
    cover_image = models.ImageField(
        "Foto del taller",
        upload_to="workshops/",
        blank=True,
        null=True,
        help_text="Recomendado: foto horizontal (16:10 o 4:3) en JPG, PNG o WebP (máx. 5 MB).",
    )
    cover_alt = models.CharField(
        "Texto alternativo de la foto",
        max_length=180,
        blank=True,
        help_text="Describe la imagen para accesibilidad y SEO.",
    )
    placeholder_variant = models.CharField(
        "Ilustración de respaldo",
        max_length=20,
        choices=[
            ("current", "Tetera y journal"),
            ("upcoming", "Infusión y hierbas"),
            ("tablescape", "Mesa de té"),
        ],
        default="current",
        help_text="Se muestra solo si aún no subes una foto real.",
    )
    duration_text = models.CharField(
        "Duración (opcional)",
        max_length=60,
        blank=True,
        help_text="Ejemplo: 2 h 30 min",
    )
    location_text = models.CharField(
        "Lugar (opcional)",
        max_length=140,
        blank=True,
        default="",
        db_default="",
        help_text="Ejemplo: Cafetería y dirección, Viña del Mar. Se muestra en la página.",
    )
    price_text = models.CharField(
        "Valor referencial (opcional)",
        max_length=60,
        blank=True,
        help_text="Solo se publica si marcas 'Mostrar valor'.",
    )
    show_price = models.BooleanField(
        "Mostrar valor en la landing",
        default=False,
    )
    includes_text = models.TextField(
        "Qué incluye (una línea por item)",
        blank=True,
        default="Creación de tu página de journal de tecitos\nPrompt creativo temático\nSet de papelería exclusivo\nMateriales de uso en taller\nDegustación de tecitos\nSorteo de marcas colaboradoras",
        help_text="Escribe cada elemento en una línea separada.",
    )
    is_featured_on_landing = models.BooleanField(
        "Visible en la agenda",
        default=True,
    )
    order = models.PositiveSmallIntegerField("Orden", default=1)
    updated_at = models.DateTimeField("Actualizado", auto_now=True)

    class Meta:
        ordering = ["order", "-updated_at"]
        verbose_name = "Taller de agenda"
        verbose_name_plural = "Agenda de próximos talleres"

    def __str__(self) -> str:
        return f"{self.title} ({self.get_status_display()})"

    def clean(self) -> None:
        if self.show_price and not self.price_text.strip():
            raise ValidationError(
                {"price_text": "Ingresa el valor si activas 'Mostrar valor en la landing'."}
            )

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:140] or "taller"
            slug = base
            counter = 2
            while Workshop.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def includes_list(self) -> list[str]:
        return [line.strip() for line in self.includes_text.splitlines() if line.strip()]

    @property
    def display_alt(self) -> str:
        return self.cover_alt.strip() or f"Imagen de {self.title}"


class WorkshopDate(models.Model):
    """Fechas u horarios asociados a un taller."""

    class Availability(models.TextChoices):
        AVAILABLE = "available", "Disponible"
        FULL = "full", "Completo"
        WAITLIST = "waitlist", "Lista de espera"
        NOTIFY = "notify", "Por confirmar (aviso)"

    workshop = models.ForeignKey(
        Workshop,
        on_delete=models.CASCADE,
        related_name="dates",
        verbose_name="Taller",
    )
    display_date = models.CharField(
        "Fecha visible",
        max_length=80,
        help_text="Ejemplo: Sáb 20 dic o Por confirmar",
    )
    subtitle = models.CharField(
        "Horario o mes",
        max_length=80,
        blank=True,
        help_text="Ejemplo: 16:00 – 18:30 o Enero 2027",
    )
    availability = models.CharField(
        "Estado del cupo",
        max_length=20,
        choices=Availability.choices,
        default=Availability.NOTIFY,
    )
    spots_label = models.CharField(
        "Cupos visibles (opcional)",
        max_length=60,
        blank=True,
        help_text="Ejemplo: Quedan 4 cupos (déjalo vacío si prefieres no mostrarlo).",
    )
    whatsapp_message = models.CharField(
        "Mensaje WhatsApp personalizado (opcional)",
        max_length=220,
        blank=True,
        help_text="Si se deja vacío, se genera automáticamente con el título y la fecha.",
    )
    order = models.PositiveSmallIntegerField("Orden", default=1)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Fecha de taller"
        verbose_name_plural = "Fechas del taller"

    def __str__(self) -> str:
        return f"{self.workshop.title} - {self.display_date}"

    @property
    def cta_label(self) -> str:
        if self.availability == self.Availability.AVAILABLE:
            return "Consultar / Reservar"
        if self.availability == self.Availability.FULL:
            return "Lista de espera"
        if self.availability == self.Availability.WAITLIST:
            return "Lista de espera"
        return "Avísame / Consultar"

    @property
    def built_whatsapp_message(self) -> str:
        if self.whatsapp_message.strip():
            return self.whatsapp_message.strip()
        config = SiteConfiguration.objects.filter(pk=1).first() or SiteConfiguration()
        if self.availability in (self.Availability.FULL, self.Availability.WAITLIST):
            texto = config.wa_espera
        elif self.availability == self.Availability.NOTIFY:
            texto = config.wa_aviso
        else:
            texto = config.wa_reserva
        horario = f"({self.subtitle})" if self.subtitle else ""
        for clave, valor in (
            ("{taller}", self.workshop.title),
            ("{fecha}", self.display_date),
            ("{horario}", horario),
        ):
            texto = texto.replace(clave, valor)
        return texto.replace(" .", ".").strip()


class PastWorkshopAlbum(models.Model):
    """Álbum de galería / talleres anteriores estilo polaroid."""

    class TapeTone(models.TextChoices):
        CORAL = "coral", "Coral suave"
        GOLD = "gold", "Dorado suave"
        SAGE = "sage", "Verde té suave"
        BEIGE = "beige", "Beige cálido"

    title = models.CharField("Título del recuerdo", max_length=120)
    subtitle = models.CharField(
        "Etiqueta o mes (opcional)",
        max_length=80,
        blank=True,
        help_text="Ejemplo: Club Journal · Mesas de té · Kits creativos",
    )
    description = models.TextField("Breve nota (opcional)", max_length=320, blank=True)
    cover_image = models.ImageField(
        "Foto de portada (opcional)",
        upload_to="gallery/covers/",
        blank=True,
        null=True,
    )
    tape_tone = models.CharField(
        "Color de cinta washi",
        max_length=16,
        choices=TapeTone.choices,
        default=TapeTone.CORAL,
    )
    is_published = models.BooleanField("Visible en galería", default=True)
    order = models.PositiveSmallIntegerField("Orden", default=1)
    updated_at = models.DateTimeField("Actualizado", auto_now=True)

    class Meta:
        ordering = ["order", "-updated_at"]
        verbose_name = "Álbum de galería"
        verbose_name_plural = "Galería / Talleres anteriores"

    def __str__(self) -> str:
        return self.title

    @property
    def photo_count(self) -> int:
        count = self.photos.count()
        if count == 0 and self.cover_image:
            return 1
        return count


class PastWorkshopPhoto(models.Model):
    """Fotos individuales dentro de un álbum de la galería."""

    album = models.ForeignKey(
        PastWorkshopAlbum,
        on_delete=models.CASCADE,
        related_name="photos",
        verbose_name="Álbum",
    )
    image = models.ImageField("Fotografía", upload_to="gallery/photos/")
    caption = models.CharField("Pie de foto (opcional)", max_length=160, blank=True)
    order = models.PositiveSmallIntegerField("Orden", default=1)

    class Meta:
        ordering = ["order", "pk"]
        verbose_name = "Foto de galería"
        verbose_name_plural = "Fotos de galería"

    def __str__(self) -> str:
        return self.caption or f"Foto #{self.pk} - {self.album.title}"


class Testimonial(models.Model):
    """Mensajes reales de participantes (requiere autorización)."""

    quote = models.TextField("Mensaje de la participante", max_length=420)
    author_name = models.CharField(
        "Nombre o iniciales (opcional)",
        max_length=80,
        blank=True,
    )
    context_label = models.CharField(
        "Experiencia / contexto (opcional)",
        max_length=80,
        blank=True,
        help_text="Ejemplo: Club Journal de Tecitos",
    )
    is_published = models.BooleanField("Publicado", default=False)
    order = models.PositiveSmallIntegerField("Orden", default=1)
    created_at = models.DateTimeField("Creado", auto_now_add=True)

    class Meta:
        ordering = ["order", "-created_at"]
        verbose_name = "Testimonio"
        verbose_name_plural = "Ustedes / Testimonios"

    def __str__(self) -> str:
        label = self.author_name or "Participante"
        return f"{label}: {self.quote[:45]}"


RECORDATORIOS = (
    "• Tu Journal: si es tu primera vez, recibirás tu libretita en el encuentro. "
    "Si ya eres parte del Club, recuerda traer tu journal.\n"
    "• Intercambio de tecitos: trae 2 o más tecitos para compartir e intercambiar con la comunidad.\n"
    "• Consumo en la cafetería: un día antes del encuentro recibirás por correo una breve encuesta "
    "para coordinar tu bebestible y acompañamiento."
)


TEXTO_PREFERENCIAS = (
    "¿Tienes alguna preferencia o requerimiento especial respecto a tu consumo? Cuéntanos aquí."
)


# Una inscripción sin pagar guarda el cupo este tiempo; luego se cancela sola.


class Encuentro(models.Model):
    """Encuentro con inscripción en línea (Club Journal u otros talleres)."""

    titulo = models.CharField("Nombre del encuentro", max_length=140)
    descripcion = models.TextField("Descripción (opcional)", max_length=600, blank=True)
    taller = models.ForeignKey(
        Workshop, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="encuentros", verbose_name="Taller de la agenda donde se muestra",
        help_text="Los botones de inscripción aparecen en la tarjeta de ese taller.",
    )
    fecha_hora = models.DateTimeField("Fecha y hora", null=True, blank=True)
    lugar = models.CharField("Lugar", max_length=200, blank=True)
    precio_nueva = models.PositiveIntegerField("Valor participante nueva", default=25000)
    precio_antigua = models.PositiveIntegerField("Valor integrante del Club", default=20000)
    cupos = models.PositiveSmallIntegerField("Cupos", default=10)
    umbral_ultimos = models.PositiveSmallIntegerField(
        "Avisar «Últimos cupos» cuando queden", default=3
    )
    cierre = models.DateTimeField(
        "Cierre de inscripciones (opcional)", null=True, blank=True,
        help_text="Si lo dejas vacío, se cierran al comenzar el encuentro.",
    )
    publicado = models.BooleanField("Visible en la página", default=False)
    info_previa = models.TextField(
        "Recordatorios importantes", max_length=1200, blank=True, default=RECORDATORIOS,
        help_text="Van en el correo de confirmación de cupo. Cámbialos según el encuentro.",
    )
    cafe_opciones = models.TextField(
        "Bebestibles de la encuesta (uno por línea)", blank=True,
        default="Café de grano\nCapuccino\nTé o infusión\nNada, gracias",
        help_text="Según la cafetería. Si lo dejas vacío, no se pregunta.",
    )
    acompanamiento_opciones = models.TextField(
        "Acompañamientos de la encuesta (uno por línea)", blank=True, default="", db_default="",
        help_text="Lo que ofrezca la cafetería. Si lo dejas vacío, no se pregunta.",
    )
    momento_pregunta = models.CharField(
        "Pregunta del momento (encuesta)", max_length=160,
        default="¿En qué momento prefieres disfrutar de tu consumo?",
        db_default="¿En qué momento prefieres disfrutar de tu consumo?",
    )
    momento_opciones = models.TextField(
        "Opciones del momento", blank=True, default="", db_default="",
        help_text="Una por línea. Déjalo vacío para no hacer la pregunta.",
    )
    eliminado = models.DateTimeField(null=True, blank=True, editable=False)
    texto_nota = models.CharField(
        "Texto bajo «Algo que debamos saber»", max_length=200, blank=True,
        default=TEXTO_PREFERENCIAS, db_default=TEXTO_PREFERENCIAS,
        help_text="Aparece en la encuesta, debajo del cuadro para escribir.",
    )
    foto_correo = models.ImageField(
        "Foto de encabezado de los correos", upload_to="correos/", blank=True, null=True,
        help_text="Según la temática. Se recorta al centro, en formato apaisado. "
        "Si no subes una, va la foto de las tazas.",
    )
    cafe_cierre = models.DateTimeField(
        "Plazo para responder la encuesta (opcional)", null=True, blank=True,
        help_text="Si lo dejas vacío, se puede responder hasta que comience.",
    )
    encuesta_enviada = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-fecha_hora"]

    def __str__(self) -> str:
        if not self.fecha_hora:
            return f"{self.titulo} (sin fecha)"
        return f"{self.titulo} ({timezone.localtime(self.fecha_hora):%d/%m/%Y})"

    @property
    def ya_paso(self) -> bool:
        return bool(self.fecha_hora) and self.fecha_hora <= timezone.now()

    @property
    def confirmadas(self) -> int:
        return self.inscripciones.filter(estado=Inscripcion.Estado.PAGADA).count()

    @property
    def disponibles(self) -> int:
        return self.libres()

    def libres(self, excluir: int | None = None) -> int:
        """Cupos sin pagar ni reservar. `excluir` no cuenta a esa inscripción."""
        ocupados = self.inscripciones.filter(
            models.Q(estado=Inscripcion.Estado.PAGADA)
            | models.Q(estado=Inscripcion.Estado.PENDIENTE, vence__gt=timezone.now())
        ).exclude(pk=excluir)
        return max(self.cupos - ocupados.count(), 0)

    @property
    def estado_publico(self) -> str:
        """proximo, cerrado, agotado, ultimos o abierto."""
        if self.taller and self.taller.status == Workshop.Status.UPCOMING:
            return "proximo"
        if not self.fecha_hora or self.ya_paso or (self.cierre and timezone.now() >= self.cierre):
            return "cerrado"
        libres = self.disponibles
        if libres == 0:
            return "agotado"
        return "ultimos" if libres <= self.umbral_ultimos else "abierto"

    @property
    def lista_cafe(self) -> list[str]:
        return [l.strip() for l in self.cafe_opciones.splitlines() if l.strip()]

    @property
    def lista_acompanamiento(self) -> list[str]:
        return [l.strip() for l in self.acompanamiento_opciones.splitlines() if l.strip()]

    @property
    def lista_momento(self) -> list[str]:
        return [l.strip() for l in self.momento_opciones.splitlines() if l.strip()]

    @property
    def encuesta_abierta(self) -> bool:
        if not self.fecha_hora:
            return False
        return bool(self.lista_cafe or self.lista_acompanamiento or self.lista_momento) and timezone.now() < min(
            self.cafe_cierre or self.fecha_hora, self.fecha_hora
        )


def _nuevo_token() -> str:
    return secrets.token_urlsafe(24)


class Inscripcion(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "pendiente", "Pendiente de pago"
        PAGADA = "pagada", "Pagada/Confirmada"
        CANCELADA = "cancelada", "Cancelada"
        ESPERA = "espera", "Lista de espera"

    class Tipo(models.TextChoices):
        NUEVA = "nueva", "Participante nueva"
        ANTIGUA = "antigua", "Ya soy parte del Club"

    encuentro = models.ForeignKey(
        Encuentro, on_delete=models.PROTECT, related_name="inscripciones"
    )
    nombre = models.CharField("Nombre y apellido", max_length=120)
    # En las acompañantes el correo es opcional: responde quien las inscribió.
    email = models.EmailField("Correo electrónico", blank=True)
    whatsapp = models.CharField("Número de WhatsApp", max_length=20, blank=True)
    titular = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, editable=False,
        related_name="acompanantes",
    )
    tipo = models.CharField(
        "Tipo de participante", max_length=10, choices=Tipo.choices, default=Tipo.NUEVA
    )
    acepta_grupo = models.BooleanField("Quiere entrar al grupo", default=False)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    monto = models.PositiveIntegerField("Valor a pagar", default=0)
    token = models.CharField(max_length=40, unique=True, default=_nuevo_token, editable=False)
    cafe_eleccion = models.CharField(max_length=80, blank=True)
    cafe_acompanamiento = models.CharField(max_length=80, blank=True, default="", db_default="")
    cafe_nota = models.CharField(max_length=200, blank=True)
    cafe_momento = models.CharField(max_length=80, blank=True, default="", db_default="")
    eliminada = models.DateTimeField(null=True, blank=True, editable=False)
    kit_entregado = models.DateTimeField(null=True, blank=True, editable=False)
    vence = models.DateTimeField(null=True, blank=True, editable=False)
    recordatorios = models.PositiveSmallIntegerField(default=0, db_default=0, editable=False)
    reservado_en = models.DateTimeField(null=True, blank=True, editable=False)

    def reservar(self) -> None:
        """Guarda el cupo y reinicia el plazo de pago."""
        self.reservado_en = timezone.now()
        horas = SiteConfiguration.get_solo().horas_reserva
        self.vence = self.reservado_en + timedelta(hours=horas)
        self.recordatorios = 0

    @property
    def pedido_cafe(self) -> str:
        return " + ".join(x for x in (self.cafe_eleccion, self.cafe_acompanamiento, self.cafe_momento) if x)
    creada = models.DateTimeField(auto_now_add=True)
    pagada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["creada"]

    def __str__(self) -> str:
        return f"{self.nombre} – {self.encuentro.titulo}"

    @property
    def es_antigua_verificada(self) -> bool:
        return es_del_club(self.email, self.whatsapp, excluir_encuentro=self.encuentro_id)

    @property
    def cabeza_id(self) -> int:
        """Quien hizo la inscripción: ella misma o quien la anotó."""
        return self.titular_id or self.pk

    def grupo(self):
        return Inscripcion.objects.filter(models.Q(pk=self.cabeza_id) | models.Q(titular_id=self.cabeza_id))

    @property
    def correo_de_contacto(self) -> str:
        return self.email or (self.titular.email if self.titular_id else "")


class Integrante(models.Model):
    """Quien ya vino antes de que existiera la página: se le cobra como del Club."""

    nombre = models.CharField(max_length=120, blank=True)
    whatsapp = models.CharField(max_length=20, blank=True, db_index=True)
    email = models.EmailField(blank=True, db_index=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["nombre", "id"]

    def __str__(self) -> str:
        return self.nombre or self.whatsapp or self.email


def es_del_club(email: str = "", whatsapp: str = "", excluir_encuentro=None) -> bool:
    """Ya vino una vez: está en la lista del panel o tiene un pago confirmado."""
    misma = models.Q()
    if email:
        misma |= models.Q(email__iexact=email)
    if whatsapp:
        misma |= models.Q(whatsapp=whatsapp)
    if not misma:
        return False
    if Integrante.objects.filter(misma).exists():
        return True
    pagadas = Inscripcion.objects.filter(
        misma, estado=Inscripcion.Estado.PAGADA, encuentro__eliminado__isnull=True
    )
    if excluir_encuentro:
        pagadas = pagadas.exclude(encuentro_id=excluir_encuentro)
    return pagadas.exists()


# Lo que se conserva al repetir un taller, ya sea con una fecha nueva o al duplicarlo.
CONFIGURACION_REPETIBLE = (
    "precio_nueva", "precio_antigua", "cupos", "umbral_ultimos",
    "info_previa", "cafe_opciones", "acompanamiento_opciones", "foto_correo",
    "texto_nota", "momento_pregunta", "momento_opciones",
)


def duplicar_taller(taller: Workshop) -> Workshop:
    """Copia un taller con su configuración, en borrador y sin fecha."""
    origen = taller.encuentros.filter(eliminado__isnull=True).order_by("-pk").first()
    copia = Workshop.objects.get(pk=taller.pk)
    copia.pk = None
    copia._state.adding = True
    copia.slug = ""
    copia.title = f"{taller.title[:132]} (copia)"
    copia.status = Workshop.Status.DRAFT
    copia.save()
    if origen:
        Encuentro.objects.create(
            taller=copia, titulo=copia.title, lugar=copia.location_text,
            descripcion=copia.summary[:600],
            **{campo: getattr(origen, campo) for campo in CONFIGURACION_REPETIBLE},
        )
    return copia


def sincronizar_encuentro(
    taller: Workshop, datos: dict | None = None, *, cambiado: bool = False
) -> Encuentro | None:
    """Mantiene la inscripción de un taller al día con lo escrito en la Agenda.

    Un encuentro que ya pasó queda como historial: la siguiente fecha crea uno nuevo.
    """
    anterior = taller.encuentros.filter(eliminado__isnull=True).order_by("-pk").first()
    actual = None if anterior and anterior.ya_paso else anterior
    if actual is None:
        hace_falta = (datos or {}).get("fecha_hora") or taller.status == Workshop.Status.UPCOMING
        # Si ella cambió algo de la inscripción se guarda, aunque todavía no haya fecha.
        if not (hace_falta or cambiado):
            return None
        actual = Encuentro(taller=taller)
        if anterior:
            for campo in CONFIGURACION_REPETIBLE:
                setattr(actual, campo, getattr(anterior, campo))
    for campo, valor in (datos or {}).items():
        if valor is not None or campo in ("fecha_hora", "cierre", "foto_correo"):
            setattr(actual, campo, valor)
    actual.titulo = taller.title
    actual.lugar = taller.location_text
    actual.descripcion = taller.summary[:600]
    actual.publicado = taller.status != Workshop.Status.DRAFT and taller.is_featured_on_landing
    actual.save()
    return actual


class Dispositivo(models.Model):
    """Celular o computador del panel que aceptó recibir alertas."""

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dispositivos")
    endpoint = models.URLField(max_length=600, unique=True)
    p256dh = models.CharField(max_length=120)
    auth = models.CharField(max_length=40)
    creado = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"{self.usuario} · {self.creado:%d/%m/%Y}"


class Intento(models.Model):
    """Rastro breve para frenar abusos. Guarda una huella, no la IP ni el correo."""

    clave = models.CharField(max_length=64, db_index=True)
    creado = models.DateTimeField(auto_now_add=True, db_index=True)
