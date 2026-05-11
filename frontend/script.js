const API_BASE_URL = "http://127.0.0.1:8000";
const API_URL = `${API_BASE_URL}/analyze`;
const APPLICATIONS_API_URL = `${API_BASE_URL}/applications`;

const form = document.getElementById("analyzeForm");
const analyzeBtn = document.getElementById("analyzeBtn");
const statusText = document.getElementById("statusText");
const dropZone = document.getElementById("dropZone");
const fileInput = document.getElementById("resumeFile");
const selectedFile = document.getElementById("selectedFile");
const progressWrap = document.getElementById("progressWrap");
const progressFill = document.getElementById("progressFill");
const progressText = document.getElementById("progressText");
const resultPanel = document.getElementById("resultPanel");
const errorPanel = document.getElementById("errorPanel");
const errorText = document.getElementById("errorText");
const matchScore = document.getElementById("matchScore");
const skillsFound = document.getElementById("skillsFound");
const missingSkills = document.getElementById("missingSkills");
const skillsFoundByCategory = document.getElementById("skillsFoundByCategory");
const missingSkillsByCategory = document.getElementById("missingSkillsByCategory");

const trackerForm = document.getElementById("trackerForm");
const companyInput = document.getElementById("companyInput");
const roleInput = document.getElementById("roleInput");
const statusInput = document.getElementById("statusInput");
const appliedDateInput = document.getElementById("appliedDateInput");
const reminderEmailInput = document.getElementById("reminderEmailInput");
const reminderDateInput = document.getElementById("reminderDateInput");
const notesInput = document.getElementById("notesInput");
const saveApplicationBtn = document.getElementById("saveApplicationBtn");
const trackerStatus = document.getElementById("trackerStatus");
const trackerMessage = document.getElementById("trackerMessage");
const applicationsList = document.getElementById("applicationsList");
const searchInput = document.getElementById("searchInput");
const statusFilter = document.getElementById("statusFilter");
const sendRemindersBtn = document.getElementById("sendRemindersBtn");
const themeToggleBtn = document.getElementById("themeToggleBtn");

let editingApplicationId = null;
let progressTimer = null;

const THEME_STORAGE_KEY = "cvan_theme";

function setTheme(theme) {
  const applied = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", applied);
  localStorage.setItem(THEME_STORAGE_KEY, applied);

  if (themeToggleBtn) {
    const isDark = applied === "dark";
    themeToggleBtn.textContent = isDark ? "☀️ Light Mode" : "🌙 Dark Mode";
    themeToggleBtn.setAttribute("aria-pressed", String(isDark));
  }
}

function initTheme() {
  const savedTheme = localStorage.getItem(THEME_STORAGE_KEY);
  const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  const effectiveTheme = savedTheme || (prefersDark ? "dark" : "light");
  setTheme(effectiveTheme);

  if (themeToggleBtn) {
    themeToggleBtn.addEventListener("click", () => {
      const currentTheme = document.documentElement.getAttribute("data-theme") || "light";
      setTheme(currentTheme === "dark" ? "light" : "dark");
    });
  }
}

function renderSkills(listElement, skills) {
  listElement.innerHTML = "";
  if (!skills || skills.length === 0) {
    const item = document.createElement("li");
    item.textContent = "None";
    listElement.appendChild(item);
    return;
  }

  skills.forEach((skill) => {
    const item = document.createElement("li");
    item.textContent = skill;
    listElement.appendChild(item);
  });
}

function renderGroupedSkills(containerElement, groupedSkills) {
  containerElement.innerHTML = "";

  const entries = Object.entries(groupedSkills || {});
  if (entries.length === 0) {
    return;
  }

  entries.forEach(([category, skills]) => {
    const group = document.createElement("div");
    group.className = "category-group";

    const title = document.createElement("h4");
    title.className = "category-name";
    title.textContent = category;

    const chips = document.createElement("ul");
    chips.className = "chips";

    skills.forEach((skill) => {
      const item = document.createElement("li");
      item.textContent = skill;
      chips.appendChild(item);
    });

    group.appendChild(title);
    group.appendChild(chips);
    containerElement.appendChild(group);
  });
}

function setLoading(isLoading) {
  analyzeBtn.disabled = isLoading;
  statusText.textContent = isLoading ? "Analyzing..." : "Ready";
}

function setProgress(value) {
  const clamped = Math.max(0, Math.min(100, value));
  progressFill.style.width = `${clamped}%`;
  progressText.textContent = `${Math.round(clamped)}%`;
}

function startProgress() {
  progressWrap.classList.remove("hidden");
  setProgress(8);
  if (progressTimer) clearInterval(progressTimer);
  progressTimer = setInterval(() => {
    const current = parseFloat(progressFill.style.width || "0");
    if (current < 90) {
      setProgress(current + Math.random() * 10);
    }
  }, 250);
}

function completeProgress() {
  if (progressTimer) {
    clearInterval(progressTimer);
    progressTimer = null;
  }
  setProgress(100);
  setTimeout(() => {
    progressWrap.classList.add("hidden");
    setProgress(0);
  }, 400);
}

function setSelectedFile(file) {
  selectedFile.textContent = file ? `Selected: ${file.name}` : "No file selected";
}

function showError(message) {
  resultPanel.classList.add("hidden");
  errorPanel.classList.remove("hidden");
  errorText.textContent = message;
}

function showResults(data) {
  errorPanel.classList.add("hidden");
  resultPanel.classList.remove("hidden");

  matchScore.textContent = `${data.match_score ?? 0}%`;
  renderSkills(skillsFound, data.skills_found || []);
  renderSkills(missingSkills, data.missing_skills || []);
  renderGroupedSkills(skillsFoundByCategory, data.skills_found_by_category || {});
  renderGroupedSkills(missingSkillsByCategory, data.missing_skills_by_category || {});
}

dropZone.addEventListener("click", () => fileInput.click());

dropZone.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    fileInput.click();
  }
});

fileInput.addEventListener("change", () => {
  setSelectedFile(fileInput.files[0]);
});

["dragenter", "dragover"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    event.stopPropagation();
    dropZone.classList.add("drag-over");
  });
});

["dragleave", "drop"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    event.stopPropagation();
    dropZone.classList.remove("drag-over");
  });
});

dropZone.addEventListener("drop", (event) => {
  const files = event.dataTransfer?.files;
  if (!files || files.length === 0) return;

  const file = files[0];
  const isValid = file.name.toLowerCase().endsWith(".pdf") || file.name.toLowerCase().endsWith(".docx");
  if (!isValid) {
    showError("Please drop a PDF or DOCX file.");
    return;
  }

  const transfer = new DataTransfer();
  transfer.items.add(file);
  fileInput.files = transfer.files;
  setSelectedFile(file);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();

  const descriptionInput = document.getElementById("jobDescription");

  const file = fileInput.files[0];
  const jobDescription = descriptionInput.value.trim();

  if (!file) {
    showError("Please select a resume file.");
    return;
  }

  if (!jobDescription) {
    showError("Please paste a job description.");
    return;
  }

  const formData = new FormData();
  formData.append("file", file);
  formData.append("job_description", jobDescription);

  setLoading(true);
  startProgress();

  try {
    const response = await fetch(API_URL, {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      let detail = "Failed to analyze resume.";
      try {
        const payload = await response.json();
        if (payload.detail) detail = payload.detail;
      } catch {
      }
      throw new Error(detail);
    }

    const result = await response.json();
    showResults(result);
  } catch (error) {
    showError(error.message || "Unexpected error occurred.");
  } finally {
    completeProgress();
    setLoading(false);
  }
});

function setTrackerStatus(message, isError = false) {
  trackerStatus.textContent = message;
  trackerStatus.style.color = isError ? "var(--danger)" : "var(--muted)";
}

function setTrackerMessage(message, isError = false) {
  trackerMessage.textContent = message;
  trackerMessage.style.color = isError ? "var(--danger)" : "var(--brand-2)";
}

function resetTrackerForm() {
  trackerForm.reset();
  editingApplicationId = null;
  saveApplicationBtn.textContent = "Save Application";
  setTrackerStatus("Ready");
}

function getStatusClass(status) {
  const normalized = (status || "").toLowerCase().replace(/\s+/g, "-");
  return `status-${normalized}`;
}

function renderApplications(applications) {
  applicationsList.innerHTML = "";

  if (!applications || applications.length === 0) {
    const empty = document.createElement("p");
    empty.className = "tracker-empty";
    empty.textContent = "No applications found.";
    applicationsList.appendChild(empty);
    return;
  }

  applications.forEach((application) => {
    const card = document.createElement("article");
    card.className = `application-card ${getStatusClass(application.status)}`;

    const header = document.createElement("div");
    header.className = "application-header";

    const titleWrap = document.createElement("div");
    const title = document.createElement("h3");
    title.textContent = `${application.company} — ${application.role}`;

    const statusBadge = document.createElement("span");
    statusBadge.className = `status-badge ${getStatusClass(application.status)}`;
    statusBadge.textContent = application.status || "Applied";

    const meta = document.createElement("p");
    meta.className = "application-meta";
    meta.textContent = `Applied: ${application.applied_date || "N/A"}`;

    titleWrap.appendChild(statusBadge);
    titleWrap.appendChild(title);
    titleWrap.appendChild(meta);

    const actions = document.createElement("div");
    actions.className = "application-actions";

    const editBtn = document.createElement("button");
    editBtn.type = "button";
    editBtn.textContent = "Edit";
    editBtn.addEventListener("click", () => {
      editingApplicationId = application.id;
      companyInput.value = application.company || "";
      roleInput.value = application.role || "";
      statusInput.value = application.status || "Applied";
      appliedDateInput.value = application.applied_date || "";
      reminderEmailInput.value = application.reminder_email || "";
      reminderDateInput.value = application.reminder_date || "";
      notesInput.value = application.notes || "";
      saveApplicationBtn.textContent = "Update Application";
      setTrackerStatus("Editing application");
      window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" });
    });

    const deleteBtn = document.createElement("button");
    deleteBtn.type = "button";
    deleteBtn.className = "danger-btn";
    deleteBtn.textContent = "Delete";
    deleteBtn.addEventListener("click", async () => {
      if (!confirm("Delete this application?")) return;
      setTrackerStatus("Deleting...");
      try {
        const response = await fetch(`${APPLICATIONS_API_URL}/${application.id}`, { method: "DELETE" });
        if (!response.ok) {
          throw new Error("Failed to delete application.");
        }
        setTrackerMessage("Application deleted.");
        setTrackerStatus("Ready");
        await loadApplications();
      } catch (error) {
        setTrackerMessage(error.message || "Delete failed.", true);
        setTrackerStatus("Error", true);
      }
    });

    actions.appendChild(editBtn);
    actions.appendChild(deleteBtn);
    header.appendChild(titleWrap);
    header.appendChild(actions);

    const notes = document.createElement("p");
    notes.className = "application-notes";
    notes.textContent = application.notes || "No notes";

    const reminder = document.createElement("p");
    reminder.className = "application-reminder";
    reminder.textContent = `Reminder: ${application.reminder_date || "N/A"} | Email: ${application.reminder_email || "N/A"} | Sent: ${application.reminder_sent ? "Yes" : "No"}`;

    card.appendChild(header);
    card.appendChild(notes);
    card.appendChild(reminder);
    applicationsList.appendChild(card);
  });
}

async function loadApplications() {
  const params = new URLSearchParams();
  if (searchInput.value.trim()) params.set("q", searchInput.value.trim());
  if (statusFilter.value.trim()) params.set("status", statusFilter.value.trim());

  const url = params.toString() ? `${APPLICATIONS_API_URL}?${params.toString()}` : APPLICATIONS_API_URL;
  const response = await fetch(url);
  if (!response.ok) {
    throw new Error("Failed to load applications.");
  }

  const data = await response.json();
  renderApplications(data.applications || []);
}

trackerForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const payload = {
    company: companyInput.value.trim(),
    role: roleInput.value.trim(),
    status: statusInput.value,
    notes: notesInput.value.trim(),
    applied_date: appliedDateInput.value || null,
    reminder_email: reminderEmailInput.value.trim() || null,
    reminder_date: reminderDateInput.value || null,
  };

  if (!payload.company || !payload.role) {
    setTrackerMessage("Company and role are required.", true);
    return;
  }

  setTrackerStatus(editingApplicationId ? "Updating..." : "Saving...");
  setTrackerMessage("");

  try {
    const isEditing = Boolean(editingApplicationId);
    const response = await fetch(
      isEditing ? `${APPLICATIONS_API_URL}/${editingApplicationId}` : APPLICATIONS_API_URL,
      {
        method: isEditing ? "PUT" : "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }
    );

    if (!response.ok) {
      let detail = "Failed to save application.";
      try {
        const errorPayload = await response.json();
        if (errorPayload.detail) detail = errorPayload.detail;
      } catch {
      }
      throw new Error(detail);
    }

    setTrackerMessage(isEditing ? "Application updated." : "Application saved.");
    resetTrackerForm();
    await loadApplications();
  } catch (error) {
    setTrackerMessage(error.message || "Save failed.", true);
    setTrackerStatus("Error", true);
  }
});

searchInput.addEventListener("input", async () => {
  try {
    await loadApplications();
  } catch (error) {
    setTrackerMessage(error.message || "Search failed.", true);
  }
});

statusFilter.addEventListener("change", async () => {
  try {
    await loadApplications();
  } catch (error) {
    setTrackerMessage(error.message || "Filter failed.", true);
  }
});

sendRemindersBtn.addEventListener("click", async () => {
  setTrackerStatus("Sending reminders...");
  setTrackerMessage("");
  try {
    const response = await fetch(`${APPLICATIONS_API_URL}/send-reminders`, { method: "POST" });
    if (!response.ok) {
      let detail = "Failed to send reminders.";
      try {
        const payload = await response.json();
        if (payload.detail) detail = payload.detail;
      } catch {
      }
      throw new Error(detail);
    }

    const result = await response.json();
    setTrackerMessage(`Reminders sent: ${result.sent}. Skipped: ${result.skipped}.`);
    setTrackerStatus("Ready");
    await loadApplications();
  } catch (error) {
    setTrackerMessage(error.message || "Reminder sending failed.", true);
    setTrackerStatus("Error", true);
  }
});

loadApplications().catch((error) => {
  setTrackerMessage(error.message || "Unable to load tracker.", true);
});

initTheme();
