/**
 * LifeFlow Admin Dashboard, User Management, Blood Records, Requests,
 * Donor Coordination, and Contact Messages Modules (Flask REST Integrated)
 */
(function (global) {
  "use strict";

  const LifeFlow = (global.LifeFlow = global.LifeFlow || {});
  const { Config, API, Auth, Validation, UI, Modal, Toast } = LifeFlow;
  const { ROUTES } = Config;

  function renderBloodGroupOptions(selectedValue = "") {
    return Config.BLOOD_GROUPS.map((bg) => {
      const sel = Config.normalizeBloodGroup(selectedValue) === bg ? " selected" : "";
      return '<option value="' + bg + '"' + sel + ">" + UI.escapeHtml(Config.formatBloodGroup(bg)) + "</option>";
    }).join("");
  }

  /* ========================================================================
     1. Admin Overview Dashboard & Native SVG Chart
     ======================================================================== */
  function renderBloodAvailabilitySvgChart(containerEl, distribution) {
    if (!containerEl) return;
    const groups = Config.BLOOD_GROUPS;
    const values = groups.map((bg) => (distribution && distribution[bg]) || 0);
    const rawMax = Math.max(4, ...values);
    const steps = 4;
    const tickStep = Math.ceil(rawMax / steps);
    const maxVal = tickStep * steps;

    const width = 640;
    const height = 240;
    const padLeft = 36;
    const padBottom = 34;
    const padTop = 20;
    const chartHeight = height - padTop - padBottom;
    const slotWidth = (width - padLeft - 16) / groups.length;
    const barWidth = Math.min(42, slotWidth * 0.56);

    let gridLines = "";
    for (let i = 0; i <= steps; i += 1) {
      const y = padTop + chartHeight - (chartHeight * i) / steps;
      const tickVal = tickStep * i;
      gridLines +=
        '<line x1="' + padLeft + '" y1="' + y + '" x2="' + (width - 10) + '" y2="' + y + '" stroke="#E2E8F0" stroke-dasharray="3 3" />' +
        '<text x="' + (padLeft - 8) + '" y="' + (y + 4) + '" text-anchor="end" fill="#64748B" font-size="11">' + tickVal + "</text>";
    }

    let bars = "";
    groups.forEach((bg, idx) => {
      const count = values[idx];
      const barH = (count / maxVal) * chartHeight;
      const x = padLeft + idx * slotWidth + (slotWidth - barWidth) / 2;
      const y = padTop + chartHeight - barH;
      bars +=
        '<rect x="' + x + '" y="' + y + '" width="' + barWidth + '" height="' + Math.max(2, barH) + '" rx="6" fill="#DC2626" />' +
        '<text x="' + (x + barWidth / 2) + '" y="' + (y - 6) + '" text-anchor="middle" fill="#1E293B" font-size="12" font-weight="700">' + count + "</text>" +
        '<text x="' + (x + barWidth / 2) + '" y="' + (height - 10) + '" text-anchor="middle" fill="#1E293B" font-size="12" font-weight="600">' +
        UI.escapeHtml(Config.formatBloodGroup(bg)) + "</text>";
    });

    containerEl.innerHTML =
      '<svg class="svg-chart" viewBox="0 0 ' + width + " " + height + '" role="img" aria-label="Available donor records by blood group">' +
      gridLines +
      bars +
      "</svg>";
  }

  async function initAdminOverview() {
    const statUsersEl = document.getElementById("adminStatUsers");
    if (!statUsersEl) return;

    try {
      const stats = await API.getAdminDashboard();
      statUsersEl.textContent = stats.total_users;
      document.getElementById("adminStatDonors").textContent = stats.available_donor_records;
      document.getElementById("adminStatTotalReq").textContent = stats.total_requests;
      document.getElementById("adminStatPending").textContent = stats.pending_requests;
      document.getElementById("adminStatApproved").textContent = stats.approved_requests;
      document.getElementById("adminStatRejected").textContent = stats.rejected_requests;
      document.getElementById("adminStatCompleted").textContent = stats.completed_requests;

      const activeUsersEl = document.getElementById("adminStatActiveUsers");
      if (activeUsersEl) activeUsersEl.textContent = stats.active_users;
      const emergencyEl = document.getElementById("adminStatEmergency");
      if (emergencyEl) emergencyEl.textContent = stats.emergency_requests;

      renderBloodAvailabilitySvgChart(
        document.getElementById("adminBloodChart"),
        stats.blood_group_availability
      );

      const regTbody = document.getElementById("adminRecentUsersTbody");
      if (regTbody) {
        const regList = stats.recent_registrations || [];
        regTbody.innerHTML =
          regList.length === 0
            ? '<tr><td colspan="5"><div class="empty-state"><p>No user registrations yet.</p></div></td></tr>'
            : regList
                .map(
                  (u) =>
                    "<tr>" +
                    '<td class="fw-600">' + UI.escapeHtml(u.full_name) + "</td>" +
                    '<td><span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(u.blood_group)) + "</span></td>" +
                    "<td>" + UI.escapeHtml(u.city) + "</td>" +
                    "<td>" + (u.willing_to_donate ? '<span class="badge badge-success">Donor</span>' : '<span class="badge badge-neutral">Seeker</span>') + "</td>" +
                    "<td>" + UI.escapeHtml((u.created_at || "").slice(0, 10)) + "</td>" +
                    "</tr>"
                )
                .join("");
      }

      const reqTbody = document.getElementById("adminRecentRequestsTbody");
      if (reqTbody) {
        const reqList = stats.recent_requests || [];
        reqTbody.innerHTML =
          reqList.length === 0
            ? '<tr><td colspan="5"><div class="empty-state"><p>No blood requests submitted yet.</p></div></td></tr>'
            : reqList
                .map(
                  (r) =>
                    '<tr class="' + (r.urgency_level === "Emergency" ? "row-emergency" : "") + '">' +
                    '<td class="fw-600">' + UI.escapeHtml(r.request_code) + "</td>" +
                    "<td>" + UI.escapeHtml(r.patient_name) + "</td>" +
                    '<td><span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(r.blood_group)) + "</span></td>" +
                    '<td><span class="badge ' + UI.getUrgencyBadgeClass(r.urgency_level) + '">' + UI.escapeHtml(r.urgency_level) + "</span></td>" +
                    '<td><span class="badge ' + UI.getStatusBadgeClass(r.status) + '">' + UI.escapeHtml(r.status) + "</span></td>" +
                    "</tr>"
                )
                .join("");
      }
    } catch (err) {
      Toast.show("Dashboard Error", err.message, "error");
    }
  }

  /* ========================================================================
     2. Manage Users Module
     ======================================================================== */
  async function initManageUsersPage() {
    const tbody = document.getElementById("adminUsersTbody");
    if (!tbody) return;

    const searchInput = document.getElementById("usersSearchInput");
    const bgFilter = document.getElementById("usersBloodFilter");
    const cityFilter = document.getElementById("usersCityFilter");
    const paginationEl = document.getElementById("adminUsersPagination");

    let currentUsers = [];
    let currentPage = 1;
    const pageSize = 8;

    function populateCityFilter(cities) {
      if (!cityFilter) return;
      const current = cityFilter.value;
      cityFilter.innerHTML =
        '<option value="">All Cities</option>' +
        (cities || []).map((c) => '<option value="' + UI.escapeHtml(c) + '">' + UI.escapeHtml(c) + "</option>").join("");
      if (current) cityFilter.value = current;
    }

    function openViewUserModal(user) {
      const statusLabel = user.is_active ? "Active" : "Inactive";
      Modal.open({
        title: "User Details \u2014 #" + user.id,
        bodyHtml:
          '<div class="detail-list">' +
          '<div class="detail-item"><span class="detail-label">Full Name</span><span class="detail-value">' + UI.escapeHtml(user.full_name) + "</span></div>" +
          '<div class="detail-item"><span class="detail-label">Account Status</span><span class="detail-value"><span class="badge ' + UI.getStatusBadgeClass(statusLabel) + '">' + statusLabel + "</span></span></div>" +
          '<div class="detail-item"><span class="detail-label">Email</span><span class="detail-value">' + UI.escapeHtml(user.email) + "</span></div>" +
          '<div class="detail-item"><span class="detail-label">Phone</span><span class="detail-value">' + UI.escapeHtml(user.phone) + "</span></div>" +
          '<div class="detail-item"><span class="detail-label">Blood Group</span><span class="detail-value"><span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(user.blood_group)) + "</span></span></div>" +
          '<div class="detail-item"><span class="detail-label">Donor Willingness</span><span class="detail-value">' + (user.willing_to_donate ? "Yes (Volunteer Donor)" : "No") + "</span></div>" +
          '<div class="detail-item"><span class="detail-label">City</span><span class="detail-value">' + UI.escapeHtml(user.city) + "</span></div>" +
          '<div class="detail-item"><span class="detail-label">Registered On</span><span class="detail-value">' + UI.escapeHtml((user.created_at || "").slice(0, 10)) + "</span></div>" +
          '<div class="detail-item full"><span class="detail-label">Address</span><span class="detail-value">' + UI.escapeHtml(user.address) + "</span></div>" +
          "</div>",
        footerHtml: '<button type="button" class="btn btn-secondary" data-close-modal>Close</button>',
        onMount: (el) => el.querySelector("[data-close-modal]").addEventListener("click", () => Modal.close())
      });
    }

    function openEditUserModal(user) {
      Modal.open({
        title: "Edit User \u2014 #" + user.id,
        bodyHtml:
          '<form id="editUserModalForm" class="form-grid" novalidate>' +
          '<div class="form-group"><label class="form-label" for="euName">Full Name</label><input id="euName" name="fullName" class="form-control" value="' + UI.escapeHtml(user.full_name) + '" required><span class="form-error"></span></div>' +
          '<div class="form-group"><label class="form-label" for="euEmail">Email</label><input id="euEmail" name="email" type="email" class="form-control" value="' + UI.escapeHtml(user.email) + '" required><span class="form-error"></span></div>' +
          '<div class="form-group"><label class="form-label" for="euPhone">Phone</label><input id="euPhone" name="phone" class="form-control" value="' + UI.escapeHtml(user.phone) + '" required><span class="form-error"></span></div>' +
          '<div class="form-group"><label class="form-label" for="euBg">Blood Group</label><select id="euBg" name="bloodGroup" class="form-select">' + renderBloodGroupOptions(user.blood_group) + "</select></div>" +
          '<div class="form-group"><label class="form-label" for="euCity">City</label><input id="euCity" name="city" class="form-control" value="' + UI.escapeHtml(user.city) + '" required><span class="form-error"></span></div>' +
          '<div class="form-group"><label class="form-label" for="euStatus">Status</label><select id="euStatus" name="isActive" class="form-select"><option value="1"' + (user.is_active ? " selected" : "") + '>Active</option><option value="0"' + (!user.is_active ? " selected" : "") + ">Inactive</option></select></div>" +
          '<div class="form-group full-width"><label class="form-label" for="euAddress">Address</label><input id="euAddress" name="address" class="form-control" value="' + UI.escapeHtml(user.address) + '" required><span class="form-error"></span></div>' +
          '<div class="form-group full-width"><label class="checkbox-field"><input type="checkbox" name="willingToDonate"' + (user.willing_to_donate ? " checked" : "") + "><span>Willing to donate blood</span></label></div>" +
          "</form>",
        footerHtml:
          '<button type="button" class="btn btn-secondary" data-close-modal>Cancel</button>' +
          '<button type="button" class="btn btn-primary" data-save-user>Save Changes</button>',
        onMount: (el) => {
          el.querySelector("[data-close-modal]").addEventListener("click", () => Modal.close());
          const form = el.querySelector("#editUserModalForm");
          Validation.attachLiveValidation(form);
          el.querySelector("[data-save-user]").addEventListener("click", async () => {
            Validation.clearFormErrors(form);
            let ok = true;
            if (!Validation.isRequired(form.fullName.value)) { Validation.showFieldError(form.fullName, "Required."); ok = false; }
            if (!Validation.isValidEmail(form.email.value)) { Validation.showFieldError(form.email, "Valid email required."); ok = false; }
            if (!Validation.isValidPhone(form.phone.value)) { Validation.showFieldError(form.phone, "Valid phone required."); ok = false; }
            if (!Validation.isRequired(form.city.value)) { Validation.showFieldError(form.city, "Required."); ok = false; }
            if (!Validation.isRequired(form.address.value)) { Validation.showFieldError(form.address, "Required."); ok = false; }
            if (!ok) return;

            try {
              await API.updateAdminUser(user.id, {
                full_name: form.fullName.value.trim(),
                email: form.email.value.trim(),
                phone: form.phone.value.trim(),
                blood_group: form.bloodGroup.value,
                city: form.city.value.trim(),
                is_active: form.isActive.value === "1",
                address: form.address.value.trim(),
                willing_to_donate: form.willingToDonate.checked
              });
              Modal.close();
              Toast.show("User Updated", user.full_name + " has been updated.", "success");
              loadAndRender();
            } catch (err) {
              Toast.show("Update Failed", err.message, "error");
            }
          });
        }
      });
    }

    async function loadAndRender() {
      try {
        const data = await API.getAdminUsers({
          search: searchInput ? searchInput.value.trim() : "",
          blood_group: bgFilter ? bgFilter.value : "",
          city: cityFilter ? cityFilter.value : "",
          page: currentPage,
          per_page: pageSize
        });

        currentUsers = data.items || [];
        populateCityFilter(data.cities || []);

        if (currentUsers.length === 0) {
          tbody.innerHTML = '<tr><td colspan="10"><div class="empty-state"><h3>No matching users</h3><p>Try adjusting search or filter options.</p></div></td></tr>';
        } else {
          tbody.innerHTML = currentUsers
            .map((u) => {
              const statusLabel = u.is_active ? "Active" : "Inactive";
              return (
                "<tr>" +
                '<td class="fw-600">#' + u.id + "</td>" +
                "<td>" + UI.escapeHtml(u.full_name) + "</td>" +
                "<td>" + UI.escapeHtml(u.email) + "</td>" +
                "<td>" + UI.escapeHtml(u.phone) + "</td>" +
                '<td><span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(u.blood_group)) + "</span></td>" +
                "<td>" + UI.escapeHtml(u.city) + "</td>" +
                "<td>" + (u.willing_to_donate ? '<span class="badge badge-success">Yes</span>' : '<span class="badge badge-neutral">No</span>') + "</td>" +
                "<td>" + UI.escapeHtml((u.created_at || "").slice(0, 10)) + "</td>" +
                '<td><span class="badge ' + UI.getStatusBadgeClass(statusLabel) + '">' + statusLabel + "</span></td>" +
                '<td><div class="table-actions">' +
                '<button type="button" class="btn btn-secondary btn-sm" data-view-user="' + u.id + '">View</button>' +
                '<button type="button" class="btn btn-secondary btn-sm" data-edit-user="' + u.id + '">Edit</button>' +
                '<button type="button" class="btn btn-warning btn-sm" data-toggle-user="' + u.id + '">' + (u.is_active ? "Deactivate" : "Activate") + "</button>" +
                '<button type="button" class="btn btn-danger-soft btn-sm" data-delete-user="' + u.id + '">Delete</button>' +
                "</div></td>" +
                "</tr>"
              );
            })
            .join("");

          tbody.querySelectorAll("[data-view-user]").forEach((b) =>
            b.addEventListener("click", () => {
              const user = currentUsers.find((u) => u.id === Number(b.getAttribute("data-view-user")));
              if (user) openViewUserModal(user);
            })
          );
          tbody.querySelectorAll("[data-edit-user]").forEach((b) =>
            b.addEventListener("click", () => {
              const user = currentUsers.find((u) => u.id === Number(b.getAttribute("data-edit-user")));
              if (user) openEditUserModal(user);
            })
          );
          tbody.querySelectorAll("[data-toggle-user]").forEach((b) =>
            b.addEventListener("click", async () => {
              const user = currentUsers.find((u) => u.id === Number(b.getAttribute("data-toggle-user")));
              if (!user) return;
              try {
                await API.toggleAdminUserStatus(user.id, !user.is_active);
                Toast.show("Account Status Changed", user.full_name + " updated.", "info");
                loadAndRender();
              } catch (err) {
                Toast.show("Error", err.message, "error");
              }
            })
          );
          tbody.querySelectorAll("[data-delete-user]").forEach((b) =>
            b.addEventListener("click", () => {
              const user = currentUsers.find((u) => u.id === Number(b.getAttribute("data-delete-user")));
              if (!user) return;
              Modal.confirm({
                title: "Delete User Account",
                message: "Are you sure you want to delete user " + user.full_name + " (#" + user.id + ")?",
                confirmLabel: "Delete User",
                confirmClass: "btn-primary",
                onConfirm: async () => {
                  try {
                    await API.deleteAdminUser(user.id);
                    Toast.show("User Updated", user.full_name + " removed or safely deactivated.", "success");
                    loadAndRender();
                  } catch (err) {
                    Toast.show("Delete Failed", err.message, "error");
                  }
                }
              });
            })
          );
        }

        UI.renderPagination(paginationEl, data.total || 0, currentPage, pageSize, (p) => {
          currentPage = p;
          loadAndRender();
        });
      } catch (err) {
        Toast.show("Users Error", err.message, "error");
      }
    }

    [searchInput, bgFilter, cityFilter].forEach((el) => {
      if (!el) return;
      el.addEventListener(el.tagName === "INPUT" ? "input" : "change", () => {
        currentPage = 1;
        loadAndRender();
      });
    });

    loadAndRender();
  }

  /* ========================================================================
     3. Manage Blood Records Module
     ======================================================================== */
  async function initBloodRecordsPage() {
    const tbody = document.getElementById("adminBloodRecordsTbody");
    const addForm = document.getElementById("addBloodRecordForm");
    if (!tbody || !addForm) return;

    const searchInput = document.getElementById("recordsSearchInput");
    const bgFilter = document.getElementById("recordsBloodFilter");
    const cityFilter = document.getElementById("recordsCityFilter");
    const paginationEl = document.getElementById("adminRecordsPagination");

    Validation.attachLiveValidation(addForm);

    let currentRecords = [];
    let currentPage = 1;
    const pageSize = 8;

    function populateCityFilter(cities) {
      if (!cityFilter) return;
      const current = cityFilter.value;
      cityFilter.innerHTML =
        '<option value="">All Cities</option>' +
        (cities || []).map((c) => '<option value="' + UI.escapeHtml(c) + '">' + UI.escapeHtml(c) + "</option>").join("");
      if (current) cityFilter.value = current;
    }

    addForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      Validation.clearFormErrors(addForm);

      let valid = true;
      if (!Validation.isRequired(addForm.donorName.value)) { Validation.showFieldError(addForm.donorName, "Donor name is required."); valid = false; }
      if (!Validation.isValidPhone(addForm.phone.value)) { Validation.showFieldError(addForm.phone, "Valid phone number is required."); valid = false; }
      if (!Validation.isRequired(addForm.bloodGroup.value)) { Validation.showFieldError(addForm.bloodGroup, "Select blood group."); valid = false; }
      if (!Validation.isRequired(addForm.address.value)) { Validation.showFieldError(addForm.address, "Address is required."); valid = false; }
      if (!Validation.isRequired(addForm.city.value)) { Validation.showFieldError(addForm.city, "City is required."); valid = false; }
      if (!valid) return;

      try {
        await API.createAdminBloodRecord({
          donor_name: addForm.donorName.value,
          phone: addForm.phone.value,
          blood_group: addForm.bloodGroup.value,
          address: addForm.address.value,
          city: addForm.city.value,
          availability_status: addForm.availabilityStatus.value,
          last_donation_date: addForm.lastDonationDate.value,
          notes: addForm.notes.value
        });
        addForm.reset();
        Toast.show("Blood Record Added", "Potential donor record saved in SQLite.", "success");
        loadAndRender();
      } catch (err) {
        Toast.show("Save Failed", err.message, "error");
      }
    });

    function openEditRecordModal(rec) {
      Modal.open({
        title: "Edit Blood Record \u2014 #" + rec.id,
        bodyHtml:
          '<form id="editRecordModalForm" class="form-grid" novalidate>' +
          '<div class="form-group"><label class="form-label" for="erName">Donor Name</label><input id="erName" name="donorName" class="form-control" value="' + UI.escapeHtml(rec.donor_name) + '" required><span class="form-error"></span></div>' +
          '<div class="form-group"><label class="form-label" for="erPhone">Phone</label><input id="erPhone" name="phone" class="form-control" value="' + UI.escapeHtml(rec.phone) + '" required><span class="form-error"></span></div>' +
          '<div class="form-group"><label class="form-label" for="erBg">Blood Group</label><select id="erBg" name="bloodGroup" class="form-select">' + renderBloodGroupOptions(rec.blood_group) + "</select></div>" +
          '<div class="form-group"><label class="form-label" for="erStatus">Availability Status</label><select id="erStatus" name="availabilityStatus" class="form-select"><option value="Available"' + (rec.availability_status === "Available" ? " selected" : "") + '>Available</option><option value="Unavailable"' + (rec.availability_status === "Unavailable" ? " selected" : "") + ">Unavailable</option></select></div>" +
          '<div class="form-group"><label class="form-label" for="erCity">City</label><input id="erCity" name="city" class="form-control" value="' + UI.escapeHtml(rec.city) + '" required><span class="form-error"></span></div>' +
          '<div class="form-group"><label class="form-label" for="erDate">Last Donation Date</label><input id="erDate" name="lastDonationDate" type="date" class="form-control" value="' + UI.escapeHtml(rec.last_donation_date || "") + '"></div>' +
          '<div class="form-group full-width"><label class="form-label" for="erAddr">Address</label><input id="erAddr" name="address" class="form-control" value="' + UI.escapeHtml(rec.address) + '" required><span class="form-error"></span></div>' +
          '<div class="form-group full-width"><label class="form-label" for="erNotes">Additional Notes</label><textarea id="erNotes" name="notes" class="form-textarea">' + UI.escapeHtml(rec.notes || "") + "</textarea></div>" +
          "</form>",
        footerHtml:
          '<button type="button" class="btn btn-secondary" data-close-modal>Cancel</button>' +
          '<button type="button" class="btn btn-primary" data-save-rec>Update Record</button>',
        onMount: (el) => {
          el.querySelector("[data-close-modal]").addEventListener("click", () => Modal.close());
          const form = el.querySelector("#editRecordModalForm");
          Validation.attachLiveValidation(form);
          el.querySelector("[data-save-rec]").addEventListener("click", async () => {
            Validation.clearFormErrors(form);
            let ok = true;
            if (!Validation.isRequired(form.donorName.value)) { Validation.showFieldError(form.donorName, "Required."); ok = false; }
            if (!Validation.isValidPhone(form.phone.value)) { Validation.showFieldError(form.phone, "Valid phone required."); ok = false; }
            if (!Validation.isRequired(form.city.value)) { Validation.showFieldError(form.city, "Required."); ok = false; }
            if (!Validation.isRequired(form.address.value)) { Validation.showFieldError(form.address, "Required."); ok = false; }
            if (!ok) return;

            try {
              await API.updateAdminBloodRecord(rec.id, {
                donor_name: form.donorName.value.trim(),
                phone: form.phone.value.trim(),
                blood_group: form.bloodGroup.value,
                availability_status: form.availabilityStatus.value,
                city: form.city.value.trim(),
                last_donation_date: form.lastDonationDate.value,
                address: form.address.value.trim(),
                notes: form.notes.value.trim()
              });
              Modal.close();
              Toast.show("Record Updated", "#" + rec.id + " saved.", "success");
              loadAndRender();
            } catch (err) {
              Toast.show("Update Failed", err.message, "error");
            }
          });
        }
      });
    }

    async function loadAndRender() {
      try {
        const data = await API.getAdminBloodRecords({
          search: searchInput ? searchInput.value.trim() : "",
          blood_group: bgFilter ? bgFilter.value : "",
          city: cityFilter ? cityFilter.value : "",
          page: currentPage,
          per_page: pageSize
        });
        currentRecords = data.items || [];
        populateCityFilter(data.cities || []);

        if (currentRecords.length === 0) {
          tbody.innerHTML = '<tr><td colspan="7"><div class="empty-state"><h3>No donor records found</h3><p>Add a new record above or clear filters.</p></div></td></tr>';
        } else {
          tbody.innerHTML = currentRecords
            .map(
              (r) =>
                "<tr>" +
                '<td class="fw-600">#' + r.id + "</td>" +
                "<td>" + UI.escapeHtml(r.donor_name) + "</td>" +
                '<td><span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(r.blood_group)) + "</span></td>" +
                "<td>" + UI.escapeHtml(r.phone) + "</td>" +
                "<td>" + UI.escapeHtml(r.city) + "</td>" +
                '<td><span class="badge ' + UI.getStatusBadgeClass(r.availability_status) + '">' + UI.escapeHtml(r.availability_status) + "</span></td>" +
                '<td><div class="table-actions">' +
                '<button type="button" class="btn btn-secondary btn-sm" data-edit-rec="' + r.id + '">Edit</button>' +
                '<button type="button" class="btn btn-warning btn-sm" data-toggle-rec="' + r.id + '">' + (r.availability_status === "Available" ? "Set Unavailable" : "Set Available") + "</button>" +
                '<button type="button" class="btn btn-danger-soft btn-sm" data-del-rec="' + r.id + '">Delete</button>' +
                "</div></td>" +
                "</tr>"
            )
            .join("");

          tbody.querySelectorAll("[data-edit-rec]").forEach((b) =>
            b.addEventListener("click", () => {
              const rec = currentRecords.find((r) => r.id === Number(b.getAttribute("data-edit-rec")));
              if (rec) openEditRecordModal(rec);
            })
          );
          tbody.querySelectorAll("[data-toggle-rec]").forEach((b) =>
            b.addEventListener("click", async () => {
              const rec = currentRecords.find((r) => r.id === Number(b.getAttribute("data-toggle-rec")));
              if (!rec) return;
              const nextStatus = rec.availability_status === "Available" ? "Unavailable" : "Available";
              try {
                await API.updateAdminBloodAvailability(rec.id, nextStatus);
                Toast.show("Availability Updated", "#" + rec.id + " marked " + nextStatus + ".", "info");
                loadAndRender();
              } catch (err) {
                Toast.show("Error", err.message, "error");
              }
            })
          );
          tbody.querySelectorAll("[data-del-rec]").forEach((b) =>
            b.addEventListener("click", () => {
              const rec = currentRecords.find((r) => r.id === Number(b.getAttribute("data-del-rec")));
              if (!rec) return;
              Modal.confirm({
                title: "Delete Blood Record",
                message: "Remove potential donor record #" + rec.id + " (" + rec.donor_name + ")?",
                confirmLabel: "Delete Record",
                confirmClass: "btn-primary",
                onConfirm: async () => {
                  try {
                    await API.deleteAdminBloodRecord(rec.id);
                    Toast.show("Record Deleted", "#" + rec.id + " removed.", "success");
                    loadAndRender();
                  } catch (err) {
                    Toast.show("Delete Failed", err.message, "error");
                  }
                }
              });
            })
          );
        }

        UI.renderPagination(paginationEl, data.total || 0, currentPage, pageSize, (p) => {
          currentPage = p;
          loadAndRender();
        });
      } catch (err) {
        Toast.show("Records Error", err.message, "error");
      }
    }

    [searchInput, bgFilter, cityFilter].forEach((el) => {
      if (!el) return;
      el.addEventListener(el.tagName === "INPUT" ? "input" : "change", () => {
        currentPage = 1;
        loadAndRender();
      });
    });

    loadAndRender();
  }

  /* ========================================================================
     4. Blood Requests Management Module
     ======================================================================== */
  async function initAdminRequestsPage() {
    const tbody = document.getElementById("adminRequestsTbody");
    if (!tbody) return;

    const searchInput = document.getElementById("reqSearchInput");
    const statusFilter = document.getElementById("reqStatusFilter");
    const urgencyFilter = document.getElementById("reqUrgencyFilter");
    const paginationEl = document.getElementById("adminRequestsPagination");

    let currentRequests = [];
    let currentPage = 1;
    const pageSize = 8;

    function openActionModal(req, mode) {
      const titles = {
        approve: "Approve Blood Request \u2014 " + req.request_code,
        reject: "Reject Blood Request \u2014 " + req.request_code
      };
      const defaultMsg =
        mode === "approve"
          ? "Request approved for donor outreach. Note: Approval does not automatically guarantee blood availability until a donor confirms."
          : "";

      Modal.open({
        title: titles[mode],
        bodyHtml:
          '<p class="mb-2"><strong>Patient:</strong> ' + UI.escapeHtml(req.patient_name) + " &middot; <strong>Group:</strong> " + UI.escapeHtml(Config.formatBloodGroup(req.blood_group)) + " &middot; <strong>Hospital:</strong> " + UI.escapeHtml(req.hospital_name) + "</p>" +
          '<form id="reqActionForm" novalidate>' +
          '<div class="form-group">' +
          '<label class="form-label" for="adminRespText">' + (mode === "reject" ? "Rejection Reason (Required)" : "Administrator Response Message") + "</label>" +
          '<textarea id="adminRespText" name="adminResponse" class="form-textarea" placeholder="Enter clear guidance for the requester...">' + UI.escapeHtml(defaultMsg) + "</textarea>" +
          '<span class="form-error"></span>' +
          "</div></form>",
        footerHtml:
          '<button type="button" class="btn btn-secondary" data-close-modal>Cancel</button>' +
          '<button type="button" class="btn ' + (mode === "reject" ? "btn-primary" : "btn-success") + '" data-submit-action>' +
          (mode === "approve" ? "Confirm Approval" : "Confirm Rejection") + "</button>",
        onMount: (el) => {
          el.querySelector("[data-close-modal]").addEventListener("click", () => Modal.close());
          const form = el.querySelector("#reqActionForm");
          el.querySelector("[data-submit-action]").addEventListener("click", async () => {
            const respVal = form.adminResponse.value.trim();
            if (mode === "reject" && !Validation.isRequired(respVal)) {
              Validation.showFieldError(form.adminResponse, "Please specify a rejection reason.");
              return;
            }
            try {
              if (mode === "approve") {
                await API.approveAdminRequest(req.id, respVal);
              } else {
                await API.rejectAdminRequest(req.id, respVal, "Rejected: " + respVal);
              }
              Modal.close();
              Toast.show("Request Updated", req.request_code + " updated.", "success");
              loadAndRender();
            } catch (err) {
              Toast.show("Action Failed", err.message, "error");
            }
          });
        }
      });
    }

    async function loadAndRender() {
      try {
        const data = await API.getAdminRequests({
          search: searchInput ? searchInput.value.trim() : "",
          status: statusFilter ? statusFilter.value : "",
          urgency: urgencyFilter ? urgencyFilter.value : "",
          page: currentPage,
          per_page: pageSize
        });
        currentRequests = data.items || [];

        if (currentRequests.length === 0) {
          tbody.innerHTML = '<tr><td colspan="11"><div class="empty-state"><h3>No blood requests match</h3><p>Adjust search or filters to view requests.</p></div></td></tr>';
        } else {
          tbody.innerHTML = currentRequests
            .map((r) => {
              const isEmergency = r.urgency_level === "Emergency";
              return (
                '<tr class="' + (isEmergency ? "row-emergency" : "") + '">' +
                '<td class="fw-600">' + UI.escapeHtml(r.request_code) + "</td>" +
                "<td>" + UI.escapeHtml(r.patient_name) + "</td>" +
                '<td><span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(r.blood_group)) + "</span></td>" +
                "<td>" + UI.escapeHtml(r.required_units) + "</td>" +
                "<td>" + UI.escapeHtml(r.hospital_name) + "</td>" +
                "<td>" + UI.escapeHtml(r.city) + "</td>" +
                "<td>" + UI.escapeHtml(r.contact_number) + "</td>" +
                '<td><span class="badge ' + UI.getUrgencyBadgeClass(r.urgency_level) + '">' + UI.escapeHtml(r.urgency_level) + "</span></td>" +
                "<td>" + UI.escapeHtml(r.required_date) + "</td>" +
                '<td><span class="badge ' + UI.getStatusBadgeClass(r.status) + '">' + UI.escapeHtml(r.status) + "</span></td>" +
                '<td><div class="table-actions">' +
                '<button type="button" class="btn btn-secondary btn-sm" data-req-view="' + r.id + '">View</button>' +
                (r.status === "Pending"
                  ? '<button type="button" class="btn btn-success btn-sm" data-req-approve="' + r.id + '">Approve</button>' +
                    '<button type="button" class="btn btn-danger-soft btn-sm" data-req-reject="' + r.id + '">Reject</button>'
                  : "") +
                (r.status === "Approved"
                  ? '<a href="' + ROUTES.ADMIN_COORDINATION + "?request_id=" + r.id + '" class="btn btn-primary btn-sm">Find Donors</a>' +
                    '<button type="button" class="btn btn-success btn-sm" data-req-complete="' + r.id + '">Complete</button>'
                  : "") +
                "</div></td>" +
                "</tr>"
              );
            })
            .join("");

          tbody.querySelectorAll("[data-req-view]").forEach((b) =>
            b.addEventListener("click", () => {
              const req = currentRequests.find((r) => r.id === Number(b.getAttribute("data-req-view")));
              if (req && LifeFlow.RequestsModule) LifeFlow.RequestsModule.openRequestDetailsModal(req);
            })
          );
          tbody.querySelectorAll("[data-req-approve]").forEach((b) =>
            b.addEventListener("click", () => {
              const req = currentRequests.find((r) => r.id === Number(b.getAttribute("data-req-approve")));
              if (req) openActionModal(req, "approve");
            })
          );
          tbody.querySelectorAll("[data-req-reject]").forEach((b) =>
            b.addEventListener("click", () => {
              const req = currentRequests.find((r) => r.id === Number(b.getAttribute("data-req-reject")));
              if (req) openActionModal(req, "reject");
            })
          );
          tbody.querySelectorAll("[data-req-complete]").forEach((b) =>
            b.addEventListener("click", () => {
              const req = currentRequests.find((r) => r.id === Number(b.getAttribute("data-req-complete")));
              if (!req) return;
              Modal.confirm({
                title: "Mark Request Completed",
                message: "Confirm that donor coordination for " + req.request_code + " (" + req.patient_name + ") is completed?",
                confirmLabel: "Mark Completed",
                confirmClass: "btn-success",
                onConfirm: async () => {
                  try {
                    await API.completeAdminRequest(req.id, "Donor coordination completed.");
                    Toast.show("Request Completed", req.request_code + " marked as Completed.", "success");
                    loadAndRender();
                  } catch (err) {
                    Toast.show("Completion Blocked", err.message, "error");
                  }
                }
              });
            })
          );
        }

        UI.renderPagination(paginationEl, data.total || 0, currentPage, pageSize, (p) => {
          currentPage = p;
          loadAndRender();
        });
      } catch (err) {
        Toast.show("Requests Error", err.message, "error");
      }
    }

    [searchInput, statusFilter, urgencyFilter].forEach((el) => {
      if (!el) return;
      el.addEventListener(el.tagName === "INPUT" ? "input" : "change", () => {
        currentPage = 1;
        loadAndRender();
      });
    });

    loadAndRender();
  }

  /* ========================================================================
     5. Donor Coordination Module
     ======================================================================== */
  async function initDonorCoordinationPage() {
    const reqSelect = document.getElementById("coordRequestSelect");
    if (!reqSelect) return;

    const reqSummaryEl = document.getElementById("coordRequestSummary");
    const donorsTbody = document.getElementById("coordDonorsTbody");
    const includeAllCities = document.getElementById("coordAllCitiesCheck");
    const coordForm = document.getElementById("coordLogForm");
    const selectedDonorInput = document.getElementById("coordSelectedDonorLabel");
    const selectedRecordIdInput = document.getElementById("coordSelectedRecordId");
    const historyTbody = document.getElementById("coordHistoryTbody");
    const markCompletedBtn = document.getElementById("coordCompleteRequestBtn");

    let approvedRequests = [];
    let matchingDonors = [];
    let selectedRequest = null;

    const params = new URLSearchParams(global.location.search);
    const paramReqId = Number(params.get("request_id") || params.get("requestId") || 0);

    async function load() {
      try {
        const data = await API.getAdminRequests({ status: "Approved", per_page: 100 });
        approvedRequests = data.items || [];

        if (approvedRequests.length === 0) {
          reqSelect.innerHTML = '<option value="">No approved requests pending coordination</option>';
          reqSummaryEl.innerHTML = '<p class="text-muted mb-0">Approve a blood request in Blood Requests Management to begin donor coordination.</p>';
          donorsTbody.innerHTML = '<tr><td colspan="6"><div class="empty-state"><h3>No approved request selected</h3></div></td></tr>';
          historyTbody.innerHTML = "";
          return;
        }

        reqSelect.innerHTML = approvedRequests
          .map(
            (r) =>
              '<option value="' + r.id + '">' +
              UI.escapeHtml(r.request_code + " \u2014 " + r.patient_name + " (" + Config.formatBloodGroup(r.blood_group) + ", " + r.city + ")") +
              "</option>"
          )
          .join("");

        if (paramReqId && approvedRequests.some((r) => r.id === paramReqId)) {
          reqSelect.value = String(paramReqId);
        }

        onRequestChange();
      } catch (err) {
        Toast.show("Load Error", err.message, "error");
      }
    }

    async function onRequestChange() {
      const reqId = Number(reqSelect.value);
      selectedRequest = approvedRequests.find((r) => r.id === reqId) || null;
      if (!selectedRequest) return;

      reqSummaryEl.innerHTML =
        '<div class="detail-list">' +
        '<div class="detail-item"><span class="detail-label">Patient &amp; Group</span><span class="detail-value">' + UI.escapeHtml(selectedRequest.patient_name) + ' <span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(selectedRequest.blood_group)) + "</span></span></div>" +
        '<div class="detail-item"><span class="detail-label">Hospital &amp; City</span><span class="detail-value">' + UI.escapeHtml(selectedRequest.hospital_name + ", " + selectedRequest.city) + "</span></div>" +
        '<div class="detail-item"><span class="detail-label">Units / Required Date</span><span class="detail-value">' + UI.escapeHtml(selectedRequest.required_units + " unit(s) by " + selectedRequest.required_date) + "</span></div>" +
        '<div class="detail-item"><span class="detail-label">Seeker Contact</span><span class="detail-value">' + UI.escapeHtml(selectedRequest.contact_number) + "</span></div>" +
        "</div>";

      await renderMatchingDonors();
      await renderHistory();
    }

    async function renderMatchingDonors() {
      if (!selectedRequest) return;
      const showAll = Boolean(includeAllCities && includeAllCities.checked);
      try {
        const res = await API.getMatchingDonors(selectedRequest.id, showAll);
        matchingDonors = res.donors || [];

        if (matchingDonors.length === 0) {
          donorsTbody.innerHTML =
            '<tr><td colspan="6"><div class="empty-state"><h3>No matching available donors in ' +
            UI.escapeHtml(selectedRequest.city) +
            '</h3><p>Try enabling "Include all cities" to search nearby potential donors.</p></div></td></tr>';
          return;
        }

        donorsTbody.innerHTML = matchingDonors
          .map(
            (d) =>
              "<tr>" +
              '<td class="fw-600">#' + d.id + "</td>" +
              "<td>" + UI.escapeHtml(d.donor_name) + "</td>" +
              "<td>" + UI.escapeHtml(d.phone) + "</td>" +
              "<td>" + UI.escapeHtml(d.city) + "</td>" +
              "<td>" + UI.escapeHtml(d.last_donation_date || "Unknown") + "</td>" +
              '<td><button type="button" class="btn btn-primary btn-sm" data-select-donor="' + d.id + '">Select Donor</button></td>' +
              "</tr>"
          )
          .join("");

        donorsTbody.querySelectorAll("[data-select-donor]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const donor = matchingDonors.find((d) => d.id === Number(btn.getAttribute("data-select-donor")));
            if (!donor) return;
            selectedRecordIdInput.value = String(donor.id);
            selectedDonorInput.value = donor.donor_name + " (" + donor.phone + " \u2014 " + donor.city + ")";
            Validation.clearFieldError(selectedDonorInput);
          });
        });
      } catch (err) {
        Toast.show("Donor Lookup Error", err.message, "error");
      }
    }

    async function renderHistory() {
      if (!selectedRequest) return;
      try {
        const res = await API.getCoordinations(selectedRequest.id);
        const logs = res.items || [];
        if (logs.length === 0) {
          historyTbody.innerHTML = '<tr><td colspan="6"><div class="empty-state"><h3>No coordination logs recorded yet</h3></div></td></tr>';
          return;
        }
        historyTbody.innerHTML = logs
          .map(
            (l) =>
              "<tr>" +
              '<td class="fw-600">' + UI.escapeHtml(l.donor_name) + "</td>" +
              "<td>" + UI.escapeHtml(l.donor_phone) + "</td>" +
              "<td>" + (l.donor_confirmation ? '<span class="badge badge-success">Confirmed</span>' : '<span class="badge badge-neutral">Pending</span>') + "</td>" +
              '<td><span class="badge ' + UI.getStatusBadgeClass(l.coordination_status) + '">' + UI.escapeHtml(l.coordination_status) + "</span></td>" +
              "<td>" + UI.escapeHtml(l.coordination_notes || "\u2014") + "</td>" +
              '<td><button type="button" class="btn btn-secondary btn-sm" data-edit-coord="' + l.id + '">Update</button></td>' +
              "</tr>"
          )
          .join("");

        historyTbody.querySelectorAll("[data-edit-coord]").forEach((btn) => {
          btn.addEventListener("click", () => {
            const log = logs.find((item) => item.id === Number(btn.getAttribute("data-edit-coord")));
            if (!log) return;
            Modal.open({
              title: "Update Coordination #" + log.id,
              bodyHtml:
                '<form id="editCoordForm" class="form-grid" novalidate>' +
                '<div class="form-group full-width"><label class="form-label" for="ecStatus">Coordination Status</label><select id="ecStatus" name="coordinationStatus" class="form-select">' +
                Config.BLOOD_GROUPS && ["Assigned", "Contacted", "Confirmed", "Declined", "Completed", "Cancelled"].map(
                  (s) => '<option value="' + s + '"' + (log.coordination_status === s ? " selected" : "") + ">" + s + "</option>"
                ).join("") +
                "</select></div>" +
                '<div class="form-group full-width"><label class="checkbox-field"><input type="checkbox" name="donorConfirmation"' + (log.donor_confirmation ? " checked" : "") + "><span>Donor confirmed availability</span></label></div>" +
                '<div class="form-group full-width"><label class="form-label" for="ecNotes">Notes</label><textarea id="ecNotes" name="coordinationNotes" class="form-textarea">' + UI.escapeHtml(log.coordination_notes || "") + "</textarea></div>" +
                "</form>",
              footerHtml:
                '<button type="button" class="btn btn-secondary" data-close-modal>Cancel</button>' +
                '<button type="button" class="btn btn-primary" data-save-coord>Save</button>',
              onMount: (el) => {
                el.querySelector("[data-close-modal]").addEventListener("click", () => Modal.close());
                const f = el.querySelector("#editCoordForm");
                el.querySelector("[data-save-coord]").addEventListener("click", async () => {
                  try {
                    await API.updateCoordination(log.id, {
                      coordination_status: f.coordinationStatus.value,
                      donor_confirmation: f.donorConfirmation.checked,
                      coordination_notes: f.coordinationNotes.value
                    });
                    Modal.close();
                    Toast.show("Coordination Updated", "Outreach record updated.", "success");
                    renderHistory();
                  } catch (err) {
                    Toast.show("Update Failed", err.message, "error");
                  }
                });
              }
            });
          });
        });
      } catch (err) {
        Toast.show("History Error", err.message, "error");
      }
    }

    reqSelect.addEventListener("change", onRequestChange);
    if (includeAllCities) includeAllCities.addEventListener("change", renderMatchingDonors);

    if (coordForm) {
      coordForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!selectedRequest) return;
        const recordId = Number(selectedRecordIdInput.value);
        if (!recordId) {
          Validation.showFieldError(selectedDonorInput, "Please select a donor from the matching list.");
          return;
        }

        try {
          await API.createCoordination({
            request_id: selectedRequest.id,
            blood_record_id: recordId,
            coordination_status: coordForm.coordStatus.value,
            donor_confirmation: coordForm.donorConfirmed.checked,
            coordination_notes: coordForm.coordNotes.value
          });
          Toast.show("Coordination Saved", "Donor coordination record saved.", "success");
          coordForm.coordNotes.value = "";
          renderHistory();
        } catch (err) {
          Toast.show("Coordination Error", err.message, "error");
        }
      });
    }

    if (markCompletedBtn) {
      markCompletedBtn.addEventListener("click", () => {
        if (!selectedRequest) return;
        Modal.confirm({
          title: "Mark Coordinated Request Completed",
          message: "Mark request " + selectedRequest.request_code + " for " + selectedRequest.patient_name + " as Completed?",
          confirmLabel: "Mark Completed",
          confirmClass: "btn-success",
          onConfirm: async () => {
            try {
              await API.completeAdminRequest(
                selectedRequest.id,
                "Donor coordination completed and confirmed."
              );
              Toast.show("Request Completed", selectedRequest.request_code + " marked as Completed.", "success");
              load();
            } catch (err) {
              Toast.show("Completion Blocked", err.message, "error");
            }
          }
        });
      });
    }

    load();
  }

  /* ========================================================================
     6. Contact Messages Module
     ======================================================================== */
  async function initAdminMessagesPage() {
    const tbody = document.getElementById("adminMessagesTbody");
    if (!tbody) return;

    const statusFilter = document.getElementById("msgStatusFilter");
    const paginationEl = document.getElementById("adminMessagesPagination");

    let currentMessages = [];
    let currentPage = 1;
    const pageSize = 8;

    function openMessageModal(msg) {
      Modal.open({
        title: "Contact Inquiry \u2014 #" + msg.id,
        bodyHtml:
          '<div class="detail-list">' +
          '<div class="detail-item"><span class="detail-label">Sender</span><span class="detail-value">' + UI.escapeHtml(msg.full_name) + "</span></div>" +
          '<div class="detail-item"><span class="detail-label">Date</span><span class="detail-value">' + UI.escapeHtml((msg.created_at || "").slice(0, 10)) + "</span></div>" +
          '<div class="detail-item"><span class="detail-label">Email</span><span class="detail-value">' + UI.escapeHtml(msg.email) + "</span></div>" +
          '<div class="detail-item"><span class="detail-label">Phone</span><span class="detail-value">' + UI.escapeHtml(msg.phone) + "</span></div>" +
          '<div class="detail-item full"><span class="detail-label">Subject</span><span class="detail-value">' + UI.escapeHtml(msg.subject) + "</span></div>" +
          '<div class="detail-item full"><span class="detail-label">Message</span><span class="detail-value">' + UI.escapeHtml(msg.message) + "</span></div>" +
          "</div>",
        footerHtml:
          '<button type="button" class="btn btn-secondary" data-close-modal>Close</button>' +
          '<button type="button" class="btn btn-success" data-mark-read>Mark as Read</button>',
        onMount: async (el) => {
          if (!msg.is_read) {
            try {
              await API.markAdminMessageRead(msg.id, true);
              loadAndRender();
            } catch (err) {
              // Ignore background read mark error
            }
          }
          el.querySelector("[data-close-modal]").addEventListener("click", () => Modal.close());
          el.querySelector("[data-mark-read]").addEventListener("click", async () => {
            await API.markAdminMessageRead(msg.id, true);
            Modal.close();
            Toast.show("Marked Read", "#" + msg.id + " marked as Read.", "success");
            loadAndRender();
          });
        }
      });
    }

    async function loadAndRender() {
      try {
        const st = statusFilter ? statusFilter.value : "";
        const data = await API.getAdminMessages({
          is_read: st,
          page: currentPage,
          per_page: pageSize
        });
        currentMessages = data.items || [];

        if (currentMessages.length === 0) {
          tbody.innerHTML = '<tr><td colspan="7"><div class="empty-state"><h3>No contact messages</h3></div></td></tr>';
        } else {
          tbody.innerHTML = currentMessages
            .map((m) => {
              const statusLabel = m.is_read ? "Read" : "Unread";
              return (
                "<tr>" +
                '<td class="fw-600">#' + m.id + "</td>" +
                "<td>" + UI.escapeHtml(m.full_name) + "</td>" +
                "<td>" + UI.escapeHtml(m.email) + "</td>" +
                "<td>" + UI.escapeHtml(m.subject) + "</td>" +
                "<td>" + UI.escapeHtml((m.created_at || "").slice(0, 10)) + "</td>" +
                '<td><span class="badge ' + UI.getStatusBadgeClass(statusLabel) + '">' + statusLabel + "</span></td>" +
                '<td><div class="table-actions">' +
                '<button type="button" class="btn btn-secondary btn-sm" data-view-msg="' + m.id + '">Read</button>' +
                '<button type="button" class="btn btn-danger-soft btn-sm" data-del-msg="' + m.id + '">Delete</button>' +
                "</div></td>" +
                "</tr>"
              );
            })
            .join("");

          tbody.querySelectorAll("[data-view-msg]").forEach((b) =>
            b.addEventListener("click", () => {
              const msg = currentMessages.find((m) => m.id === Number(b.getAttribute("data-view-msg")));
              if (msg) openMessageModal(msg);
            })
          );
          tbody.querySelectorAll("[data-del-msg]").forEach((b) =>
            b.addEventListener("click", () => {
              const msg = currentMessages.find((m) => m.id === Number(b.getAttribute("data-del-msg")));
              if (!msg) return;
              Modal.confirm({
                title: "Delete Contact Message",
                message: "Delete inquiry #" + msg.id + " from " + msg.full_name + "?",
                confirmLabel: "Delete",
                onConfirm: async () => {
                  await API.deleteAdminMessage(msg.id);
                  Toast.show("Message Deleted", "#" + msg.id + " removed.", "success");
                  loadAndRender();
                }
              });
            })
          );
        }

        UI.renderPagination(paginationEl, data.total || 0, currentPage, pageSize, (p) => {
          currentPage = p;
          loadAndRender();
        });
      } catch (err) {
        Toast.show("Messages Error", err.message, "error");
      }
    }

    if (statusFilter) {
      statusFilter.addEventListener("change", () => {
        currentPage = 1;
        loadAndRender();
      });
    }

    loadAndRender();
  }

  document.addEventListener("DOMContentLoaded", async () => {
    if (document.body.getAttribute("data-portal") !== "admin") return;
    const admin = await Auth.requireRole("admin");
    if (!admin) return;

    const topName = document.getElementById("topbarAdminName");
    if (topName) topName.textContent = admin.full_name;

    initAdminOverview();
    initManageUsersPage();
    initBloodRecordsPage();
    initAdminRequestsPage();
    initDonorCoordinationPage();
    initAdminMessagesPage();
  });
})(window);
