const API_ROOT = "/api";
let csrfToken = "";

function readCookie(name) {
  const prefix = `${name}=`;
  const item = document.cookie.split("; ").find((cookie) => cookie.startsWith(prefix));
  return item ? decodeURIComponent(item.slice(prefix.length)) : "";
}

async function getCsrfToken() {
  const cookieToken = readCookie("minicrm_csrf");
  if (cookieToken) {
    csrfToken = cookieToken;
    return csrfToken;
  }
  const response = await fetch(`${API_ROOT}/auth/csrf`, { credentials: "include" });
  if (!response.ok) throw new Error("Could not initialize a secure session.");
  const body = await response.json();
  csrfToken = body.csrf_token;
  return csrfToken;
}

export async function api(path, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = new Headers(options.headers || {});
  const request = { method, headers, credentials: "include" };

  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && options.csrf !== false) {
    headers.set("X-CSRF-Token", await getCsrfToken());
  }
  if (options.body !== undefined) {
    if (options.body instanceof FormData) {
      request.body = options.body;
    } else {
      headers.set("Content-Type", "application/json");
      request.body = JSON.stringify(options.body);
    }
  }

  const response = await fetch(`${API_ROOT}${path}`, request);
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try {
      const error = await response.json();
      if (typeof error.detail === "string") message = error.detail;
      else if (Array.isArray(error.detail)) message = error.detail.map((item) => item.msg).join(", ");
    } catch {
      // Retain the HTTP status message for non-JSON responses.
    }
    const failure = new Error(message);
    failure.status = response.status;
    throw failure;
  }
  if (response.status === 204) return null;
  return response.json();
}

export function formatDate(value, options = { month: "short", day: "numeric", year: "numeric" }) {
  if (!value) return "—";
  return new Intl.DateTimeFormat(undefined, options).format(new Date(value));
}

export function formatDateTime(value) {
  if (!value) return "—";
  return new Intl.DateTimeFormat(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}
