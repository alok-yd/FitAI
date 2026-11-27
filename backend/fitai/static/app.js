import { getApps, initializeApp } from "firebase/app";
import {
  browserLocalPersistence,
  connectAuthEmulator,
  createUserWithEmailAndPassword,
  getAuth,
  onAuthStateChanged,
  reload,
  sendEmailVerification,
  sendPasswordResetEmail,
  setPersistence,
  signInWithEmailAndPassword,
  signOut as firebaseSignOut,
} from "firebase/auth";

const TOKEN_KEY = "fitai_access_token";

const byId = (id) => document.getElementById(id);
let registering = true;
let selectedFood = null;
let toastTimer;
let firebaseAuth = null;
let firebaseEnabled = false;
let authTransition = false;

async function api(path, options = {}) {
  const headers = {
    ...(options.body ? { "Content-Type": "application/json" } : {}),
    ...options.headers,
  };
  if (firebaseEnabled && firebaseAuth?.currentUser) {
    headers.Authorization = `Bearer ${await firebaseAuth.currentUser.getIdToken()}`;
  } else if (!firebaseEnabled && localStorage.getItem(TOKEN_KEY)) {
    headers.Authorization = `Bearer ${localStorage.getItem(TOKEN_KEY)}`;
  }
  return fetch(path, { ...options, headers });
}

function toast(message) {
  const element = byId("toast");
  element.textContent = message;
  element.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => element.classList.remove("show"), 3200);
}

async function responseJson(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || "Something went wrong. Please try again.");
  return data;
}

function showAuth() {
  clearUserData();
  byId("auth-view").hidden = false;
  byId("app-view").hidden = true;
  byId("account-actions").hidden = true;
}

function clearUserData() {
  for (const id of ["display-name", "goal", "weight", "height", "dietary-preferences", "allergies"]) {
    byId(id).value = "";
  }
  for (const id of ["calories", "protein", "carbs", "fat"]) byId(id).textContent = "0";
  byId("welcome-title").textContent = "Your daily snapshot";
  byId("account-email").textContent = "";
  byId("meal-count").textContent = "0 meals";
  byId("meal-list").replaceChildren();
  byId("food-results").replaceChildren();
  byId("meal-form").hidden = true;
  selectedFood = null;
  byId("auth-message").textContent = "";
  byId("auth-message").classList.remove("error");
}

function showApp(email) {
  byId("auth-view").hidden = true;
  byId("app-view").hidden = false;
  byId("account-actions").hidden = false;
  byId("account-email").textContent = email;
  byId("today-label").textContent = new Intl.DateTimeFormat(undefined, { weekday: "long", month: "long", day: "numeric" }).format(new Date()).toUpperCase();
}

async function loadProfile() {
  const profile = await responseJson(await api("/api/v1/users/me/profile"));
  byId("display-name").value = profile.display_name || "";
  byId("goal").value = profile.goal || "";
  byId("weight").value = profile.weight_kg || "";
  byId("height").value = profile.height_cm || "";
  byId("dietary-preferences").value = profile.dietary_preferences.join(", ");
  byId("allergies").value = profile.allergies.join(", ");
  byId("welcome-title").textContent = profile.display_name ? `Your day, ${profile.display_name}` : "Your daily snapshot";
}

async function loadSummary() {
  const summary = await responseJson(await api("/api/v1/health/summary"));
  byId("calories").textContent = summary.totals.calories_kcal;
  byId("protein").textContent = summary.totals.protein_g;
  byId("carbs").textContent = summary.totals.carbohydrates_g;
  byId("fat").textContent = summary.totals.fat_g;
  byId("meal-count").textContent = `${summary.meals.length} ${summary.meals.length === 1 ? "meal" : "meals"}`;
  const list = byId("meal-list");
  list.replaceChildren();
  if (!summary.meals.length) {
    const empty = document.createElement("p");
    empty.className = "empty-state";
    empty.textContent = "Nothing logged yet. Search for a food to add your first meal.";
    list.append(empty);
    return;
  }
  for (const meal of summary.meals) {
    const title = document.createElement("p");
    title.className = "meal-group-title";
    title.textContent = meal.meal_type.toUpperCase();
    list.append(title);
    for (const item of meal.items) {
      const row = document.createElement("div");
      row.className = "meal-entry";
      const text = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = item.name;
      const portion = document.createElement("small");
      portion.textContent = `${item.portion_g} g · ${item.calories_kcal} kcal · ${item.protein_g} g protein`;
      text.append(name, portion);
      row.append(text);
      list.append(row);
    }
  }
}

async function enterApp() {
  const endpoint = firebaseEnabled ? "/api/v1/auth/firebase/session" : "/api/v1/users/me";
  const user = await responseJson(await api(endpoint, { method: firebaseEnabled ? "POST" : "GET" }));
  showApp(user.email);
  await Promise.all([loadProfile(), loadSummary()]);
}

function showAuthError(message) {
  byId("auth-message").textContent = message;
  byId("auth-message").classList.add("error");
}

function authErrorMessage(error) {
  if (["auth/invalid-credential", "auth/user-not-found", "auth/wrong-password"].includes(error.code)) {
    return "Email or password is incorrect.";
  }
  return error.message || "Authentication failed. Please try again.";
}

async function handleFirebaseUser(user) {
  if (authTransition) return;
  authTransition = true;
  byId("firebase-actions").hidden = false;
  byId("forgot-password").hidden = false;
  byId("resend-verification").hidden = !user || user.emailVerified;
  byId("check-verification").hidden = !user || user.emailVerified;
  if (!user) {
    showAuth();
    authTransition = false;
    return;
  }
  if (!user.emailVerified) {
    showAuth();
    byId("auth-message").classList.remove("error");
    byId("auth-message").textContent = "Check your inbox and verify your email before continuing.";
    authTransition = false;
    return;
  }
  try {
    await enterApp();
  } catch (error) {
    showAuth();
    showAuthError(error.message);
  } finally {
    authTransition = false;
  }
}

function setRegistrationMode(value) {
  registering = value;
  byId("auth-eyebrow").textContent = registering ? "GET STARTED" : "WELCOME BACK";
  byId("auth-title").textContent = registering ? "Create your account" : "Sign in to FitAI";
  byId("auth-submit").textContent = registering ? "Create account" : "Sign in";
  byId("password").autocomplete = registering ? "new-password" : "current-password";
  byId("auth-switch-text").textContent = registering ? "Already have an account?" : "New to FitAI?";
  byId("auth-switch").textContent = registering ? "Sign in" : "Create account";
}

byId("auth-switch").addEventListener("click", () => {
  setRegistrationMode(!registering);
  byId("auth-message").textContent = "";
  byId("auth-message").classList.remove("error");
});

byId("auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = byId("auth-message");
  message.textContent = "";
  message.classList.remove("error");
  const credentials = { email: byId("email").value, password: byId("password").value };
  try {
    if (firebaseEnabled) {
      if (registering) {
        const credential = await createUserWithEmailAndPassword(
          firebaseAuth,
          credentials.email,
          credentials.password,
        );
        await sendEmailVerification(credential.user);
        byId("password").value = "";
        setRegistrationMode(false);
        showAuth();
        byId("firebase-actions").hidden = false;
        byId("forgot-password").hidden = true;
        byId("resend-verification").hidden = false;
        byId("check-verification").hidden = false;
        message.textContent = "We sent a verification link to your email. Verify it, then continue here.";
      } else {
        await signInWithEmailAndPassword(firebaseAuth, credentials.email, credentials.password);
        byId("password").value = "";
      }
      return;
    }
    if (registering) await responseJson(await api("/api/v1/auth/register", { method: "POST", body: JSON.stringify(credentials) }));
    const session = await responseJson(await api("/api/v1/auth/login", { method: "POST", body: JSON.stringify(credentials) }));
    byId("password").value = "";
    localStorage.setItem(TOKEN_KEY, session.access_token);
    await enterApp();
  } catch (error) {
    showAuthError(authErrorMessage(error));
  }
});

byId("forgot-password").addEventListener("click", async () => {
  const email = byId("email").value.trim();
  if (!email) {
    showAuthError("Enter your email address first.");
    byId("email").focus();
    return;
  }
  try {
    await sendPasswordResetEmail(firebaseAuth, email);
    byId("auth-message").classList.remove("error");
    byId("auth-message").textContent = "If an account exists for that address, a password reset email has been sent.";
  } catch (error) {
    if (["auth/user-not-found", "auth/email-not-found"].includes(error.code)) {
      byId("auth-message").classList.remove("error");
      byId("auth-message").textContent = "If an account exists for that address, a password reset email has been sent.";
    } else {
      showAuthError(authErrorMessage(error));
    }
  }
});

byId("resend-verification").addEventListener("click", async () => {
  if (!firebaseAuth?.currentUser) return;
  try {
    await sendEmailVerification(firebaseAuth.currentUser);
    byId("auth-message").classList.remove("error");
    byId("auth-message").textContent = "Verification email sent.";
  } catch (error) {
    showAuthError(authErrorMessage(error));
  }
});

byId("check-verification").addEventListener("click", async () => {
  if (!firebaseAuth?.currentUser) return;
  try {
    const user = firebaseAuth.currentUser;
    await reload(user);
    if (user.emailVerified) await user.getIdToken(true);
    await handleFirebaseUser(user);
  } catch (error) {
    showAuthError(authErrorMessage(error));
  }
});

byId("logout").addEventListener("click", async () => {
  try {
    if (firebaseEnabled) {
      localStorage.removeItem(TOKEN_KEY);
      await firebaseSignOut(firebaseAuth);
      return;
    }
    localStorage.removeItem(TOKEN_KEY);
    showAuth();
  } catch (error) {
    showAuthError(authErrorMessage(error));
  }
});

byId("food-search-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const results = byId("food-results");
  results.replaceChildren();
  const loading = document.createElement("p");
  loading.className = "empty-state";
  loading.textContent = "Searching USDA food records…";
  results.append(loading);
  try {
    const query = encodeURIComponent(byId("food-query").value.trim());
    const foods = await responseJson(await api(`/api/v1/foods?q=${query}`));
    results.replaceChildren();
    if (!foods.length) {
      loading.textContent = "No matching records found. Try a different search.";
      results.append(loading);
      return;
    }
    for (const food of foods) {
      const row = document.createElement("div");
      row.className = "food-result";
      const details = document.createElement("div");
      const name = document.createElement("strong");
      name.textContent = food.name;
      const macros = document.createElement("small");
      const energy = food.calories_per_100g == null ? "Energy unavailable" : `${food.calories_per_100g} kcal / 100 g`;
      macros.textContent = `${food.data_type} · ${energy}`;
      details.append(name, macros);
      const button = document.createElement("button");
      button.type = "button";
      button.className = "button button-quiet";
      button.textContent = "Select";
      button.addEventListener("click", () => selectFood(food));
      row.append(details, button);
      results.append(row);
    }
  } catch (error) {
    loading.textContent = error.message;
    loading.classList.add("error");
    results.append(loading);
  }
});

function selectFood(food) {
  selectedFood = food;
  byId("selected-fdc-id").value = food.fdc_id;
  byId("selected-food-name").textContent = food.name;
  byId("selected-food-nutrients").textContent = food.calories_per_100g == null
    ? "Some nutrient values may be unavailable"
    : `${food.calories_per_100g} kcal per 100 g · USDA ${food.data_type}`;
  byId("meal-form").hidden = false;
  byId("portion").focus();
}

byId("meal-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  if (!selectedFood) return;
  try {
    await responseJson(await api("/api/v1/meals", {
      method: "POST",
      body: JSON.stringify({
        meal_type: byId("meal-type").value,
        items: [{ fdc_id: Number(byId("selected-fdc-id").value), portion_g: Number(byId("portion").value) }],
      }),
    }));
    byId("meal-form").hidden = true;
    selectedFood = null;
    await loadSummary();
    toast("Meal saved to your daily log.");
  } catch (error) {
    toast(error.message);
  }
});

byId("profile-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const message = byId("profile-message");
  message.textContent = "";
  message.classList.remove("error");
  const splitList = (value) => value.split(",").map((part) => part.trim()).filter(Boolean);
  try {
    const profile = await responseJson(await api("/api/v1/users/me/profile", {
      method: "PATCH",
      body: JSON.stringify({
        display_name: byId("display-name").value || null,
        goal: byId("goal").value || null,
        weight_kg: byId("weight").value ? Number(byId("weight").value) : null,
        height_cm: byId("height").value ? Number(byId("height").value) : null,
        dietary_preferences: splitList(byId("dietary-preferences").value),
        allergies: splitList(byId("allergies").value),
      }),
    }));
    byId("welcome-title").textContent = profile.display_name ? `Your day, ${profile.display_name}` : "Your daily snapshot";
    message.textContent = "Profile saved.";
  } catch (error) {
    message.textContent = error.message;
    message.classList.add("error");
  }
});

async function initializeAuthentication() {
  try {
    const configResponse = await fetch("/api/v1/config/firebase");
    const { enabled, config, emulatorUrl } = await responseJson(configResponse);
    firebaseEnabled = enabled;
    if (firebaseEnabled) {
      localStorage.removeItem(TOKEN_KEY);
      const app = getApps().length ? getApps()[0] : initializeApp(config);
      firebaseAuth = getAuth(app);
      if (emulatorUrl) connectAuthEmulator(firebaseAuth, emulatorUrl, { disableWarnings: true });
      await setPersistence(firebaseAuth, browserLocalPersistence);
      onAuthStateChanged(firebaseAuth, (user) => {
        handleFirebaseUser(user).catch((error) => showAuthError(error.message));
      });
      byId("firebase-actions").hidden = false;
      return;
    }
    if (localStorage.getItem(TOKEN_KEY)) {
      await enterApp();
    } else {
      showAuth();
    }
  } catch (error) {
    if (!firebaseEnabled) localStorage.removeItem(TOKEN_KEY);
    showAuth();
    showAuthError(`Authentication setup failed: ${error.message}`);
  }
}

initializeAuthentication();
