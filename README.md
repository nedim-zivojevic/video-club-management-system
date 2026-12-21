# Video Club Management System

## Project Overview

Video Club Management System is a Django application for managing a film rental club. It combines customer records, rental history, catalog administration, stock tracking, and management reporting in an English-language interface.

[Project repository](https://github.com/nedim-zivojevic/video-club-management-system)

## Main Features

- Search customers and view, issue, return, or manage their rentals.
- Maintain movies, genres, actors, and directors in Django administration.
- Track available copies with transaction-based stock updates.
- Review live dashboard metrics, rental trends, and overdue items.
- Generate printable customer rental reports with ReportLab.

## Technologies

Python 3.13, Django 5.2, SQLite, Bootstrap 5, jQuery, DataTables 2, Chart.js, and ReportLab. Frontend libraries load from CDNs.

## System Requirements

Install Python 3.13 with pip and virtual environment support. Use a modern browser and an internet connection to download Python packages and load the frontend libraries. SQLite is included with Python.

## Installation on Windows

1. Open the [repository](https://github.com/nedim-zivojevic/video-club-management-system), choose **Code → Download ZIP**, and extract the archive.
2. Open PowerShell in the extracted folder containing `manage.py`.
3. Run these commands in the same PowerShell window.

```powershell
cd video-club-management-system-main
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -c "from pathlib import Path; from django.core.management.utils import get_random_secret_key; Path('.django-secret-key').open('x', encoding='ascii').write(get_random_secret_key())"
$env:VIDEO_CLUB_DATABASE = Join-Path (Get-Location) 'demo.sqlite3'
$env:VIDEO_CLUB_DEMO = '1'
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py seed_demo_users
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8002
```

Open [the application](http://127.0.0.1:8002/) and sign in with one of the accounts below.

## Installation on Linux/macOS

Download the ZIP using **Code → Download ZIP**, extract it, and open a terminal in the folder containing `manage.py`.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
(umask 077; .venv/bin/python -c "from pathlib import Path; from django.core.management.utils import get_random_secret_key; Path('.django-secret-key').open('x', encoding='ascii').write(get_random_secret_key())")
export VIDEO_CLUB_DATABASE="$PWD/demo.sqlite3"
export VIDEO_CLUB_DEMO=1
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
.venv/bin/python manage.py seed_demo_users
.venv/bin/python manage.py runserver 127.0.0.1:8002
```

Open [the application](http://127.0.0.1:8002/) and sign in with a demo account.

## Virtual Environment

The commands use the Python executable inside `.venv` directly. Activation is optional. On Windows this also avoids PowerShell script execution policy issues with `Activate.ps1`.

## Dependencies

Install the pinned packages with `python -m pip install -r requirements.txt` using the virtual environment's Python. Check the environment with `python -m pip check` and list installed versions with `python -m pip freeze`.

## Secret Key Configuration

Generate the key after installing dependencies. The setup commands write it directly to the ignored `.django-secret-key` file as ASCII. The command is for first-time setup and preserves an existing file. Django also accepts a nonempty `DJANGO_SECRET_KEY` environment variable, which takes precedence over the file. Keep the key local.

## Database Setup

`manage.py migrate` creates the tables and registers the dashboard permission. The default database is `db.sqlite3`. For the demo, set `VIDEO_CLUB_DATABASE` explicitly to the separate `demo.sqlite3` file. In a new shell, set this variable again before running the demo server or management commands.

For a private local installation with your own accounts, use the default database, run `manage.py migrate`, and create an administrator interactively with `manage.py createsuperuser`. Keep all local SQLite files and credentials out of Git.

## Demo Data

`manage.py seed_demo` creates six fictional customers, six movies, four genres, an actor, a director, and ten rentals. It uses the application stock logic and refuses to seed a populated catalog. Rental dates are relative to the day when the seed runs.

## Demo User Accounts and Passwords

These credentials are public examples for the localhost demo.

| Username | Demo password | Role |
| --- | --- | --- |
| `demo-admin` | `DemoAdmin123!` | Administrator |
| `demo-manager` | `DemoManager123!` | Manager |
| `demo-employee` | `DemoEmployee123!` | Employee |

`seed_demo_users` requires debug mode, `VIDEO_CLUB_DEMO=1`, and an explicitly selected SQLite file named `demo.sqlite3`. It refuses to run when users or its demo groups already exist. Keep this demo bound to `127.0.0.1`.

## User Roles and Permissions

**Administrator** has full access. An active Django superuser has all model permissions. The demo administrator also has **Staff status**, which grants entry to Django administration.

**Manager** is staff and receives its permissions through **Demo Managers**. The role has Dashboard access and manages customers, rentals, movies, genres, actors, and directors. User and group administration stays with accounts that have those separate Django permissions.

**Employee** is a regular authenticated user with permissions from **Demo Employees**. The employee can view, add, and edit customers and rentals in the application and generate customer reports.

**Staff status** permits entry to the admin site. Individual actions still depend on model permissions. A regular user can use application features through assigned permissions. Django **Groups** bundle permissions, and accounts can also receive them directly. To add or remove permissions, open **Admin → Users**, edit the account, adjust **Groups** or **User permissions**, then save. Removing a direct assignment leaves access in place if a group still grants it.

Grant **Can access dashboard** (the customer model's `can_access_dashboard` permission) directly or through a group. The dashboard and its JSON endpoint enforce this permission. Detailed rental tables on the dashboard require customer and rental view access. PDF reports require both view permissions.

| Function | Administrator | Manager | Employee |
| --- | --- | --- | --- |
| Sign in and change own password | Yes | Yes | Yes |
| View, add, or edit customers | Yes | Yes | Yes |
| Delete customers | Yes | Yes | No |
| View, issue, edit, and return rentals | Yes | Yes | Yes |
| Delete rentals | Yes | Yes | No |
| View catalog in Django admin | Yes | Yes | No |
| Add, edit, or delete catalog records in Django admin | Yes | Yes | No |
| Access Dashboard and its live data | Yes | Yes | No |
| Generate customer rental PDFs | Yes | Yes | Yes |
| Manage users, groups, and permissions | Yes | No | No |

The Customers screen disables its delete button for customers with rentals. The application checks permissions on direct URLs and POST requests as well. Employee has `view_movie`, and Django admin access still requires staff status.

## Application Architecture

The Customers table is the master list. Selecting a customer refreshes the detail Rentals table using AJAX. DataTables adds sorting, pagination, and customer search. Django forms validate input. The ORM stores customers and movies as separate entities linked by rentals. Movies have many-to-many relationships with genres, directors, and actors.

## Dashboard

The dashboard shows eight metrics, four Chart.js charts, the five latest rentals, and overdue rentals. It refreshes through a permission-protected endpoint every 15 seconds. The due date is calculated from the rental date and duration.

## Inventory Management

Stock is the number of available copies. Issuing a rental reduces stock by one. Returning it restores the copy once. Zero stock blocks a new reservation. Date and duration edits leave stock intact. Switching movies or deleting an open rental updates stock in the same transaction through the application or Django administration.

## PDF Reports

ReportLab is installed by `pip install -r requirements.txt`. Select a customer with rentals and choose **Rental report** to open a PDF with movie titles, issue dates, days, and totals. The project switched from WeasyPrint after its native Windows Pango and GLib dependencies encountered DLL loading restrictions under Windows Smart App Control. ReportLab generates the current PDFs without that dependency stack.

## Screenshots

The previews use fictional demo records.

| Screen | Preview |
| --- | --- |
| Sign in | ![Sign-in screen](docs/screenshots/login.png) |
| Customers and rentals | ![Customer directory and rental history](docs/screenshots/customers-rentals.png) |
| Customer form | ![Edit customer form](docs/screenshots/customer-form.png) |
| Rental report | ![ReportLab rental PDF](docs/screenshots/rental-report.png) |
| Dashboard | ![Dashboard metrics and charts](docs/screenshots/dashboard.png) |

## Local Network Access

For private development on a trusted LAN, bind the server to the intended interface and use that machine's LAN address. Django accepts the detected LAN address and localhost. Use your own accounts and credentials for LAN access.

## Automated Testing

Run `.\.venv\Scripts\python.exe manage.py test` on Windows or `.venv/bin/python manage.py test` on macOS or Linux. Django creates an isolated test database. The suite covers authentication, role permissions, demo account safety, rentals, stock, PDF output, dashboard metrics, and migrations.

## Troubleshooting

- **Python launcher unavailable on Windows** — verify `python --version`. If it is Python 3.13, run `python -m venv .venv` in place of `py -3.13 -m venv .venv`.
- **Module missing** — use the executable under `.venv` to install requirements and run Django from the extracted project folder.
- **Secret key missing** — run the key-generation command after installing dependencies, from the folder containing `manage.py`. Use the command as written so Python writes the key directly in the expected encoding.
- **FileExistsError when generating a key** — the local key file already exists. Continue with the current key.
- **Missing tables or rejected demo seed** — confirm that `VIDEO_CLUB_DATABASE` points to the intended `demo.sqlite3` and run `migrate` first. If already seeded, reuse the demo or start with a fresh separate database.
- **Port 8002 in use** — select an unused local port in `runserver` and open the corresponding URL.
- **Charts or DataTables controls missing** — confirm that the browser can load the frontend libraries from their CDNs.

## Skills Demonstrated

Relational modeling, server-side authorization, AJAX master/detail views, stock transactions, dashboard aggregation, PDF generation, and automated regression testing.

## Author

Developed and maintained by Nedim Zivojevic.
