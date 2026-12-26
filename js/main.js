const burger = document.querySelector(".burger");
const nav = document.querySelector("#nav");
const bookingForm = document.querySelector("#booking-form");
const formStatus = document.querySelector("#form-status");
const calcForm = document.querySelector("#calc-form");
const calcAmount = document.querySelector("#calc-amount");
const calcMonthly = document.querySelector("#calc-monthly");
const monthInputs = document.querySelectorAll('input[name="months"]');

const ALLOWED_SERVICES = new Set([
  "Имплантация",
  "All-on-4 / All-on-6",
  "Коронки и виниры",
  "Съёмное протезирование",
  "Консультация и план лечения",
]);

const SUBMIT_COOLDOWN_MS = 15000;
let lastSubmitAt = 0;

function formatRub(value) {
  return new Intl.NumberFormat("ru-RU").format(Math.round(value)) + " ₽";
}

function sanitizeText(value, maxLength) {
  return String(value || "")
    .replace(/[<>]/g, "")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, maxLength);
}

const CALC_MIN = 30000;
const CALC_MAX = 1500000;

function clampAmount(value) {
  const rawAmount = Number(value);
  if (!Number.isFinite(rawAmount) || rawAmount <= 0) return CALC_MIN;
  return Math.min(CALC_MAX, Math.max(CALC_MIN, rawAmount));
}

function updateCalc() {
  const amount = clampAmount(calcAmount.value);
  const months = Number(document.querySelector('input[name="months"]:checked')?.value || 12);
  const safeMonths = months === 6 || months === 12 ? months : 12;
  calcMonthly.textContent = formatRub(amount / safeMonths);
}

function setMenu(open) {
  nav?.classList.toggle("is-open", open);
  document.documentElement.classList.toggle("is-menu-open", open);
  document.body.classList.toggle("is-menu-open", open);
  burger?.setAttribute("aria-expanded", String(open));
  burger?.setAttribute("aria-label", open ? "Закрыть меню" : "Открыть меню");
}

function setStatus(message, type) {
  formStatus.hidden = false;
  formStatus.classList.remove("is-ok", "is-error");
  formStatus.textContent = message;
  formStatus.classList.add(type);
}

burger?.addEventListener("click", () => {
  setMenu(!nav.classList.contains("is-open"));
});

nav?.querySelectorAll("a").forEach((link) => {
  link.addEventListener("click", () => setMenu(false));
});

document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") setMenu(false);
});

window.addEventListener("resize", () => {
  if (window.innerWidth > 1100) setMenu(false);
});

calcForm?.addEventListener("submit", (event) => {
  event.preventDefault();
});

calcAmount?.addEventListener("input", updateCalc);
calcAmount?.addEventListener("change", () => {
  calcAmount.value = String(clampAmount(calcAmount.value));
  updateCalc();
});
monthInputs.forEach((input) => input.addEventListener("change", updateCalc));
updateCalc();

function todayIso() {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}

const dateInput = bookingForm?.querySelector('input[name="date"]');
if (dateInput) {
  dateInput.min = todayIso();
}

bookingForm?.addEventListener("submit", (event) => {
  event.preventDefault();

  const now = Date.now();
  if (now - lastSubmitAt < SUBMIT_COOLDOWN_MS) {
    setStatus("Подождите несколько секунд перед повторной отправкой.", "is-error");
    return;
  }

  const data = new FormData(bookingForm);
  const honeypot = sanitizeText(data.get("company"), 80);
  const name = sanitizeText(data.get("name"), 80);
  const phone = sanitizeText(data.get("phone"), 20);
  const service = sanitizeText(data.get("service"), 80);
  const comment = sanitizeText(data.get("comment"), 500);
  const date = sanitizeText(data.get("date"), 10);
  const consent = data.get("consent");
  const digits = phone.replace(/\D/g, "");
  const nameOk = /^[A-Za-zА-Яа-яЁё\s-]{2,80}$/.test(name);
  const dateOk = !date || (/^\d{4}-\d{2}-\d{2}$/.test(date) && date >= todayIso());

  if (honeypot) {
    setStatus("Заявка принята. Это демо: администратор свяжется с вами в рабочей версии сайта.", "is-ok");
    bookingForm.reset();
    return;
  }

  if (!nameOk || digits.length < 10 || digits.length > 15 || !ALLOWED_SERVICES.has(service) || !consent || !dateOk) {
    setStatus("Проверьте имя, телефон, направление и согласие на обработку данных.", "is-error");
    return;
  }

  if (comment.length > 500) {
    setStatus("Комментарий слишком длинный.", "is-error");
    return;
  }

  lastSubmitAt = now;
  setStatus("Заявка принята. Это демо: администратор свяжется с вами в рабочей версии сайта.", "is-ok");
  bookingForm.reset();
});

if (location.protocol === "http:" && location.hostname !== "localhost" && location.hostname !== "127.0.0.1") {
  location.replace(`https://${location.host}${location.pathname}${location.search}${location.hash}`);
}
