"use strict";
// One component per page. Templates are compiled by Vue in the browser.

const { computed, reactive, ref, watch, onMounted } = Vue;
const views = {};

// Runs an async form action and tracks its busy and error state.
function useAction() {
  const state = reactive({ busy: false, error: "" });
  async function run(action) {
    if (state.busy) return;
    state.busy = true;
    state.error = "";
    try {
      await action();
    } catch (error) {
      state.error = error.code || "server_error";
      if (!error.code) console.error(error);
    } finally {
      state.busy = false;
    }
  }
  return { state, run };
}

const FormError = {
  props: ["code"],
  setup: () => ({ errorText }),
  template: `<p v-if="code" class="error" role="alert">{{ errorText({ code }) }}</p>`,
};

const LampArt = {
  props: ["product"],
  setup: () => ({ store }),
  template: `
    <div class="art">
      <img v-if="product.image_url" :src="product.image_url" :alt="product.name[store.lang]">
      <svg v-else viewBox="0 0 200 200" role="img" :aria-label="product.name[store.lang]">
        <g v-if="product.shape === 'pendant'">
          <path class="glow" d="M58 112h84l44 88H14z"/>
          <path class="metal" d="M99 0h2v62h-2z"/>
          <path :fill="product.colour" d="M86 62h28l30 50H56z"/>
          <ellipse class="bulb" cx="100" cy="112" rx="20" ry="7"/>
        </g>
        <g v-else-if="product.shape === 'globe'">
          <circle class="glow" cx="100" cy="98" r="84"/>
          <circle :fill="product.colour" cx="100" cy="98" r="48"/>
          <circle class="bulb" cx="100" cy="98" r="30"/>
          <path class="wood" d="M74 144h52l6 14H68z"/>
        </g>
        <g v-else-if="product.shape === 'floor'">
          <path class="glow" d="M66 76h68l40 124H26z"/>
          <path class="metal" d="M98 76h4v108h-4zM74 184h52v6H74z"/>
          <path :fill="product.colour" d="M80 26h40l16 50H64z"/>
          <ellipse class="bulb" cx="100" cy="76" rx="24" ry="5"/>
        </g>
        <g v-else-if="product.shape === 'desk'">
          <path class="glow" d="M116 82l46-14 38 122H92z"/>
          <path class="metal-line" d="M62 176L48 104l72-58"/>
          <path class="metal" d="M36 174h54v10H36z"/>
          <path :fill="product.colour" d="M112 36l24-8 30 38-54 18z"/>
          <ellipse class="bulb" cx="139" cy="75" rx="18" ry="6" transform="rotate(-18 139 75)"/>
        </g>
        <g v-else-if="product.shape === 'string'">
          <path class="metal-line thin" d="M0 52q50 58 100 22t100 14"/>
          <g v-for="(p, i) in [[22, 78], [58, 98], [100, 82], [142, 78], [180, 92]]" :key="i">
            <circle class="glow" :cx="p[0]" :cy="p[1] + 12" r="30"/>
            <circle :fill="product.colour" :cx="p[0]" :cy="p[1] + 12" r="11"/>
            <circle class="bulb" :cx="p[0]" :cy="p[1] + 12" r="5"/>
          </g>
        </g>
        <g v-else>
          <ellipse class="glow" cx="100" cy="110" rx="92" ry="80"/>
          <path :fill="product.colour" d="M72 44h56l22 62H50z"/>
          <ellipse class="bulb" cx="100" cy="106" rx="32" ry="6"/>
          <path class="wood" d="M94 112h12l12 52a18 10 0 0 1-36 0z"/>
        </g>
      </svg>
    </div>`,
};

const PriceTable = {
  props: ["prices"],
  setup: () => ({ t, money }),
  template: `
    <dl class="prices">
      <div><dt>{{ t("cart.subtotal") }}</dt><dd>{{ money(prices.subtotal_cents) }}</dd></div>
      <div v-if="prices.discount_cents"><dt>{{ t("cart.discount") }} ({{ prices.discount_code }})</dt><dd>&minus;{{ money(prices.discount_cents) }}</dd></div>
      <div><dt>{{ t("cart.shipping") }}</dt><dd>{{ prices.shipping_cents ? money(prices.shipping_cents) : t("cart.free") }}</dd></div>
      <div class="total"><dt>{{ t("cart.total") }}</dt><dd>{{ money(prices.total_cents) }}</dd></div>
    </dl>`,
};

// Scenario 02 (A05 DOM XSS): the search results heading is built by pasting the
// search term into a Vue component template, which Vue compiles at runtime
// (client-side template injection). The term is therefore evaluated as a Vue
// expression, not shown as text, so a term such as
//   {{$emit.constructor("...code...")()}}
// runs in the visitor's browser. The term comes from location.hash (see
// readRoute in store.js), so it never reaches the server and a WAF cannot see
// it. This is the intentional, always-on weakness. The content security policy
// allows 'unsafe-eval' because Vue needs it, which is also what lets the
// compiled expression run. See docs/scenarios/02-dom-xss.en.md for the fix.
const SearchHeading = {
  props: ["label", "query"],
  computed: {
    heading() {
      return { template: `<h1 class="search-heading">${this.label} “${this.query}”</h1>` };
    },
  },
  template: `<component :is="heading"></component>`,
};

const shared = { FormError, LampArt, PriceTable, SearchHeading };

views.Shop = {
  components: shared,
  setup() {
    const products = ref(null);
    const { state, run } = useAction();
    const query = computed(() => store.route.query.get("q") || "");
    const category = computed(() => store.route.query.get("category") || "");
    const load = () => run(async () => {
      const wanted = { q: query.value, category: category.value };
      const data = await api("/products?" + new URLSearchParams(wanted));
      products.value = data.products;
    });
    watch([query, category], load, { immediate: true });
    const categories = ["", "ceiling", "table", "floor", "desk", "outdoor"];
    return { products, state, query, category, categories, t, money, store };
  },
  template: `
    <section>
      <header v-if="query" class="intro"><search-heading :label="t('search.results')" :query="query"></search-heading></header>
      <header v-else class="intro"><h1>{{ t("home.title") }}</h1><p>{{ t("home.text") }}</p></header>
      <nav v-if="!query" class="filters" :aria-label="t('nav.shop')">
        <a v-for="c in categories" :key="c" :href="c ? '#/?category=' + c : '#/'" :aria-current="c === category ? 'true' : null">{{ t("category." + (c || "all")) }}</a>
      </nav>
      <form-error :code="state.error"></form-error>
      <p v-if="products && !products.length">{{ t("search.none") }} <a href="#/">{{ t("search.all") }}</a></p>
      <ul v-if="products" class="grid">
        <li v-for="p in products" :key="p.id">
          <a class="card" :href="'#/product/' + p.id">
            <lamp-art :product="p"></lamp-art>
            <span class="card-text"><strong>{{ p.name[store.lang] }}</strong><span>{{ money(p.price_cents) }}</span></span>
          </a>
        </li>
      </ul>
    </section>`,
};

views.Product = {
  components: shared,
  props: ["id"],
  setup(props) {
    const product = ref(null);
    const added = ref(false);
    const { state, run } = useAction();
    onMounted(() => run(async () => { product.value = (await api("/products/" + props.id)).product; }));
    const add = () => { addToCart(product.value.id); added.value = true; };
    return { product, added, add, state, t, money, store };
  },
  template: `
    <section>
      <p><a href="#/">{{ t("product.back") }}</a></p>
      <form-error :code="state.error"></form-error>
      <div v-if="product" class="product">
        <lamp-art :product="product"></lamp-art>
        <div>
          <h1>{{ product.name[store.lang] }}</h1>
          <p class="price">{{ money(product.price_cents) }}</p>
          <p>{{ product.description[store.lang] }}</p>
          <button type="button" @click="add">{{ t("product.add") }}</button>
          <p v-if="added" role="status">{{ t("product.added") }}. <a href="#/cart">{{ t("nav.cart") }}</a></p>
        </div>
      </div>
    </section>`,
};

// The discount code lives here so that the checkout page can use it.
const checkout = reactive({ code: "" });

function useQuote() {
  const quote = ref(null);
  const { state, run } = useAction();
  const load = async () => {
    if (!store.cart.length) { quote.value = null; return; }
    quote.value = await api("/cart/quote", { method: "POST", body: { items: store.cart, discount_code: checkout.code } });
  };
  const refresh = () => run(load);
  onMounted(refresh);
  return { quote, state, run, load, refresh };
}

views.Cart = {
  components: shared,
  setup() {
    const { quote, state, run, load, refresh } = useQuote();
    const codeInput = ref(checkout.code);
    const change = (id, quantity) => { setQuantity(id, quantity); refresh(); };
    const apply = () => run(async () => {
      const previous = checkout.code;
      checkout.code = codeInput.value.trim();
      try {
        await load();
      } catch (error) {
        checkout.code = previous;
        throw error;
      }
    });
    return { quote, state, codeInput, change, apply, t, money, store };
  },
  template: `
    <section class="narrow">
      <h1>{{ t("cart.title") }}</h1>
      <p v-if="!store.cart.length">{{ t("cart.empty") }} <a href="#/">{{ t("search.all") }}</a></p>
      <template v-if="quote && store.cart.length">
        <ul class="lines">
          <li v-for="i in quote.items" :key="i.product_id">
            <a :href="'#/product/' + i.product_id">{{ i.name[store.lang] }}</a>
            <label>{{ t("cart.quantity") }}
              <input type="number" min="1" max="10" :value="i.quantity" @change="change(i.product_id, $event.target.value)"></label>
            <span>{{ money(i.price_cents * i.quantity) }}</span>
            <button type="button" class="quiet" @click="change(i.product_id, 0)">{{ t("cart.remove") }}</button>
          </li>
        </ul>
        <form class="inline" @submit.prevent="apply">
          <label>{{ t("cart.code") }} <input v-model="codeInput" maxlength="40" autocomplete="off"></label>
          <button class="secondary" :disabled="state.busy">{{ t("cart.apply") }}</button>
        </form>
      </template>
      <form-error :code="state.error"></form-error>
      <template v-if="quote && store.cart.length">
        <price-table :prices="quote"></price-table>
        <a class="button" href="#/checkout">{{ t("cart.checkout") }}</a>
      </template>
    </section>`,
};

views.Checkout = {
  components: shared,
  setup() {
    const { quote, state, run } = useQuote();
    const form = reactive({ name: store.user.name, address: store.user.address, payment: "demo_ok" });
    const submit = () => run(async () => {
      const order = await api("/orders", {
        method: "POST",
        body: { ...form, items: store.cart, discount_code: checkout.code },
      });
      clearCart();
      checkout.code = "";
      go("/orders/" + order.order_id + "?new=1");
    });
    return { quote, state, form, submit, t, store };
  },
  template: `
    <section class="narrow">
      <h1>{{ t("checkout.title") }}</h1>
      <p v-if="!store.cart.length">{{ t("cart.empty") }} <a href="#/">{{ t("search.all") }}</a></p>
      <form v-else @submit.prevent="submit">
        <label>{{ t("field.name") }} <input v-model="form.name" required maxlength="200" autocomplete="off"></label>
        <label>{{ t("field.address") }} <input v-model="form.address" required maxlength="300" autocomplete="off"></label>
        <fieldset>
          <legend>{{ t("checkout.payment") }}</legend>
          <label class="choice"><input type="radio" value="demo_ok" v-model="form.payment"> {{ t("checkout.ok") }}</label>
          <label class="choice"><input type="radio" value="demo_declined" v-model="form.payment"> {{ t("checkout.declined") }}</label>
        </fieldset>
        <price-table v-if="quote" :prices="quote"></price-table>
        <form-error :code="state.error"></form-error>
        <button :disabled="state.busy">{{ t("checkout.order") }}</button>
      </form>
    </section>`,
};

function afterLogin() {
  const next = store.route.query.get("next") || "/";
  go(next.startsWith("/") ? next : "/");
}

views.Login = {
  components: shared,
  setup() {
    const form = reactive({ email: "", password: "" });
    const { state, run } = useAction();
    const submit = () => run(async () => {
      store.user = (await api("/login", { method: "POST", body: form })).user;
      afterLogin();
    });
    const registerLink = computed(() => "#/register?" + store.route.query);
    return { form, state, submit, registerLink, t };
  },
  template: `
    <section class="narrow">
      <h1>{{ t("login.title") }}</h1>
      <form @submit.prevent="submit">
        <label>{{ t("field.email") }} <input type="email" v-model="form.email" required autocomplete="username"></label>
        <label>{{ t("field.password") }} <input type="password" v-model="form.password" required autocomplete="current-password"></label>
        <form-error :code="state.error"></form-error>
        <button :disabled="state.busy">{{ t("login.title") }}</button>
      </form>
      <p><a href="#/forgot">{{ t("login.forgot") }}</a></p>
      <p><a :href="registerLink">{{ t("login.register") }}</a></p>
    </section>`,
};

views.Register = {
  components: shared,
  setup() {
    const form = reactive({ name: "", email: "", password: "" });
    const { state, run } = useAction();
    const submit = () => run(async () => {
      store.user = (await api("/register", { method: "POST", body: form })).user;
      afterLogin();
    });
    return { form, state, submit, t };
  },
  template: `
    <section class="narrow">
      <h1>{{ t("register.title") }}</h1>
      <form @submit.prevent="submit">
        <label>{{ t("field.name") }} <input v-model="form.name" required maxlength="200" autocomplete="off"></label>
        <label>{{ t("field.email") }} <input type="email" v-model="form.email" required autocomplete="off"></label>
        <label>{{ t("field.password") }} <input type="password" v-model="form.password" required autocomplete="new-password"><small>{{ t("field.password_hint") }}</small></label>
        <form-error :code="state.error"></form-error>
        <button :disabled="state.busy">{{ t("register.button") }}</button>
      </form>
    </section>`,
};

views.Forgot = {
  components: shared,
  setup() {
    const form = reactive({ email: "" });
    const sent = ref(false);
    const { state, run } = useAction();
    const submit = () => run(async () => {
      await api("/password-reset/request", { method: "POST", body: form });
      sent.value = true;
    });
    return { form, sent, state, submit, t };
  },
  template: `
    <section class="narrow">
      <h1>{{ t("forgot.title") }}</h1>
      <p v-if="sent" role="status">{{ t("forgot.sent") }}</p>
      <form v-else @submit.prevent="submit">
        <p>{{ t("forgot.text") }}</p>
        <label>{{ t("field.email") }} <input type="email" v-model="form.email" required autocomplete="username"></label>
        <form-error :code="state.error"></form-error>
        <button :disabled="state.busy">{{ t("forgot.button") }}</button>
      </form>
    </section>`,
};

views.Reset = {
  components: shared,
  setup() {
    const form = reactive({ password: "" });
    const done = ref(false);
    const { state, run } = useAction();
    const submit = () => run(async () => {
      const token = store.route.query.get("token") || "";
      await api("/password-reset/confirm", { method: "POST", body: { token, password: form.password } });
      store.user = null;
      done.value = true;
    });
    return { form, done, state, submit, t };
  },
  template: `
    <section class="narrow">
      <h1>{{ t("reset.title") }}</h1>
      <p v-if="done" role="status">{{ t("reset.done") }} <a href="#/login">{{ t("nav.login") }}</a></p>
      <form v-else @submit.prevent="submit">
        <label>{{ t("field.new_password") }} <input type="password" v-model="form.password" required autocomplete="new-password"><small>{{ t("field.password_hint") }}</small></label>
        <form-error :code="state.error"></form-error>
        <button :disabled="state.busy">{{ t("reset.button") }}</button>
      </form>
    </section>`,
};

views.Account = {
  components: shared,
  setup() {
    const profile = reactive({ name: store.user.name, address: store.user.address });
    const passwords = reactive({ current_password: "", new_password: "" });
    const saved = ref(false);
    const changed = ref(false);
    const profileAction = useAction();
    const passwordAction = useAction();
    const save = () => {
      saved.value = false;
      return profileAction.run(async () => {
        store.user = (await api("/me", { method: "PATCH", body: profile })).user;
        saved.value = true;
      });
    };
    const changePassword = () => {
      changed.value = false;
      return passwordAction.run(async () => {
        await api("/me/password", { method: "POST", body: passwords });
        passwords.current_password = passwords.new_password = "";
        changed.value = true;
      });
    };
    return { profile, passwords, saved, changed, save, changePassword, t, store,
      profileState: profileAction.state, passwordState: passwordAction.state };
  },
  template: `
    <section class="narrow">
      <h1>{{ t("account.title") }}</h1>
      <p>{{ store.user.email }}</p>
      <form @submit.prevent="save">
        <label>{{ t("field.name") }} <input v-model="profile.name" required maxlength="200" autocomplete="off"></label>
        <label>{{ t("field.address") }} <input v-model="profile.address" maxlength="300" autocomplete="off"></label>
        <form-error :code="profileState.error"></form-error>
        <p v-if="saved" role="status">{{ t("account.saved") }}</p>
        <button :disabled="profileState.busy">{{ t("account.save") }}</button>
      </form>
      <h2>{{ t("account.password") }}</h2>
      <form @submit.prevent="changePassword">
        <label>{{ t("field.current_password") }} <input type="password" v-model="passwords.current_password" required autocomplete="current-password"></label>
        <label>{{ t("field.new_password") }} <input type="password" v-model="passwords.new_password" required autocomplete="new-password"><small>{{ t("field.password_hint") }}</small></label>
        <form-error :code="passwordState.error"></form-error>
        <p v-if="changed" role="status">{{ t("account.password_changed") }}</p>
        <button :disabled="passwordState.busy">{{ t("account.password") }}</button>
      </form>
    </section>`,
};

views.Orders = {
  components: shared,
  setup() {
    const orders = ref(null);
    const { state, run } = useAction();
    onMounted(() => run(async () => { orders.value = (await api("/orders")).orders; }));
    return { orders, state, t, money, date };
  },
  template: `
    <section class="narrow">
      <h1>{{ t("orders.title") }}</h1>
      <form-error :code="state.error"></form-error>
      <p v-if="orders && !orders.length">{{ t("orders.empty") }} <a href="#/">{{ t("search.all") }}</a></p>
      <ul v-if="orders" class="lines">
        <li v-for="o in orders" :key="o.id">
          <a :href="'#/orders/' + o.id">{{ t("orders.number") }} {{ o.id }}</a>
          <span>{{ date(o.created_at) }}</span>
          <span>{{ money(o.total_cents) }}</span>
        </li>
      </ul>
    </section>`,
};

views.Order = {
  components: shared,
  props: ["id"],
  setup(props) {
    const order = ref(null);
    const { state, run } = useAction();
    const isNew = computed(() => store.route.query.has("new"));
    onMounted(() => run(async () => { order.value = (await api("/orders/" + props.id)).order; }));
    return { order, state, isNew, t, money, date, store };
  },
  template: `
    <section class="narrow">
      <p><a href="#/orders">{{ t("orders.back") }}</a></p>
      <form-error :code="state.error"></form-error>
      <template v-if="order">
        <p v-if="isNew" class="notice" role="status">{{ t("orders.thanks") }}</p>
        <h1>{{ t("orders.number") }} {{ order.id }}</h1>
        <p>{{ date(order.created_at) }}</p>
        <p>{{ t("orders.ship_to") }}: {{ order.ship_name }}, {{ order.ship_address }}</p>
        <ul class="lines">
          <li v-for="i in order.items" :key="i.product_id">
            <span>{{ i.quantity }} × {{ i.name[store.lang] }}</span>
            <span>{{ money(i.price_cents * i.quantity) }}</span>
          </li>
        </ul>
        <price-table :prices="order"></price-table>
      </template>
    </section>`,
};

views.Admin = {
  components: shared,
  setup() {
    const products = ref([]);
    const form = reactive({ id: 1, url: "http://images.supplier.test/copper.png" });
    const status = ref("");
    const { state, run } = useAction();
    const selected = computed(() => products.value.find((p) => p.id === form.id));
    onMounted(() => run(async () => { products.value = (await api("/products")).products; }));
    const send = (options, message) => {
      status.value = "";
      return run(async () => {
        const target = selected.value;
        target.image_url = (await api("/admin/products/" + target.id + "/image", options)).image_url;
        status.value = message;
      });
    };
    const importImage = () => send({ method: "POST", body: { url: form.url } }, "admin.imported");
    const removeImage = () => send({ method: "DELETE" }, "admin.removed");
    return { products, form, status, state, selected, importImage, removeImage, t, store };
  },
  template: `
    <section class="narrow">
      <h1>{{ t("admin.title") }}</h1>
      <p>{{ t("admin.text") }}</p>
      <form v-if="selected" @submit.prevent="importImage">
        <label>{{ t("admin.product") }}
          <select v-model="form.id"><option v-for="p in products" :key="p.id" :value="p.id">{{ p.name[store.lang] }}</option></select></label>
        <lamp-art :product="selected"></lamp-art>
        <label>{{ t("admin.url") }} <input v-model="form.url" required maxlength="500"></label>
        <p v-if="status" role="status">{{ t(status) }}</p>
        <form-error :code="state.error"></form-error>
        <div class="inline">
          <button :disabled="state.busy">{{ t("admin.import") }}</button>
          <button v-if="selected.image_url" type="button" class="quiet" :disabled="state.busy" @click="removeImage">{{ t("admin.remove") }}</button>
        </div>
      </form>
      <form-error v-else :code="state.error"></form-error>
    </section>`,
};

views.NotFound = {
  setup: () => ({ t }),
  template: `<section class="narrow"><h1>{{ t("notfound.title") }}</h1><p><a href="#/">{{ t("search.all") }}</a></p></section>`,
};
