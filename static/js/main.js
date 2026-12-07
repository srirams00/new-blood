/**
 * LifeFlow Global UI Utilities, Public Navbar, Home Page & Contact Page Logic
 */
(function (global) {
  "use strict";

  const LifeFlow = (global.LifeFlow = global.LifeFlow || {});
  const { Config, API, Auth, Validation } = LifeFlow;
  const { ROUTES } = Config;

  const Icons = {
    eye: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/></svg>',
    eyeOff: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/></svg>',
    close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>',
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
    droplet: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/></svg>'
  };

  function escapeHtml(str) {
    return String(str == null ? "" : str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function getUrgencyBadgeClass(urgency) {
    if (urgency === "Emergency") return "badge-danger";
    if (urgency === "Urgent") return "badge-warning";
    return "badge-info";
  }

  function getStatusBadgeClass(status) {
    switch (status) {
      case "Approved":
      case "Available":
      case "Active":
      case "Confirmed":
      case "Completed":
        return "badge-success";
      case "Pending":
      case "Limited":
      case "Contacted":
      case "Assigned":
      case "Unread":
        return "badge-warning";
      case "Rejected":
      case "Unavailable":
      case "Inactive":
      case "Declined":
      case "Cancelled":
        return "badge-danger";
      case "Read":
        return "badge-info";
      default:
        return "badge-neutral";
    }
  }

  /* -------------------- Toast Notifications -------------------- */
  const Toast = {
    getContainer() {
      let container = document.getElementById("lfToastContainer");
      if (!container) {
        container = document.createElement("div");
        container.id = "lfToastContainer";
        container.className = "toast-container";
        container.setAttribute("aria-live", "polite");
        document.body.appendChild(container);
      }
      return container;
    },
    show(title, message, type = "info") {
      const container = this.getContainer();
      const toast = document.createElement("div");
      toast.className = "toast toast--" + type;

      const body = document.createElement("div");
      body.className = "toast-body";
      const titleEl = document.createElement("div");
      titleEl.className = "toast-title";
      titleEl.textContent = title;
      const msgEl = document.createElement("div");
      msgEl.textContent = message;
      body.appendChild(titleEl);
      body.appendChild(msgEl);

      const closeBtn = document.createElement("button");
      closeBtn.type = "button";
      closeBtn.className = "toast-close";
      closeBtn.setAttribute("aria-label", "Dismiss notification");
      closeBtn.innerHTML = Icons.close;
      closeBtn.addEventListener("click", () => toast.remove());

      toast.appendChild(body);
      toast.appendChild(closeBtn);
      container.appendChild(toast);

      setTimeout(() => {
        if (toast.parentNode) toast.remove();
      }, 4500);
    }
  };

  /* -------------------- Modal & Confirmation Dialog -------------------- */
  const Modal = {
    open({ title, bodyHtml, footerHtml = "", onMount = null }) {
      this.close();
      const backdrop = document.createElement("div");
      backdrop.id = "lfActiveModal";
      backdrop.className = "modal-backdrop open";
      backdrop.setAttribute("role", "dialog");
      backdrop.setAttribute("aria-modal", "true");
      backdrop.innerHTML =
        '<div class="modal-dialog">' +
        '<div class="modal-header">' +
        '<h3 class="modal-title">' + escapeHtml(title) + "</h3>" +
        '<button type="button" class="modal-close" aria-label="Close modal">' + Icons.close + "</button>" +
        "</div>" +
        '<div class="modal-body">' + bodyHtml + "</div>" +
        (footerHtml ? '<div class="modal-footer">' + footerHtml + "</div>" : "") +
        "</div>";

      backdrop.querySelector(".modal-close").addEventListener("click", () => this.close());
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) this.close();
      });

      document.body.appendChild(backdrop);
      if (typeof onMount === "function") onMount(backdrop);
      return backdrop;
    },

    close() {
      const existing = document.getElementById("lfActiveModal");
      if (existing) existing.remove();
    },

    confirm({ title, message, confirmLabel = "Confirm", confirmClass = "btn-primary", onConfirm }) {
      const modal = this.open({
        title,
        bodyHtml: "<p>" + escapeHtml(message) + "</p>",
        footerHtml:
          '<button type="button" class="btn btn-secondary" data-modal-cancel>Cancel</button>' +
          '<button type="button" class="btn ' + confirmClass + '" data-modal-confirm>' + escapeHtml(confirmLabel) + "</button>",
        onMount: (el) => {
          el.querySelector("[data-modal-cancel]").addEventListener("click", () => this.close());
          el.querySelector("[data-modal-confirm]").addEventListener("click", async () => {
            await onConfirm();
            this.close();
          });
        }
      });
      return modal;
    }
  };

  /* -------------------- Pagination Helper -------------------- */
  function renderPagination(containerEl, totalItems, currentPage, pageSize, onPageChange) {
    if (!containerEl) return;
    const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
    if (totalItems <= pageSize) {
      containerEl.innerHTML = "";
      return;
    }
    const start = (currentPage - 1) * pageSize + 1;
    const end = Math.min(totalItems, currentPage * pageSize);

    let buttonsHtml =
      '<button type="button" class="page-btn" data-page="' + (currentPage - 1) + '"' +
      (currentPage === 1 ? " disabled" : "") + ">Prev</button>";

    for (let p = 1; p <= totalPages; p += 1) {
      buttonsHtml +=
        '<button type="button" class="page-btn' + (p === currentPage ? " active" : "") +
        '" data-page="' + p + '">' + p + "</button>";
    }

    buttonsHtml +=
      '<button type="button" class="page-btn" data-page="' + (currentPage + 1) + '"' +
      (currentPage === totalPages ? " disabled" : "") + ">Next</button>";

    containerEl.innerHTML =
      '<div class="pagination-bar">' +
      "<span>Showing " + start + "\u2013" + end + " of " + totalItems + " records</span>" +
      '<div class="pagination-controls">' + buttonsHtml + "</div>" +
      "</div>";

    containerEl.querySelectorAll("[data-page]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const nextPage = Number(btn.getAttribute("data-page"));
        if (nextPage >= 1 && nextPage <= totalPages && nextPage !== currentPage) {
          onPageChange(nextPage);
        }
      });
    });
  }

  /* -------------------- Public Navbar & Mobile Menu -------------------- */
  async function initPublicNavbar() {
    const navActions = document.getElementById("navAuthActions");
    if (navActions) {
      const sessionState = await Auth.fetchCurrentSession();
      if (sessionState.authenticated && sessionState.user && sessionState.user.role === "admin") {
        navActions.innerHTML =
          '<a href="' + ROUTES.ADMIN_DASHBOARD + '" class="btn btn-primary btn-sm">Dashboard</a>' +
          '<button type="button" class="btn btn-secondary btn-sm" id="navLogoutBtn">Logout</button>';
      } else if (sessionState.authenticated && sessionState.user && sessionState.user.role === "user") {
        navActions.innerHTML =
          '<a href="' + ROUTES.USER_DASHBOARD + '" class="btn btn-primary btn-sm">Dashboard</a>' +
          '<button type="button" class="btn btn-secondary btn-sm" id="navLogoutBtn">Logout</button>';
      } else {
        navActions.innerHTML =
          '<a href="' + ROUTES.ADMIN_LOGIN + '" class="btn btn-ghost btn-sm">Admin Login</a>' +
          '<a href="' + ROUTES.LOGIN + '" class="btn btn-secondary btn-sm">User Login</a>' +
          '<a href="' + ROUTES.REGISTER + '" class="btn btn-primary btn-sm">Register</a>';
      }

      const logoutBtn = document.getElementById("navLogoutBtn");
      if (logoutBtn) {
        logoutBtn.addEventListener("click", () => Auth.logoutUser());
      }
    }

    const navToggle = document.getElementById("navToggle");
    const navMenu = document.getElementById("navMenu");
    if (navToggle && navMenu) {
      navToggle.addEventListener("click", () => {
        const isOpen = navMenu.classList.toggle("open");
        navToggle.setAttribute("aria-expanded", String(isOpen));
      });
    }
  }

  /* -------------------- Dashboard Sidebar Toggle -------------------- */
  function initDashboardSidebar() {
    const sidebar = document.getElementById("dashboardSidebar");
    const toggleBtn = document.getElementById("sidebarToggleBtn");
    const backdrop = document.getElementById("sidebarBackdrop");

    if (!sidebar || !toggleBtn) return;

    function closeMobileSidebar() {
      sidebar.classList.remove("mobile-open");
      if (backdrop) backdrop.classList.remove("active");
    }

    const sidebarHeader = sidebar.querySelector(".sidebar-header");
    if (sidebarHeader && !sidebarHeader.querySelector(".sidebar-mobile-close")) {
      const closeBtn = document.createElement("button");
      closeBtn.type = "button";
      closeBtn.className = "sidebar-mobile-close";
      closeBtn.setAttribute("aria-label", "Close navigation drawer");
      closeBtn.innerHTML = Icons.close;
      closeBtn.addEventListener("click", closeMobileSidebar);
      sidebarHeader.appendChild(closeBtn);
    }

    function isMobileViewport() {
      return global.innerWidth <= 960;
    }

    toggleBtn.addEventListener("click", () => {
      if (isMobileViewport()) {
        const open = sidebar.classList.toggle("mobile-open");
        if (backdrop) backdrop.classList.toggle("active", open);
      } else {
        sidebar.classList.toggle("collapsed");
      }
    });

    if (backdrop) {
      backdrop.addEventListener("click", closeMobileSidebar);
    }

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && sidebar.classList.contains("mobile-open")) {
        closeMobileSidebar();
      }
    });

    document.querySelectorAll("[data-logout-btn]").forEach((btn) => {
      btn.addEventListener("click", () => Auth.logoutUser());
    });
  }

  /* -------------------- Home Page Initialization -------------------- */
  async function initHomePage() {
    const gridEl = document.getElementById("homeBloodGrid");
    if (!gridEl) return;

    try {
      const data = await API.getPublicStatistics();
      const countsByGroup = data.groups || {};
      const stats = data.statistics || {};

      gridEl.innerHTML = Config.BLOOD_GROUPS.map((bg) => {
        const count = countsByGroup[bg] || 0;
        const displayGroup = Config.formatBloodGroup(bg);
        const searchHref = ROUTES.SEARCH + "?blood_group=" + encodeURIComponent(bg);
        return (
          '<article class="blood-card">' +
          '<div class="blood-card-top">' +
          '<div class="blood-group-pill">' + escapeHtml(displayGroup) + "</div>" +
          '<span class="badge ' + (count > 0 ? "badge-success" : "badge-neutral") + '">' +
          (count > 0 ? "Potential Donors" : "None Listed") + "</span>" +
          "</div>" +
          "<div>" +
          '<div class="blood-count">' + count + "</div>" +
          '<div class="blood-count-label">Available donor record' + (count === 1 ? "" : "s") + "</div>" +
          "</div>" +
          '<a href="' + searchHref + '" class="btn btn-outline-primary btn-sm btn-block">View Availability</a>' +
          "</article>"
        );
      }).join("");

      const statUsers = document.getElementById("statRegisteredUsers");
      const statDonors = document.getElementById("statAvailableDonors");
      const statCompleted = document.getElementById("statCompletedRequests");
      const statCities = document.getElementById("statCitiesCovered");

      if (statUsers) statUsers.textContent = stats.registered_users ?? 0;
      if (statDonors) statDonors.textContent = stats.available_donors ?? 0;
      if (statCompleted) statCompleted.textContent = stats.completed_requests ?? 0;
      if (statCities) statCities.textContent = stats.cities_covered ?? 0;
    } catch (err) {
      gridEl.innerHTML = '<div class="alert alert-danger">Unable to load blood availability overview.</div>';
    }

    document.querySelectorAll(".faq-question").forEach((btn) => {
      btn.addEventListener("click", () => {
        const item = btn.closest(".faq-item");
        if (!item) return;
        const isOpen = item.classList.toggle("open");
        btn.setAttribute("aria-expanded", String(isOpen));
      });
    });
  }

  /* -------------------- Contact Page Initialization -------------------- */
  function initContactPage() {
    const form = document.getElementById("contactForm");
    if (!form) return;
    Validation.attachLiveValidation(form);

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      Validation.clearFormErrors(form);

      let valid = true;
      if (!Validation.isRequired(form.fullName.value)) {
        Validation.showFieldError(form.fullName, "Full name is required.");
        valid = false;
      }
      if (!Validation.isValidEmail(form.email.value)) {
        Validation.showFieldError(form.email, "Enter a valid email address.");
        valid = false;
      }
      if (!Validation.isValidPhone(form.phone.value)) {
        Validation.showFieldError(form.phone, "Enter a valid phone number.");
        valid = false;
      }
      if (!Validation.isRequired(form.subject.value)) {
        Validation.showFieldError(form.subject, "Subject is required.");
        valid = false;
      }
      if (!Validation.isRequired(form.message.value)) {
        Validation.showFieldError(form.message, "Please enter your message.");
        valid = false;
      }

      if (!valid) return;

      const submitBtn = form.querySelector('button[type="submit"]');
      submitBtn.disabled = true;
      submitBtn.textContent = "Sending...";

      try {
        await API.submitContactMessage({
          full_name: form.fullName.value,
          email: form.email.value,
          phone: form.phone.value,
          subject: form.subject.value,
          message: form.message.value
        });
        form.reset();
        const successBox = document.getElementById("contactSuccessAlert");
        if (successBox) successBox.classList.remove("hidden");
        Toast.show("Message Sent", "Your inquiry has been saved for administrator review.", "success");
      } catch (err) {
        Toast.show("Submission Error", err.message, "error");
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Send Message";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initPublicNavbar();
    initDashboardSidebar();
    initHomePage();
    initContactPage();
  });

  LifeFlow.Icons = Icons;
  LifeFlow.Toast = Toast;
  LifeFlow.Modal = Modal;
  LifeFlow.UI = {
    escapeHtml,
    getStatusBadgeClass,
    getUrgencyBadgeClass,
    renderPagination
  };
})(window);
