
document.addEventListener("DOMContentLoaded", function () {

    // ==========================================
    // FILE UPLOAD
    // ==========================================

    const fileInput = document.getElementById("id_file");
    const fileName = document.getElementById("file-name");

    if (fileInput && fileName) {
        fileInput.addEventListener("change", function () {
            const file = this.files[0];

            fileName.textContent = file
                ? file.name
                : "No file selected";

            fileName.classList.toggle("file-selected", !!file);
        });
    }


    // ==========================================
    // SAFE JSON READER
    // ==========================================

    function readJSONScript(id) {
        const element = document.getElementById(id);

        if (!element) return null;

        try {
            let data = JSON.parse(element.textContent);

            if (typeof data === "string") {
                data = JSON.parse(data);
            }

            return data;
        } catch (error) {
            console.error("JSON parsing error:", id, error);
            return null;
        }
    }


    // ==========================================
    // TABLE RENDERER
    // ==========================================

    function renderTable(columns, records, headerId, bodyId) {

        const header = document.getElementById(headerId);
        const body = document.getElementById(bodyId);

        if (!header || !body) return;

        header.replaceChildren();
        body.replaceChildren();

        if (!Array.isArray(columns) || !Array.isArray(records)) {
            return;
        }

        columns.forEach(function (column) {
            const th = document.createElement("th");
            th.textContent = column;
            header.appendChild(th);
        });

        records.forEach(function (record) {

            const tr = document.createElement("tr");

            columns.forEach(function (column) {

                const td = document.createElement("td");
                const value = record[column];

                if (value === null || value === undefined || value === "") {
                    td.textContent = "-";
                } else if (typeof value === "object") {
                    td.textContent = JSON.stringify(value);
                } else {
                    td.textContent = String(value);
                }

                tr.appendChild(td);
            });

            body.appendChild(tr);
        });

        if (records.length === 0) {
            const tr = document.createElement("tr");
            const td = document.createElement("td");

            td.colSpan = Math.max(columns.length, 1);
            td.textContent = "No data available.";
            td.className = "empty-table";

            tr.appendChild(td);
            body.appendChild(tr);
        }
    }


    // ==========================================
    // ORIGINAL DATA PREVIEW
    // ==========================================

    const previewRecords = readJSONScript("preview-data");
    const previewColumns = readJSONScript("column-data");

    if (previewRecords && previewColumns) {
        renderTable(
            previewColumns,
            previewRecords,
            "table-header",
            "table-body"
        );
    }


    // ==========================================
    // PROCESSED DATA PREVIEW
    // ==========================================

    const selectionRecords = readJSONScript("selection-data");
    const selectionColumns = readJSONScript("selection-columns");

    if (selectionRecords && selectionColumns) {
        renderTable(
            selectionColumns,
            selectionRecords,
            "selection-header",
            "selection-body"
        );
    }


    // ==========================================
    // CHART TYPE INFORMATION
    // ==========================================

    const chartType = document.getElementById("id_chart_type");

    const chartInfo = document.getElementById("chart-info");
    const chartInfoIcon = document.getElementById("chart-info-icon");
    const chartInfoTitle = document.getElementById("chart-info-title");
    const chartInfoDescription = document.getElementById(
        "chart-info-description"
    );

    const chartDescriptions = {

        bar: {
            icon: "📊",
            title: "Bar Chart",
            description:
                "Compare values across different categories. " +
                "Useful for sales, revenue, products and regions."
        },

        line: {
            icon: "📈",
            title: "Line Chart",
            description:
                "Show trends and changes over time. " +
                "Useful for monthly sales and performance."
        },

        pie: {
            icon: "🥧",
            title: "Pie Chart",
            description:
                "Show how each category contributes to the total. " +
                "Best for a small number of categories."
        },

        scatter: {
            icon: "⚬",
            title: "Scatter Plot",
            description:
                "Explore the relationship between two numerical values. " +
                "The X-Axis and Y-Axis should both be numerical."
        },

        histogram: {
            icon: "📶",
            title: "Histogram",
            description:
                "Understand the distribution of numerical values. " +
                "The selected Y-Axis column will be used."
        },

        area: {
            icon: "🏔️",
            title: "Area Chart",
            description:
                "Visualize trends and cumulative changes over time."
        },

        box: {
            icon: "📦",
            title: "Box Plot",
            description:
                "Explore the distribution, median and potential outliers."
        },

        heatmap: {
            icon: "🔥",
            title: "Heatmap",
            description:
                "Display numerical intensity using a color matrix. " +
                "Requires suitable numerical data."
        }

    };


    function updateChartInformation() {

        if (!chartType) return;

        const selectedType = chartType.value;
        const information = chartDescriptions[selectedType];

        if (!information) return;

        if (chartInfoIcon) {
            chartInfoIcon.textContent = information.icon;
        }

        if (chartInfoTitle) {
            chartInfoTitle.textContent = information.title;
        }

        if (chartInfoDescription) {
            chartInfoDescription.textContent = information.description;
        }

        if (chartInfo) {
            chartInfo.dataset.chartType = selectedType;
        }
    }


    if (chartType) {
        chartType.addEventListener("change", updateChartInformation);
        updateChartInformation();
    }


    // ==========================================
    // FORM DOUBLE-SUBMISSION PROTECTION
    // ==========================================

    document.querySelectorAll(".upload-form, .column-form").forEach(
        function (form) {

            form.addEventListener("submit", function () {

                const button = form.querySelector(
                    'button[type="submit"]'
                );

                if (button) {
                    button.disabled = true;
                    button.classList.add("is-loading");
                }
            });
        }
    );


    // ==========================================
    // SIDEBAR SMOOTH SCROLL
    // ==========================================

    document.querySelectorAll('.sidebar a[href^="#"]').forEach(
        function (link) {

            link.addEventListener("click", function (event) {

                const target = document.querySelector(
                    this.getAttribute("href")
                );

                if (target) {
                    event.preventDefault();

                    target.scrollIntoView({
                        behavior: "smooth",
                        block: "start"
                    });
                }
            });
        }
    );

});


/* ==========================================
   DRAG & DROP DATASET UPLOAD
========================================== */
document.addEventListener("DOMContentLoaded", function () {
    const fileInput = document.getElementById("id_file");
    const uploadArea = document.querySelector(".upload-area");
    const fileName = document.getElementById("file-name");

    if (!fileInput || !uploadArea) return;

    ["dragenter", "dragover"].forEach(function (eventName) {
        uploadArea.addEventListener(eventName, function (event) {
            event.preventDefault();
            event.stopPropagation();
            uploadArea.classList.add("is-dragover");
        });
    });

    ["dragleave", "dragend", "drop"].forEach(function (eventName) {
        uploadArea.addEventListener(eventName, function (event) {
            event.preventDefault();
            event.stopPropagation();
            uploadArea.classList.remove("is-dragover");
        });
    });

    uploadArea.addEventListener("drop", function (event) {
        const files = event.dataTransfer && event.dataTransfer.files;
        if (!files || !files.length) return;

        try {
            const transfer = new DataTransfer();
            transfer.items.add(files[0]);
            fileInput.files = transfer.files;
            fileInput.dispatchEvent(new Event("change", { bubbles: true }));
        } catch (error) {
            console.warn("Could not attach the dropped file:", error);
            if (fileName) fileName.textContent = "Please click to select your file.";
        }
    });
});


/* ==========================================
   3D MOTION / SCROLL REVEAL
   Progressive enhancement only
========================================== */
document.addEventListener("DOMContentLoaded", function () {
    const reduceMotion = window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    if (reduceMotion) return;

    document.body.classList.add("motion-ready");

    const revealTargets = document.querySelectorAll(
        ".panel, .dataset-section, .generated-chart-section, .page-footer"
    );

    revealTargets.forEach(function (element, index) {
        element.classList.add("reveal-on-scroll");
        element.style.transitionDelay = (index % 3) * 70 + "ms";
    });

    if ("IntersectionObserver" in window) {
        const observer = new IntersectionObserver(function (entries, currentObserver) {
            entries.forEach(function (entry) {
                if (entry.isIntersecting) {
                    entry.target.classList.add("is-visible");
                    currentObserver.unobserve(entry.target);
                }
            });
        }, {
            threshold: 0.08,
            rootMargin: "0px 0px -35px 0px"
        });

        revealTargets.forEach(function (element) {
            observer.observe(element);
        });
    } else {
        revealTargets.forEach(function (element) {
            element.classList.add("is-visible");
        });
    }

    // Subtle pointer tilt for the hero only; disabled on touch layouts.
    const hero = document.querySelector(".welcome-section");
    const finePointer = window.matchMedia &&
        window.matchMedia("(hover: hover) and (pointer: fine)").matches;

    if (hero && finePointer) {
        hero.addEventListener("pointermove", function (event) {
            const rect = hero.getBoundingClientRect();
            const x = (event.clientX - rect.left) / rect.width;
            const y = (event.clientY - rect.top) / rect.height;
            const rotateY = (x - 0.5) * 5;
            const rotateX = (0.5 - y) * 4;

            hero.style.transform =
                "perspective(1000px) rotateX(" + rotateX +
                "deg) rotateY(" + rotateY + "deg) translateY(-2px)";
        });

        hero.addEventListener("pointerleave", function () {
            hero.style.transform = "";
        });
    }
});


/* ==========================================
   INTERACTIVE 3D TILT — CARDS & CHART SURFACES
   Mouse-only enhancement; no impact on forms.
========================================== */
document.addEventListener("DOMContentLoaded", function () {
    const reduceMotion = window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const finePointer = window.matchMedia &&
        window.matchMedia("(hover: hover) and (pointer: fine)").matches;

    if (reduceMotion || !finePointer) return;

    const surfaces = document.querySelectorAll(
        ".stat-card, .info-card, .upload-area, .generated-chart-section, .chart-info"
    );

    surfaces.forEach(function (surface) {
        let frame = null;

        surface.addEventListener("pointermove", function (event) {
            const rect = surface.getBoundingClientRect();
            if (!rect.width || !rect.height) return;

            const x = (event.clientX - rect.left) / rect.width;
            const y = (event.clientY - rect.top) / rect.height;
            const rotateY = (x - 0.5) * 7;
            const rotateX = (0.5 - y) * 6;

            if (frame) cancelAnimationFrame(frame);
            frame = requestAnimationFrame(function () {
                surface.style.setProperty("--tilt-x", rotateX.toFixed(2) + "deg");
                surface.style.setProperty("--tilt-y", rotateY.toFixed(2) + "deg");
            });
        });

        surface.addEventListener("pointerleave", function () {
            if (frame) cancelAnimationFrame(frame);
            surface.style.setProperty("--tilt-x", "0deg");
            surface.style.setProperty("--tilt-y", "0deg");
        });
    });
});


/* ==========================================
   AMBIENT 3D LIGHT — POINTER-TRACKED GLOW
========================================== */
document.addEventListener("DOMContentLoaded", function () {
    const reduceMotion = window.matchMedia &&
        window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const finePointer = window.matchMedia &&
        window.matchMedia("(hover: hover) and (pointer: fine)").matches;
    if (reduceMotion || !finePointer) return;

    const root = document.documentElement;
    let frame = null;
    let lastX = 0;
    let lastY = 0;

    document.addEventListener("pointermove", function (event) {
        lastX = (event.clientX / window.innerWidth) * 100;
        lastY = (event.clientY / window.innerHeight) * 100;
        if (frame) return;
        frame = requestAnimationFrame(function () {
            root.style.setProperty("--pointer-x", lastX.toFixed(2) + "%");
            root.style.setProperty("--pointer-y", lastY.toFixed(2) + "%");
            frame = null;
        });
    }, { passive: true });
});


/* MULTI-FILE MERGE UPLOAD AND PREVIEW */
document.addEventListener("DOMContentLoaded", function () {
    const input = document.getElementById("merge_files");
    const label = document.querySelector(".merge-upload-area");
    const names = document.getElementById("merge-file-names");

    if (input && names) {
        input.addEventListener("change", function () {
            const files = Array.from(input.files || []);
            names.textContent = files.length ? files.map(file => file.name).join(" · ") : "No files selected";
        });
    }
    if (input && label) {
        ["dragenter", "dragover"].forEach(name => label.addEventListener(name, event => {
            event.preventDefault();
            label.classList.add("is-dragover");
        }));
        ["dragleave", "drop"].forEach(name => label.addEventListener(name, event => {
            event.preventDefault();
            label.classList.remove("is-dragover");
        }));
        label.addEventListener("drop", function (event) {
            const files = event.dataTransfer && event.dataTransfer.files;
            if (!files || !files.length) return;
            try {
                const transfer = new DataTransfer();
                Array.from(files).forEach(file => transfer.items.add(file));
                input.files = transfer.files;
                input.dispatchEvent(new Event("change", {bubbles: true}));
            } catch (error) {
                console.warn("Unable to attach dropped files:", error);
            }
        });
    }

    const previewElement = document.getElementById("merge-preview-data");
    const columnsElement = document.getElementById("merge-preview-columns");
    if (!previewElement || !columnsElement) return;
    try {
        const records = JSON.parse(previewElement.textContent);
        const columns = JSON.parse(columnsElement.textContent);
        const header = document.getElementById("merge-table-header");
        const body = document.getElementById("merge-table-body");
        if (!header || !body) return;
        const filterColumn = document.getElementById("preview-filter-column");
        const filterQuery = document.getElementById("preview-filter-query");
        const clearFilter = document.getElementById("clear-preview-filter");
        if (filterColumn) {
            columns.forEach(column => {
                const option = document.createElement("option");
                option.value = column;
                option.textContent = column;
                filterColumn.appendChild(option);
            });
        }
        function renderFilteredPreview() {
            const selectedColumn = filterColumn ? filterColumn.value : "";
            const query = filterQuery ? filterQuery.value.trim().toLocaleLowerCase() : "";
            const filtered = records.filter(record => {
                const candidates = selectedColumn ? [record[selectedColumn]] : columns.map(column => record[column]);
                return !query || candidates.some(value => String(value ?? "").toLocaleLowerCase().includes(query));
            });
            body.replaceChildren();
            filtered.forEach(record => {
                const tr = document.createElement("tr");
                columns.forEach(column => {
                    const td = document.createElement("td");
                    const value = record[column];
                    td.textContent = value === null || value === undefined || value === "" ? "—" : String(value);
                    tr.appendChild(td);
                });
                body.appendChild(tr);
            });
            const footer = document.querySelector("#merge-result-section .table-footer");
            if (footer) footer.textContent = "Showing " + filtered.length.toLocaleString() + " of " + records.length.toLocaleString() + " preview records (up to 100).";
        }
        if (filterColumn) filterColumn.addEventListener("change", renderFilteredPreview);
        if (filterQuery) filterQuery.addEventListener("input", renderFilteredPreview);
        if (clearFilter) clearFilter.addEventListener("click", function () {
            if (filterColumn) filterColumn.value = "";
            if (filterQuery) filterQuery.value = "";
            renderFilteredPreview();
        });
        renderFilteredPreview();
    } catch (error) {
        console.error("Unable to render merged data preview:", error);
    }
});


/* TEMPORARY CLEANED DATASET SESSION + CHART SOURCE */
document.addEventListener("DOMContentLoaded", function () {
    const storageKey = "vizora.cleanedDataset.v1";
    const embedded = document.getElementById("cleaned-dataset-json");
    const source = document.getElementById("data-source");
    const chartForm = document.querySelector(".column-form");
    const cleanedPayload = document.getElementById("cleaned-data-payload");
    const downloadForm = document.getElementById("download-cleaned-form");
    const downloadPayload = document.getElementById("download-cleaned-payload");
    const insightsPdfForm = document.getElementById("download-insights-pdf-form");
    const insightsPdfPayload = document.getElementById("insights-pdf-payload");
    const status = document.getElementById("cleaned-session-status");
    const xSelect = document.getElementById("id_x_column");
    const ySelect = document.getElementById("id_y_column");
    const categorySelect = document.getElementById("id_category_column");
    const aggregationSelect = document.getElementById("id_aggregation");
    const datasetId = document.getElementById("id_dataset_id");

    let cleanedJson = "";
    let cleanedRows = [];
    let sessionStored = false;
    let uploadedRows = [];
    try {
        const uploadedElement = document.getElementById("preview-data");
        uploadedRows = uploadedElement ? JSON.parse(uploadedElement.textContent) : [];
    } catch (error) {
        uploadedRows = [];
    }

    if (embedded) {
        try {
            const embeddedValue = JSON.parse(embedded.textContent);
            cleanedJson = typeof embeddedValue === "string"
                ? embeddedValue
                : JSON.stringify(embeddedValue);
            cleanedRows = JSON.parse(cleanedJson);
            if (Array.isArray(cleanedRows) && cleanedRows.length) {
                try {
                    sessionStorage.setItem(storageKey, cleanedJson);
                    sessionStored = true;
                } catch (storageError) {
                    console.warn("Cleaned dataset could not be retained in sessionStorage:", storageError);
                }
            }
        } catch (error) {
            console.error("Could not read the cleaned dataset:", error);
        }
    } else {
        try {
            cleanedJson = sessionStorage.getItem(storageKey) || "";
            cleanedRows = cleanedJson ? JSON.parse(cleanedJson) : [];
            sessionStored = !!cleanedJson;
        } catch (error) {
            console.warn("Could not restore the temporary cleaned dataset:", error);
            cleanedJson = "";
            cleanedRows = [];
        }
    }

    const hasCleanedData = Array.isArray(cleanedRows) && cleanedRows.length > 0;
    const originalChoices = {
        x: xSelect ? Array.from(xSelect.options).map(option => [option.value, option.textContent]) : [],
        y: ySelect ? Array.from(ySelect.options).map(option => [option.value, option.textContent]) : [],
        category: categorySelect ? Array.from(categorySelect.options).map(option => [option.value, option.textContent]) : []
    };

    function setOptions(select, options, includeBlank) {
        if (!select) return;

        // Keep the server-rendered/user-selected value when rebuilding options.
        // Without this, a POST response or page refresh silently selects the first column.
        const previousValue = select.value;

        select.replaceChildren();
        if (includeBlank) {
            const blank = document.createElement("option");
            blank.value = "";
            blank.textContent = "No Category";
            select.appendChild(blank);
        }
        options.forEach(function (value) {
            const option = document.createElement("option");
            option.value = value;
            option.textContent = value;
            select.appendChild(option);
        });

        const hasPreviousValue = Array.from(select.options).some(
            option => option.value === previousValue
        );
        if (hasPreviousValue) {
            select.value = previousValue;
        } else if (select.options.length) {
            select.selectedIndex = 0;
        }
    }

    function setSourceFields() {
        if (!source) return;
        const useCleaned = source.value === "cleaned";
        if (cleanedPayload) cleanedPayload.value = useCleaned ? cleanedJson : "";
        if (datasetId) datasetId.disabled = useCleaned;

        if (useCleaned && hasCleanedData) {
            const columns = Object.keys(cleanedRows[0] || {});
            const numericColumns = columns.filter(function (column) {
                const values = cleanedRows.map(row => row[column]).filter(value =>
                    value !== null && value !== "" && value !== undefined
                );
                return values.length > 0 && values.every(value =>
                    typeof value === "number"
                );
            });
            setOptions(xSelect, columns, false);
            setOptions(ySelect, columns, false);
            setOptions(categorySelect, columns, true);
            if (status) status.textContent = "Temporary cleaned dataset ready · " + cleanedRows.length.toLocaleString() + " rows · " + columns.length + " columns." + (sessionStored ? " Stored only for this tab session." : " Browser storage limit reached; use it before leaving this page.");
        } else if (useCleaned) {
            if (status) status.textContent = "No cleaned dataset in this tab session. Run Merge & Clean first.";
            setOptions(xSelect, [], false);
            setOptions(ySelect, [], false);
            setOptions(categorySelect, [], true);
        } else {
            const availableColumns = originalChoices.x.map(item => item[0]).filter(Boolean);
            setOptions(xSelect, availableColumns, false);
            // Build Y-axis from X-axis columns too, so categorical fields remain selectable
            // even if an older rendered form supplied an empty numeric-only Y list.
            setOptions(ySelect, availableColumns, false);
            setOptions(categorySelect, originalChoices.category.filter(item => item[0]).map(item => item[0]), true);
            if (status) status.textContent = "Using the saved uploaded dataset.";
        }
        updateAggregationOptions();
    }

    function updateAggregationOptions() {
        if (!aggregationSelect || !ySelect) return;
        const selectedColumn = ySelect.value;
        let numeric = false;
        if (source && source.value === "cleaned" && hasCleanedData) {
            const values = cleanedRows.map(row => row[selectedColumn]).filter(value =>
                value !== null && value !== "" && value !== undefined
            );
            numeric = values.length > 0 && values.every(value =>
                typeof value === "number"
            );
        } else {
            const values = uploadedRows.map(row => row[selectedColumn]).filter(value =>
                value !== null && value !== "" && value !== undefined
            );
            numeric = values.length > 0 && values.every(value =>
                typeof value === "number"
            );
        }
        const choices = numeric
            ? [["sum", "Sum"], ["mean", "Average"], ["count", "Count"], ["min", "Minimum"], ["max", "Maximum"]]
            : [["count", "Count"]];
        const previous = aggregationSelect.value;
        aggregationSelect.replaceChildren();
        choices.forEach(([value, label]) => {
            const option = document.createElement("option");
            option.value = value;
            option.textContent = label;
            aggregationSelect.appendChild(option);
        });
        aggregationSelect.value = choices.some(item => item[0] === previous)
            ? previous
            : (numeric ? "sum" : "count");
    }

    if (ySelect) ySelect.addEventListener("change", updateAggregationOptions);

    if (source) {
        if (hasCleanedData) source.value = "cleaned";
        else if (datasetId && datasetId.value) source.value = "uploaded";
        source.addEventListener("change", setSourceFields);
        setSourceFields();
    }

    if (chartForm) {
        chartForm.addEventListener("submit", function (event) {
            if (source && source.value === "cleaned") {
                if (!hasCleanedData) {
                    event.preventDefault();
                    if (status) status.textContent = "Run Merge & Clean before selecting this source.";
                    return;
                }
                if (cleanedPayload) cleanedPayload.value = cleanedJson;
            }
        });
    }

    if (downloadForm) {
        downloadForm.addEventListener("submit", function (event) {
            if (!hasCleanedData) {
                event.preventDefault();
                if (status) status.textContent = "The temporary cleaned dataset is no longer available. Run Merge & Clean again.";
                return;
            }
            if (downloadPayload) downloadPayload.value = cleanedJson;
        });
    }

    if (insightsPdfForm) {
        insightsPdfForm.addEventListener("submit", function (event) {
            if (!hasCleanedData) {
                event.preventDefault();
                if (status) status.textContent = "The temporary cleaned dataset is no longer available. Run Merge & Clean again.";
                return;
            }
            if (insightsPdfPayload) insightsPdfPayload.value = cleanedJson;
        });
    }

    // Keep the session-only dataset independent from the Generated Chart output.
    window.addEventListener("pagehide", function () {
        // sessionStorage is intentionally retained for this tab until it is closed.
    });
});


/* AUTOMATIC CLEANING REVIEW GATE */
document.addEventListener("DOMContentLoaded", function () {
    const continueButton = document.getElementById("continue-to-chart-builder");
    const builder = document.getElementById("builder-section");
    if (!continueButton || !builder) return;

    continueButton.addEventListener("click", function () {
        builder.hidden = false;
        builder.scrollIntoView({ behavior: "smooth", block: "start" });
    });
});
