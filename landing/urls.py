"""Rutas de la landing y del panel autogestionable movil."""
from django.urls import path

from . import views_app as app
from . import views
from . import views_inscripciones as ins
from . import views_estadisticas as est

app_name = "landing"

urlpatterns = [
    path("", views.landing_view, name="home"),
    path("panel/ingresar/", views.panel_login_view, name="panel_login"),
    path("panel/salir/", views.panel_logout_view, name="panel_logout"),
    path("panel/", views.panel_dashboard_view, name="panel_dashboard"),
    path("panel/talleres/nuevo/", views.panel_workshop_edit_view, name="panel_workshop_new"),
    path(
        "panel/talleres/<int:pk>/",
        views.panel_workshop_edit_view,
        name="panel_workshop_edit",
    ),
    path(
        "panel/talleres/<int:pk>/eliminar/",
        views.panel_workshop_delete_view,
        name="panel_workshop_delete",
    ),
    path(
        "panel/talleres/<int:pk>/duplicar/",
        views.panel_workshop_duplicate_view,
        name="panel_workshop_duplicate",
    ),
    path("panel/galeria/", views.panel_album_list_view, name="panel_album_list"),
    path("panel/galeria/nuevo/", views.panel_album_edit_view, name="panel_album_new"),
    path(
        "panel/galeria/<int:pk>/",
        views.panel_album_edit_view,
        name="panel_album_edit",
    ),
    path("panel/testimonios/", views.panel_testimonial_list_view, name="panel_testimonial_list"),
    path(
        "panel/testimonios/nuevo/",
        views.panel_testimonial_edit_view,
        name="panel_testimonial_new",
    ),
    path(
        "panel/testimonios/<int:pk>/",
        views.panel_testimonial_edit_view,
        name="panel_testimonial_edit",
    ),
    path("panel/marca/", views.panel_brand_view, name="panel_brand"),
    path("panel/sobre-mi/", views.panel_about_view, name="panel_about"),
    path("panel/mensajes/", views.panel_messages_view, name="panel_messages"),
    path("panel/usuarios/", views.panel_users_view, name="panel_users"),
    path("panel/usuarios/nuevo/", views.panel_user_edit_view, name="panel_user_new"),
    path("panel/usuarios/<int:pk>/", views.panel_user_edit_view, name="panel_user_edit"),
    path("inscripcion/<int:pk>/", ins.inscribirse, name="inscribirse"),
    path("inscripcion/<int:pk>/club/", ins.consulta_club, name="consulta_club"),
    path("inscripcion/taller/<int:pk>/", ins.inscribir_taller, name="inscribir_taller"),
    path("inscripcion/lista/<str:token>/", ins.inscripcion_lista, name="inscripcion_lista"),
    path("cafe/<str:token>/", ins.cafe, name="cafe"),
    path("tareas/pagos/", ins.tarea_pagos, name="tarea_pagos"),
    path("tareas/encuesta-cafe/", ins.tarea_encuesta_cafe, name="tarea_encuesta_cafe"),
    path("panel/inscripciones/", ins.panel_encuentros, name="panel_encuentros"),
    path("panel/inscripciones/club/", ins.panel_club, name="panel_club"),
    path("panel/inscripciones/grupo/<int:pk>/", ins.panel_grupo, name="panel_grupo"),
    path("panel/inscripciones/eliminados/", ins.panel_eliminados, name="panel_eliminados"),
    path("panel/inscripciones/<int:pk>/quitar/", ins.panel_quitar_canceladas, name="panel_quitar_canceladas"),
    path("panel/inscripciones/nuevo/", ins.panel_encuentro_editar, name="panel_encuentro_nuevo"),
    path("panel/inscripciones/<int:pk>/", ins.panel_encuentro, name="panel_encuentro"),
    path("panel/inscripciones/<int:pk>/editar/", ins.panel_encuentro_editar, name="panel_encuentro_editar"),
    path("panel/inscripciones/<int:pk>/duplicar/", ins.panel_encuentro_duplicar, name="panel_encuentro_duplicar"),
    path("panel/inscripciones/<int:pk>/eliminar/", ins.panel_encuentro_eliminar, name="panel_encuentro_eliminar"),
    path("panel/inscripciones/<int:pk>/encuesta/", ins.panel_encuesta, name="panel_encuesta"),
    path("panel/inscripciones/<int:pk>/excel/", ins.panel_excel, name="panel_excel"),
    path("panel/inscripciones/persona/<int:pk>/", ins.panel_persona, name="panel_persona"),
    path("panel/estadisticas/", est.panel_estadisticas, name="panel_estadisticas"),
    path("panel/estadisticas/excel/", est.panel_estadisticas_excel, name="panel_estadisticas_excel"),
    path("panel/clientas/", est.panel_clientas, name="panel_clientas"),
    path("panel/clientas/<int:pk>/", est.panel_clienta, name="panel_clienta"),
    path("panel/kit/<int:pk>/", est.panel_kit, name="panel_kit"),
    path("panel/app.webmanifest", app.manifiesto, name="app_manifiesto"),
    path("panel/sw.js", app.servicio, name="app_servicio"),
    path("panel/avisos/suscribir/", app.suscribir, name="avisos_suscribir"),
    path("panel/avisos/probar/", app.probar, name="avisos_probar"),
]
