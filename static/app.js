/**
 * Electoral Roll Converter Web Application Client
 * Real-time polling, manual verification table, inline editing, and Excel export.
 */

document.addEventListener("DOMContentLoaded", () => {
  // DOM Elements
  const dropzone = document.getElementById("pdfDropzone");
  const fileInput = document.getElementById("pdfFileInput");
  const dropzonePrompt = document.getElementById("dropzonePrompt");
  const selectedFileCard = document.getElementById("selectedFileCard");
  const fileNameDisplay = document.getElementById("fileNameDisplay");
  const fileSizeDisplay = document.getElementById("fileSizeDisplay");
  const removeFileBtn = document.getElementById("removeFileBtn");
  const startProcessBtn = document.getElementById("startProcessBtn");

  const idlePlaceholder = document.getElementById("idlePlaceholder");
  const processingState = document.getElementById("processingState");
  const completedState = document.getElementById("completedState");
  const tableSection = document.getElementById("tableSection");

  const currentStageBadge = document.getElementById("currentStageBadge");
  const progressPercentDisplay = document.getElementById("progressPercentDisplay");
  const progressMessageDisplay = document.getElementById("progressMessageDisplay");
  const progressBarFill = document.getElementById("progressBarFill");
  const liveActivityText = document.getElementById("liveActivityText");

  const metricTotalElectors = document.getElementById("metricTotalElectors");
  const metricMale = document.getElementById("metricMale");
  const metricFemale = document.getElementById("metricFemale");
  const metricModifications = document.getElementById("metricModifications");

  const downloadVotersBtn = document.getElementById("downloadVotersBtn");
  const downloadZipBtn = document.getElementById("downloadZipBtn");
  const saveEditedBtn = document.getElementById("saveEditedBtn");

  const tableSearchInput = document.getElementById("tableSearchInput");
  const votersTableBody = document.getElementById("votersTableBody");
  const tableFooterInfo = document.getElementById("tableFooterInfo");
  const filterTabs = document.querySelectorAll(".filter-tab");
  const countAll = document.getElementById("countAll");
  const countFlagged = document.getElementById("countFlagged");
  const countModified = document.getElementById("countModified");

  // State
  let selectedFile = null;
  let activeJobId = null;
  let pollInterval = null;
  let allRecords = [];
  let currentFilter = "all";
  let searchTerm = "";

  // -------------------------------------------------------------
  // File Upload & Drag-and-Drop Handlers
  // -------------------------------------------------------------
  dropzone.addEventListener("click", () => {
    if (!selectedFile) fileInput.click();
  });

  fileInput.addEventListener("change", (e) => {
    if (e.target.files.length > 0) {
      handleFileSelected(e.target.files[0]);
    }
  });

  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });

  dropzone.addEventListener("dragleave", () => {
    dropzone.classList.remove("dragover");
  });

  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files.length > 0) {
      handleFileSelected(e.dataTransfer.files[0]);
    }
  });

  removeFileBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    resetFileInput();
  });

  function handleFileSelected(file) {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      alert("Please upload a valid Form 20 PDF file.");
      return;
    }
    selectedFile = file;
    fileNameDisplay.textContent = file.name;
    fileSizeDisplay.textContent = `${(file.size / (1024 * 1024)).toFixed(2)} MB`;

    dropzonePrompt.classList.add("hidden");
    selectedFileCard.classList.remove("hidden");
    startProcessBtn.disabled = false;
  }

  function resetFileInput() {
    selectedFile = null;
    fileInput.value = "";
    dropzonePrompt.classList.remove("hidden");
    selectedFileCard.classList.add("hidden");
    startProcessBtn.disabled = true;
  }

  // -------------------------------------------------------------
  // Pipeline Execution & Status Polling
  // -------------------------------------------------------------
  startProcessBtn.addEventListener("click", async () => {
    if (!selectedFile) return;

    startProcessBtn.disabled = true;
    idlePlaceholder.classList.add("hidden");
    completedState.classList.add("hidden");
    tableSection.classList.add("hidden");
    processingState.classList.remove("hidden");

    updateProgressUI("INITIALIZING", 0, "Uploading document to extraction engine...");

    const formData = new FormData();
    formData.append("file", selectedFile);

    try {
      const response = await fetch("/api/convert", {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        throw new Error(`Upload failed: ${response.statusText}`);
      }

      const data = await response.json();
      activeJobId = data.job_id;
      startPolling(activeJobId);
    } catch (err) {
      alert(`Error starting pipeline: ${err.message}`);
      resetUI();
    }
  });

  function startPolling(jobId) {
    if (pollInterval) clearInterval(pollInterval);

    pollInterval = setInterval(async () => {
      try {
        const res = await fetch(`/api/status/${jobId}`);
        if (!res.ok) throw new Error("Status check failed");

        const job = await res.json();
        const prog = job.progress || {};

        updateProgressUI(
          prog.stage || "PROCESSING",
          prog.percentage || 0,
          prog.message || "Extracting cards..."
        );

        if (job.status === "completed") {
          clearInterval(pollInterval);
          handleJobCompletion(job);
        } else if (job.status === "failed") {
          clearInterval(pollInterval);
          alert(`Extraction Failed: ${job.error || "Unknown error"}`);
          resetUI();
        }
      } catch (e) {
        console.error("Polling error:", e);
      }
    }, 1000);
  }

  function updateProgressUI(stage, pct, msg) {
    currentStageBadge.textContent = stage;
    progressPercentDisplay.textContent = `${Math.round(pct)}%`;
    progressBarFill.style.width = `${pct}%`;
    progressMessageDisplay.textContent = msg;
    liveActivityText.textContent = msg;
  }

  function handleJobCompletion(job) {
    processingState.classList.add("hidden");
    completedState.classList.remove("hidden");
    tableSection.classList.remove("hidden");

    const res = job.result || {};
    const extTotals = res.extracted_totals || {};

    metricTotalElectors.textContent = extTotals.total_electors || res.valid_records_count || 0;
    metricMale.textContent = extTotals.male_count || 0;
    metricFemale.textContent = extTotals.female_count || 0;
    metricModifications.textContent = extTotals.modifications_count || 0;

    allRecords = res.records || [];
    renderTable();
    updateFilterCounts();

    // Configure Direct Download Buttons
    downloadVotersBtn.onclick = () => {
      window.location.href = `/api/download/${job.job_id}/voters`;
    };
    downloadZipBtn.onclick = () => {
      window.location.href = `/api/download/${job.job_id}/bundle`;
    };
  }

  function resetUI() {
    startProcessBtn.disabled = false;
    processingState.classList.add("hidden");
    completedState.classList.add("hidden");
    tableSection.classList.add("hidden");
    idlePlaceholder.classList.remove("hidden");
  }

  // -------------------------------------------------------------
  // Manual Verification & Inline Table Rendering
  // -------------------------------------------------------------
  function updateFilterCounts() {
    countAll.textContent = allRecords.length;
    countFlagged.textContent = allRecords.filter((r) => r.has_flags).length;
    countModified.textContent = allRecords.filter(
      (r) => (r.status || "").toLowerCase() === "modified"
    ).length;
  }

  function renderTable() {
    votersTableBody.innerHTML = "";

    const filtered = allRecords.filter((r) => {
      // Filter tab logic
      if (currentFilter === "flagged" && !r.has_flags) return false;
      if (currentFilter === "modified" && (r.status || "").toLowerCase() !== "modified") return false;

      // Search term logic
      if (searchTerm) {
        const text = `${r.serial_number} ${r.voter_id} ${r.name} ${r.relation} ${r.house_number} ${r.village_section_name}`.toLowerCase();
        if (!text.includes(searchTerm.toLowerCase())) return false;
      }
      return true;
    });

    tableFooterInfo.textContent = `Showing ${filtered.length} of ${allRecords.length} records`;

    if (filtered.length === 0) {
      votersTableBody.innerHTML = `<tr><td colspan="11" style="text-align:center; padding: 24px; color: var(--text-muted);">No records found matching current search/filter.</td></tr>`;
      return;
    }

    filtered.forEach((r) => {
      const tr = document.createElement("tr");
      if (r.has_flags) tr.classList.add("row-flagged");
      if ((r.status || "").toLowerCase() === "modified") tr.classList.add("row-modified");

      const isModified = (r.status || "").toLowerCase() === "modified";
      const statusBadge = isModified
        ? `<span class="badge-status badge-mod">Modified (#)</span>`
        : `<span class="badge-status badge-active">Active</span>`;

      tr.innerHTML = `
        <td class="cell-center" contenteditable="true" data-field="serial_number" data-id="${r.card_id}">${r.serial_number ?? ""}</td>
        <td class="cell-center" contenteditable="true" data-field="part_number" data-id="${r.card_id}">${r.part_number ?? "152"}</td>
        <td contenteditable="true" data-field="village_section_name" data-id="${r.card_id}">${r.village_section_name ?? ""}</td>
        <td contenteditable="true" data-field="voter_id" data-id="${r.card_id}" style="font-weight:600; color:#60A5FA;">${r.voter_id ?? ""}</td>
        <td contenteditable="true" data-field="name" data-id="${r.card_id}" style="font-weight:600;">${r.name ?? ""}</td>
        <td contenteditable="true" data-field="relation" data-id="${r.card_id}">${r.relation ?? ""}</td>
        <td contenteditable="true" data-field="house_number" data-id="${r.card_id}">${r.house_number ?? ""}</td>
        <td class="cell-center" contenteditable="true" data-field="age" data-id="${r.card_id}">${r.age ?? ""}</td>
        <td class="cell-center" contenteditable="true" data-field="gender" data-id="${r.card_id}">${r.gender ?? ""}</td>
        <td class="cell-center">${statusBadge}</td>
        <td class="cell-center" contenteditable="true" data-field="photo_available" data-id="${r.card_id}">${r.photo_available ?? "Available"}</td>
      `;

      votersTableBody.appendChild(tr);
    });

    // Attach inline blur/edit listeners
    votersTableBody.querySelectorAll("td[contenteditable='true']").forEach((cell) => {
      cell.addEventListener("blur", (e) => {
        const field = e.target.getAttribute("data-field");
        const cardId = e.target.getAttribute("data-id");
        const newVal = e.target.innerText.trim();

        const record = allRecords.find((item) => item.card_id === cardId);
        if (record) {
          record[field] = newVal;
          // Re-evaluate flags
          record.has_flags = !record.name || !record.voter_id || record.serial_number === null;
          updateFilterCounts();
        }
      });
    });
  }

  // -------------------------------------------------------------
  // Filter Tabs & Search Event Handlers
  // -------------------------------------------------------------
  filterTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      filterTabs.forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      currentFilter = tab.getAttribute("data-filter");
      renderTable();
    });
  });

  tableSearchInput.addEventListener("input", (e) => {
    searchTerm = e.target.value;
    renderTable();
  });

  // -------------------------------------------------------------
  // Save & Export Edited Records
  // -------------------------------------------------------------
  saveEditedBtn.addEventListener("click", async () => {
    if (!activeJobId || allRecords.length === 0) return;

    saveEditedBtn.disabled = true;
    saveEditedBtn.innerHTML = `<span>Saving...</span>`;

    try {
      const resp = await fetch(`/api/save-edited/${activeJobId}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ records: allRecords }),
      });

      if (!resp.ok) throw new Error("Failed to save edited data");

      const result = await resp.json();
      saveEditedBtn.innerHTML = `<span>✓ Saved! Downloading...</span>`;

      // Trigger download of the newly saved voters.xlsx
      window.location.href = result.download_url;

      setTimeout(() => {
        saveEditedBtn.disabled = false;
        saveEditedBtn.innerHTML = `
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"></path>
            <polyline points="17 21 17 13 7 13 7 21"></polyline>
            <polyline points="7 3 7 8 15 8"></polyline>
          </svg>
          <span>Save & Export Updated Excel</span>
        `;
      }, 2000);
    } catch (err) {
      alert(`Save error: ${err.message}`);
      saveEditedBtn.disabled = false;
      saveEditedBtn.innerHTML = `<span>Save & Export Updated Excel</span>`;
    }
  });
});
