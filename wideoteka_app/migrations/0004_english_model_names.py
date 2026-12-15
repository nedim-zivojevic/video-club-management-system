from django.db import migrations


MODEL_NAMES = (
    ("Zanr", "Genre"),
    ("Glumac", "Actor"),
    ("Reziser", "Director"),
    ("Film", "Movie"),
    ("Korisnik", "Customer"),
    ("Promet", "Rental"),
)

FIELD_NAMES = {
    "genre": {"naziv": "name"},
    "actor": {"naziv": "name"},
    "director": {"ime": "name"},
    "movie": {
        "naziv": "title", "godina": "release_year", "cijena": "price",
        "stanje": "stock", "zanr": "genres", "reziser": "directors", "glumac": "actors",
    },
    "customer": {
        "sifra": "code", "ime": "name", "datum_rodj": "date_of_birth",
        "adresa": "address", "mjesto": "city",
    },
    "rental": {
        "film": "movie", "korisnik": "customer", "dat_izd": "rental_date",
        "dat_vra": "return_date", "br_dana": "rental_days", "vracen": "is_returned",
    },
}


def rename_permissions(apps, schema_editor, *, reverse=False):
    permission = apps.get_model("auth", "Permission")
    permissions = permission.objects.using(schema_editor.connection.alias)
    for old_class, new_class in MODEL_NAMES:
        source, target = (new_class, old_class) if reverse else (old_class, new_class)
        for action in ("add", "change", "delete", "view"):
            permissions.filter(
                content_type__app_label="wideoteka_app",
                content_type__model=new_class.lower(),
                codename=f"{action}_{source.lower()}",
            ).update(
                codename=f"{action}_{target.lower()}",
                name=f"Can {action} {target.lower()}",
            )


def forwards(apps, schema_editor):
    rename_permissions(apps, schema_editor)


def backwards(apps, schema_editor):
    rename_permissions(apps, schema_editor, reverse=True)


class RenameRelatedModel(migrations.RenameModel):
    def database_backwards(self, app_label, schema_editor, from_state, to_state):
        # Rebuild historical registries so reverse relation metadata uses the
        # model names at this operation, even after later renames in this migration.
        states = [state.clone() for state in (from_state, to_state)]
        for state in states:
            state.__dict__.pop("apps", None)
        migrations.RenameModel(self.new_name, self.old_name).database_forwards(
            app_label, schema_editor, *states,
        )


class Migration(migrations.Migration):
    dependencies = [
        ("wideoteka_app", "0003_alter_korisnik_datum_rodj_alter_promet_dat_vra"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [
        *[RenameRelatedModel(old, new) for old, new in MODEL_NAMES],
        *[
            migrations.RenameField(model, old, new)
            for model, fields in FIELD_NAMES.items()
            for old, new in fields.items()
        ],
        *[
            migrations.AlterModelOptions(model, {"ordering": (field,)})
            for model, field in (
                ("genre", "name"), ("actor", "name"), ("director", "name"),
                ("movie", "title"), ("customer", "name"),
            )
        ],
        migrations.RunPython(forwards, backwards),
    ]
