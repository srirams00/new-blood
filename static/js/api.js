/**
 * LifeFlow Centralized Fetch API Client
 * Communicates with Flask REST endpoints using session cookies and CSRF tokens.
 */
(function (global) {
  "use strict";

  const LifeFlow = (global.LifeFlow = global.LifeFlow || {});
  const { ENDPOINTS, ROUTES } = LifeFlow.Config;

  let cachedCsrfToken = "";

  function getCsrfToken() {
    if (cachedCsrfToken) return cachedCsrfToken;
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta && meta.getAttribute("content")) {
      cachedCsrfToken = meta.getAttribute("content");
      return cachedCsrfToken;
    }
    return "";
  }

  function setCsrfToken(token) {
    if (!token) return;
    cachedCsrfToken = token;
    const meta = document.querySelector('meta[name="csrf-token"]');
    if (meta) meta.setAttribute("content", token);
  }

  function buildQueryString(paramsObj) {
    const params = new URLSearchParams();
    Object.entries(paramsObj || {}).forEach(([key, val]) => {
      if (val !== undefined && val !== null && String(val) !== "") {
        params.set(key, String(val));
      }
    });
    const qs = params.toString();
    return qs ? "?" + qs : "";
  }

  async function request(method, url, bodyData = null, options = {}) {
    const upperMethod = method.toUpperCase();
    const headers = {
      Accept: "application/json"
    };

    if (bodyData !== null) {
      headers["Content-Type"] = "application/json";
    }

    if (["POST", "PUT", "PATCH", "DELETE"].includes(upperMethod)) {
      const token = getCsrfToken();
      if (token) {
        headers["X-CSRFToken"] = token;
      }
    }

    const response = await fetch(url, {
      method: upperMethod,
      credentials: "same-origin",
      headers,
      body: bodyData !== null ? JSON.stringify(bodyData) : undefined
    });

    const payload = await response.json().catch(() => ({
      success: false,
      message: "Unexpected server response."
    }));

    if (payload && payload.data && payload.data.csrf_token) {
      setCsrfToken(payload.data.csrf_token);
    }

    if (response.status === 401 && !options.skipAuthRedirect) {
      const path = global.location.pathname;
      if (path.startsWith("/admin/") && path !== ROUTES.ADMIN_LOGIN) {
        global.location.replace(ROUTES.ADMIN_LOGIN);
      } else if (path.startsWith("/user/")) {
        global.location.replace(ROUTES.LOGIN);
      }
    }

    if (!response.ok || payload.success === false) {
      const error = new Error(payload.message || "Request failed (" + response.status + ")");
      error.status = response.status;
      error.errors = payload.errors || {};
      throw error;
    }

    return payload.data;
  }

  LifeFlow.API = {
    get: (url, opts) => request("GET", url, null, opts),
    post: (url, data, opts) => request("POST", url, data, opts),
    put: (url, data, opts) => request("PUT", url, data, opts),
    patch: (url, data, opts) => request("PATCH", url, data, opts),
    del: (url, opts) => request("DELETE", url, null, opts),

    /* -------------------- Authentication -------------------- */
    getMe: () => request("GET", ENDPOINTS.AUTH_ME, null, { skipAuthRedirect: true }),
    registerUser: (payload) => request("POST", ENDPOINTS.AUTH_REGISTER, payload, { skipAuthRedirect: true }),
    loginUser: (email, password) =>
      request("POST", ENDPOINTS.AUTH_LOGIN, { email, password }, { skipAuthRedirect: true }),
    loginAdmin: (identifier, password) =>
      request("POST", ENDPOINTS.AUTH_ADMIN_LOGIN, { identifier, password }, { skipAuthRedirect: true }),
    logout: () => request("POST", ENDPOINTS.AUTH_LOGOUT, {}, { skipAuthRedirect: true }),
    changePassword: (payload) => request("POST", ENDPOINTS.AUTH_CHANGE_PASSWORD, payload),

    /* -------------------- Public Search & Statistics -------------------- */
    getPublicStatistics: () => request("GET", ENDPOINTS.PUBLIC_STATISTICS, null, { skipAuthRedirect: true }),
    searchAvailableBlood: (filters = {}) =>
      request("GET", ENDPOINTS.BLOOD_SEARCH + buildQueryString(filters), null, { skipAuthRedirect: true }),

    /* -------------------- User Portal -------------------- */
    getUserDashboard: () => request("GET", ENDPOINTS.USER_DASHBOARD),
    getProfile: () => request("GET", ENDPOINTS.USER_PROFILE),
    updateProfile: (payload) => request("PUT", ENDPOINTS.USER_PROFILE, payload),
    getMyRequests: (filters = {}) =>
      request("GET", ENDPOINTS.REQUESTS_MY + buildQueryString(filters)),
    getMyRequestById: (id) => request("GET", ENDPOINTS.REQUESTS_MY + "/" + id),
    createBloodRequest: (payload) => request("POST", ENDPOINTS.REQUESTS, payload),

    /* -------------------- Admin Portal -------------------- */
    getAdminDashboard: () => request("GET", ENDPOINTS.ADMIN_DASHBOARD),
    getAdminUsers: (filters = {}) =>
      request("GET", ENDPOINTS.ADMIN_USERS + buildQueryString(filters)),
    getAdminUserById: (id) => request("GET", ENDPOINTS.ADMIN_USERS + "/" + id),
    updateAdminUser: (id, payload) => request("PUT", ENDPOINTS.ADMIN_USERS + "/" + id, payload),
    toggleAdminUserStatus: (id, isActive) =>
      request("PATCH", ENDPOINTS.ADMIN_USERS + "/" + id + "/status", { is_active: isActive }),
    deleteAdminUser: (id) => request("DELETE", ENDPOINTS.ADMIN_USERS + "/" + id),

    getAdminBloodRecords: (filters = {}) =>
      request("GET", ENDPOINTS.ADMIN_BLOOD_RECORDS + buildQueryString(filters)),
    createAdminBloodRecord: (payload) => request("POST", ENDPOINTS.ADMIN_BLOOD_RECORDS, payload),
    updateAdminBloodRecord: (id, payload) =>
      request("PUT", ENDPOINTS.ADMIN_BLOOD_RECORDS + "/" + id, payload),
    updateAdminBloodAvailability: (id, availabilityStatus) =>
      request("PATCH", ENDPOINTS.ADMIN_BLOOD_RECORDS + "/" + id + "/availability", {
        availability_status: availabilityStatus
      }),
    deleteAdminBloodRecord: (id) => request("DELETE", ENDPOINTS.ADMIN_BLOOD_RECORDS + "/" + id),

    getAdminRequests: (filters = {}) =>
      request("GET", ENDPOINTS.ADMIN_REQUESTS + buildQueryString(filters)),
    getAdminRequestById: (id) => request("GET", ENDPOINTS.ADMIN_REQUESTS + "/" + id),
    approveAdminRequest: (id, adminResponse) =>
      request("PATCH", ENDPOINTS.ADMIN_REQUESTS + "/" + id + "/approve", {
        admin_response: adminResponse
      }),
    rejectAdminRequest: (id, rejectionReason, adminResponse) =>
      request("PATCH", ENDPOINTS.ADMIN_REQUESTS + "/" + id + "/reject", {
        rejection_reason: rejectionReason,
        admin_response: adminResponse
      }),
    completeAdminRequest: (id, adminResponse) =>
      request("PATCH", ENDPOINTS.ADMIN_REQUESTS + "/" + id + "/complete", {
        admin_response: adminResponse
      }),

    getMatchingDonors: (requestId, includeAllCities = false) =>
      request(
        "GET",
        ENDPOINTS.ADMIN_REQUESTS +
          "/" +
          requestId +
          "/matching-donors" +
          buildQueryString({ include_all_cities: includeAllCities ? "1" : "0" })
      ),
    createCoordination: (payload) => request("POST", ENDPOINTS.ADMIN_COORDINATION, payload),
    getCoordinations: (requestId = "") =>
      request(
        "GET",
        ENDPOINTS.ADMIN_COORDINATION + buildQueryString({ request_id: requestId })
      ),
    updateCoordination: (id, payload) =>
      request("PATCH", ENDPOINTS.ADMIN_COORDINATION + "/" + id, payload),

    /* -------------------- Contact Messages -------------------- */
    submitContactMessage: (payload) =>
      request("POST", ENDPOINTS.CONTACT, payload, { skipAuthRedirect: true }),
    getAdminMessages: (filters = {}) =>
      request("GET", ENDPOINTS.ADMIN_MESSAGES + buildQueryString(filters)),
    markAdminMessageRead: (id, isRead = true) =>
      request("PATCH", ENDPOINTS.ADMIN_MESSAGES + "/" + id + "/read", { is_read: isRead }),
    deleteAdminMessage: (id) => request("DELETE", ENDPOINTS.ADMIN_MESSAGES + "/" + id)
  };
})(window);
