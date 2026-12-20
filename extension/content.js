(() => {
  const previewClass = "relaylm-inline-preview";
  const inputSelector = "textarea, [contenteditable='true']";

  function getText(input) {
    if (input instanceof HTMLTextAreaElement || input instanceof HTMLInputElement) {
      return input.value;
    }
    return input.textContent || "";
  }

  function setPreview(input) {
    const host = input.parentElement;
    if (!host) return;

    const existing = host.querySelector(`:scope > .${previewClass}`);
    const hasTrigger = /@relay\b/i.test(getText(input));

    if (!hasTrigger) {
      existing?.remove();
      return;
    }
    if (existing) return;

    const preview = document.createElement("div");
    preview.className = previewClass;
    preview.setAttribute("role", "status");
    preview.textContent = "RelayLM trigger detected · configure the backend and target in the extension popup.";
    preview.style.cssText =
      "box-sizing:border-box;margin:0 0 8px;padding:8px 12px;border:1px solid #cbd5e1;border-radius:8px;background:#f8fafc;color:#0f172a;font:13px/1.4 system-ui,sans-serif;";
    host.insertBefore(preview, input);
  }

  document.addEventListener("input", (event) => {
    const target = event.target;
    if (target instanceof Element) {
      const input = target.closest(inputSelector);
      if (input) setPreview(input);
    }
  });
})();
