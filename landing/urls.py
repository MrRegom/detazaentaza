"""Rutas de la landing y del panel autogestionable movil."""
from django.urls import path

from . import views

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
]
