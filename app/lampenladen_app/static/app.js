"use strict";
// Routing and page frame.

const routes = [
  { pattern: /^\/$/, view: "Shop", key: "shop" },
  { pattern: /^\/product\/(\d+)$/, view: "Product" },
  { pattern: /^\/cart$/, view: "Cart" },
  { pattern: /^\/checkout$/, view: "Checkout", login: true },
  { pattern: /^\/login$/, view: "Login" },
  { pattern: /^\/register$/, view: "Register" },
  { pattern: /^\/forgot$/, view: "Forgot" },
  { pattern: /^\/reset$/, view: "Reset" },
  { pattern: /^\/account$/, view: "Account", login: true },
  { pattern: /^\/orders$/, view: "Orders", login: true },
  { pattern: /^\/orders\/(\d+)$/, view: "Order", login: true },
  { pattern: /^\/admin$/, view: "Admin", login: true },
];

const App = {
  components: { FormError },
  setup() {
    const search = ref("");
    const page = computed(() => {
      const path = store.route.path;
      for (const route of routes) {
        const match = path.match(route.pattern);
        if (!match) continue;
        if (route.login && !store.user) return { view: views.Login, key: "login", props: {}, next: path };
        return { view: views[route.view], key: route.key || path, props: match[1] ? { id: match[1] } : {} };
      }
      return { view: views.NotFound, key: "404", props: {} };
    });
    // Protected pages show the login form and remember where to go next.
    watch(page, (value) => {
      if (value.next) location.replace("#/login?next=" + encodeURIComponent(value.next));
    }, { immediate: true });
    const { state: logoutState, run } = useAction();
    watch(() => store.route, (route) => {
      search.value = route.query.get("q") || "";
      logoutState.error = "";
    }, { immediate: true });
    const logout = () => run(async () => {
      await api("/logout", { method: "POST", body: {} });
      store.user = null;
      go("/");
    });
    const cartCount = computed(() => store.cart.reduce((sum, i) => sum + i.quantity, 0));
    const submitSearch = () => {
      const q = search.value.trim();
      go(q ? "/?q=" + encodeURIComponent(q) : "/");
    };
    return { search, page, cartCount, submitSearch, logout, logoutState, setLanguage, t, store };
  },
  template: `
    <p class="banner">{{ t("banner") }}</p>
    <header class="top">
      <a class="logo" href="#/">lampenladen</a>
      <form class="search" role="search" @submit.prevent="submitSearch">
        <input type="search" v-model="search" :aria-label="t('search.label')" :placeholder="t('search.label')" maxlength="200">
        <button class="secondary">{{ t("search.button") }}</button>
      </form>
      <nav>
        <a href="#/cart">{{ t("nav.cart") }}<span v-if="cartCount" class="count">{{ cartCount }}</span></a>
        <template v-if="store.user">
          <a href="#/orders">{{ t("nav.orders") }}</a>
          <a href="#/account">{{ t("nav.account") }}</a>
          <a v-if="store.user.is_admin" href="#/admin">{{ t("nav.admin") }}</a>
        </template>
        <a v-else href="#/login">{{ t("nav.login") }}</a>
        <span class="languages" role="group" :aria-label="t('nav.language')">
          <button v-for="l in ['en', 'de']" :key="l" type="button" :lang="l" :aria-pressed="store.lang === l ? 'true' : 'false'" @click="setLanguage(l)">{{ l.toUpperCase() }}</button>
        </span>
        <button v-if="store.user" type="button" class="danger" :disabled="logoutState.busy" @click="logout">{{ t("login.logout") }}</button>
      </nav>
    </header>
    <main><form-error :code="logoutState.error"></form-error><component :is="page.view" :key="page.key" v-bind="page.props"></component></main>`,
};

async function start() {
  const load = (lang) => fetch("/static/i18n/" + lang + ".json").then((r) => r.json());
  [store.messages.en, store.messages.de] = await Promise.all([load("en"), load("de")]);
  setLanguage(readStorage("lang", "en"));
  loadCart();
  readRoute();
  window.addEventListener("hashchange", () => { readRoute(); window.scrollTo(0, 0); });
  store.user = await api("/me").then((data) => data.user, () => null);
  Vue.createApp(App).mount("#app");
}

start();
