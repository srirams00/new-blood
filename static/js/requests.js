/**
 * LifeFlow Blood Request Submission & User Request Tracking Logic
 */
(function (global) {
  "use strict";

  const LifeFlow = (global.LifeFlow = global.LifeFlow || {});
  const { Config, API, Validation, UI } = LifeFlow;

  function openRequestDetailsModal(req) {
    const bodyHtml =
      '<div class="detail-list">' +
      '<div class="detail-item"><span class="detail-label">Request Code</span><span class="detail-value">' + UI.escapeHtml(req.request_code) + "</span></div>" +
      '<div class="detail-item"><span class="detail-label">Status</span><span class="detail-value"><span class="badge ' + UI.getStatusBadgeClass(req.status) + '">' + UI.escapeHtml(req.status) + "</span></span></div>" +
      '<div class="detail-item"><span class="detail-label">Patient Name</span><span class="detail-value">' + UI.escapeHtml(req.patient_name) + "</span></div>" +
      '<div class="detail-item"><span class="detail-label">Required Blood Group</span><span class="detail-value"><span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(req.blood_group)) + "</span></span></div>" +
      '<div class="detail-item"><span class="detail-label">Units Required</span><span class="detail-value">' + UI.escapeHtml(req.required_units) + " unit(s)</span></div>" +
      '<div class="detail-item"><span class="detail-label">Urgency Level</span><span class="detail-value"><span class="badge ' + UI.getUrgencyBadgeClass(req.urgency_level) + '">' + UI.escapeHtml(req.urgency_level) + "</span></span></div>" +
      '<div class="detail-item"><span class="detail-label">Hospital</span><span class="detail-value">' + UI.escapeHtml(req.hospital_name) + "</span></div>" +
      '<div class="detail-item"><span class="detail-label">City</span><span class="detail-value">' + UI.escapeHtml(req.city) + "</span></div>" +
      '<div class="detail-item full"><span class="detail-label">Hospital Address</span><span class="detail-value">' + UI.escapeHtml(req.hospital_address) + "</span></div>" +
      '<div class="detail-item"><span class="detail-label">Contact Number</span><span class="detail-value">' + UI.escapeHtml(req.contact_number) + "</span></div>" +
      '<div class="detail-item"><span class="detail-label">Required Date</span><span class="detail-value">' + UI.escapeHtml(req.required_date) + "</span></div>" +
      '<div class="detail-item full"><span class="detail-label">Additional Message</span><span class="detail-value">' + UI.escapeHtml(req.additional_message || "\u2014") + "</span></div>" +
      '<div class="detail-item full"><span class="detail-label">Administrator Response</span><span class="detail-value">' + UI.escapeHtml(req.admin_response || "Awaiting review.") + "</span></div>" +
      (req.rejection_reason
        ? '<div class="detail-item full"><span class="detail-label">Rejection Reason</span><span class="detail-value">' + UI.escapeHtml(req.rejection_reason) + "</span></div>"
        : "") +
      "</div>";

    LifeFlow.Modal.open({
      title: "Blood Request Details \u2014 " + req.request_code,
      bodyHtml,
      footerHtml: '<button type="button" class="btn btn-secondary" data-close-modal>Close</button>',
      onMount: (el) => {
        el.querySelector("[data-close-modal]").addEventListener("click", () => LifeFlow.Modal.close());
      }
    });
  }

  function initBloodRequestFormPage(user) {
    const form = document.getElementById("bloodRequestForm");
    if (!form || !user) return;

    Validation.attachLiveValidation(form);

    const params = new URLSearchParams(global.location.search);
    const paramBg = Config.normalizeBloodGroup(params.get("blood_group") || params.get("bloodGroup") || "");
    const paramCity = params.get("city") || "";
    if (paramBg && form.bloodGroup) form.bloodGroup.value = paramBg;
    if (paramCity && form.city) form.city.value = paramCity;
    if (user.phone && form.contactNumber && !form.contactNumber.value) {
      form.contactNumber.value = user.phone;
    }

    const todayStr = new Date().toISOString().slice(0, 10);
    if (form.requiredDate) {
      form.requiredDate.min = todayStr;
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      Validation.clearFormErrors(form);

      let valid = true;
      if (!Validation.isRequired(form.patientName.value)) {
        Validation.showFieldError(form.patientName, "Patient name is required.");
        valid = false;
      }
      if (!Validation.isRequired(form.bloodGroup.value)) {
        Validation.showFieldError(form.bloodGroup, "Select the required blood group.");
        valid = false;
      }
      const unitsVal = Number(form.units.value);
      if (!Number.isInteger(unitsVal) || unitsVal < 1 || unitsVal > 20) {
        Validation.showFieldError(form.units, "Enter units as a whole number between 1 and 20.");
        valid = false;
      }
      if (!Validation.isRequired(form.hospitalName.value)) {
        Validation.showFieldError(form.hospitalName, "Hospital name is required.");
        valid = false;
      }
      if (!Validation.isRequired(form.hospitalAddress.value)) {
        Validation.showFieldError(form.hospitalAddress, "Hospital address is required.");
        valid = false;
      }
      if (!Validation.isRequired(form.city.value)) {
        Validation.showFieldError(form.city, "City is required.");
        valid = false;
      }
      if (!Validation.isValidPhone(form.contactNumber.value)) {
        Validation.showFieldError(form.contactNumber, "Enter a valid contact phone number.");
        valid = false;
      }
      if (!Validation.isRequired(form.requiredDate.value)) {
        Validation.showFieldError(form.requiredDate, "Required date is mandatory.");
        valid = false;
      }
      if (!Validation.isRequired(form.urgencyLevel.value)) {
        Validation.showFieldError(form.urgencyLevel, "Select an urgency level.");
        valid = false;
      }

      if (!valid) return;

      const submitBtn = form.querySelector('button[type="submit"]');
      submitBtn.disabled = true;
      submitBtn.textContent = "Submitting request...";

      try {
        const res = await API.createBloodRequest({
          patient_name: form.patientName.value,
          blood_group: form.bloodGroup.value,
          required_units: Number(form.units.value),
          hospital_name: form.hospitalName.value,
          hospital_address: form.hospitalAddress.value,
          city: form.city.value,
          contact_number: form.contactNumber.value,
          required_date: form.requiredDate.value,
          urgency_level: form.urgencyLevel.value,
          additional_message: form.message.value
        });

        const created = res.request;
        form.reset();
        const confirmBox = document.getElementById("requestConfirmBanner");
        if (confirmBox) {
          confirmBox.classList.remove("hidden");
          const refEl = document.getElementById("createdRequestRef");
          if (refEl) refEl.textContent = created.request_code;
        }
        LifeFlow.Toast.show(
          "Blood Request Submitted",
          "Request " + created.request_code + " created with Pending status.",
          "success"
        );
      } catch (err) {
        LifeFlow.Toast.show("Submission Failed", err.message, "error");
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Submit Blood Request";
      }
    });
  }

  async function initMyRequestsPage(user) {
    const tbody = document.getElementById("myRequestsTbody");
    const statusFilter = document.getElementById("myRequestsStatusFilter");
    const searchInput = document.getElementById("myRequestsSearch");
    const paginationEl = document.getElementById("myRequestsPagination");

    if (!tbody || !user) return;

    let currentPage = 1;
    const pageSize = 6;
    let currentItems = [];

    async function loadAndRender() {
      const statusVal = statusFilter ? statusFilter.value : "";
      const query = searchInput ? searchInput.value.trim() : "";

      tbody.innerHTML =
        '<tr><td colspan="8"><div class="loading-state"><div class="spinner"></div><p>Loading requests...</p></div></td></tr>';

      try {
        const data = await API.getMyRequests({
          status: statusVal,
          search: query,
          page: currentPage,
          per_page: pageSize
        });
        currentItems = data.items || [];

        if (currentItems.length === 0) {
          tbody.innerHTML =
            '<tr><td colspan="8">' +
            '<div class="empty-state">' +
            LifeFlow.Icons.droplet +
            "<h3>No blood requests found</h3>" +
            "<p>Submit a blood request when needed or adjust your filters.</p>" +
            "</div></td></tr>";
        } else {
          tbody.innerHTML = currentItems
            .map(
              (r) =>
                '<tr class="' + (r.urgency_level === "Emergency" ? "row-emergency" : "") + '">' +
                '<td class="fw-600">' + UI.escapeHtml(r.request_code) + "</td>" +
                '<td><span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(r.blood_group)) + "</span></td>" +
                "<td>" + UI.escapeHtml(r.hospital_name) + "</td>" +
                "<td>" + UI.escapeHtml(r.required_date) + "</td>" +
                '<td><span class="badge ' + UI.getUrgencyBadgeClass(r.urgency_level) + '">' + UI.escapeHtml(r.urgency_level) + "</span></td>" +
                '<td><span class="badge ' + UI.getStatusBadgeClass(r.status) + '">' + UI.escapeHtml(r.status) + "</span></td>" +
                "<td>" + UI.escapeHtml(r.admin_response || "Pending review") + "</td>" +
                '<td><button type="button" class="btn btn-secondary btn-sm" data-view-req="' + r.id + '">Details</button></td>' +
                "</tr>"
            )
            .join("");

          tbody.querySelectorAll("[data-view-req]").forEach((btn) => {
            btn.addEventListener("click", async () => {
              const reqId = Number(btn.getAttribute("data-view-req"));
              try {
                const detail = await API.getMyRequestById(reqId);
                openRequestDetailsModal(detail.request);
              } catch (err) {
                LifeFlow.Toast.show("Error", err.message, "error");
              }
            });
          });
        }

        UI.renderPagination(paginationEl, data.total || 0, currentPage, pageSize, (nextPage) => {
          currentPage = nextPage;
          loadAndRender();
        });
      } catch (err) {
        tbody.innerHTML =
          '<tr><td colspan="8"><div class="alert alert-danger">' +
          UI.escapeHtml(err.message) +
          "</div></td></tr>";
      }
    }

    if (statusFilter) {
      statusFilter.addEventListener("change", () => {
        currentPage = 1;
        loadAndRender();
      });
    }
    if (searchInput) {
      searchInput.addEventListener("input", () => {
        currentPage = 1;
        loadAndRender();
      });
    }

    loadAndRender();
  }

  LifeFlow.RequestsModule = {
    initBloodRequestFormPage,
    initMyRequestsPage,
    openRequestDetailsModal
  };
})(window);
