const defaults = {
  backendUrl: "http://localhost:8000",
  targetModel: "openai",
  reasoningEffort: "medium",
};

const form = document.getElementById("settings-form");
const backendUrl = document.getElementById("backend-url");
const targetModel = document.getElementById("target-model");
const reasoningEffort = document.getElementById("reasoning-effort");
const statusMessage = document.getElementById("status");

chrome.storage.local.get(defaults, (settings) => {
  if (chrome.runtime.lastError) {
    statusMessage.textContent = `Unable to load settings: ${chrome.runtime.lastError.message}`;
    return;
  }
  backendUrl.value = settings.backendUrl;
  targetModel.value = settings.targetModel;
  reasoningEffort.value = settings.reasoningEffort;
});

form.addEventListener("submit", (event) => {
  event.preventDefault();
  chrome.storage.local.set(
    {
      backendUrl: backendUrl.value.trim(),
      targetModel: targetModel.value,
      reasoningEffort: reasoningEffort.value,
    },
    () => {
      if (chrome.runtime.lastError) {
        statusMessage.textContent = `Unable to save settings: ${chrome.runtime.lastError.message}`;
        return;
      }
      statusMessage.textContent = "Settings saved.";
    },
  );
});
