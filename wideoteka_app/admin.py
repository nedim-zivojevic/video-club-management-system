
from django.contrib import admin, messages
from django.shortcuts import redirect

from .forms import RentalStockForm
from .rental_stock import MovieUnavailable, save_rental

from wideoteka_app.models import (
    Genre, Director, Actor, Movie, Customer, Rental
)

class GenreAdmin(admin.ModelAdmin):
    pass

class DirectorAdmin(admin.ModelAdmin):
    search_fields = ("name",)

class ActorAdmin(admin.ModelAdmin):
    search_fields = ("name",)

class MovieAdmin(admin.ModelAdmin):
    list_display = ("title", "display_release_year", "price", "stock")
    list_filter = ("release_year",)
    search_fields = ("title",)

    @admin.display(description="Release year", ordering="release_year")
    def display_release_year(self, obj):
        return str(obj.release_year)

class CustomerAdmin(admin.ModelAdmin):
    list_display = ("id", "name")
    search_fields = ("name",)

class RentalAdminForm(RentalStockForm):
    class Meta:
        model = Rental
        fields = "__all__"

class RentalAdmin(admin.ModelAdmin):
    form = RentalAdminForm

    list_display = (
        "customer_name",
        "movie_title",
        "rental_date",
        "is_returned",
    )

    def movie_title(self, obj):
        return obj.movie.title

    movie_title.short_description = "Movie title"

    def customer_name(self, obj):
        return obj.customer.name

    customer_name.short_description = "Customer name"

    def save_model(self, request, obj, form, change):
        save_rental(obj)

    def changeform_view(self, request, object_id=None, form_url="", extra_context=None):
        try:
            return super().changeform_view(request, object_id, form_url, extra_context)
        except MovieUnavailable as error:
            # The last copy may be reserved after form validation.
            self.message_user(request, error.messages[0], level=messages.ERROR)
            return redirect(request.get_full_path())


admin.site.register(Genre, GenreAdmin)
admin.site.register(Director, DirectorAdmin)
admin.site.register(Actor, ActorAdmin)
admin.site.register(Movie, MovieAdmin)
admin.site.register(Customer, CustomerAdmin)
admin.site.register(Rental, RentalAdmin)

admin.site.site_header = "Video Club Management System"
admin.site.site_title = "Video Club Management System"
admin.site.index_title = "Administration"
