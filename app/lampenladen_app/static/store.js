"use strict";
// Shared state, API access, translations and formatting.

const store = Vue.reactive({
  lang: "en",
  messages: { en: {}, de: {} },
  user: null,
  cart: [],
  route: { path: "/", query: new URLSearchParams() },
});

function readStorage(key, fallback) {
  try {
    const value = JSON.parse(localStorage.getItem(key));
    return value === null ? fallback : value;
  } catch {
    return fallback;
  }
}

function writeStorage(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch {
    // Storage may be blocked. The shop still works until the page reloads.
  }
}

function t(key) {
  return store.messages[store.lang][key] || store.messages.en[key] || key;
}

function errorText(error) {
  const key = "error." + error.code;
  return key in store.messages.en ? t(key) : t("error.server_error");
}

function money(cents) {
  const locale = store.lang === "de" ? "de-DE" : "en-IE";
  return new Intl.NumberFormat(locale, { style: "currency", currency: "EUR" }).format(cents / 100);
}

function date(iso) {
  const locale = store.lang === "de" ? "de-DE" : "en-GB";
  return new Date(iso).toLocaleDateString(locale, { year: "numeric", month: "long", day: "numeric" });
}

function setLanguage(lang) {
  store.lang = lang === "de" ? "de" : "en";
  document.documentElement.lang = store.lang;
  writeStorage("lang", store.lang);
}

async function api(path, options = {}) {
  const request = { method: options.method || "GET", headers: {} };
  if (options.body) {
    request.headers["Content-Type"] = "application/json";
    request.body = JSON.stringify(options.body);
  }
  let response;
  try {
    response = await fetch("/api" + path, request);
  } catch {
    throw Object.assign(new Error("network"), { code: "network" });
  }
  // A WAF may answer with an HTML block page instead of JSON.
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401) store.user = null;
    const code = data.error || "server_error";
    throw Object.assign(new Error(code), { code });
  }
  return data;
}

function loadCart() {
  const saved = readStorage("cart", []);
  store.cart = Array.isArray(saved)
    ? saved.filter((i) => i && Number.isInteger(i.product_id) && Number.isInteger(i.quantity))
    : [];
}

function setQuantity(productId, quantity) {
  const amount = Math.min(10, Math.max(0, Math.trunc(Number(quantity)) || 0));
  const line = store.cart.find((i) => i.product_id === productId);
  if (amount === 0) store.cart = store.cart.filter((i) => i.product_id !== productId);
  else if (line) line.quantity = amount;
  else store.cart.push({ product_id: productId, quantity: amount });
  writeStorage("cart", store.cart);
}

function addToCart(productId) {
  const line = store.cart.find((i) => i.product_id === productId);
  setQuantity(productId, (line ? line.quantity : 0) + 1);
}

function clearCart() {
  store.cart = [];
  writeStorage("cart", store.cart);
}

function go(path) {
  location.hash = "#" + path;
  readRoute(); // Do not wait for hashchange, or a login redirect could win.
}

function readRoute() {
  const [path, query] = (location.hash.slice(1) || "/").split(/\?(.*)/s);
  store.route = { path, query: new URLSearchParams(query || "") };
}
