"""Modelos autogestionables para la landing de De Taza en Taza."""
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.text import slugify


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
    updated_at = models.DateTimeField("Ultima actualizacion", auto_now=True)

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
        if self.availability in (self.Availability.FULL, self.Availability.WAITLIST):
            return (
                f"Hola Natali! Me gustaría anotarme en la lista de espera para "
                f"'{self.workshop.title}' ({self.display_date})."
            )
        if self.availability == self.Availability.NOTIFY:
            return (
                f"Hola Natali! Quiero consultar por próximas fechas de "
                f"'{self.workshop.title}' ({self.display_date})."
            )
        return (
            f"Hola Natali! Me interesa reservar un lugar en '{self.workshop.title}' "
            f"para la fecha {self.display_date}"
            + (f" ({self.subtitle})." if self.subtitle else ".")
        )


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
