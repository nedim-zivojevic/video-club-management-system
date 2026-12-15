from django.db import models

class Genre(models.Model):
    name = models.CharField(max_length=100)
    def __str__(self):
        return f"{self.name}"
    class Meta:
        ordering = ("name",)

class Director(models.Model):
    name = models.CharField(max_length=100)
    def __str__(self):
        return f"{self.name}"
    class Meta:
        ordering = ("name",)

class Actor(models.Model):
    name = models.CharField(max_length=100)
    def __str__(self):
        return f"{self.name}"
    class Meta:
        ordering = ("name",)

class Movie(models.Model):
    title = models.CharField(max_length=150)
    release_year = models.SmallIntegerField()
    price = models.DecimalField(max_digits=6, decimal_places=2)
    stock = models.IntegerField()
    genres = models.ManyToManyField('Genre')
    directors = models.ManyToManyField('Director')
    actors = models.ManyToManyField('Actor')
    def __str__(self):
        return f"{self.title}"
    class Meta:
        ordering = ("title",)

class Customer(models.Model):
    code = models.CharField(max_length=20)
    name = models.CharField(max_length=100)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.CharField(max_length=100)
    city = models.CharField(max_length=100)
    def __str__(self):
        return f"{self.name}"
    class Meta:
        ordering = ("name",)
        permissions = [("can_access_dashboard", "Can access dashboard")]

class Rental(models.Model):
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE)
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    rental_date = models.DateField()
    return_date = models.DateField(null=True, blank=True)
    rental_days = models.SmallIntegerField()
    is_returned = models.BooleanField()
