# De Taza en Taza · Landing Page + Agenda Autogestionable

Landing page editorial mobile-first desarrollada en **Django 6** y preparada para desplegarse en **Vercel** con **Neon Postgres** (base de datos serverless) y **Cloudinary** (almacenamiento persistente de fotografías).

## Qué incluye

- **Landing one-page** fiel al brief oficial y a la estructura móvil propuesta:
  - Paleta oficial: crema `#F5EFE7`, beige `#E8D9C9`, coral suave `#EBA18F`, dorado suave `#C5A77B` y café cálido `#806B5E`.
  - Secciones: Inicio/Hero (polaroids con washi tape), Propuestas, **Agenda de próximos talleres** (actual y próximo), Club Journal de Tecitos (con detalle expandible aprobado), Experiencias privadas y catálogo (*sin* la categoría eliminada), Servicio integral / Full Experience, ¿Cómo reservo?, Galería de álbumes polaroid con lightbox accesible, Testimonios ("Ustedes"), Sobre mí (Natali), Contacto con enlaces WhatsApp prellenados dinámicamente, Pie de página y botón flotante de WhatsApp.
  - **Sin precios fijos por defecto** (el campo de valor y el de cupos son opcionales desde el panel).
  - **Sin fechas confirmadas inventadas** ni **testimonios falsos**.
  - Separación estricta: cero bloques `<style>` ni `<script>` ejecutables embebidos en plantillas HTML.
- **Panel móvil autogestionable (`/panel/`)**:
  - Editar el **taller actual** y el **próximo taller**, cambiar la **foto de portada** desde el celular, agregar/editar fechas, estados (*Disponible*, *Completo*, *Lista de espera*, *Por confirmar*), cupos opcionales y valor opcional.
  - Administrar álbumes y fotografías de **Galería (`/panel/galeria/`)**.
  - Administrar **Testimonios (`/panel/testimonios/`)** con interruptor *Publicado*.
  - Reemplazar **logo oficial, foto del hero, foto de Natali y datos de contacto (`/panel/marca/`)**.
  - También disponible el **Django Admin completo (`/admin/`)**.

## 1. Ejecutar en local (Windows PowerShell)

```powershell
# Activar entorno virtual ya creado (o crear uno nuevo con python -m venv .venv)
.\.venv\Scripts\Activate.ps1

# Instalar dependencias (si es entorno nuevo)
pip install -r requirements.txt

# Aplicar migraciones y cargar datos iniciales
python manage.py migrate
python manage.py seed_initial_data

# Crear cuenta administradora para entrar a /panel/ y /admin/
python manage.py createsuperuser

# Iniciar servidor de desarrollo
python manage.py runserver
```

- Landing pública: `http://127.0.0.1:8000/`
- Panel móvil de gestión: `http://127.0.0.1:8000/panel/`
- Django Admin completo: `http://127.0.0.1:8000/admin/`

Para correr pruebas automatizadas:

```powershell
python manage.py test landing
```

## 2. Cómo actualizar las fotos reales de la marca

Todas las imágenes base actuales provienen de las fotografías reales y el logotipo entregados en `img/pictures/` (optimizados en `static/img/real/`):

- **Desde `/panel/marca/`** (sin tocar código): sube o reemplaza el **logo oficial**, la **foto principal del hero** y el **retrato de Natali**.
- **Desde `/panel/`**: abre cada taller y sube la **foto del taller** actual o próximo (JPG/PNG/WebP, máx. 5 MB).
- **Desde `/panel/galeria/`**: agrega álbumes y sube nuevas fotos reales (*Edición Florecer*, *Encuentro de Octubre*, *Edición Noviembre*, *Tardes de Club*).
- **Alternativa por archivos estáticos**: también puedes reemplazar directamente los archivos en `static/img/real/` (`logo.webp`, `hero-tea.jpg`, `hero-journal.jpg`, `hero-group.jpg`, `agenda-current.jpg`, `agenda-next.jpg`, `founder-natali.jpg`, etc.) y `static/img/favicon.png`.

## 3. Desplegar en Vercel (Neon Postgres + Cloudinary)

> **Nota importante sobre el plan Hobby de Vercel:** El plan gratuito *Hobby* está orientado por sus términos de servicio a uso **personal / no comercial**. Para un negocio en crecimiento conviene informarlo a la clienta y evaluar Vercel Pro (u otro hosting Python) cuando corresponda.

### Paso A: Subir el proyecto a GitHub
Asegúrate de que `.env`, `.venv/`, `db.sqlite3`, `media/` y `staticfiles_build/` estén ignorados (ya incluidos en `.gitignore`).

### Paso B: Crear almacenamiento de imágenes en Cloudinary (gratis)
1. Crea una cuenta gratuita en [Cloudinary](https://cloudinary.com/).
2. Copia tu `CLOUDINARY_URL` (formato `cloudinary://API_KEY:API_SECRET@CLOUD_NAME`).

*(Sin `CLOUDINARY_URL`, las fotos que suba Natali en Vercel **no persistirán**, porque el sistema de archivos serverless es efímero.)*

### Paso C: Importar en Vercel y conectar Neon Postgres
1. Importa el repositorio en Vercel.
2. En la pestaña **Storage / Marketplace** del proyecto, conecta **Neon** (serverless Postgres). Vercel inyectará automáticamente `DATABASE_URL`.
3. En **Settings → Environment Variables**, agrega:
   - `DJANGO_DEBUG`: `False`
   - `SECRET_KEY`: una clave aleatoria larga (mínimo 50 caracteres).
   - `CLOUDINARY_URL`: tu cadena de Cloudinary.
   - `ALLOWED_HOSTS`: tu dominio final (ej. `detazaentaza.vercel.app,tudominio.cl`).
   - `CSRF_TRUSTED_ORIGINS`: `https://*.vercel.app` (y `https://tudominio.cl` si usas dominio propio).
4. Despliega el proyecto. Vercel detecta automáticamente Django (`framework: "django"` en `vercel.json`), instala `requirements.txt` con `uv` y ejecuta `python manage.py collectstatic` sirviendo los archivos de `staticfiles/` vía CDN.

### Paso D: Inicializar la base de datos de producción (una sola vez)
Ejecuta desde tu computador apuntando al `DATABASE_URL` de Neon:

```powershell
$env:DATABASE_URL="postgresql://usuario:clave@ep-xxx.aws.neon.tech/neondb?sslmode=require"
python manage.py migrate
python manage.py seed_initial_data
python manage.py createsuperuser
Remove-Item Env:DATABASE_URL
```

*(Opcional: si configuras `RUN_MIGRATIONS_ON_BUILD=1` en Vercel, las migraciones se aplican en cada deploy.)*

## Estructura del proyecto

- `config/`: configuración Django (`settings.py`, `urls.py`, `wsgi.py` compatible con Vercel).
- `landing/`: modelos (`SiteConfiguration`, `Workshop`, `WorkshopDate`, `PastWorkshopAlbum`, `PastWorkshopPhoto`, `Testimonial`), formularios validados, vistas de landing y panel, comando `seed_initial_data` y pruebas.
- `templates/`: plantillas HTML limpias (`landing/` y `panel/`).
- `static/`: estilos (`css/styles.css`, `css/panel.css`), JavaScript externo (`js/main.js`, `js/panel.js`) e ilustraciones editoriales (`img/`).
- `vercel.json`: preset nativo `"framework": "django"` para despliegue zero-config en Vercel.
