from django.apps import AppConfig


class WideotekaAppConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'wideoteka_app'
    verbose_name = "Video Club Management System"

    def ready(self):
        from . import rental_stock  # noqa: F401
