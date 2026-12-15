from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.models import User
from django.http import HttpResponseForbidden, HttpResponseNotAllowed

from django.shortcuts import get_object_or_404, render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods
from django.contrib import messages
from django.db.models import Exists, OuterRef
from .models import Customer, Rental
from django.http import JsonResponse
from .forms import CustomerForm, RentalForm, SetPasswordForm
from .dashboard import METRICS, dashboard_data as get_dashboard_data


REPORT_PERMISSIONS = ('wideoteka_app.view_customer', 'wideoteka_app.view_rental')
from django.http import HttpResponse
from .reports import build_rental_report
from .rental_stock import MovieUnavailable, save_rental


@permission_required("wideoteka_app.can_access_dashboard", raise_exception=True)
@require_GET
def dashboard(request):
    user = request.user
    snapshot = get_dashboard_data(include_rental_details=user.has_perms(REPORT_PERMISSIONS))
    can_add_rental = user.has_perms(("wideoteka_app.add_rental", "wideoteka_app.view_customer"))
    return render(request, "wideoteka_app/dashboard.html", {
        "snapshot": snapshot,
        "metrics": [(key, label, icon, snapshot["stats"][key]) for key, label, icon in METRICS],
        "chart_titles": (
            ("overview", "Rental Overview"), ("monthly", "Monthly Rentals"),
            ("top_movies", "Most Rented Movies"), ("genres", "Movies by Genre"),
        ),
        "permissions": sorted(user.get_all_permissions()),
        "can_view_rental_details": user.has_perms(REPORT_PERMISSIONS),
        "can_add_customer": user.has_perm("wideoteka_app.add_customer"),
        "can_add_movie": user.is_staff and user.has_perm("wideoteka_app.add_movie"),
        "can_add_rental": can_add_rental,
        "rental_customers": Customer.objects.only("id", "name") if can_add_rental else (),
    })


@permission_required("wideoteka_app.can_access_dashboard", raise_exception=True)
@require_GET
@never_cache
def dashboard_data(request):
    return JsonResponse(get_dashboard_data(include_rental_details=request.user.has_perms(REPORT_PERMISSIONS)))

def login_page(request):
    if request.method == "POST":
        username = request.POST.get('username')
        password = request.POST.get('password')
        if not User.objects.filter(username=username).exists():
            messages.error(request, 'Invalid Username')
            return redirect('/mylogin/')
        
        user = authenticate(username=username, password=password)
        
        if user is None:
            messages.error(request, "Invalid Password")
            return redirect('/mylogin/')
        else:
            login(request, user)
            return redirect('/')
    
    return render(request, 'wideoteka_app/mylogin.html')

@login_required(login_url='/mylogin/')
def password_change(request):
    user = request.user
    if request.method == "POST":
        form = SetPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Password changed successfully.")
            return redirect('/mylogin/')
        else:
            for error in list(form.errors.values()):
                    messages.error(request, error)
    else:
        form = SetPasswordForm(user)
    return render(request, 'wideoteka_app/password_reset_confirm.html', {'form': form})

def render_customer_tables(request, search_term=""):
    user = request.user
    can_view_rentals = user.has_perm("wideoteka_app.view_rental")
    customers = Customer.objects.annotate(
        has_rentals=Exists(Rental.objects.filter(customer_id=OuterRef("pk"))),
    )
    if search_term:
        customers = customers.filter(name__icontains=search_term)
    selected_customer = customers.first()
    rentals = (
        selected_customer.rental_set.select_related("movie").order_by("pk")
        if selected_customer and can_view_rentals else Rental.objects.none()
    )
    return render(request, "wideoteka_app/home.html", {
        "customers": customers,
        "selected_customer": selected_customer,
        "rentals": rentals,
        "search_term": search_term,
        "can_view_rentals": can_view_rentals,
        "can_view_reports": user.has_perms(REPORT_PERMISSIONS),
    })


@login_required(login_url='/mylogin/')
@permission_required('wideoteka_app.view_customer', raise_exception=True)
def home(request):
    customer_id = request.GET.get("customer_id", request.GET.get("korisnik_id"))
    if customer_id and customer_id != "0" and not request.user.has_perm("wideoteka_app.view_rental"):
        return HttpResponseForbidden("You do not have permission to access this page.")
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])
    if customer_id and customer_id != "0":
        if not customer_id.isascii() or not customer_id.isdecimal() or len(customer_id) > 19:
            return JsonResponse({"error": "Invalid customer ID."}, status=400)
        rentals = Rental.objects.filter(customer_id=customer_id).order_by("pk").values(
            "id", "movie__title", "rental_date", "rental_days", "return_date", "is_returned",
        )
        return JsonResponse(list(rentals), safe=False)

    search_term = request.GET.get("search_term", request.GET.get("search_val", ""))
    return render_customer_tables(request, search_term)


@permission_required('wideoteka_app.add_customer', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def create_customer(request, pk):

    
    button_text = "Save"

    if pk == 0:
        if request.method == "POST":
            form = CustomerForm(request.POST)
            if form.is_valid():
                if Customer.objects.filter(name = request.POST.get('name')).count() == 0:
                    try:
                        form.save()
                        messages.success(request, "Customer saved successfully.")
                        form = CustomerForm()
                    except:
                        pass
                else:
                    queryset = Customer.objects.get(name = request.POST.get('name'))
                    messages.warning(request, "A customer with that name already exists.")
                    form = CustomerForm(instance= queryset)
                    return render(request, 'wideoteka_app/customer_form.html', {'form':form, 'button_text': button_text})
        else:
            form = CustomerForm()
    return render(request, 'wideoteka_app/customer_form.html', {'form':form, 'button_text': button_text})

@permission_required('wideoteka_app.change_customer', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def edit_customer(request, pk):
    button_text = "Edit"
    if request.method == "POST":
        instance = Customer.objects.get(id = pk)
        form = CustomerForm(request.POST or None, instance=instance)
        if form.is_valid():
            try:
                search_term = request.POST.get('name')
                form.save()
                messages.success(request, "Customer saved successfully.")

                return redirect('return_to_home', search_term = search_term)
                
            except:
                pass
        else:
            return render(request, 'wideoteka_app/customer_form.html', {'form':form, 'button_text': button_text})
    else:
        instance = Customer.objects.get(id = pk)
        form = CustomerForm(instance=instance)
        return render(request, 'wideoteka_app/customer_form.html', {'form':form, 'button_text': button_text})

@permission_required('wideoteka_app.delete_customer', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def delete_customer(request, pk):
    button_text = "Delete"
    instance = get_object_or_404(Customer, pk=pk)
    if not request.user.has_perm("wideoteka_app.delete_rental") and instance.rental_set.exists():
        return HttpResponseForbidden("You do not have permission to delete this customer's rentals.")
    if request.method == "POST":
        form = CustomerForm(request.POST)
        if form.is_valid():
            try:
                instance.delete()
                return redirect('/')
            except:
                pass
    else:
        form = CustomerForm(instance=instance)
    return render(request, 'wideoteka_app/customer_form.html', {'form':form, 'button_text': button_text})
@permission_required('wideoteka_app.add_rental', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def create_rental(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    form = RentalForm(request.POST if request.method == "POST" else None)
    if form.is_bound and form.is_valid():
        rental = form.save(commit=False)
        rental.customer = customer
        try:
            save_rental(rental)
        except MovieUnavailable as error:
            form.add_error(None, error)
        else:
            messages.success(request, "Rental saved successfully.")
            form = RentalForm()
    return render(request, "wideoteka_app/rental_form.html", {
        "form": form, "button_text": "Save", "customer_id": pk,
    })


@permission_required('wideoteka_app.change_rental', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def edit_rental(request, pk):
    rental = get_object_or_404(Rental.objects.select_related("customer"), pk=pk)
    form = RentalForm(request.POST if request.method == "POST" else None, instance=rental)
    if form.is_bound and form.is_valid():
        try:
            save_rental(form.save(commit=False))
        except MovieUnavailable as error:
            form.add_error(None, error)
        else:
            messages.success(request, "Rental saved successfully.")
            return redirect("return_to_home", search_term=rental.customer.name)
    return render(request, "wideoteka_app/rental_form.html", {
        "form": form, "button_text": "Edit", "customer_id": rental.customer_id,
    })


@permission_required('wideoteka_app.delete_rental', raise_exception=True)
@require_http_methods(['GET', 'POST'])
def delete_rental(request, pk):
    rental = get_object_or_404(Rental.objects.select_related("customer"), pk=pk)
    form = RentalForm(
        request.POST if request.method == "POST" else None,
        instance=rental, check_stock=False,
    )
    if form.is_bound and form.is_valid():
        customer_name = rental.customer.name
        rental.delete()
        return redirect("return_to_home", search_term=customer_name)
    return render(request, "wideoteka_app/rental_form.html", {
        "form": form, "button_text": "Delete", "customer_id": rental.customer_id,
    })


@permission_required('wideoteka_app.view_customer', raise_exception=True)
@require_GET
def return_to_home(request, search_term):
    if search_term == "0":
        return render_customer_tables(request)
    if is_integer(search_term):
        search_term = get_object_or_404(Customer, pk=search_term).name
    return render_customer_tables(request, search_term)


def is_integer(data):
    try:
        int (data)
        return True
    except:
        return False

@permission_required(REPORT_PERMISSIONS, raise_exception=True)
@require_GET
def rental_report(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    rentals = customer.rental_set.select_related("movie").order_by("pk")
    pdf = build_rental_report(customer.name, rentals)
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = 'inline; filename="rental-report.pdf"'
    return response
