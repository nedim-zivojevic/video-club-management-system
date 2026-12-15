(() => {
    const dashboard = document.getElementById("club_dashboard");
    const status = document.getElementById("dashboard_status");
    const number = new Intl.NumberFormat("en");
    const charts = {};
    const palette = ["#18835d", "#72ba91", "#ba5e36", "#36745e", "#a8d6bc", "#5a9e83"];
    const definitions = {
        overview: { type: "doughnut", label: "Rentals" },
        monthly: { type: "line", label: "Rentals" },
        top_movies: { type: "bar", label: "Rentals", horizontal: true },
        genres: { type: "bar", label: "Movies", horizontal: true }
    };

    function renderChart(key, series) {
        const canvas = document.getElementById("chart_" + key);
        const empty = canvas.nextElementSibling;
        const hasValues = series.values.some(value => value > 0);
        empty.hidden = hasValues && Boolean(window.Chart);
        canvas.hidden = !hasValues || !window.Chart;
        canvas.setAttribute("aria-label", series.labels.map((label, index) => label + ": " + series.values[index]).join(", "));
        if (!window.Chart) {
            empty.textContent = "Charts are temporarily unavailable.";
            return;
        }
        if (!hasValues) {
            return;
        }
        const { type, label, horizontal } = definitions[key];
        if (!charts[key]) {
            charts[key] = new Chart(canvas, {
                type,
                data: {
                    labels: series.labels,
                    datasets: [{
                        label, data: series.values, tension: 0.3,
                        borderColor: "#18835d",
                        backgroundColor: key === "overview" ? palette.slice(0, 3) : "#4fae81",
                        borderWidth: key === "overview" ? 0 : 2
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    animation: false,
                    indexAxis: horizontal ? "y" : "x",
                    plugins: { legend: { display: key === "overview", position: "bottom" } },
                    scales: key === "overview" ? {} : {
                        [horizontal ? "x" : "y"]: { beginAtZero: true, ticks: { precision: 0 } },
                        [horizontal ? "y" : "x"]: { grid: { display: false }, ticks: {
                            callback(value) {
                                const text = String(this.getLabelForValue(value));
                                return text.length > 27 ? text.slice(0, 26) + "…" : text;
                            }
                        } }
                    }
                }
            });
        } else {
            charts[key].data.labels = series.labels;
            charts[key].data.datasets[0].data = series.values;
            charts[key].resize();
            charts[key].update("none");
        }
    }

    function renderRentals(key, rentals) {
        const body = document.getElementById("dashboard_" + key);
        if (!body) return;
        const overdue = key === "overdue";
        body.replaceChildren();
        if (!rentals.length) {
            const cell = body.insertRow().insertCell();
            cell.colSpan = 4;
            cell.className = "text-muted";
            cell.textContent = overdue ? "No overdue rentals." : "No rentals yet.";
            return;
        }
        for (const rental of rentals) {
            const row = body.insertRow();
            const date = overdue ? rental.due_on : rental.rental_date;
            const label = overdue ? "Overdue" : rental.is_returned ? "Returned" : "Active";
            for (const text of [rental.movie__title, rental.customer__name, date.split("-").reverse().join("."), label]) {
                row.insertCell().textContent = text;
            }
        }
    }

    function render(snapshot) {
        for (const metric of dashboard.querySelectorAll("[data-metric]")) {
            metric.textContent = number.format(snapshot.stats[metric.dataset.metric]);
        }
        for (const [key, series] of Object.entries(snapshot.charts)) {
            renderChart(key, series);
        }
        renderRentals("recent", snapshot.recent);
        renderRentals("overdue", snapshot.overdue);
    }

    let refreshing = false;
    async function refresh() {
        if (refreshing) return;
        refreshing = true;
        try {
            const response = await fetch(dashboard.dataset.refreshUrl, { cache: "no-store" });
            if (!response.ok || response.redirected) throw new Error("Dashboard refresh failed");
            render(await response.json());
            const time = new Intl.DateTimeFormat("en", { timeStyle: "short" }).format(new Date());
            status.textContent = "Last updated at " + time + " · refreshes every 15 seconds.";
        } catch {
            status.textContent = "Could not refresh. The last available figures are shown.";
        } finally {
            refreshing = false;
        }
    }

    document.getElementById("quick_rental")?.addEventListener("submit", event => {
        event.preventDefault();
        window.location.assign(document.getElementById("rental_customer").value);
    });
    render(JSON.parse(document.getElementById("dashboard_initial_data").textContent));
    window.setInterval(refresh, 15000);
})();
