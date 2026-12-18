from datetime import date, timedelta
from unittest.mock import patch

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.contenttypes.models import ContentType
from django.core.management import CommandError, call_command
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse
from django.utils import timezone

from .models import Actor, Customer, Director, Genre, Movie, Rental
from .rental_stock import MovieUnavailable, save_rental


class VideoClubTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            username="clerk", password="Sample-password-123",
        )
        cls.user.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="wideoteka_app",
            codename__in=("view_customer", "view_rental"),
        ))
        cls.customer = Customer.objects.create(code="C01", name="Ada", address="Main Street", city="Sarajevo")
        cls.movie = Movie.objects.create(title="Sample movie", release_year=2024, price="2.50", stock=1)
        cls.movie.genres.add(Genre.objects.create(name="Drama"))
        cls.movie.actors.add(Actor.objects.create(name="Sample actor"))
        cls.movie.directors.add(Director.objects.create(name="Sample director"))
        cls.rental = Rental.objects.create(
            customer=cls.customer, movie=cls.movie, rental_date=date(2025, 12, 1),
            rental_days=3, is_returned=False,
        )

    def test_sign_in_and_password_change(self):
        response = self.client.get(reverse("login_page"), HTTP_ACCEPT_LANGUAGE="bs")
        self.assertContains(response, "Video Club Management System")
        response = self.client.post(reverse("login_page"), {
            "username": "clerk", "password": "Sample-password-123",
        })
        self.assertRedirects(response, reverse("home"))
        response = self.client.post(reverse("password_change"), {
            "new_password1": "Different-password-456",
            "new_password2": "Different-password-456",
        }, follow=True)
        self.assertContains(response, "Password changed successfully.")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Different-password-456"))

    def test_dashboard_checks_permission_and_renders_for_authorized_user(self):
        self.assertEqual(self.client.get(reverse("dashboard_data")).status_code, 403)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("dashboard_data")).status_code, 403)
        permission = Permission.objects.get(
            codename="can_access_dashboard", content_type=ContentType.objects.get_for_model(Customer),
        )
        self.user.user_permissions.add(permission, Permission.objects.get(codename="add_customer"))
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "wideoteka_app.can_access_dashboard")
        self.assertContains(response, "New customer")
        self.assertNotContains(response, "New movie")
        self.assertNotContains(response, "New rental")
        self.assertEqual(self.client.get(reverse("dashboard_data")).status_code, 200)

    def test_dashboard_permission_is_available_for_manual_assignment(self):
        admin = get_user_model().objects.create_superuser(username="permissions-admin")
        manager = get_user_model().objects.create_user(username="manager")
        self.client.force_login(admin)
        page = self.client.get(reverse("admin:auth_user_change", args=[manager.pk]))
        permission = Permission.objects.get(
            codename="can_access_dashboard", content_type=ContentType.objects.get_for_model(Customer),
        )
        self.assertContains(page, "Can access dashboard")
        self.assertIn(permission, page.context["adminform"].form.fields["user_permissions"].queryset)
        self.assertFalse(manager.has_perm("wideoteka_app.can_access_dashboard"))

    def test_dashboard_admin_statistics_refresh_after_add_edit_and_delete(self):
        admin = get_user_model().objects.create_superuser(username="dashboard-admin")
        self.client.force_login(admin)
        page = self.client.get(reverse("dashboard"))
        for heading in ("Quick Actions", "New customer", "New movie", "New rental", "Rental Overview",
                        "Monthly Rentals", "Most Rented Movies", "Movies by Genre", "Latest 5 Rentals"):
            self.assertContains(page, heading)
        url = reverse("dashboard_data")
        response = self.client.get(url)
        self.assertIn("no-store", response["Cache-Control"])
        before = response.json()["stats"]
        today = timezone.localdate()
        customer = Customer.objects.create(code="C02", name="New customer")
        movie = Movie.objects.create(title="New movie", release_year=2026, price="2.00", stock=2)
        movie.genres.add(Genre.objects.create(name="Comedy"))
        rental = Rental.objects.create(
            customer=customer, movie=movie, rental_date=today - timedelta(days=2),
            rental_days=2, is_returned=False,
        )
        data = self.client.get(url).json()
        for key in ("total_customers", "total_movies", "total_rentals", "active_rentals",
                    "available_movies", "total_genres"):
            self.assertEqual(data["stats"][key], before[key] + 1, key)
        self.assertEqual(data["stats"]["overdue_rentals"], before["overdue_rentals"])
        self.assertIn("New movie", data["charts"]["top_movies"]["labels"])
        self.assertIn("Comedy", data["charts"]["genres"]["labels"])
        self.assertIn(rental.pk, [row["id"] for row in data["recent"]])

        rental.rental_days = 1
        rental.save(update_fields=["rental_days"])
        data = self.client.get(url).json()
        self.assertEqual(data["stats"]["overdue_rentals"], before["overdue_rentals"] + 1)
        self.assertIn(rental.pk, [row["id"] for row in data["overdue"]])
        rental.is_returned = True
        rental.save(update_fields=["is_returned"])
        data = self.client.get(url).json()
        self.assertEqual(data["stats"]["returned_movies"], before["returned_movies"] + 1)
        self.assertEqual(data["stats"]["overdue_rentals"], before["overdue_rentals"])

        customer.delete()
        movie.delete()
        after = self.client.get(url).json()["stats"]
        self.assertEqual(after["total_customers"], before["total_customers"])
        self.assertEqual(after["total_movies"], before["total_movies"])
        self.assertEqual(after["total_rentals"], before["total_rentals"])

    def test_customer_permission_and_english_date_form(self):
        self.client.force_login(self.user)
        url = reverse("create_customer", args=[0])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.user.user_permissions.add(Permission.objects.get(codename="add_customer"))
        self.assertContains(self.client.get(url), "Date of birth")
        response = self.client.post(url, {
            "code": "C02", "name": "Grace", "date_of_birth": "31.12.1990",
            "address": "Main Street", "city": "Sarajevo",
        })
        self.assertContains(response, "Customer saved successfully.")
        self.assertEqual(Customer.objects.get(code="C02").date_of_birth, date(1990, 12, 31))

    def test_record_forms_render_and_invalid_deletes_preserve_records(self):
        admin = get_user_model().objects.create_superuser(username="record-form-admin")
        self.client.force_login(admin)
        for route, pk, heading in (
            ("create_customer", 0, "New customer"),
            ("edit_customer", self.customer.pk, "Edit customer"),
            ("delete_customer", self.customer.pk, "Delete customer"),
            ("create_rental", self.customer.pk, "New rental"),
            ("edit_rental", self.rental.pk, "Edit rental"),
            ("delete_rental", self.rental.pk, "Delete rental"),
        ):
            with self.subTest(route=route):
                url = reverse(route, args=[pk])
                response = self.client.get(url)
                self.assertContains(response, f"<h1>{heading}</h1>")
                self.assertContains(response, "Back to Customers")
                if route.startswith("delete_"):
                    response = self.client.post(url, {})
                    self.assertContains(response, "This field is required.")
        self.assertTrue(Customer.objects.filter(pk=self.customer.pk).exists())
        self.assertTrue(Rental.objects.filter(pk=self.rental.pk).exists())

    def test_search_and_rental_json(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("home"))
        self.assertContains(response, f'data-customer-id="{self.customer.pk}"')
        self.assertContains(response, "Sample movie")
        self.assertContains(self.client.get(reverse("home"), {"search_term": "Ada"}), "Sample movie")
        response = self.client.get(reverse("home"), {"customer_id": self.customer.pk})
        self.assertEqual(response.json(), [{
            "id": self.rental.pk, "movie__title": self.movie.title, "rental_date": "2025-12-01",
            "rental_days": 3, "return_date": None, "is_returned": False,
        }])

    def test_rental_creation_and_return(self):
        self.client.force_login(self.user)
        url = reverse("create_rental", args=[self.customer.pk])
        self.assertEqual(self.client.get(url).status_code, 403)
        self.user.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="wideoteka_app", codename__in=("add_rental", "change_rental"),
        ))
        data = {
            "movie": self.movie.pk, "rental_date": "05.12.2025",
            "rental_days": 2, "return_date": "",
        }
        self.assertContains(self.client.post(url, data), "Rental saved successfully.")
        rental = self.customer.rental_set.get(rental_date=date(2025, 12, 5))
        data.update(return_date="07.12.2025", is_returned="on")
        response = self.client.post(reverse("edit_rental", args=[rental.pk]), data)
        self.assertRedirects(response, reverse("return_to_home", args=[self.customer.name]))
        rental.refresh_from_db()
        self.assertTrue(rental.is_returned)

    def test_admin_rental_updates_stock(self):
        admin = get_user_model().objects.create_superuser(username="admin", password="Sample-admin-123")
        self.client.force_login(admin)
        self.assertContains(self.client.get(reverse("admin:index")), "Video Club Management System")
        data = {
            "customer": self.customer.pk, "movie": self.movie.pk,
            "rental_date": "02.12.2025", "rental_days": 2, "return_date": "",
            "_save": "Save",
        }
        self.assertEqual(self.client.post(reverse("admin:wideoteka_app_rental_add"), data).status_code, 302)
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.stock, 0)
        rental = self.customer.rental_set.get(rental_date=date(2025, 12, 2))
        self.assertContains(self.client.post(reverse("admin:wideoteka_app_rental_add"), data),
                            "This movie is unavailable for rental.")
        data.update(is_returned="on", return_date="04.12.2025")
        change_url = reverse("admin:wideoteka_app_rental_change", args=[rental.pk])
        self.assertEqual(self.client.post(change_url, data).status_code, 302)
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.stock, 1)
        self.assertTrue(LogEntry.objects.filter(content_type=ContentType.objects.get_for_model(Rental)).exists())

    def test_application_stock_lifecycle(self):
        admin = get_user_model().objects.create_superuser(username="stock-admin")
        self.client.force_login(admin)
        available = Movie.objects.create(title="Available movie", release_year=2014, price="2.00", stock=1)
        empty = Movie.objects.create(title="Unavailable movie", release_year=2014, price="2.00", stock=0)
        payload = {"movie": available.pk, "rental_date": "12.12.2026", "rental_days": 2}
        create_url = reverse("create_rental", args=[self.customer.pk])

        def assert_stock(movie, expected):
            movie.refresh_from_db()
            self.assertEqual(movie.stock, expected)

        self.assertContains(self.client.post(create_url, payload), "Rental saved successfully.")
        rental = Rental.objects.get(movie=available)
        self.assertEqual(rental.customer, self.customer)
        assert_stock(available, 0)
        self.assertContains(self.client.post(create_url, payload), "This movie is unavailable for rental.")
        self.assertEqual(Rental.objects.filter(movie=available).count(), 1)

        edit_url = reverse("edit_rental", args=[rental.pk])
        payload.update(rental_date="13.12.2026", rental_days=4)
        self.assertEqual(self.client.post(edit_url, payload).status_code, 302)
        rental.refresh_from_db()
        self.assertEqual((rental.rental_date, rental.rental_days), (date(2026, 12, 13), 4))
        assert_stock(available, 0)

        self.assertContains(self.client.post(edit_url, {**payload, "movie": empty.pk}),
                            "This movie is unavailable for rental.")
        rental.refresh_from_db()
        self.assertEqual(rental.movie_id, available.pk)
        assert_stock(available, 0)
        assert_stock(empty, 0)

        payload["movie"] = self.movie.pk
        self.assertEqual(self.client.post(edit_url, payload).status_code, 302)
        assert_stock(available, 1)
        assert_stock(self.movie, 0)
        payload.update(is_returned="on", return_date="14.12.2026")
        for _ in range(2):
            self.assertEqual(self.client.post(edit_url, payload).status_code, 302)
            assert_stock(self.movie, 1)
        self.assertEqual(self.client.post(reverse("delete_rental", args=[rental.pk]), payload).status_code, 302)
        assert_stock(self.movie, 1)

        payload = {"movie": available.pk, "rental_date": "15.12.2026", "rental_days": 2}
        self.client.post(create_url, payload)
        rental = Rental.objects.get(movie=available)
        assert_stock(available, 0)
        self.assertEqual(self.client.post(reverse("delete_rental", args=[rental.pk]), payload).status_code, 302)
        assert_stock(available, 1)
        self.assertFalse(Rental.objects.filter(pk=rental.pk).exists())

    def test_admin_bulk_delete_restores_only_active_rentals_and_year_has_no_separator(self):
        admin = get_user_model().objects.create_superuser(username="bulk-stock-admin")
        self.client.force_login(admin)
        self.movie.release_year = 2014
        self.movie.save(update_fields=["release_year"])
        page = self.client.get(reverse("admin:wideoteka_app_movie_changelist"))
        self.assertContains(page, '<td class="field-display_release_year">2014</td>', html=True)
        self.assertNotContains(page, "2,014")

        closed = Rental.objects.create(
            customer=self.customer, movie=self.movie, rental_date=date(2025, 12, 7),
            rental_days=2, is_returned=True,
        )
        response = self.client.post(reverse("admin:wideoteka_app_rental_changelist"), {
            "action": "delete_selected", "_selected_action": [self.rental.pk, closed.pk], "post": "yes",
        })
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Rental.objects.filter(pk__in=[self.rental.pk, closed.pk]).exists())
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.stock, 2)

    def test_stock_update_is_atomic_and_rechecked_at_save(self):
        rental = Rental(customer=self.customer, movie=self.movie, rental_date=date(2025, 12, 9),
                        rental_days=3, is_returned=False)
        with patch.object(Rental, "save", side_effect=RuntimeError("simulated save failure")):
            with self.assertRaises(RuntimeError):
                save_rental(rental)
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.stock, 1)
        self.assertIsNone(rental.pk)

        Movie.objects.filter(pk=self.movie.pk).update(stock=0)
        with self.assertRaises(MovieUnavailable):
            save_rental(rental)
        self.assertIsNone(rental.pk)

    def test_customer_cascade_releases_active_rental(self):
        self.customer.delete()
        self.movie.refresh_from_db()
        self.assertEqual(self.movie.stock, 2)
        self.assertFalse(Rental.objects.filter(pk=self.rental.pk).exists())

    def test_rental_report_returns_pdf(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("rental_report", args=[self.customer.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertEqual(response["Content-Disposition"], 'inline; filename="rental-report.pdf"')
        self.assertTrue(response.content.startswith(b"%PDF-"))
        self.assertIn(b"/Title (Customer Rental Report)", response.content)

    def test_rental_report_for_missing_customer_returns_404(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("rental_report", args=[0])).status_code, 404)

    def test_employee_cannot_delete_or_bypass_navigation_permissions(self):
        employee = get_user_model().objects.create_user(username="employee", is_staff=True)
        employee.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="wideoteka_app",
            codename__in=("view_customer", "add_customer", "change_customer", "view_movie",
                          "view_rental", "add_rental", "change_rental"),
        ))
        self.client.force_login(employee)
        page = self.client.get(reverse("home"))
        for text in ("New customer", 'id="edit_customer"', 'id="create_rental"', 'id="edit_rental"', 'id="print_rental_report"'):
            self.assertContains(page, text)
        for text in ('id="delete_customer"', 'id="delete_rental"', 'href="/dashboard/"'):
            self.assertNotContains(page, text)
        for route, args, data in (
            ("delete_customer", [self.customer.pk], {"name": "Ada", "code": "C01", "address": "Main Street", "city": "Sarajevo"}),
            ("delete_rental", [self.rental.pk], {"movie": self.movie.pk, "rental_date": "01.12.2025", "rental_days": 3}),
            ("admin:wideoteka_app_movie_add", [], {}),
            ("admin:wideoteka_app_movie_delete", [self.movie.pk], {"post": "yes"}),
            ("dashboard", [], {}),
            ("dashboard_data", [], {}),
        ):
            with self.subTest(route=route):
                url = reverse(route, args=args)
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url, data).status_code, 403)
        movie_url = reverse("admin:wideoteka_app_movie_change", args=[self.movie.pk])
        self.assertEqual(self.client.get(movie_url).status_code, 200)
        self.assertEqual(self.client.post(movie_url, {"title": "Forbidden edit"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("admin:wideoteka_app_rental_changelist"), {
            "action": "delete_selected", "_selected_action": [self.rental.pk], "post": "yes",
        }).status_code, 403)
        self.assertTrue(Customer.objects.filter(pk=self.customer.pk, name="Ada").exists())
        self.assertTrue(Movie.objects.filter(pk=self.movie.pk, title="Sample movie").exists())
        self.assertTrue(Rental.objects.filter(pk=self.rental.pk, rental_days=3).exists())

    def test_direct_routes_require_permissions_before_accessing_records(self):
        outsider = get_user_model().objects.create_user(username="outsider")
        self.client.force_login(outsider)
        for route, args in (
            ("home", []), ("return_to_home", [self.customer.pk]), ("rental_report", [self.customer.pk]),
            ("create_customer", [0]), ("edit_customer", [self.customer.pk]),
            ("create_rental", [self.customer.pk]), ("edit_rental", [self.rental.pk]),
            ("admin:wideoteka_app_movie_changelist", []),
        ):
            with self.subTest(route=route):
                url = reverse(route, args=args)
                self.assertEqual(self.client.get(url).status_code, 403)
                self.assertEqual(self.client.post(url).status_code, 403)
        outsider.user_permissions.add(*Permission.objects.filter(
            content_type__app_label="wideoteka_app", codename__in=("view_customer", "delete_customer"),
        ))
        page = self.client.get(reverse("home"))
        self.assertNotContains(page, self.movie.title)
        self.assertNotContains(page, 'id="print_rental_report"')
        self.assertEqual(self.client.get(reverse("home"), {"customer_id": self.customer.pk}).status_code, 403)
        self.assertEqual(self.client.get(reverse("rental_report", args=[self.customer.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("delete_customer", args=[self.customer.pk]), {
            "name": "Ada", "code": "C01", "address": "Main Street", "city": "Sarajevo",
        }).status_code, 403)
        self.assertTrue(Customer.objects.filter(pk=self.customer.pk).exists())
        self.assertTrue(Rental.objects.filter(pk=self.rental.pk).exists())


class DemoUsersTests(TestCase):
    def test_command_requires_explicit_demo_environment(self):
        with patch.dict("os.environ", {"VIDEO_CLUB_DEMO": "0"}):
            with self.assertRaises(CommandError):
                call_command("seed_demo_users")
        self.assertFalse(get_user_model().objects.exists())

    @patch("wideoteka_app.management.commands.seed_demo_users.require_local_demo_database")
    def test_demo_roles_and_existing_users_are_preserved(self, guard):
        call_command("seed_demo_users")
        admin, manager, employee = [
            get_user_model().objects.get(username=name)
            for name in ("demo-admin", "demo-manager", "demo-employee")
        ]
        original = list(get_user_model().objects.values_list("username", "password"))
        with self.assertRaises(CommandError):
            call_command("seed_demo_users")
        self.assertEqual(list(get_user_model().objects.values_list("username", "password")), original)
        self.assertTrue(admin.is_staff and admin.is_superuser)
        self.assertTrue(manager.is_staff and not manager.is_superuser)
        self.assertFalse(employee.is_staff or employee.is_superuser)
        for user, password, dashboard_status, admin_status in (
            (admin, "DemoAdmin123!", 200, 200),
            (manager, "DemoManager123!", 200, 200),
            (employee, "DemoEmployee123!", 403, 403),
        ):
            with self.subTest(username=user.username):
                self.assertTrue(self.client.login(username=user.username, password=password))
                self.assertEqual(self.client.get(reverse("home")).status_code, 200)
                self.assertEqual(self.client.get(reverse("dashboard")).status_code, dashboard_status)
                self.assertEqual(self.client.get(reverse("admin:index")).status_code, admin_status)
                self.client.logout()
        self.assertTrue(manager.has_perm("wideoteka_app.delete_rental"))
        self.assertFalse(manager.has_perm("auth.change_user"))
        self.assertTrue(employee.has_perm("wideoteka_app.change_rental"))
        self.assertFalse(employee.has_perm("wideoteka_app.delete_customer"))


class EnglishMigrationTests(TransactionTestCase):
    app_label = "wideoteka_app"
    previous = "0003_alter_korisnik_datum_rodj_alter_promet_dat_vra"
    current = "0004_english_model_names"

    def migrate_to(self, name):
        # Use the management command so content-type migration hooks run too.
        call_command("migrate", self.app_label, name, verbosity=0)
        executor = MigrationExecutor(connection)
        return executor.loader.project_state([(self.app_label, name)]).apps

    def test_round_trip_preserves_catalog_rentals_and_permission_assignments(self):
        self.addCleanup(self.migrate_to, "0005_customer_dashboard_permission")
        old_apps = self.migrate_to(self.previous)
        customer = old_apps.get_model(self.app_label, "Korisnik").objects.create(
            sifra="C01", ime="Ada", adresa="Main Street", mjesto="Sarajevo",
        )
        movie = old_apps.get_model(self.app_label, "Film").objects.create(
            naziv="Sample movie", godina=2024, cijena="2.50", stanje=3,
        )
        genre = old_apps.get_model(self.app_label, "Zanr").objects.create(naziv="Drama")
        actor = old_apps.get_model(self.app_label, "Glumac").objects.create(naziv="Sample actor")
        director = old_apps.get_model(self.app_label, "Reziser").objects.create(ime="Sample director")
        movie.zanr.add(genre)
        movie.glumac.add(actor)
        movie.reziser.add(director)
        rental = old_apps.get_model(self.app_label, "Promet").objects.create(
            korisnik=customer, film=movie, dat_izd=date(2025, 12, 1),
            br_dana=3, vracen=False,
        )
        user = get_user_model().objects.create_user(username="migration-clerk", password="Migration-password-123")
        group = user.groups.create(name="Clerks")
        permission = Permission.objects.get(content_type__app_label=self.app_label, codename="add_korisnik")
        user.user_permissions.add(permission)
        group.permissions.add(permission)
        entry = LogEntry.objects.create(
            user=user, content_type=permission.content_type, object_id=customer.pk,
            object_repr=customer.ime, action_flag=1,
        )

        for target in (self.current, self.previous, self.current):
            with self.subTest(target=target):
                apps = self.migrate_to(target)
                english = target == self.current
                current_movie = apps.get_model(self.app_label, "Movie" if english else "Film").objects.get(pk=movie.pk)
                current_rental = apps.get_model(self.app_label, "Rental" if english else "Promet").objects.get(pk=rental.pk)
                for new, old, expected in (
                    ("genres", "zanr", genre.pk), ("actors", "glumac", actor.pk),
                    ("directors", "reziser", director.pk),
                ):
                    self.assertEqual(getattr(current_movie, new if english else old).get().pk, expected)
                self.assertEqual(getattr(current_movie, "stock" if english else "stanje"), 3)
                self.assertEqual(getattr(current_rental, "movie_id" if english else "film_id"), movie.pk)
                self.assertEqual(getattr(current_rental, "customer_id" if english else "korisnik_id"), customer.pk)
                self.assertIsNone(getattr(current_rental, "return_date" if english else "dat_vra"))
                migrated_user = get_user_model().objects.get(pk=user.pk)
                self.assertEqual(migrated_user.password, user.password)
                self.assertEqual(migrated_user.user_permissions.get().pk, permission.pk)
                self.assertEqual(migrated_user.groups.get().permissions.get().pk, permission.pk)
                permission.refresh_from_db()
                self.assertEqual(permission.codename, "add_customer" if english else "add_korisnik")
                self.assertEqual(LogEntry.objects.get(pk=entry.pk).content_type_id, permission.content_type_id)
                connection.check_constraints()
