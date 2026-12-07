/**
 * LifeFlow Public Blood Search Module
 * Fetches anonymized donor counts from /api/blood/search.
 */
(function (global) {
  "use strict";

  const LifeFlow = (global.LifeFlow = global.LifeFlow || {});
  const { Config, API, Auth, UI } = LifeFlow;
  const { ROUTES } = Config;

  async function initBloodSearchPage() {
    const filterForm = document.getElementById("bloodSearchForm");
    const bloodSelect = document.getElementById("searchBloodGroup");
    const citySelect = document.getElementById("searchCity");
    const resetBtn = document.getElementById("resetSearchBtn");
    const resultsContainer = document.getElementById("searchResultsContainer");
    const feedbackEl = document.getElementById("searchFeedback");

    if (!filterForm || !resultsContainer) return;

    const params = new URLSearchParams(global.location.search);
    const initialGroup = Config.normalizeBloodGroup(params.get("blood_group") || params.get("bloodGroup") || "");
    const initialCity = params.get("city") || "";

    if (initialGroup && bloodSelect) {
      bloodSelect.value = initialGroup;
    }

    function populateCities(cities) {
      if (!citySelect) return;
      const currentVal = citySelect.value || initialCity;
      citySelect.innerHTML =
        '<option value="">All Cities</option>' +
        (cities || [])
          .map((city) => '<option value="' + UI.escapeHtml(city) + '">' + UI.escapeHtml(city) + "</option>")
          .join("");
      if (currentVal) {
        citySelect.value = currentVal;
      }
    }

    function renderLoading() {
      resultsContainer.innerHTML =
        '<div class="loading-state card">' +
        '<div class="spinner" aria-hidden="true"></div>' +
        "<p>Searching available donor records...</p>" +
        "</div>";
    }

    async function handleRequestBloodClick(bloodGroup, city) {
      const sessionState = await Auth.fetchCurrentSession(true);
      if (!sessionState.authenticated || !sessionState.user || sessionState.user.role !== "user") {
        LifeFlow.Toast.show(
          "Login Required",
          "Please sign in with a user account to submit a blood request.",
          "warning"
        );
        global.location.href =
          ROUTES.LOGIN +
          "?redirect=request-blood&blood_group=" +
          encodeURIComponent(bloodGroup) +
          "&city=" +
          encodeURIComponent(city);
        return;
      }

      global.location.href =
        ROUTES.USER_REQUEST_BLOOD +
        "?blood_group=" +
        encodeURIComponent(bloodGroup) +
        "&city=" +
        encodeURIComponent(city);
    }

    async function performSearch(useCityParam = false) {
      renderLoading();
      const selectedGroup = bloodSelect ? bloodSelect.value : "";
      const selectedCity =
        useCityParam && initialCity && !citySelect.value
          ? initialCity
          : citySelect
          ? citySelect.value
          : "";

      try {
        const data = await API.searchAvailableBlood({
          blood_group: selectedGroup,
          city: selectedCity
        });
        const results = data.results || [];
        const availableCities = data.cities || [];

        populateCities(availableCities);
        if (useCityParam && initialCity && citySelect) {
          citySelect.value = initialCity;
        }

        const filterParts = [];
        filterParts.push(
          selectedGroup ? "Blood Group: " + Config.formatBloodGroup(selectedGroup) : "All Blood Groups"
        );
        filterParts.push(selectedCity ? "City: " + selectedCity : "All Cities");

        if (feedbackEl) {
          feedbackEl.innerHTML =
            "<strong>" +
            results.length +
            "</strong> matching location group" +
            (results.length === 1 ? "" : "s") +
            " found (" +
            UI.escapeHtml(filterParts.join(" \u00b7 ")) +
            ")";
        }

        if (results.length === 0) {
          resultsContainer.innerHTML =
            '<div class="card empty-state">' +
            LifeFlow.Icons.search +
            "<h3>No matching blood availability records</h3>" +
            "<p>Try clearing one or more filters or check all cities to view potential donors across nearby locations.</p>" +
            "</div>";
          return;
        }

        resultsContainer.innerHTML =
          '<div class="search-results-grid">' +
          results
            .map((item) => {
              const badgeClass = UI.getStatusBadgeClass(item.availability_status);
              const displayBg = Config.formatBloodGroup(item.blood_group);
              return (
                '<article class="card card-hover search-result-card">' +
                "<div>" +
                '<div class="search-result-meta mb-2">' +
                '<span class="blood-group-pill">' + UI.escapeHtml(displayBg) + "</span>" +
                '<span class="badge ' + badgeClass + '">' + UI.escapeHtml(item.availability_status) + "</span>" +
                "</div>" +
                '<h3 class="mb-1">' + UI.escapeHtml(item.city) + "</h3>" +
                '<p class="mb-1"><strong>' +
                item.available_donor_count +
                "</strong> potential donor" +
                (item.available_donor_count === 1 ? "" : "s") +
                " currently marked available</p>" +
                '<p class="form-hint mb-0">Donor identity and contact details remain protected and are coordinated only by an administrator.</p>' +
                "</div>" +
                '<button type="button" class="btn btn-primary btn-block" data-request-bg="' +
                UI.escapeHtml(item.blood_group) +
                '" data-request-city="' +
                UI.escapeHtml(item.city) +
                '">Request Blood</button>' +
                "</article>"
              );
            })
            .join("") +
          "</div>";

        resultsContainer.querySelectorAll("[data-request-bg]").forEach((btn) => {
          btn.addEventListener("click", () => {
            handleRequestBloodClick(
              btn.getAttribute("data-request-bg"),
              btn.getAttribute("data-request-city")
            );
          });
        });
      } catch (err) {
        resultsContainer.innerHTML =
          '<div class="alert alert-danger">Failed to load search results: ' +
          UI.escapeHtml(err.message) +
          "</div>";
      }
    }

    filterForm.addEventListener("submit", (e) => {
      e.preventDefault();
      performSearch(false);
    });

    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        if (bloodSelect) bloodSelect.value = "";
        if (citySelect) citySelect.value = "";
        if (global.history && global.history.replaceState) {
          global.history.replaceState({}, "", global.location.pathname);
        }
        performSearch(false);
      });
    }

    performSearch(true);
  }

  document.addEventListener("DOMContentLoaded", initBloodSearchPage);
})(window);
