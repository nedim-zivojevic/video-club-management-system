# Video Club Management System

A Django application for managing a film rental club. It brings the customer directory, rental history, movie catalog, available stock, and management dashboard into one English-language interface.

[GitHub repository](https://github.com/nedim-zivojevic/video-club-management-system)

## Main Features

- Search customers and review their rentals in a master/detail workspace.
- Manage customers and rentals in the application, and maintain movies, genres, actors, and directors in Django administration.
- Issue and return films with transactional stock updates. A rental reserves one available copy, a return releases it once, and a film with no available copies cannot be issued. Changing movies or deleting an open rental updates stock accordingly.
- Monitor a dashboard with eight metrics, four Chart.js charts, recent rentals, and overdue rentals. The dashboard refreshes in place every 15 seconds.
- Generate printable customer rental reports with ReportLab. Each PDF includes movie titles, rental dates, rental days, and the total number of days.

## Technologies

| Layer | Technology |
| --- | --- |
| Application | Python 3.13, Django 5.2, Django ORM and forms |
| Storage | SQLite |
| Interface | Django templates, Bootstrap 5, jQuery, DataTables 2 |
| Dashboard | Chart.js and a permission-protected JSON endpoint |
| Reports | ReportLab |
| Testing | Django's test runner and isolated test database |

Frontend libraries are loaded from CDNs. ReportLab runs with the Python packages in `requirements.txt`.

## Application Architecture (Master/Detail)

The **Customers** table is the master list. The **Rentals** table is the detail view for the selected customer. Django renders the initial selection and its rentals. Selecting a different customer sends an authenticated AJAX request with the customer ID and redraws only the rental table.

Django forms handle record input and validation. The ordinary rental forms and Django administration use the same stock logic. The dashboard fetches a separate JSON snapshot, and the report endpoint returns an inline PDF.

## DataTables Features

- The customer table supports client-side search, sorting, pagination, and a page-size selector.
- The rental table supports sorting and pagination. Its rows are refreshed when a customer is selected.
- The customer ID is hidden from the directory display and retained for row selection. Rental rows can be selected for editing or deletion when permitted.

## Security and User Permissions

Django authentication protects access to application data. Model permissions control viewing, adding, changing, and deleting records. The server checks direct URL and form requests, and the interface hides actions the current user cannot perform. Django administration requires staff access and the applicable model permissions.

Grant **Can access dashboard** to a user or group to enable the dashboard without superuser status. Customer and rental view permissions are required for customer PDFs and customer-level rental details on the dashboard.

Configure a local secret with `DJANGO_SECRET_KEY` or the ignored `.django-secret-key` file. Keep SQLite databases, account credentials, backups, and environment files out of the repository.

## Screenshots

All screenshots use fictional records from an isolated demonstration database.

| Screen | Preview |
| --- | --- |
| Sign in | ![Sign-in screen](docs/screenshots/login.png) |
| Customers and rentals | ![Customer directory and selected customer's rental history](docs/screenshots/customers-rentals.png) |
| Customer form | ![Edit customer form with fictional values](docs/screenshots/customer-form.png) |
| Rental report | ![ReportLab PDF showing rental rows and total days](docs/screenshots/rental-report.png) |
| Dashboard | ![Dashboard with rental totals, charts, and overdue rentals](docs/screenshots/dashboard.png) |

## Data Model

| Model | Purpose |
| --- | --- |
| Customer | Stores code, name, optional birth date, address, and city |
| Movie | Stores title, release year, price, and available stock |
| Rental | Links one customer and one movie and records issue date, rental days, optional return date, and return status |
| Genre, Director, Actor | Catalog entities linked to movies through many-to-many relationships |

Customers and movies each have a one-to-many relationship with rentals. Dashboard due dates are calculated from the issue date and number of rental days.

## Installation

Run the commands from the repository root with Python 3.13. Generate the secret key once on a fresh checkout. Keep the current key when reusing an existing installation.

**Windows PowerShell**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())" | Set-Content -Encoding ascii .django-secret-key
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

**macOS / Linux**

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
(umask 077; .venv/bin/python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())' > .django-secret-key)
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

Open [the application](http://localhost:8000/) or [Django administration](http://localhost:8000/admin/). The default database is `db.sqlite3`. Use the optional absolute path in `VIDEO_CLUB_DATABASE` to select a different SQLite database.

## Demo Data

The optional `seed_demo` management command creates six fictional customers, six movies, four genres, and ten rentals. It requires empty application tables and refuses to run if catalog or rental records already exist. It creates no accounts or passwords.

Use a separate database after setting up the Python environment and local secret. In PowerShell, from the repository root:

```powershell
$env:VIDEO_CLUB_DATABASE = Join-Path (Get-Location) 'demo.sqlite3'
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py createsuperuser
.\.venv\Scripts\python.exe manage.py runserver
```

On macOS or Linux, use `export VIDEO_CLUB_DATABASE="$PWD/demo.sqlite3"` and the `.venv/bin/python` executable for the same commands. Create your own demo administrator interactively, then sign in using that account. The demo SQLite file is covered by `.gitignore`.

## Local Network Access

For development on a trusted local network, find the host computer's LAN IPv4 address and bind the development server to all interfaces:

```powershell
.\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000
```

Open `http://<host-ip>:8000/` from a device on the same network. Django accepts localhost and the address detected by the project. If a machine with multiple interfaces returns **DisallowedHost**, add the intended LAN address to your local `ALLOWED_HOSTS` configuration. The development server is for local use.

## Testing

Run the **18 automated tests** using the configured Python environment and secret key:

```powershell
.\.venv\Scripts\python.exe manage.py test
```

On macOS or Linux, run `.venv/bin/python manage.py test`. Django creates an isolated test database. Coverage includes authentication, permissions, customer and rental workflows, transactional stock changes, dashboard metrics, PDF output, and migration round trips.

## Skills Demonstrated

- Relational data modeling and migration testing with the Django ORM
- Server-side form validation and permission enforcement
- Master/detail interfaces with AJAX and DataTables
- Inventory updates with transactions and conditional database writes
- Dashboard aggregation, charting, and PDF reporting
- Repeatable local setup, automated tests, and isolated demo data

## Author

Developed and maintained by Nedim Zivojevic.

