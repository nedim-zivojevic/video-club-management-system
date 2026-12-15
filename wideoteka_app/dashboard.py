from datetime import date

from django.db.models import Count, DateField, DateTimeField, DurationField, ExpressionWrapper, F, Q
from django.db.models.functions import Cast, TruncMonth
from django.utils import timezone

from .models import Customer, Genre, Movie, Rental


METRICS = (
    ("total_customers", "Total Customers", "users"),
    ("total_movies", "Total Movies", "film"),
    ("total_rentals", "Total Rentals", "ticket"),
    ("active_rentals", "Active Rentals", "clock-o"),
    ("returned_movies", "Returned Movies", "check-circle-o"),
    ("overdue_rentals", "Overdue Rentals", "exclamation-circle"),
    ("available_movies", "Available Movies", "play-circle-o"),
    ("total_genres", "Total Genres", "tags"),
)


def rental_rows(queryset):
    return list(queryset.values(
        "id", "customer__name", "movie__title", "rental_date", "due_on", "is_returned",
    ))


def dashboard_data(*, include_rental_details=True):
    today = timezone.localdate()
    # SQLite stores Django duration values as microseconds.
    duration = ExpressionWrapper(F("rental_days") * 86_400_000_000, output_field=DurationField())
    due_on = Cast(
        ExpressionWrapper(F("rental_date") + duration, output_field=DateTimeField()), DateField(),
    )
    rentals = Rental.objects.annotate(due_on=due_on)
    overdue = Q(is_returned=False, due_on__lt=today)
    stats = rentals.aggregate(
        total_rentals=Count("pk"),
        active_rentals=Count("pk", filter=Q(is_returned=False)),
        returned_movies=Count("pk", filter=Q(is_returned=True)),
        overdue_rentals=Count("pk", filter=overdue),
    )
    stats.update(
        total_customers=Customer.objects.count(),
        total_movies=Movie.objects.count(),
        available_movies=Movie.objects.filter(stock__gt=0).count(),
        total_genres=Genre.objects.count(),
    )

    current_month = today.year * 12 + today.month - 1
    months = [date(index // 12, index % 12 + 1, 1) for index in range(current_month - 11, current_month + 1)]
    following_month = date((current_month + 1) // 12, (current_month + 1) % 12 + 1, 1)
    monthly_totals = dict(
        Rental.objects.filter(rental_date__gte=months[0], rental_date__lt=following_month)
        .annotate(month=TruncMonth("rental_date")).values("month")
        .annotate(total=Count("pk")).values_list("month", "total")
    )
    top_movies = list(
        Rental.objects.values("movie_id", "movie__title").annotate(total=Count("pk"))
        .order_by("-total", "movie__title", "movie_id")[:8]
    )
    genres = list(Genre.objects.annotate(total=Count("movie")).order_by("-total", "name", "pk"))
    charts = {
        "overview": {
            "labels": ["Active · on time", "Returned", "Overdue"],
            "values": [
                stats["active_rentals"] - stats["overdue_rentals"],
                stats["returned_movies"],
                stats["overdue_rentals"],
            ],
        },
        "monthly": {
            "labels": [month.strftime("%b %Y") for month in months],
            "values": [monthly_totals.get(month, 0) for month in months],
        },
        "top_movies": {
            "labels": [item["movie__title"] for item in top_movies],
            "values": [item["total"] for item in top_movies],
        },
        "genres": {
            "labels": [genre.name for genre in genres],
            "values": [genre.total for genre in genres],
        },
    }
    return {
        "stats": stats,
        "charts": charts,
        "recent": rental_rows(rentals.order_by("-rental_date", "-pk")[:5]) if include_rental_details else [],
        "overdue": rental_rows(rentals.filter(overdue).order_by("due_on", "pk")) if include_rental_details else [],
    }
