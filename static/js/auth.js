/**
 * LifeFlow Session-Based Authentication & Role Navigation
 * Uses Flask HTTP-only session cookies via /api/auth/* (no localStorage auth).
 */
(function (global) {
  "use strict";

  const LifeFlow = (global.LifeFlow = global.LifeFlow || {});
  const { Config, API, Validation } = LifeFlow;
  const { ROUTES } = Config;

  let currentSessionPromise = null;

  async function fetchCurrentSession(forceRefresh = false) {
    if (!currentSessionPromise || forceRefresh) {
      currentSessionPromise = API.getMe()
        .then((data) => ({
          authenticated: Boolean(data.authenticated),
          user: data.user || null
        }))
        .catch(() => ({ authenticated: false, user: null }));
    }
    return currentSessionPromise;
  }

  async function requireRole(expectedRole) {
    const sessionState = await fetchCurrentSession(true);
    if (!sessionState.authenticated || !sessionState.user) {
      global.location.replace(expectedRole === "admin" ? ROUTES.ADMIN_LOGIN : ROUTES.LOGIN);
      return null;
    }
    if (sessionState.user.role !== expectedRole) {
      global.location.replace(
        sessionState.user.role === "admin" ? ROUTES.ADMIN_DASHBOARD : ROUTES.USER_DASHBOARD
      );
      return null;
    }
    return sessionState.user;
  }

  async function logoutUser() {
    try {
      await API.logout();
    } catch (err) {
      // Proceed with redirect even if session already expired
    }
    currentSessionPromise = null;
    global.location.href = ROUTES.HOME;
  }

  function initPasswordToggles() {
    document.querySelectorAll("[data-toggle-password]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const targetId = btn.getAttribute("data-toggle-password");
        const input = document.getElementById(targetId);
        if (!input) return;
        const isHidden = input.type === "password";
        input.type = isHidden ? "text" : "password";
        btn.setAttribute("aria-label", isHidden ? "Hide password" : "Show password");
        btn.setAttribute("title", isHidden ? "Hide password" : "Show password");
        btn.innerHTML = isHidden ? LifeFlow.Icons.eyeOff : LifeFlow.Icons.eye;
      });
    });
  }

  function initRegisterPage() {
    const form = document.getElementById("registerForm");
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
      if (!Validation.isValidPhone(form.phone.value)) {
        Validation.showFieldError(form.phone, "Enter a valid phone number (10-15 digits).");
        valid = false;
      }
      if (!Validation.isValidEmail(form.email.value)) {
        Validation.showFieldError(form.email, "Enter a valid email address.");
        valid = false;
      }
      if (!Validation.isRequired(form.address.value)) {
        Validation.showFieldError(form.address, "Address is required.");
        valid = false;
      }
      if (!Validation.isRequired(form.city.value)) {
        Validation.showFieldError(form.city, "City is required.");
        valid = false;
      }
      if (!Validation.isRequired(form.bloodGroup.value)) {
        Validation.showFieldError(form.bloodGroup, "Please select your blood group.");
        valid = false;
      }
      if (!Validation.isValidPassword(form.password.value)) {
        Validation.showFieldError(
          form.password,
          "Password must be at least 8 characters with letters and numbers."
        );
        valid = false;
      }
      if (form.confirmPassword.value !== form.password.value || !Validation.isRequired(form.confirmPassword.value)) {
        Validation.showFieldError(form.confirmPassword, "Passwords do not match.");
        valid = false;
      }
      if (!form.acceptTerms.checked) {
        Validation.showFieldError(form.acceptTerms, "You must accept the terms and privacy notice.");
        valid = false;
      }

      if (!valid) return;

      const submitBtn = form.querySelector('button[type="submit"]');
      submitBtn.disabled = true;
      submitBtn.textContent = "Creating account...";

      try {
        await API.registerUser({
          full_name: form.fullName.value,
          phone: form.phone.value,
          email: form.email.value,
          address: form.address.value,
          city: form.city.value,
          blood_group: form.bloodGroup.value,
          password: form.password.value,
          confirm_password: form.confirmPassword.value,
          willing_to_donate: form.willingToDonate.checked
        });
        LifeFlow.Toast.show("Account Created", "Registration complete. Redirecting to login...", "success");
        setTimeout(() => {
          global.location.href = ROUTES.LOGIN + "?registered=1";
        }, 700);
      } catch (err) {
        LifeFlow.Toast.show("Registration Failed", err.message, "error");
        submitBtn.disabled = false;
        submitBtn.textContent = "Register";
      }
    });
  }

  function initUserLoginPage() {
    const form = document.getElementById("userLoginForm");
    if (!form) return;
    Validation.attachLiveValidation(form);

    const params = new URLSearchParams(global.location.search);
    if (params.get("registered") === "1") {
      const notice = document.getElementById("loginSuccessBanner");
      if (notice) notice.classList.remove("hidden");
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      Validation.clearFormErrors(form);

      let valid = true;
      if (!Validation.isValidEmail(form.email.value)) {
        Validation.showFieldError(form.email, "Enter a valid email address.");
        valid = false;
      }
      if (!Validation.isRequired(form.password.value)) {
        Validation.showFieldError(form.password, "Password is required.");
        valid = false;
      }
      if (!valid) return;

      const submitBtn = form.querySelector('button[type="submit"]');
      submitBtn.disabled = true;
      submitBtn.textContent = "Signing in...";

      try {
        const res = await API.loginUser(form.email.value, form.password.value);
        currentSessionPromise = Promise.resolve({ authenticated: true, user: res.user });
        LifeFlow.Toast.show("Welcome back", "Signed in as " + res.user.full_name, "success");

        const redirectTarget = params.get("redirect");
        setTimeout(() => {
          if (redirectTarget === "request-blood") {
            const nextParams = new URLSearchParams();
            const bg = params.get("blood_group") || params.get("bloodGroup");
            const city = params.get("city");
            if (bg) nextParams.set("blood_group", bg);
            if (city) nextParams.set("city", city);
            const qs = nextParams.toString();
            global.location.href = ROUTES.USER_REQUEST_BLOOD + (qs ? "?" + qs : "");
          } else {
            global.location.href = ROUTES.USER_DASHBOARD;
          }
        }, 400);
      } catch (err) {
        LifeFlow.Toast.show("Login Failed", err.message, "error");
        submitBtn.disabled = false;
        submitBtn.textContent = "Login";
      }
    });
  }

  function initAdminLoginPage() {
    const form = document.getElementById("adminLoginForm");
    if (!form) return;
    Validation.attachLiveValidation(form);

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      Validation.clearFormErrors(form);

      let valid = true;
      if (!Validation.isRequired(form.username.value)) {
        Validation.showFieldError(form.username, "Administrator email or username is required.");
        valid = false;
      }
      if (!Validation.isRequired(form.password.value)) {
        Validation.showFieldError(form.password, "Password is required.");
        valid = false;
      }
      if (!valid) return;

      const submitBtn = form.querySelector('button[type="submit"]');
      submitBtn.disabled = true;
      submitBtn.textContent = "Verifying...";

      try {
        const res = await API.loginAdmin(form.username.value, form.password.value);
        currentSessionPromise = Promise.resolve({ authenticated: true, user: res.user });
        LifeFlow.Toast.show("Admin Access Granted", "Redirecting to Admin Dashboard...", "success");
        setTimeout(() => {
          global.location.href = ROUTES.ADMIN_DASHBOARD;
        }, 400);
      } catch (err) {
        LifeFlow.Toast.show("Admin Login Failed", err.message, "error");
        submitBtn.disabled = false;
        submitBtn.textContent = "Login as Admin";
      }
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initPasswordToggles();
    initRegisterPage();
    initUserLoginPage();
    initAdminLoginPage();
  });

  LifeFlow.Auth = {
    fetchCurrentSession,
    requireRole,
    logoutUser
  };
})(window);
