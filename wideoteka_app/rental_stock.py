from django.core.exceptions import ValidationError
from django.db import router, transaction
from django.db.models import F
from django.db.models.signals import pre_delete
from django.dispatch import receiver

from .models import Movie, Rental


class MovieUnavailable(ValidationError):
    def __init__(self):
        super().__init__("This movie is unavailable for rental.")


def needs_reservation(previous, movie_id, is_returned):
    return not is_returned and (
        previous is None or previous.is_returned or previous.movie_id != movie_id
    )


def save_rental(rental):
    using = router.db_for_write(Rental, instance=rental)
    movies = Movie.objects.using(using)
    with transaction.atomic(using=using):
        previous = None
        if rental.pk is not None:
            previous = Rental.objects.using(using).select_for_update().get(pk=rental.pk)

        if needs_reservation(previous, rental.movie_id, rental.is_returned):
            reserved = movies.filter(pk=rental.movie_id, stock__gt=0).update(stock=F("stock") - 1)
            if not reserved:
                raise MovieUnavailable()

        if previous and not previous.is_returned and (rental.is_returned or previous.movie_id != rental.movie_id):
            movies.filter(pk=previous.movie_id).update(stock=F("stock") + 1)

        rental.save(using=using)


@receiver(pre_delete, sender=Rental)
def release_deleted_rental(sender, instance, using, **kwargs):
    # Django's deletion transaction also covers bulk and cascading deletes.
    movie_id = (
        sender.objects.using(using).select_for_update()
        .filter(pk=instance.pk, is_returned=False)
        .values_list("movie_id", flat=True).first()
    )
    if movie_id is not None:
        Movie.objects.using(using).filter(pk=movie_id).update(stock=F("stock") + 1)
