const app = document.getElementById("app");
let notice = "";
let analysisAssessment = null;

const analysisImages = [
    {
        file: "classification_confusion_matrices.png",
        title: "Classification Confusion Matrices",
        alt: "Confusion matrices for the notebook's classification models.",
        description: "True and predicted labels for each classification model.",
    },
    {
        file: "classification_roc_and_accuracy.png",
        title: "ROC Curves and Accuracy Comparison",
        alt: "ROC curves and a grouped chart comparing cross-validation and test accuracy.",
        description: "ROC curves and cross-validation versus test accuracy.",
    },
    {
        file: "decision_tree_shelter_prediction.png",
        title: "Decision Tree: Shelter Prediction",
        alt: "Decision tree diagram showing shelter prediction rules.",
        description: "The decision rules used by the notebook's shelter prediction tree.",
    },
    {
        file: "linear_regression_actual_vs_predicted.png",
        title: "Linear Regression: Actual vs. Predicted Damage",
        alt: "Scatter plot comparing actual and predicted damage scores against an ideal-fit line.",
        description: "Actual damage scores compared with linear-regression predictions.",
    },
    {
        file: "random_forest_feature_importance.png",
        title: "Random Forest Feature Importance",
        alt: "Horizontal bar chart ranking features by Random Forest importance.",
        description: "Relative importance of features in the notebook's Random Forest.",
    },
];

const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
}[char]));

async function api(path, options = {}) {
    const response = await fetch(`/api/${path}`, {
        ...options,
        headers: {
            ...(options.body ? { "Content-Type": "application/json" } : {}),
            ...options.headers,
        },
    });
    const result = await response.json();
    if (!response.ok) {
        throw new Error(result.error || "The request failed.");
    }
    return result;
}

function message() {
    if (!notice) return "";
    const result = `<p class="message success" role="status">${escapeHtml(notice)}</p>`;
    notice = "";
    return result;
}

function table(headers, rows, emptyMessage) {
    return `<div class="table-container"><table><thead><tr>${headers
        .map((header) => `<th>${header}</th>`).join("")}</tr></thead><tbody>${
        rows || `<tr><td colspan="${headers.length}">${emptyMessage}</td></tr>`
    }</tbody></table></div>`;
}

function stat(title, value) {
    return `<div class="card"><h3>${escapeHtml(title)}</h3><p class="number">${escapeHtml(value)}</p></div>`;
}

function barList(items, labelKey, valueKey) {
    const maximum = Math.max(1, ...items.map((item) => item[valueKey]));
    return items.map((item) => `<div class="bar-row">
        <div class="bar-label"><span>${escapeHtml(item[labelKey])}</span>
            <strong>${escapeHtml(item[valueKey])}</strong></div>
        <div class="bar-track"><span style="width:${Math.round(item[valueKey] / maximum * 100)}%"></span></div>
    </div>`).join("");
}

function barFigure(title, description, items, labelKey, valueKey, maximum, formatValue) {
    const rows = items.map((item) => {
        const value = Number(item[valueKey]);
        const width = maximum > 0 ? Math.min(100, value / maximum * 100) : 0;
        return `<div class="chart-row">
            <div class="bar-label"><span>${escapeHtml(item[labelKey])}</span>
                <strong>${escapeHtml(formatValue(value))}</strong></div>
            <div class="bar-track"><span style="width:${width}%"></span></div>
        </div>`;
    }).join("");
    return `<figure class="card analysis-figure">
        <figcaption><h3>${escapeHtml(title)}</h3><p class="analysis-note">${escapeHtml(description)}</p></figcaption>
        ${rows || '<p class="analysis-note">No chart data available.</p>'}
    </figure>`;
}

function confusionMatrixFigure(modelName, accuracy, matrix, labels) {
    const maximum = Math.max(1, ...matrix.flat());
    const rows = matrix.map((row, rowIndex) => `<tr>
        <th scope="row">${escapeHtml(labels[rowIndex])}</th>
        ${row.map((count) => {
            const strength = count / maximum;
            const background = `rgba(2, 132, 199, ${0.12 + strength * 0.68})`;
            const color = strength > 0.55 ? "white" : "#1e293b";
            return `<td style="background:${background};color:${color}">${escapeHtml(count)}</td>`;
        }).join("")}
    </tr>`).join("");
    return `<figure class="card analysis-figure">
        <figcaption><h3>${escapeHtml(modelName)}</h3>
            <p class="analysis-note">Test accuracy: ${escapeHtml(accuracy)}%</p>
        </figcaption>
        <div class="table-container"><table class="confusion-matrix">
            <caption>Actual labels are rows; predicted labels are columns</caption>
            <thead><tr><th scope="col">Actual \\ Predicted</th>
                ${labels.map((label) => `<th scope="col">${escapeHtml(label)}</th>`).join("")}
            </tr></thead><tbody>${rows}</tbody>
        </table></div>
    </figure>`;
}

function imageGallery() {
    const figures = analysisImages.map((image) => {
        const source = `/Image/${encodeURIComponent(image.file)}`;
        return `<figure class="analysis-image-card">
            <a href="${source}" target="_blank" rel="noopener">
                <img src="${source}" alt="${escapeHtml(image.alt)}" loading="lazy" decoding="async">
            </a>
            <figcaption>
                <h4>${escapeHtml(image.title)}</h4>
                <p>${escapeHtml(image.description)}</p>
            </figcaption>
        </figure>`;
    }).join("");
    return `<section class="card analysis-image-gallery">
        <h3>Saved ML Figures</h3>
        <p class="analysis-note">These notebook figures are shown from the project Image folder. Their saved scores may use a different dataset or split than the live analysis above.</p>
        <div class="analysis-image-grid">${figures}</div>
    </section>`;
}

async function dashboard() {
    const summary = await api("dashboard");
    app.innerHTML = `${message()}<h2>Dashboard</h2>
        <section class="stats">
            ${stat("Registered Families", summary.family_count)}
            ${stat("People Affected", summary.people_count)}
            ${stat("Families Served", summary.served_count)}
            ${stat("Shelters", summary.shelter_count)}
            ${stat("Inventory Items", summary.inventory_count)}
            ${stat("Distributions", summary.distribution_count)}
        </section>`;
}

async function families() {
    const search = new URLSearchParams(location.hash.split("?")[1] || "").get("q") || "";
    const records = await api(`families?q=${encodeURIComponent(search)}`);
    const rows = records.map((family) => `<tr>
        <td>${escapeHtml(family.familyId)}</td><td>${escapeHtml(family.headName)}</td>
        <td>${escapeHtml(family.phone)}</td><td>${escapeHtml(family.district)}</td>
        <td>${escapeHtml(family.members)}</td><td>${escapeHtml(family.damageLevel)}</td>
        <td>${family.receivedRelief ? "Received" : "Waiting"}</td>
        <td><button class="danger" data-delete-family="${escapeHtml(family.familyId)}">Delete</button></td>
    </tr>`).join("");
    app.innerHTML = `${message()}<h2>Family Management</h2>
        <section class="card"><h3>Register Affected Family</h3>
            <form id="family-form">
                <label>Family ID<input name="familyId" required></label>
                <label>Head of Family<input name="headName" required></label>
                <label>Phone Number (11 digits)<input name="phone" type="tel" pattern="[0-9]{11}" maxlength="11" required></label>
                <label>District<input name="district" required></label>
                <label>Upazila<input name="upazila" required></label>
                <label>Village<input name="village" required></label>
                <label>Total Family Members<input name="members" type="number" min="1" required></label>
                <label>Children<input name="children" type="number" min="0" value="0" required></label>
                <label>Elderly Members<input name="elderly" type="number" min="0" value="0" required></label>
                <label>Members with Disabilities<input name="disabledMembers" type="number" min="0" value="0" required></label>
                <label>Damage Level<select name="damageLevel" required>
                    <option>Low</option><option>Medium</option><option>High</option><option>Extreme</option>
                </select></label>
                <label>Shelter Needed<select name="shelterNeeded" required>
                    <option value="yes">Yes</option><option value="no">No</option>
                </select></label>
                <button type="submit">Register Family</button>
            </form>
        </section>
        <section class="card"><h3>Registered Families</h3>
            <form id="family-search"><label>Search by ID, name, phone, or district
                <input name="q" value="${escapeHtml(search)}"></label><button>Search</button>
                <a href="#families">Show All</a>
            </form>
            ${table(["Family ID", "Head of Family", "Phone", "District", "Members", "Damage", "Relief Status", "Action"], rows, "No family records found.")}
        </section>`;
}

async function inventory() {
    const records = await api("inventory");
    const rows = records.map((item) => `<tr>
        <td>${escapeHtml(item.itemId)}</td><td>${escapeHtml(item.itemName)}</td>
        <td>${escapeHtml(item.quantity)}</td><td>${escapeHtml(item.unit)}</td>
        <td>${escapeHtml(item.minimumStock)}</td>
        <td>${item.quantity <= item.minimumStock ? '<span class="low-stock">Low Stock</span>' : '<span class="available">Available</span>'}</td>
        <td><form data-update-inventory="${escapeHtml(item.itemId)}">
            <label>Quantity<input name="quantity" type="number" min="0" value="${escapeHtml(item.quantity)}" required></label>
            <label>Minimum stock<input name="minimumStock" type="number" min="0" value="${escapeHtml(item.minimumStock)}" required></label>
            <button>Update</button>
        </form></td>
        <td><button class="danger" data-delete-inventory="${escapeHtml(item.itemId)}">Delete</button></td>
    </tr>`).join("");
    app.innerHTML = `${message()}<h2>Relief Inventory Management</h2>
        <section class="card"><h3>Add New Item</h3>
            <form id="inventory-form">
                <label>Item ID<input name="itemId" required></label>
                <label>Item Name<input name="itemName" required></label>
                <label>Quantity<input name="quantity" type="number" min="0" required></label>
                <label>Unit<input name="unit" required></label>
                <label>Minimum Stock Level<input name="minimumStock" type="number" min="0" required></label>
                <button type="submit">Add Item</button>
            </form>
        </section>
        <section class="card"><h3>Available Inventory</h3>
            ${table(["Item ID", "Name", "Quantity", "Unit", "Minimum Stock", "Status", "Update Stock", "Action"], rows, "No inventory items found.")}
        </section>`;
}

async function shelters() {
    const [records, familyRecords] = await Promise.all([api("shelters"), api("families")]);
    const rows = records.map((shelter) => `<tr>
        <td>${escapeHtml(shelter.shelterId)}</td><td>${escapeHtml(shelter.shelterName)}</td>
        <td>${escapeHtml(shelter.district)}</td><td>${escapeHtml(shelter.capacity)}</td>
        <td>${escapeHtml(shelter.currentOccupancy)}</td>
        <td>${escapeHtml(shelter.capacity - shelter.currentOccupancy)}</td>
        <td><form data-update-shelter="${escapeHtml(shelter.shelterId)}">
            <label>Name<input name="shelterName" value="${escapeHtml(shelter.shelterName)}" required></label>
            <label>District<input name="district" value="${escapeHtml(shelter.district)}" required></label>
            <label>Capacity<input name="capacity" type="number" min="${escapeHtml(shelter.currentOccupancy)}" value="${escapeHtml(shelter.capacity)}" required></label>
            <button>Update</button>
        </form></td>
        <td><button class="danger" data-delete-shelter="${escapeHtml(shelter.shelterId)}">Delete</button></td>
    </tr>`).join("");
    const familyRows = familyRecords.map((family) => `<tr>
        <td>${escapeHtml(family.familyId)}</td><td>${escapeHtml(family.headName)}</td>
        <td>${escapeHtml(family.district)}</td><td>${family.shelterNeeded ? "Yes" : "No"}</td>
    </tr>`).join("");
    app.innerHTML = `${message()}<h2>Shelter Management</h2>
        <section class="card"><h3>Add Shelter</h3>
            <form id="shelter-form">
                <label>Shelter ID<input name="shelterId" type="number" min="1" required></label>
                <label>Shelter Name<input name="shelterName" required></label>
                <label>District<input name="district" required></label>
                <label>Total Capacity<input name="capacity" type="number" min="0" required></label>
                <button type="submit">Add Shelter</button>
            </form>
        </section>
        <section class="card"><h3>Registered Shelters</h3>
            ${table(["ID", "Shelter", "District", "Capacity", "Occupancy", "Available Places", "Update", "Delete"], rows, "No shelters registered yet.")}
        </section>
        <section class="card"><h3>Registered Families</h3>
            ${table(["Family ID", "Family Head", "District", "Shelter Needed"], familyRows, "No families registered.")}
        </section>`;
}

async function distribution() {
    const [familyRecords, records] = await Promise.all([
        api("families"),
        api("distributions"),
    ]);
    const eligible = familyRecords.filter((family) => !family.receivedRelief);
    const options = eligible.map((family) => `<option value="${escapeHtml(family.familyId)}">
        ${escapeHtml(family.familyId)} - ${escapeHtml(family.headName)} - ${escapeHtml(family.damageLevel)} Damage
    </option>`).join("");
    const rows = records.map((record) => `<tr>
        <td>${escapeHtml(record.distributionId)}</td><td>${escapeHtml(record.date)}</td>
        <td>${escapeHtml(record.familyId)}</td><td>${escapeHtml(record.headName)}</td>
        <td>${escapeHtml(record.package)}</td>
        <td>${record.items.map((item) => `${escapeHtml(item.itemName)}: ${escapeHtml(item.quantity)} ${escapeHtml(item.unit)}`).join("<br>")}</td>
    </tr>`).join("");
    app.innerHTML = `${message()}<h2>Relief Distribution</h2>
        <section class="card"><h3>Distribute Relief Package</h3>
            <p>The system selects the relief package according to the family's recorded damage level.</p>
            <form id="distribution-form"><label>Select Eligible Family
                <select name="familyId" required><option value="">-- Select Family --</option>${options}</select>
            </label><button ${eligible.length ? "" : "disabled"}>Distribute Relief</button></form>
        </section>
        <section class="card"><h3>Distribution History</h3>
            ${table(["Distribution ID", "Date", "Family ID", "Family Head", "Package", "Items Distributed"], rows, "No distributions recorded yet.")}
        </section>`;
}

async function reports() {
    const [summary, inventoryRecords, distributionRecords, groups] = await Promise.all([
        api("dashboard"), api("inventory"), api("distributions"), api("reports"),
    ]);
    const districtRows = groups.by_district.map((entry) =>
        `<tr><td>${escapeHtml(entry.district)}</td><td>${escapeHtml(entry.count)}</td></tr>`).join("");
    const damageRows = groups.by_damage.map((entry) =>
        `<tr><td>${escapeHtml(entry.damage)}</td><td>${escapeHtml(entry.count)}</td></tr>`).join("");
    const inventoryRows = inventoryRecords.map((item) => `<tr>
        <td>${escapeHtml(item.itemName)}</td><td>${escapeHtml(item.quantity)}</td>
        <td>${escapeHtml(item.unit)}</td>
        <td>${item.quantity <= item.minimumStock ? "Low Stock" : "Available"}</td>
    </tr>`).join("");
    const historyRows = distributionRecords.map((record) => `<tr>
        <td>${escapeHtml(record.distributionId)}</td><td>${escapeHtml(record.date)}</td>
        <td>${escapeHtml(record.familyId)} - ${escapeHtml(record.headName)}</td>
        <td>${escapeHtml(record.package)}</td>
    </tr>`).join("");
    app.innerHTML = `${message()}<h2>Management Reports</h2>
        <section class="stats">
            ${stat("Total Families", summary.family_count)}
            ${stat("Families Served", summary.served_count)}
            ${stat("Total People Affected", summary.people_count)}
            ${stat("Total Shelters", summary.shelter_count)}
            ${stat("Inventory Items", summary.inventory_count)}
            ${stat("Total Distributions", summary.distribution_count)}
        </section>
        <section class="card"><h3>Families by District</h3>${table(["District", "Number of Families"], districtRows, "No district data available.")}</section>
        <section class="card"><h3>Families by Damage Level</h3>${table(["Damage Level", "Number of Families"], damageRows, "No damage data available.")}</section>
        <section class="card"><h3>Inventory Summary</h3>${table(["Item", "Quantity", "Unit", "Status"], inventoryRows, "No inventory records available.")}</section>
        <section class="card"><h3>Relief Distribution History</h3>${table(["ID", "Date", "Family", "Package"], historyRows, "No distribution history available.")}</section>`;
}

async function analysis() {
    const report = await api("analysis");
    const cleaning = report.cleaning;
    const metrics = report.model_metrics;
    const needRows = report.relief_needs.map((item) => `<tr>
        <td>${escapeHtml(item.item)}</td><td>${escapeHtml(item.households)}</td>
        <td>${escapeHtml(item.percentage)}%</td>
    </tr>`).join("");
    const areaRows = report.shelter_by_area.map((item) => `<tr>
        <td>${escapeHtml(item.area_type)}</td><td>${escapeHtml(item.households)}</td>
        <td>${escapeHtml(item.needs_shelter)}</td><td>${escapeHtml(item.shelter_percentage)}%</td>
    </tr>`).join("");
    const depthRows = report.depth_damage.map((item) => `<tr>
        <td>${escapeHtml(item.water_depth)}</td><td>${escapeHtml(item.damage_severity)}</td>
        <td>${escapeHtml(item.households)}</td>
    </tr>`).join("");
    const classRows = ["No shelter needed", "Needs shelter"].map((label) => {
        const result = metrics.random_forest_report[label];
        return `<tr><td>${escapeHtml(label)}</td>
            <td>${(result.precision * 100).toFixed(1)}%</td>
            <td>${(result.recall * 100).toFixed(1)}%</td>
            <td>${(result["f1-score"] * 100).toFixed(1)}%</td></tr>`;
    }).join("");
    const benchmarkRows = (metrics.supervised_benchmark || []).map((item) => `<tr>
        <td>${escapeHtml(item.model_name)}</td>
        <td>${escapeHtml(item.accuracy)}%</td>
        <td>${escapeHtml(item.precision)}</td>
        <td>${escapeHtml(item.recall)}</td>
        <td>${escapeHtml(item.f1_score)}</td>
    </tr>`).join("");
    const trainTestRows = (metrics.supervised_benchmark || []).map((item) => `<tr>
        <td>${escapeHtml(item.model_name)}</td>
        <td>${Number(item.train_accuracy).toFixed(2)}</td>
        <td>${Number(item.accuracy).toFixed(2)}</td>
        <td>${Number(item.accuracy_gap).toFixed(2)}</td>
    </tr>`).join("");
    const regressionRows = (metrics.regression_benchmark || []).map((item) => `<tr>
        <td>${escapeHtml(item.model_name)}</td>
        <td>${escapeHtml(item.mae)}</td>
        <td>${escapeHtml(item.mse)}</td>
        <td>${escapeHtml(item.rmse)}</td>
        <td>${escapeHtml(item.r2_score)}</td>
    </tr>`).join("");
    const reliefAreaRows = (report.relief_by_area || []).map((item) => `<tr>
        <td>${escapeHtml(item.area_type)}</td><td>${escapeHtml(item.households)}</td>
        ${Object.values(item.needs).map((count) => `<td>${escapeHtml(count)}</td>`).join("")}
    </tr>`).join("");
    const reliefItemNames = report.relief_needs.map((item) => item.item);
    const damageSummaryRows = (report.damage_summary || []).map((item) => `<tr>
        <td>${escapeHtml(item.damage_severity)}</td>
        <td>${escapeHtml(item.average_water_depth)}</td>
        <td>${escapeHtml(item.average_household_size)}</td>
        <td>${escapeHtml(item.shelter_requests)}</td>
        <td>${escapeHtml(item.households)}</td>
        <td>${escapeHtml(item.shelter_percentage)}%</td>
    </tr>`).join("");
    const perceptionBenefits = Object.keys((report.user_perception || [])[0]?.benefit_counts || {});
    const perceptionRows = (report.user_perception || []).map((item) => `<tr>
        <td>${escapeHtml(item.trust_level)}</td>
        ${perceptionBenefits.map((benefit) => `<td>${escapeHtml(item.benefit_counts[benefit] || 0)}</td>`).join("")}
    </tr>`).join("");
    const riskRows = (metrics.risk_segments || []).map((item) => `<tr>
        <td>${escapeHtml(item.tier)}</td>
        <td>${escapeHtml(item.households)}</td>
        <td>${escapeHtml(item.average_water_depth)}</td>
        <td>${escapeHtml(item.average_damage)}</td>
        <td>${escapeHtml(item.shelter_request_rate)}%</td>
    </tr>`).join("");
    const featureImportance = metrics.feature_importance || [];
    const regressionErrors = metrics.regression_benchmark || [];
    const riskSegments = metrics.risk_segments || [];
    const classifierBenchmark = metrics.supervised_benchmark || [];
    const pcaVariance = (metrics.pca_explained_variance || []).map((value, index) => ({
        component: `Principal component ${index + 1}`,
        variance: value * 100,
    }));
    const classifierMatrices = classifierBenchmark.map((item) =>
        confusionMatrixFigure(
            item.model_name,
            item.accuracy,
            item.confusion_matrix || [],
            ["No (0)", "Yes (1)"],
        ),
    ).join("");
    const assessmentModelRows = Object.entries(analysisAssessment?.classifier_predictions || {})
        .map(([name, item]) => `<tr>
            <td>${escapeHtml(name)}</td>
            <td>${item.shelter_required ? "Yes" : "No"}</td>
            <td>${escapeHtml(item.probability)}%</td>
        </tr>`).join("");
    const assessment = analysisAssessment ? `<section class="card assessment-result" aria-live="polite">
        <h3>Assessment result</h3>
        <p><strong>${analysisAssessment.shelter_required ? "Shelter review recommended" : "Shelter not predicted"}</strong>
            · Estimated probability: ${escapeHtml(analysisAssessment.probability)}%</p>
        <p>Estimated damage score: ${escapeHtml(analysisAssessment.predicted_damage_score)} / 3
            · Risk tier: ${escapeHtml(analysisAssessment.vulnerability_tier)}</p>
        ${table(["Classifier", "Shelter Predicted", "Probability"], assessmentModelRows, "No model predictions available.")}
        <p>${escapeHtml(analysisAssessment.priority_action)}</p>
        <p class="analysis-note">${escapeHtml(analysisAssessment.notice)}</p>
    </section>` : "";

    app.innerHTML = `${message()}<h2>Survey Analysis</h2>
        <p class="analysis-note">Calculations and shelter assessment are based on the demonstration survey stored in the separate flood_analysis folder.</p>
        <section class="stats">
            ${stat("Survey Responses", cleaning.responses_before_cleaning)}
            ${stat("Responses After Cleaning", cleaning.responses_after_cleaning)}
            ${stat("Shelter Requests", `${report.summary.shelter_requests} (${report.summary.shelter_percentage}%)`)}
            ${stat("Random Forest Test Accuracy", `${(metrics.random_forest_accuracy * 100).toFixed(1)}%`)}
            ${stat("Logistic Regression Test Accuracy", `${(metrics.logistic_regression_accuracy * 100).toFixed(1)}%`)}
        </section>
        ${barFigure("Classifier Accuracy Comparison", `Accuracy on ${metrics.test_responses} held-out responses; scores are measured, not adjusted.`, classifierBenchmark, "model_name", "accuracy", 100, (value) => `${value.toFixed(1)}%`)}
        <section class="confusion-matrices">
            <h3>Confusion Matrices on Held-Out Test Set</h3>
            <p class="analysis-note">Each matrix uses the same held-out responses as its model's accuracy score.</p>
            <div class="confusion-matrix-grid">${classifierMatrices || '<p class="analysis-note">No confusion matrix data available.</p>'}</div>
        </section>
        <section class="card"><h3>Data cleaning</h3>
            <p>Removed ${escapeHtml(cleaning.duplicates_removed)} duplicate responses and
            ${escapeHtml(cleaning.invalid_responses_removed)} invalid responses; filled
            ${escapeHtml(cleaning.missing_depth_values_filled)} missing water-depth values.</p>
        </section>
        <section class="analysis-grid">
            <section class="card"><h3>Most Requested Relief</h3>
                ${table(["Relief Item", "Households", "Share of Responses"], needRows, "No relief-demand data available.")}
            </section>
            <section class="card"><h3>Relief Operation Problems</h3>
                ${barList(report.bottlenecks, "problem", "households")}
            </section>
        </section>
        <section class="card"><h3>Shelter Need by Area</h3>
            ${table(["Area", "Households", "Shelter Requests", "Request Rate"], areaRows, "No area data available.")}
        </section>
        <section class="card"><h3>Water Depth and Damage</h3>
            ${table(["Reported Water Depth", "Damage Severity", "Households"], depthRows, "No flood-depth data available.")}
        </section>
        <section class="analysis-grid">
            <section class="card"><h3>Relief Material Demand by Area</h3>
                ${table(["Area", "Households", ...reliefItemNames], reliefAreaRows, "No relief-by-area data available.")}
            </section>
            <section class="card"><h3>Damage Severity Summary</h3>
                ${table(["Damage", "Average Depth", "Average Household Size", "Shelter Requests", "Households", "Request Rate"], damageSummaryRows, "No damage summary available.")}
            </section>
        </section>
        <section class="card"><h3>AI Trust and Website Benefit</h3>
            ${table(["AI Trust", ...perceptionBenefits], perceptionRows, "No perception data available.")}
        </section>
        <section class="analysis-grid">
            <section class="card"><h3>Random Forest: Test-Set Classification</h3>
                <p>Evaluated on ${escapeHtml(metrics.test_responses)} held-out survey responses.</p>
                ${table(["Class", "Precision", "Recall", "F1 Score"], classRows, "No model metrics available.")}
            </section>
            ${barFigure("Random Forest Feature Importance", "Relative contribution of each input feature to the fitted Random Forest.", featureImportance, "feature", "importance", Math.max(1e-9, ...featureImportance.map((item) => item.importance)), (value) => `${(value * 100).toFixed(1)}%`)}
        </section>
        <section class="card"><h3>Supervised Model Benchmark</h3>
            <p class="analysis-note">Higher accuracy, precision, recall and F1 scores indicate better classification results.</p>
            ${table(["Model", "Accuracy", "Precision", "Recall", "F1 Score"], benchmarkRows, "No benchmark data available.")}
        </section>
        <section class="card"><h3>Train/test overfitting check</h3>
            <p class="analysis-note">Gap = train accuracy minus test accuracy, in percentage points. A larger positive gap can indicate overfitting; with this small survey, treat it as a rough diagnostic.</p>
            ${table(["Model", "Train Accuracy (%)", "Test Accuracy (%)", "Gap (Train - Test)"], trainTestRows, "No train/test accuracy data available.")}
        </section>
        <section class="analysis-grid">
            ${barFigure("Damage Severity Prediction Error (RMSE)", "Lower RMSE means predictions are closer to the observed damage scores.", regressionErrors, "model_name", "rmse", Math.max(1e-9, ...regressionErrors.map((item) => item.rmse)), (value) => value.toFixed(3))}
            ${barFigure("PCA Explained Variance", "Share of data variation represented by each principal component.", pcaVariance, "component", "variance", 100, (value) => `${value.toFixed(1)}%`)}
        </section>
        <section class="card"><h3>Damage Severity Regression Benchmark</h3>
            ${table(["Model", "MAE", "MSE", "RMSE", "R² Score"], regressionRows, "No regression metrics available.")}
        </section>
        <section class="analysis-grid">
            ${barFigure("Households by Risk Tier", "Number of survey households assigned to each K-Means vulnerability tier.", riskSegments, "tier", "households", Math.max(1, ...riskSegments.map((item) => item.households)), (value) => `${value} households`)}
            ${barFigure("Shelter Request Rate by Risk Tier", "Observed shelter-request share within each vulnerability tier.", riskSegments, "tier", "shelter_request_rate", 100, (value) => `${value.toFixed(1)}%`)}
        </section>
        <section class="card"><h3>K-Means Vulnerability Segments</h3>
            ${table(["Risk Tier", "Households", "Average Depth", "Average Damage", "Shelter Request Rate"], riskRows, "No risk segments available.")}
        </section>
        ${imageGallery()}
        <section class="card"><h3>Try a Shelter-Need Assessment</h3>
            <form id="analysis-form">
                <label>Area type<select name="area_type" required>
                    <option>Urban area</option><option>Rural village</option>
                    <option>Riverbank area</option><option>Coastal area</option><option>Char area</option>
                </select></label>
                <label>Floodwater depth<select name="water_depth" required>
                    <option>Below ankle level</option><option>Ankle to knee level</option>
                    <option>Knee to waist level</option><option>Waist to chest level</option>
                </select></label>
                <label>Damage severity<select name="damage_severity" required>
                    <option>No damage</option><option>Low damage</option>
                    <option>Medium damage</option><option>Completely destroyed</option>
                </select></label>
                <label>Household size<select name="household_size" required>
                    <option>1–2 members</option><option>3–4 members</option>
                    <option>5–6 members</option><option>7–8 members</option>
                </select></label>
                <label>Flood frequency in the last five years<select name="flood_frequency" required>
                    <option>Never</option><option>Once</option>
                    <option>2–3 times</option><option>4–5 times</option>
                </select></label>
                <button type="submit">Calculate Assessment</button>
            </form>
            ${assessment}
            <p class="analysis-note">The sample is small and for demonstration only. Do not use these predictions to make real emergency or relief decisions.</p>
        </section>`;
}

const pages = { dashboard, families, inventory, shelters, distribution, reports, analysis };

function formObject(form) {
    const values = Object.fromEntries(new FormData(form).entries());
    for (const key of ["members", "children", "elderly", "disabledMembers",
        "quantity", "minimumStock", "capacity", "shelterId"]) {
        if (key in values) values[key] = Number(values[key]);
    }
    return values;
}

async function handleSubmit(event) {
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    event.preventDefault();
    try {
        if (form.id === "family-search") {
            location.hash = `families?q=${encodeURIComponent(new FormData(form).get("q"))}`;
            return;
        }
        if (form.id === "family-form") {
            await api("families", { method: "POST", body: JSON.stringify(formObject(form)) });
            notice = "Family registered successfully.";
        } else if (form.id === "inventory-form") {
            await api("inventory", { method: "POST", body: JSON.stringify(formObject(form)) });
            notice = "Inventory item added successfully.";
        } else if (form.id === "shelter-form") {
            await api("shelters", { method: "POST", body: JSON.stringify(formObject(form)) });
            notice = "Shelter added successfully.";
        } else if (form.id === "distribution-form") {
            await api("distributions", { method: "POST", body: JSON.stringify(formObject(form)) });
            notice = "Relief package distributed successfully.";
        } else if (form.id === "analysis-form") {
            analysisAssessment = await api("analysis/assess", {
                method: "POST", body: JSON.stringify(formObject(form)),
            });
            notice = "Shelter assessment calculated.";
        } else if (form.matches("[data-update-inventory]")) {
            await api(`inventory/${encodeURIComponent(form.dataset.updateInventory)}`, {
                method: "PUT", body: JSON.stringify(formObject(form)),
            });
            notice = "Inventory updated successfully.";
        } else if (form.matches("[data-update-shelter]")) {
            await api(`shelters/${encodeURIComponent(form.dataset.updateShelter)}`, {
                method: "PUT", body: JSON.stringify(formObject(form)),
            });
            notice = "Shelter updated successfully.";
        }
        await render();
    } catch (error) {
        alert(error.message);
    }
}

async function handleClick(event) {
    const button = event.target.closest("button[data-delete-family], button[data-delete-inventory], button[data-delete-shelter]");
    if (!button) return;
    if (!confirm("Are you sure you want to delete this record?")) return;
    try {
        if (button.dataset.deleteFamily) {
            await api(`families/${encodeURIComponent(button.dataset.deleteFamily)}`, { method: "DELETE" });
        } else if (button.dataset.deleteInventory) {
            await api(`inventory/${encodeURIComponent(button.dataset.deleteInventory)}`, { method: "DELETE" });
        } else {
            await api(`shelters/${encodeURIComponent(button.dataset.deleteShelter)}`, { method: "DELETE" });
        }
        notice = "Record deleted successfully.";
        await render();
    } catch (error) {
        alert(error.message);
    }
}

async function render() {
    const pageName = location.hash.slice(1).split("?")[0] || "dashboard";
    const page = pages[pageName] || dashboard;
    try {
        await page();
    } catch (error) {
        app.innerHTML = `<section class="card message error"><h2>Unable to load this page</h2><p>${escapeHtml(error.message)}</p><p>Restart the Python server and check its console for details.</p></section>`;
    }
}

app.addEventListener("submit", handleSubmit);
app.addEventListener("click", handleClick);
window.addEventListener("hashchange", render);
render();
