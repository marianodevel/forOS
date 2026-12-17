"""Repara los enlaces de detalle público guardados con la ruta duplicada."""

from django.db import migrations

# El parser público armaba la ruta relativa con un ``../expediente/`` de más y
# el ``urljoin`` contra la URL de búsqueda producía tres segmentos
# ``/expediente/``. La intranet responde 404 a esa ruta.
RUTA_DUPLICADA = (
    "/siped/expediente/expediente/expediente/buscar/DetalleExpediente.php"
)
RUTA_CORRECTA = "/siped/expediente/buscar/DetalleExpediente.php"
RUTA_DUPLICADA_CORTA = (
    "/siped/expediente/expediente/buscar/DetalleExpediente.php"
)


def _reemplazar(expediente, reemplazos) -> bool:
    original = expediente.link_detalle or ""
    actualizado = original
    for viejo, nuevo in reemplazos:
        actualizado = actualizado.replace(viejo, nuevo)
    if actualizado == original:
        return False
    expediente.link_detalle = actualizado
    return True


def reparar_links(apps, schema_editor):
    """Reescribe los enlaces mal formados de los expedientes públicos."""
    Expediente = apps.get_model("siped", "Expediente")
    reemplazos = (
        (RUTA_DUPLICADA, RUTA_CORRECTA),
        (RUTA_DUPLICADA_CORTA, RUTA_CORRECTA),
    )
    for expediente in Expediente.objects.filter(
        link_detalle__contains="DetalleExpediente.php",
    ).only("id", "link_detalle"):
        if _reemplazar(expediente, reemplazos):
            expediente.save(update_fields=["link_detalle"])


def reintroducir_links_duplicados(apps, schema_editor):
    """Revierte la reparación para las búsquedas avanzadas."""
    Expediente = apps.get_model("siped", "Expediente")
    reemplazos = ((RUTA_CORRECTA, RUTA_DUPLICADA),)
    for expediente in Expediente.objects.filter(
        origen="BUSQUEDA_AVANZADA",
        link_detalle__contains="DetalleExpediente.php",
    ).only("id", "link_detalle"):
        if _reemplazar(expediente, reemplazos):
            expediente.save(update_fields=["link_detalle"])


class Migration(migrations.Migration):

    dependencies = [
        ("siped", "0009_movimiento_novedad"),
    ]

    operations = [
        migrations.RunPython(reparar_links, reintroducir_links_duplicados),
    ]
