
from django import forms
from .models import Customer, Rental
from bootstrap_datepicker_plus.widgets import DatePickerInput
from django.contrib.auth.forms import SetPasswordForm as DjangoSetPasswordForm
from django.contrib.auth import get_user_model
from .rental_stock import MovieUnavailable, needs_reservation

class CustomerForm(forms.ModelForm):
    
    class Meta:
        model = Customer
        fields = ['code', 'name', 'date_of_birth', 'address', 'city']
        labels = {
            'code': ('Code'),
            'date_of_birth': ('Date of birth'),
        }

        widgets = {
            'date_of_birth': DatePickerInput(),
        }
        

class RentalStockForm(forms.ModelForm):
    def __init__(self, *args, check_stock=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.check_stock = check_stock

    def clean(self):
        cleaned = super().clean()
        movie = cleaned.get("movie")
        if not self.check_stock or movie is None:
            return cleaned

        previous = Rental.objects.filter(pk=self.instance.pk).first() if self.instance.pk else None
        if needs_reservation(previous, movie.pk, cleaned.get("is_returned")) and movie.stock <= 0:
            raise MovieUnavailable()
        return cleaned


class RentalForm(RentalStockForm):
    class Meta:
       model = Rental
       fields = ['movie', 'rental_date', 'rental_days', 'return_date', 'is_returned']
       labels = {
           'movie': ('Movie title'),
           'rental_date': ('Rental date'),
           'rental_days': ('Rental days'),
           'return_date': ('Return date'),
       }
       widgets = {
           'rental_date': DatePickerInput(),
           'return_date': DatePickerInput(),
       }
    

class SetPasswordForm(DjangoSetPasswordForm):
    class Meta:
        model = get_user_model()
        fields = ['new_password1', 'new_password2']
