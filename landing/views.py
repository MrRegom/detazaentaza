"""Vistas de la landing publica y panel movil autogestionable."""
from functools import wraps
from types import SimpleNamespace

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout, update_session_auth_hash
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm, SetPasswordForm
from django.core.exceptions import ValidationError
from django.db import DatabaseError
from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods

from . import limites
from .forms_inscripciones import InscripcionTallerForm
from .forms import (
    AboutForm,
    MensajesForm,
    SeccionTestimoniosForm,
    SeccionGaleriaForm,
    EditarUsuarioForm,
    NuevoUsuarioForm,
    PastWorkshopAlbumForm,
    PastWorkshopPhotoFormSet,
    SiteBrandImagesForm,
    TestimonialForm,
    WorkshopDateFormSet,
    WorkshopForm,
    _validate_image_upload,
)
from .models import (
    Encuentro,
    PastWorkshopAlbum,
    PastWorkshopPhoto,
    SiteConfiguration,
    Testimonial,
    Workshop,
    WorkshopDate,
    duplicar_taller, sincronizar_encuentro,
)

# Catalogo aprobado (6 tarjetas equilibradas 3x2, sin "Manualidades & Proyectos creativos")
EXPERIENCES = [
    {
        "slug": "talleres-tematicos",
        "badge": "Cada mes",
        "title": "Talleres temáticos",
        "summary": (
            "Propuestas inspiradas en estaciones, temporadas especiales, celebraciones y universos creativos."
        ),
        "detail": "",
        "bullets": [],
        "cta_label": "Ver próximas fechas",
        "href": "#agenda",
        "is_external": False,
        "wa_message": "Hola Natali! Me gustaría saber sobre los talleres temáticos disponibles.",
        "tone": "blush",
        "image": "img/real/exp-tematicos.jpg",
        "image_alt": "Plumones, cintas washi y tarjeta de bienvenida De Taza en Taza sobre mantel vichy",
    },
    {
        "slug": "club-journal",
        "badge": "Comunidad",
        "title": "Club Journal de Tecitos",
        "summary": (
            "Un espacio de encuentros presenciales donde el té y el journaling se unen "
            "para crear momentos de inspiración, creatividad y conexión."
        ),
        "detail": (
            "Un espacio de encuentro para disfrutar del té, explorar el journaling creativo "
            "y compartir momentos de inspiración. Cada sesión propone una temática especial, "
            "degustaciones, actividades guiadas y pequeños detalles para crear, conectar y "
            "disfrutar en comunidad."
        ),
        "bullets": [
            "Journaling creativo y scrapbook.",
            "Degustaciones e intercambio de té.",
            "Temáticas especiales y materiales preparados.",
        ],
        "cta_label": "Consultar por WhatsApp",
        "href": "",
        "is_external": True,
        "wa_message": (
            "Hola Natali! Me gustaría conocer las próximas fechas del "
            "Club Journal de Tecitos y consultar por mi lugar."
        ),
        "tone": "lavender",
        "image": "img/real/exp-club.jpg",
        "image_alt": "Participantes del Club Journal Edición Florecer con tarjetas de bienvenida, té y flores",
    },
    {
        "slug": "degustaciones",
        "badge": "Degustaciones",
        "title": "Experiencias de té & Degustaciones",
        "summary": (
            "Degustaciones de distintas variedades y marcas colaboradoras, explorando "
            "aromas, sabores e ingredientes. Cada encuentro invita a elegir un té como "
            "inspiración para diseñar una página de journal, con una guía para registrar "
            "sus antecedentes y características sensoriales."
        ),
        "detail": (
            "Descubre nuevas variedades, conoce marcas colaboradoras y explora el mundo "
            "del té a través de degustaciones guiadas. Una experiencia que une aromas, "
            "sabores y journaling creativo."
        ),
        "bullets": [],
        "cta_label": "Consultar esta experiencia",
        "href": "",
        "is_external": True,
        "wa_message": (
            "Hola Natali! Quiero consultar por las Experiencias de té y Degustaciones."
        ),
        "tone": "sage",
        "image": "img/real/exp-degustaciones.jpg",
        "image_alt": "Taza de té roja, guía sensorial de journal y manos decorando una página creativa",
    },
    {
        "slug": "journaling-scrapbook",
        "badge": "Papelería",
        "title": "Journaling creativo & Scrapbook",
        "summary": (
            "Creación de journals, collage, decoración de libretas, escritura creativa y composición visual."
        ),
        "detail": "",
        "bullets": [],
        "cta_label": "Cotizar taller",
        "href": "",
        "is_external": True,
        "wa_message": (
            "Hola Natali! Me interesa cotizar un taller de Journaling creativo y Scrapbook."
        ),
        "tone": "sand",
        "image": "img/real/exp-scrapbook.jpg",
        "image_alt": "Participantes decorando sus libretas de journaling en una mesa llena de papelería",
    },
    {
        "slug": "celebraciones-privadas",
        "badge": "Celebraciones",
        "title": "Celebraciones privadas",
        "summary": (
            "Cumpleaños, despedidas de soltera, reuniones de amigas y encuentros especiales."
        ),
        "detail": "",
        "bullets": [],
        "cta_label": "Cotizar mi celebración",
        "href": "",
        "is_external": True,
        "wa_message": (
            "Hola Natali! Estoy organizando una celebración privada y me gustaría cotizar "
            "una experiencia De Taza en Taza."
        ),
        "tone": "blush",
        "image": "img/real/exp-celebraciones.jpg",
        "image_alt": "Arreglo de flores frescas en frasco con encaje y bolsa kraft de De Taza en Taza",
    },
    {
        "slug": "experiencias-corporativas",
        "badge": "Empresas",
        "title": "Experiencias corporativas",
        "summary": (
            "Pausas creativas, talleres colaborativos y actividades de integración para equipos y organizaciones."
        ),
        "detail": "",
        "bullets": [],
        "cta_label": "Pedir propuesta",
        "href": "",
        "is_external": True,
        "wa_message": (
            "Hola Natali! Quisiera solicitar una propuesta de pausa creativa para mi "
            "equipo de trabajo."
        ),
        "tone": "sage",
        "image": "img/real/exp-equipos.jpg",
        "image_alt": "Grupo compartiendo un taller creativo en mesa larga con tazas de té y libros",
    },
]

# Fotos reales empaquetadas en static/img/real/ para la galeria inicial
DEFAULT_ALBUM_GALLERIES = {
    "Edición Florecer": {
        "cover": "img/real/gal-sep-cover.jpg",
        "photos": [
            ("img/real/gal-sep-1.jpg", "Grupo mostrando sus journals terminados"),
            ("img/real/gal-sep-2.jpg", "Bienvenida al encuentro"),
            ("img/real/gal-sep-3.jpg", "Página abierta: época de florecer"),
            ("img/real/gal-sep-4.jpg", "Mesa preparada con plumones y cintas washi"),
            ("img/real/gal-sep-5.jpg", "Selección de bolsitas de té"),
            ("img/real/gal-sep-6.jpg", "Detalles florales y bolsita De Taza en Taza"),
            ("img/real/gal-sep-7.jpg", "Ficha de cata sensorial en el journal"),
            ("img/real/gal-sep-8.jpg", "Participantes con su kit creativo"),
        ],
    },
    "Encuentro de Octubre": {
        "cover": "img/real/gal-oct-1.jpg",
        "photos": [
            ("img/real/gal-oct-1.jpg", "Infusión azul en taza amarilla y papelería"),
            ("img/real/gal-oct-2.jpg", "Tarde compartida de té y collage"),
        ],
    },
    "Edición Noviembre": {
        "cover": "img/real/gal-nov-cover.jpg",
        "photos": [
            ("img/real/gal-nov-1.jpg", "Journal de temporada con té Winter Spice"),
            ("img/real/gal-nov-2.jpg", "Mesa lista esperando a las participantes"),
        ],
    },
    "Tardes de Club": {
        "cover": "img/real/gal-club-1.jpg",
        "photos": [
            ("img/real/gal-club-1.jpg", "Tarde de té, café, libros y journal en comunidad"),
            ("img/real/gal-sep-3.jpg", "Páginas creadas con recortes y sobres de té"),
            ("img/real/gal-sep-5.jpg", "El momento de elegir tu variedad favorita"),
        ],
    },
}

INCLUYE = [
    "Creación de tu página de journal de tecitos",
    "Prompt creativo temático",
    "Set de papelería exclusivo",
    "Materiales de uso en taller",
    "Degustación de tecitos",
    "Sorteo de marcas colaboradoras",
]

FOTO_DE_EXPERIENCIA = {
    "talleres-tematicos": "photo_exp_themed",
    "degustaciones": "photo_exp_tasting",
    "journaling-scrapbook": "photo_exp_scrapbook",
    "celebraciones-privadas": "photo_exp_parties",
    "experiencias-corporativas": "photo_exp_companies",
}


def _foto_experiencia(site, exp):
    foto = getattr(site, FOTO_DE_EXPERIENCIA.get(exp["slug"], ""), None)
    return foto.url if foto else static(exp["image"])


MENSAJE_DE_EXPERIENCIA = {
    "club-journal": "wa_club",
    "degustaciones": "wa_degustaciones",
    "journaling-scrapbook": "wa_journaling_scrapbook",
    "celebraciones-privadas": "wa_celebraciones_privadas",
    "experiencias-corporativas": "wa_experiencias_corporativas",
}

FULL_EXPERIENCE_ITEMS = [
    "Concepto y planificación de la experiencia",
    "Temática y diseño",
    "Ambientación y decoración",
    "Montaje de mesas / tablescape",
    "Materiales y kits personalizados",
    "Facilitación del taller o actividad",
]

BOOKING_STEPS = [
    {
        "number": "1",
        "title": "Elige tu fecha",
        "text": "Mira los próximos talleres y sus cupos. Para tu grupo, arma tu encuentro y cotiza.",
    },
    {
        "number": "2",
        "title": "Inscríbete",
        "text": "Deja tus datos en línea. Tu cupo queda reservado y te llegan los datos para transferir.",
    },
    {
        "number": "3",
        "title": "Confirmamos tu cupo",
        "text": "Envía tu comprobante y recibirás un correo con la confirmación.",
    },
]


def _staff_required(view_func):
    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            return redirect("landing:panel_login")
        return view_func(request, *args, **kwargs)

    return wrapped


def _galeria_general(albumes):
    """Junta las fotos de todos los álbumes en una sola galería, sin repetidas."""
    vistas = {}
    for album in albumes:
        for foto in album["photos"]:
            vistas.setdefault(foto["url"], foto)
    return [{"title": "Últimos encuentros", "subtitle": "", "photos": list(vistas.values())}]


def _default_fallback_workshops():
    """Respaldo seguro si la BD aun no fue migrada en un primer despliegue."""
    return [
        SimpleNamespace(
            title="Club Journal de Tecitos",
            status=Workshop.Status.OPEN,
            get_status_display="Inscripciones abiertas",
            get_slot_role_display="Taller actual",
            summary=(
                "Un espacio de encuentros presenciales donde el té y el journaling se "
                "unen para crear momentos de inspiración, creatividad y conexión."
            ),
            cover_image=None,
            placeholder_variant="current",
            duration_text="",
            show_price=False,
            price_text="",
            includes_list=list(INCLUYE),
            dates=SimpleNamespace(
                all=lambda: [
                    SimpleNamespace(
                        display_date="Próxima fecha por confirmar",
                        subtitle="Consulta por cupos disponibles",
                        availability="notify",
                        spots_label="",
                        get_availability_display="Por confirmar (aviso)",
                        cta_label="Avísame / Consultar",
                        built_whatsapp_message=(
                            "Hola Natali! Quiero consultar por próximas fechas de "
                            "'Club Journal de Tecitos'."
                        ),
                    )
                ]
            ),
        ),
        SimpleNamespace(
            title="Siguiente taller temático",
            status=Workshop.Status.UPCOMING,
            get_status_display="Próximamente",
            get_slot_role_display="Próximo taller",
            summary=(
                "Tenemos nuevas temáticas y encuentros durante el año. Escríbenos "
                "para enterarte antes de que se abran las inscripciones."
            ),
            cover_image=None,
            placeholder_variant="upcoming",
            duration_text="",
            show_price=False,
            price_text="",
            includes_list=list(INCLUYE),
            dates=SimpleNamespace(
                all=lambda: [
                    SimpleNamespace(
                        display_date="Por confirmar",
                        subtitle="Lista de aviso",
                        availability="notify",
                        spots_label="",
                        get_availability_display="Por confirmar (aviso)",
                        cta_label="Avísame / Consultar",
                        built_whatsapp_message=(
                            "Hola Natali! Quiero que me avises cuando se abra el "
                            "siguiente taller temático."
                        ),
                    )
                ]
            ),
        ),
    ]


def _default_fallback_albums():
    tones = [
        ("Edición Florecer", "Septiembre 2026", "coral"),
        ("Encuentro de Octubre", "Octubre 2026", "gold"),
        ("Edición Noviembre", "Noviembre 2026", "sage"),
        ("Tardes de Club", "Club Journal", "beige"),
    ]
    payload = []
    for idx, (title, subtitle, tone) in enumerate(tones, start=1):
        meta = DEFAULT_ALBUM_GALLERIES[title]
        photos = [{"url": static(path), "caption": cap} for path, cap in meta["photos"]]
        payload.append(
            {
                "id": idx,
                "title": title,
                "subtitle": subtitle,
                "description": "",
                "tape_tone": tone,
                "cover_url": static(meta["cover"]),
                "photos": photos,
                "count": len(photos),
            }
        )
    return payload


@never_cache
def landing_view(request):
    try:
        site = SiteConfiguration.get_solo()
        workshops = list(
            Workshop.objects.filter(is_featured_on_landing=True)
            .exclude(status=Workshop.Status.DRAFT)
            .prefetch_related(
                Prefetch("dates", queryset=WorkshopDate.objects.order_by("order", "pk"))
            )
            .order_by("order", "-updated_at")
        )
        albums = list(
            PastWorkshopAlbum.objects.filter(is_published=True)
            .prefetch_related(
                Prefetch("photos", queryset=PastWorkshopPhoto.objects.order_by("order", "pk"))
            )
            .order_by("order", "-updated_at")
        )
        testimonials = list(
            Testimonial.objects.filter(is_published=True).order_by(
                "order", "-created_at"
            )
        )
    except DatabaseError:
        site = SiteConfiguration()
        workshops = _default_fallback_workshops()
        album_payload = _default_fallback_albums()
        testimonials = []
    else:
        if not workshops and not albums:
            workshops = _default_fallback_workshops()
            album_payload = _default_fallback_albums()
        else:
            album_payload = []
            for album in albums:
                items = []
                if album.cover_image:
                    items.append(
                        {
                            "url": album.cover_image.url,
                            "caption": "",
                        }
                    )
                for photo in album.photos.all():
                    items.append(
                        {
                            "url": photo.image.url,
                            "caption": photo.caption,
                        }
                    )

                fallback_meta = DEFAULT_ALBUM_GALLERIES.get(album.title)
                if not items and fallback_meta:
                    for path, caption in fallback_meta["photos"]:
                        items.append({"url": static(path), "caption": caption})

                cover_url = album.cover_image.url if album.cover_image else ""
                if not cover_url and fallback_meta:
                    cover_url = static(fallback_meta["cover"])

                album_payload.append(
                    {
                        "id": album.pk,
                        "title": album.title,
                        "subtitle": album.subtitle,
                        "description": album.description,
                        "tape_tone": album.tape_tone,
                        "cover_url": cover_url,
                        "photos": items,
                        "count": len(items),
                    }
                )

    experiencias = [
        {**e, "wa_message": getattr(site, MENSAJE_DE_EXPERIENCIA[e["slug"]])}
        if e["slug"] in MENSAJE_DE_EXPERIENCIA
        else e
        for e in EXPERIENCES
    ]

    experiencias = [{**e, "image_url": _foto_experiencia(site, e)} for e in experiencias]

    try:
        encuentros = list(
            Encuentro.objects.filter(
                publicado=True, taller__isnull=True, fecha_hora__gt=timezone.now()
            ).order_by("fecha_hora")
        )
        for taller in workshops:
            if isinstance(taller, Workshop):
                previo = taller.encuentros.filter(eliminado__isnull=True).order_by("-pk").first()
                vigente = previo and previo.publicado and not previo.ya_paso and previo.fecha_hora
                taller.inscripcion = previo if vigente else None
                primera = next(iter(taller.dates.all()), None)
                taller.consulta = taller.wa_consulta.strip() or (
                    primera.built_whatsapp_message
                    if primera
                    else f"Hola Natali! Quiero consultar por '{taller.title}'."
                )
    except DatabaseError:
        encuentros = []

    con_fecha = [t.inscripcion for t in workshops if getattr(t, "inscripcion", None)] + encuentros
    abiertos = [e for e in con_fecha if e.estado_publico in ("abierto", "ultimos", "agotado")]
    context = {
        "proxima": min(abiertos, key=lambda e: e.fecha_hora, default=None),
        "encuentros": encuentros,
        "site": site,
        "workshops": workshops,
        "experiences": [e for e in experiencias if e["slug"] != "club-journal"],
        "club": next(e for e in experiencias if e["slug"] == "club-journal"),
        "full_experience_items": FULL_EXPERIENCE_ITEMS,
        "booking_steps": BOOKING_STEPS,
        "albums": _galeria_general(album_payload),
        "testimonials": testimonials,
        "general_wa_msg": site.wa_general,
    }
    return render(request, "landing/index.html", context)


def formulario_vencido(request, reason=""):
    if request.path.startswith("/panel/"):
        return redirect(reverse("landing:panel_login") + "?expirada=1")
    return redirect(request.path)


@require_http_methods(["GET", "POST"])
def panel_login_view(request):
    try:
        site = SiteConfiguration.get_solo()
    except DatabaseError:
        site = SiteConfiguration()

    if request.user.is_authenticated and request.user.is_staff:
        return redirect("landing:panel_dashboard")

    datos = request.POST.copy() if request.method == "POST" else None
    bloqueado = datos is not None and limites.acceso_bloqueado(request, datos.get("username", ""))
    form = AuthenticationForm(request, data=None if bloqueado else datos)
    if datos is not None and not bloqueado:
        clave = datos.get("password", "")
        # El teclado del celular suele colar un espacio al final: se prueba sin él.
        if clave != clave.strip() and not form.is_valid():
            datos["password"] = clave.strip()
            form = AuthenticationForm(request, data=datos)
        if form.is_valid():
            user = form.get_user()
            if user.is_staff:
                limites.olvidar_fallos(request, user.username)
                login(request, user)
                return redirect("landing:panel_dashboard")
            form.add_error(None, "Tu cuenta no tiene permisos para administrar la agenda.")
        else:
            limites.anotar_fallo(request, datos.get("username", ""))

    return render(
        request,
        "panel/login.html",
        {"form": form, "site": site, "bloqueado": bloqueado},
    )


@require_http_methods(["POST"])
def panel_logout_view(request):
    logout(request)
    return redirect("landing:home")


def _resumen_inscripciones() -> dict:
    # Import local: views_inscripciones ya importa este módulo.
    from .views_inscripciones import pagos_por_confirmar, proximo_encuentro

    from .avisos import clave_publica

    return {
        "por_pagar": pagos_por_confirmar(),
        "proximo": proximo_encuentro(),
        "clave_avisos": clave_publica(),
    }


@_staff_required
def panel_dashboard_view(request):
    site = SiteConfiguration.get_solo()
    workshops = Workshop.objects.prefetch_related("dates").order_by("order", "-updated_at")
    return render(
        request,
        "panel/dashboard.html",
        {
            "site": site,
            "workshops": workshops,
            "active_tab": "agenda",
            **_resumen_inscripciones(),
        },
    )


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_workshop_edit_view(request, pk=None):
    site = SiteConfiguration.get_solo()
    workshop = get_object_or_404(Workshop, pk=pk) if pk else Workshop()
    is_new = pk is None

    form = WorkshopForm(request.POST or None, request.FILES or None, instance=workshop)
    inscripcion = InscripcionTallerForm(request.POST or None, request.FILES or None, taller=workshop)
    formset = WorkshopDateFormSet(
        request.POST or None,
        instance=workshop,
        prefix="dates",
    )

    if request.method == "POST":
        if all([form.is_valid(), formset.is_valid(), inscripcion.is_valid()]):
            saved = form.save()
            formset.instance = saved
            formset.save()
            sincronizar_encuentro(saved, inscripcion.cleaned_data, cambiado=inscripcion.has_changed())
            messages.success(
                request,
                "Taller guardado y actualizado en la agenda."
                if not is_new
                else "Nuevo taller creado correctamente.",
            )
            return redirect("landing:panel_dashboard")
        messages.error(request, "Revisa los campos marcados antes de guardar.")

    return render(
        request,
        "panel/workshop_form.html",
        {
            "site": site,
            "form": form,
            "formset": formset,
            "inscripcion": inscripcion,
            "workshop": workshop,
            "is_new": is_new,
            "active_tab": "agenda",
        },
    )


@_staff_required
@require_http_methods(["POST"])
def panel_workshop_duplicate_view(request, pk):
    copia = duplicar_taller(get_object_or_404(Workshop, pk=pk))
    messages.success(
        request,
        "Copia creada en borrador. Cambia lo que varíe, pon la fecha y el estado, y guarda.",
    )
    return redirect("landing:panel_workshop_edit", pk=copia.pk)


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_workshop_delete_view(request, pk):
    workshop = get_object_or_404(Workshop, pk=pk)
    if request.method == "POST":
        title = workshop.title
        workshop.encuentros.filter(fecha_hora__isnull=True, inscripciones__isnull=True).delete()
        workshop.encuentros.update(publicado=False)
        workshop.delete()
        messages.success(request, f"Se eliminó '{title}' de la agenda.")
        return redirect("landing:panel_dashboard")
    return render(
        request,
        "panel/workshop_confirm_delete.html",
        {
            "site": SiteConfiguration.get_solo(),
            "workshop": workshop,
            "active_tab": "agenda",
        },
    )


@_staff_required
def panel_album_list_view(request):
    site = SiteConfiguration.get_solo()
    seccion = SeccionGaleriaForm(request.POST or None, instance=site)
    if request.method == "POST" and seccion.is_valid():
        seccion.save()
        messages.success(request, "Texto de la galería actualizado.")
        return redirect("landing:panel_album_list")
    albums = PastWorkshopAlbum.objects.prefetch_related("photos").order_by(
        "order", "-updated_at"
    )
    return render(
        request,
        "panel/album_list.html",
        {
            "site": site,
            "seccion": seccion,
            "albums": albums,
            "active_tab": "galeria",
        },
    )


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_album_edit_view(request, pk=None):
    album = get_object_or_404(PastWorkshopAlbum, pk=pk) if pk else PastWorkshopAlbum()
    is_new = pk is None

    form = PastWorkshopAlbumForm(
        request.POST or None,
        request.FILES or None,
        instance=album,
    )
    formset = PastWorkshopPhotoFormSet(
        request.POST or None,
        request.FILES or None,
        instance=album,
        prefix="photos",
    )

    if request.method == "POST":
        nuevas = request.FILES.getlist("nuevas")
        errores = []
        for archivo in nuevas:
            try:
                forms.ImageField().clean(archivo)
                _validate_image_upload(archivo)
            except ValidationError as error:
                errores.append(f"{archivo.name}: {error.messages[0]}")
        for error in errores:
            messages.error(request, error)
        if form.is_valid() and formset.is_valid() and not errores:
            saved = form.save()
            formset.instance = saved
            formset.save()
            orden = max((foto.order for foto in saved.photos.all()), default=0)
            for archivo in nuevas:
                orden += 1
                archivo.seek(0)
                PastWorkshopPhoto.objects.create(album=saved, image=archivo, order=orden)
            messages.success(request, "Galería guardada correctamente.")
            return redirect("landing:panel_album_list")
        messages.error(request, "Revisa los campos o imágenes seleccionadas.")

    return render(
        request,
        "panel/album_form.html",
        {
            "site": SiteConfiguration.get_solo(),
            "form": form,
            "formset": formset,
            "album": album,
            "is_new": is_new,
            "active_tab": "galeria",
        },
    )


@_staff_required
def panel_testimonial_list_view(request):
    site = SiteConfiguration.get_solo()
    seccion = SeccionTestimoniosForm(request.POST or None, instance=site)
    if request.method == "POST" and seccion.is_valid():
        seccion.save()
        messages.success(request, "Título y bajada actualizados.")
        return redirect("landing:panel_testimonial_list")
    testimonials = Testimonial.objects.order_by("order", "-created_at")
    return render(
        request,
        "panel/testimonial_list.html",
        {
            "site": site,
            "seccion": seccion,
            "testimonials": testimonials,
            "active_tab": "testimonios",
        },
    )


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_testimonial_edit_view(request, pk=None):
    testimonial = get_object_or_404(Testimonial, pk=pk) if pk else Testimonial()
    is_new = pk is None
    form = TestimonialForm(request.POST or None, instance=testimonial)

    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Testimonio guardado correctamente.")
        return redirect("landing:panel_testimonial_list")

    return render(
        request,
        "panel/testimonial_form.html",
        {
            "site": SiteConfiguration.get_solo(),
            "form": form,
            "testimonial": testimonial,
            "is_new": is_new,
            "active_tab": "testimonios",
        },
    )


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_brand_view(request):
    site = SiteConfiguration.get_solo()
    form = SiteBrandImagesForm(
        request.POST or None,
        request.FILES or None,
        instance=site,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Datos e imágenes de marca actualizados.")
        return redirect("landing:panel_brand")

    return render(
        request,
        "panel/brand_form.html",
        {
            "site": site,
            "form": form,
            "active_tab": "marca",
        },
    )


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_about_view(request):
    site = SiteConfiguration.get_solo()
    form = AboutForm(request.POST or None, request.FILES or None, instance=site)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Sección \"Sobre mí\" actualizada.")
        return redirect("landing:panel_about")
    return render(
        request,
        "panel/about_form.html",
        {"site": site, "form": form, "active_tab": "sobre"},
    )


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_users_view(request):
    clave = PasswordChangeForm(request.user, request.POST or None)
    if request.method == "POST" and clave.is_valid():
        clave.save()
        update_session_auth_hash(request, clave.user)
        messages.success(request, "Tu contraseña se cambió correctamente.")
        return redirect("landing:panel_users")
    usuarios = get_user_model().objects.filter(is_staff=True).order_by("username")
    return render(
        request,
        "panel/user_list.html",
        {
            "site": SiteConfiguration.get_solo(),
            "clave": clave,
            "usuarios": usuarios if request.user.is_superuser else [],
            "active_tab": "usuarios",
        },
    )


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_user_edit_view(request, pk=None):
    if not request.user.is_superuser:
        messages.error(request, "No tienes permiso para administrar usuarios.")
        return redirect("landing:panel_users")

    usuarios = get_user_model().objects.filter(is_staff=True)
    usuario = get_object_or_404(usuarios, pk=pk) if pk else None
    if usuario and usuario.pk == request.user.pk:
        return redirect("landing:panel_users")

    datos = request.POST or None
    clave = None
    if usuario is None:
        form = NuevoUsuarioForm(datos)
    elif request.method == "POST" and "cambiar_clave" in request.POST:
        form = EditarUsuarioForm(instance=usuario)
        clave = SetPasswordForm(usuario, datos)
    else:
        form = EditarUsuarioForm(datos, instance=usuario)

    enviado = clave or form
    if request.method == "POST" and enviado.is_valid():
        enviado.save()
        messages.success(request, "Usuario guardado correctamente.")
        return redirect("landing:panel_users")

    return render(
        request,
        "panel/user_form.html",
        {
            "site": SiteConfiguration.get_solo(),
            "form": form,
            "clave": clave or (SetPasswordForm(usuario) if usuario else None),
            "usuario": usuario,
            "active_tab": "usuarios",
        },
    )


@_staff_required
@require_http_methods(["GET", "POST"])
def panel_messages_view(request):
    site = SiteConfiguration.get_solo()
    form = MensajesForm(request.POST or None, instance=site)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Mensajes actualizados.")
        return redirect("landing:panel_messages")
    return render(
        request,
        "panel/messages_form.html",
        {"site": site, "form": form, "active_tab": "mensajes"},
    )
