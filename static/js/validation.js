/**
 * LifeFlow Form Validation Helpers
 */
(function (global) {
  "use strict";

  const LifeFlow = (global.LifeFlow = global.LifeFlow || {});

  function isRequired(value) {
    return String(value || "").trim().length > 0;
  }

  function isValidEmail(email) {
    return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(email || "").trim());
  }

  function isValidPhone(phone) {
    const digits = String(phone || "").replace(/[\s\-()+]/g, "");
    return /^[0-9]{10,15}$/.test(digits);
  }

  function isValidPassword(password) {
    const pwd = String(password || "");
    return pwd.length >= 8 && /[A-Za-z]/.test(pwd) && /[0-9]/.test(pwd);
  }

  function showFieldError(fieldEl, message) {
    if (!fieldEl) return;
    fieldEl.classList.add("is-invalid");
    const group = fieldEl.closest(".form-group") || fieldEl.parentElement;
    if (!group) return;
    const errorEl = group.querySelector(".form-error");
    if (errorEl) {
      errorEl.textContent = message;
    }
  }

  function clearFieldError(fieldEl) {
    if (!fieldEl) return;
    fieldEl.classList.remove("is-invalid");
    const group = fieldEl.closest(".form-group") || fieldEl.parentElement;
    if (!group) return;
    const errorEl = group.querySelector(".form-error");
    if (errorEl) {
      errorEl.textContent = "";
    }
  }

  function clearFormErrors(form) {
    if (!form) return;
    form.querySelectorAll(".is-invalid").forEach((el) => el.classList.remove("is-invalid"));
    form.querySelectorAll(".form-error").forEach((el) => {
      el.textContent = "";
    });
  }

  function attachLiveValidation(form) {
    if (!form) return;
    form.querySelectorAll("input, select, textarea").forEach((el) => {
      const eventName = el.type === "checkbox" || el.tagName === "SELECT" ? "change" : "input";
      el.addEventListener(eventName, () => clearFieldError(el));
    });
  }

  LifeFlow.Validation = {
    isRequired,
    isValidEmail,
    isValidPhone,
    isValidPassword,
    showFieldError,
    clearFieldError,
    clearFormErrors,
    attachLiveValidation
  };
})(window);
