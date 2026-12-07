/**
 * LifeFlow User Dashboard & Profile Logic
 */
(function (global) {
  "use strict";

  const LifeFlow = (global.LifeFlow = global.LifeFlow || {});
  const { Config, API, Auth, Validation, UI, RequestsModule } = LifeFlow;

  function hydrateUserShell(user) {
    const nameEl = document.getElementById("topbarUserName");
    const avatarEl = document.getElementById("topbarUserAvatar");
    if (nameEl) nameEl.textContent = user.full_name;
    if (avatarEl) {
      const initials = user.full_name
        .split(" ")
        .map((p) => p[0])
        .slice(0, 2)
        .join("")
        .toUpperCase();
      avatarEl.textContent = initials || "U";
    }
  }

  async function initUserOverview(user) {
    const totalEl = document.getElementById("userStatTotal");
    if (!totalEl) return;

    const welcomeEl = document.getElementById("userWelcomeTitle");
    if (welcomeEl) {
      welcomeEl.textContent = "Welcome back, " + user.full_name;
    }

    try {
      const stats = await API.getUserDashboard();
      totalEl.textContent = stats.total_requests;
      document.getElementById("userStatPending").textContent = stats.pending_requests;
      document.getElementById("userStatApproved").textContent = stats.approved_requests;
      document.getElementById("userStatRejected").textContent = stats.rejected_requests;

      const completedEl = document.getElementById("userStatCompleted");
      if (completedEl) completedEl.textContent = stats.completed_requests;

      const recentTbody = document.getElementById("userRecentRequestsTbody");
      if (recentTbody) {
        const recent = stats.recent_requests || [];
        if (recent.length === 0) {
          recentTbody.innerHTML =
            '<tr><td colspan="6"><div class="empty-state"><h3>No requests yet</h3><p>Use Request Blood in the sidebar to submit your first request.</p></div></td></tr>';
        } else {
          recentTbody.innerHTML = recent
            .map(
              (r) =>
                '<tr class="' + (r.urgency_level === "Emergency" ? "row-emergency" : "") + '">' +
                '<td class="fw-600">' + UI.escapeHtml(r.request_code) + "</td>" +
                '<td><span class="badge badge-blood">' + UI.escapeHtml(Config.formatBloodGroup(r.blood_group)) + "</span></td>" +
                "<td>" + UI.escapeHtml(r.hospital_name) + "</td>" +
                "<td>" + UI.escapeHtml(r.required_date) + "</td>" +
                '<td><span class="badge ' + UI.getUrgencyBadgeClass(r.urgency_level) + '">' + UI.escapeHtml(r.urgency_level) + "</span></td>" +
                '<td><span class="badge ' + UI.getStatusBadgeClass(r.status) + '">' + UI.escapeHtml(r.status) + "</span></td>" +
                "</tr>"
            )
            .join("");
        }
      }
    } catch (err) {
      LifeFlow.Toast.show("Dashboard Error", err.message, "error");
    }
  }

  async function initProfilePage() {
    const form = document.getElementById("userProfileForm");
    if (!form) return;

    Validation.attachLiveValidation(form);

    try {
      const res = await API.getProfile();
      const profile = res.profile;
      form.fullName.value = profile.full_name || "";
      form.email.value = profile.email || "";
      form.phone.value = profile.phone || "";
      form.address.value = profile.address || "";
      form.city.value = profile.city || "";
      form.bloodGroup.value = Config.normalizeBloodGroup(profile.blood_group);
      form.willingToDonate.checked = Boolean(profile.willing_to_donate);
    } catch (err) {
      LifeFlow.Toast.show("Profile Error", err.message, "error");
    }

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      Validation.clearFormErrors(form);

      let valid = true;
      if (!Validation.isRequired(form.fullName.value)) {
        Validation.showFieldError(form.fullName, "Name is required.");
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
      if (!Validation.isRequired(form.address.value)) {
        Validation.showFieldError(form.address, "Address is required.");
        valid = false;
      }
      if (!Validation.isRequired(form.city.value)) {
        Validation.showFieldError(form.city, "City is required.");
        valid = false;
      }
      if (!Validation.isRequired(form.bloodGroup.value)) {
        Validation.showFieldError(form.bloodGroup, "Select your blood group.");
        valid = false;
      }
      if (!valid) return;

      const submitBtn = form.querySelector('button[type="submit"]');
      submitBtn.disabled = true;
      submitBtn.textContent = "Saving changes...";

      try {
        const res = await API.updateProfile({
          full_name: form.fullName.value,
          email: form.email.value,
          phone: form.phone.value,
          address: form.address.value,
          city: form.city.value,
          blood_group: form.bloodGroup.value,
          willing_to_donate: form.willingToDonate.checked
        });
        hydrateUserShell(res.profile);
        LifeFlow.Toast.show("Profile Updated", "Your account details have been saved.", "success");
      } catch (err) {
        LifeFlow.Toast.show("Update Failed", err.message, "error");
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = "Save Profile Changes";
      }
    });

    const pwdForm = document.getElementById("changePasswordForm");
    if (pwdForm) {
      Validation.attachLiveValidation(pwdForm);
      pwdForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        Validation.clearFormErrors(pwdForm);

        let valid = true;
        if (!Validation.isRequired(pwdForm.currentPassword.value)) {
          Validation.showFieldError(pwdForm.currentPassword, "Current password is required.");
          valid = false;
        }
        if (!Validation.isValidPassword(pwdForm.newPassword.value)) {
          Validation.showFieldError(
            pwdForm.newPassword,
            "New password must be at least 8 characters with letters and numbers."
          );
          valid = false;
        }
        if (pwdForm.confirmNewPassword.value !== pwdForm.newPassword.value) {
          Validation.showFieldError(pwdForm.confirmNewPassword, "New passwords do not match.");
          valid = false;
        }
        if (!valid) return;

        const btn = pwdForm.querySelector('button[type="submit"]');
        btn.disabled = true;
        btn.textContent = "Updating password...";

        try {
          await API.changePassword({
            current_password: pwdForm.currentPassword.value,
            new_password: pwdForm.newPassword.value,
            confirm_password: pwdForm.confirmNewPassword.value
          });
          pwdForm.reset();
          LifeFlow.Toast.show("Password Updated", "Your password has been changed.", "success");
        } catch (err) {
          LifeFlow.Toast.show("Password Error", err.message, "error");
        } finally {
          btn.disabled = false;
          btn.textContent = "Update Password";
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", async () => {
    const isUserPage = document.body.getAttribute("data-portal") === "user";
    if (!isUserPage) return;

    const user = await Auth.requireRole("user");
    if (!user) return;

    hydrateUserShell(user);
    initUserOverview(user);
    initProfilePage();
    RequestsModule.initBloodRequestFormPage(user);
    RequestsModule.initMyRequestsPage(user);
  });
})(window);
