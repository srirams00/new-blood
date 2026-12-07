/**
 * LifeFlow Frontend Configuration & Constants
 * Connected to Flask + SQLite REST Backend.
 */
(function (global) {
  "use strict";

  const LifeFlow = (global.LifeFlow = global.LifeFlow || {});

  const BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

  const DISPLAY_BLOOD_GROUP = {
    "A+": "A+",
    "A-": "A\u2212",
    "B+": "B+",
    "B-": "B\u2212",
    "AB+": "AB+",
    "AB-": "AB\u2212",
    "O+": "O+",
    "O-": "O\u2212"
  };

  function normalizeBloodGroup(value) {
    if (!value) return "";
    return String(value).trim().toUpperCase().replace(/\u2212/g, "-");
  }

  function formatBloodGroup(value) {
    const norm = normalizeBloodGroup(value);
    return DISPLAY_BLOOD_GROUP[norm] || value || "";
  }

  LifeFlow.Config = {
    APP_NAME: "LifeFlow",
    ROUTES: {
      HOME: "/",
      SEARCH: "/search",
      ABOUT: "/about",
      CONTACT: "/contact",
      LOGIN: "/login",
      REGISTER: "/register",
      ADMIN_LOGIN: "/admin/login",
      USER_DASHBOARD: "/user/dashboard",
      USER_REQUEST_BLOOD: "/user/request-blood",
      USER_MY_REQUESTS: "/user/my-requests",
      USER_PROFILE: "/user/profile",
      ADMIN_DASHBOARD: "/admin/dashboard",
      ADMIN_USERS: "/admin/users",
      ADMIN_BLOOD_RECORDS: "/admin/blood-records",
      ADMIN_REQUESTS: "/admin/requests",
      ADMIN_COORDINATION: "/admin/donor-coordination",
      ADMIN_MESSAGES: "/admin/messages"
    },
    ENDPOINTS: {
      AUTH_LOGIN: "/api/auth/login",
      AUTH_REGISTER: "/api/auth/register",
      AUTH_ADMIN_LOGIN: "/api/auth/admin/login",
      AUTH_ME: "/api/auth/me",
      AUTH_LOGOUT: "/api/auth/logout",
      AUTH_CHANGE_PASSWORD: "/api/auth/change-password",
      BLOOD_GROUPS: "/api/blood/groups",
      BLOOD_SEARCH: "/api/blood/search",
      BLOOD_CITIES: "/api/blood/cities",
      PUBLIC_STATISTICS: "/api/public/statistics",
      USER_DASHBOARD: "/api/user/dashboard",
      USER_PROFILE: "/api/user/profile",
      USER_REQUESTS: "/api/user/requests",
      REQUESTS: "/api/requests",
      REQUESTS_MY: "/api/requests/my",
      ADMIN_DASHBOARD: "/api/admin/dashboard",
      ADMIN_USERS: "/api/admin/users",
      ADMIN_BLOOD_RECORDS: "/api/admin/blood-records",
      ADMIN_REQUESTS: "/api/admin/requests",
      ADMIN_COORDINATION: "/api/admin/coordination",
      CONTACT: "/api/contact",
      ADMIN_MESSAGES: "/api/admin/messages"
    },
    BLOOD_GROUPS,
    normalizeBloodGroup,
    formatBloodGroup
  };
})(window);
