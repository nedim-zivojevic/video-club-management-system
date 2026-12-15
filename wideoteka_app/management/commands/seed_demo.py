"""Create fictional catalog and rental records in an empty demo database."""

from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from wideoteka_app.models import Actor, Customer, Director, Genre, Movie, Rental
from wideoteka_app.rental_stock import save_rental


class Command(BaseCommand):
    help = "Populate an empty catalog with fictional demo records. No users are created."

    @transaction.atomic
    def handle(self, *args, **options):
        models = (Actor, Customer, Director, Genre, Movie, Rental)
        if any(model.objects.exists() for model in models):
            raise CommandError("Use an empty demo database. Existing catalog data was left unchanged.")

        genres = {name: Genre.objects.create(name=name) for name in ("Adventure", "Drama", "Mystery", "Science Fiction")}
        director = Director.objects.create(name="Riley Morgan")
        actor = Actor.objects.create(name="Jordan Quinn")
        customers = [
            Customer.objects.create(code=f"DEMO-{index:03d}", name=name, address=f"{index} Example Lane", city=city)
            for index, (name, city) in enumerate((
                ("Avery Brooks", "Cedar Bay"), ("Blair Carter", "Maple Hill"),
                ("Cameron Diazson", "Cedar Bay"), ("Drew Ellis", "Pine Harbor"),
                ("Harper Finch", "Pine Harbor"), ("Jamie Gray", "Maple Hill"),
            ), 1)
        ]
        movies = []
        for title, year, category in (
            ("Beyond the Signal", 2024, "Science Fiction"),
            ("The Cedar Map", 2022, "Adventure"),
            ("Echoes of Winter", 2021, "Drama"),
            ("Midnight at Hollow Pier", 2023, "Mystery"),
            ("Orbits of Glass", 2025, "Science Fiction"),
            ("The Last Orchard", 2020, "Drama"),
        ):
            movie = Movie.objects.create(title=title, release_year=year, price="3.50", stock=4)
            movie.genres.add(genres[category])
            movie.directors.add(director)
            movie.actors.add(actor)
            movies.append(movie)

        today = timezone.localdate()
        for customer, movie, days_ago, duration, returned in (
            (0, 0, 1, 4, False), (0, 1, 9, 3, False), (0, 2, 20, 5, True),
            (1, 0, 5, 3, True), (2, 3, 12, 4, False), (3, 4, 37, 5, True),
            (4, 0, 62, 4, True), (4, 5, 8, 3, True), (5, 1, 95, 4, True),
            (5, 2, 3, 7, False),
        ):
            issued = today - timedelta(days=days_ago)
            save_rental(Rental(
                customer=customers[customer], movie=movies[movie],
                rental_date=issued, rental_days=duration, is_returned=returned,
                return_date=issued + timedelta(days=duration) if returned else None,
            ))

        self.stdout.write(self.style.SUCCESS("Created 6 customers, 6 movies, and 10 demo rentals."))
