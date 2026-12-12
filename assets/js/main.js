"use strict";

const elements = [...document.querySelectorAll("[data-ja]")];
const buttons = [...document.querySelectorAll("[data-language]")];
const english = new Map(elements.map((element) => [element, element.textContent]));
const localizedLinks = [...document.querySelectorAll("a[data-href-ja]")];
const englishHrefs = new Map(localizedLinks.map((link) => [link, link.getAttribute("href")]));
const emailAddress = document.querySelector("#email-address");
const copyEmailButton = document.querySelector("#copy-email");
const emailCopyStatus = document.querySelector("#email-copy-status");

function setLanguage(language) {
  const selected = language === "ja" ? "ja" : "en";
  document.documentElement.lang = selected;
  for (const element of elements) {
    element.textContent = selected === "ja" ? element.dataset.ja : english.get(element);
  }
  for (const link of localizedLinks) {
    link.setAttribute("href", selected === "ja" ? link.dataset.hrefJa : englishHrefs.get(link));
  }
  for (const button of buttons) {
    button.setAttribute("aria-pressed", String(button.dataset.language === selected));
  }
  if (copyEmailButton && emailCopyStatus) {
    const label = selected === "ja" ? "メールアドレスをコピー" : "Copy email address";
    copyEmailButton.setAttribute("aria-label", label);
    copyEmailButton.title = label;
    emailCopyStatus.textContent = "";
  }
}

for (const button of buttons) {
  button.addEventListener("click", () => setLanguage(button.dataset.language));
}

async function copyText(value) {
  if (navigator.clipboard && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(value);
      return;
    } catch {
      // Fall back to a temporary text field if Clipboard API access fails.
    }
  }
  const previous = document.activeElement;
  const field = document.createElement("textarea");
  field.value = value;
  field.readOnly = true;
  field.style.position = "fixed";
  field.style.opacity = "0";
  field.style.pointerEvents = "none";
  document.body.appendChild(field);
  try {
    field.select();
    field.setSelectionRange(0, field.value.length);
    if (!document.execCommand("copy")) throw new Error("Copy failed");
  } finally {
    field.remove();
    if (previous instanceof HTMLElement) previous.focus({ preventScroll: true });
  }
}

if (emailAddress && copyEmailButton && emailCopyStatus) {
  copyEmailButton.hidden = false;
  copyEmailButton.addEventListener("click", async () => {
    emailCopyStatus.textContent = "";
    const address = emailAddress.textContent.trim().replace("[at]", "@");
    try {
      await copyText(address);
      emailCopyStatus.textContent = document.documentElement.lang === "ja" ? "コピーしました" : "Copied!";
    } catch {
      emailCopyStatus.textContent = document.documentElement.lang === "ja" ? "コピーできませんでした" : "Copy failed";
    }
  });
}

// Always start in English; the buttons switch the language for the current page.
setLanguage("en");

/* Reserve space for the fixed header and keep anchor destinations visible. */
const header = document.querySelector(".site-header");

if (header) {
  const updateHeaderHeight = () => {
    document.documentElement.style.setProperty("--header-height", `${header.offsetHeight}px`);
  };
  updateHeaderHeight();
  window.addEventListener("resize", updateHeaderHeight);
  if ("ResizeObserver" in window) {
    new ResizeObserver(updateHeaderHeight).observe(header);
  }
}
