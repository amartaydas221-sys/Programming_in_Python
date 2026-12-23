from functools import lru_cache
from pathlib import Path

import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    recall_score,
    r2_score,
)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor


DATA_FILE = Path(__file__).with_name("survey_data.csv")
RELIEF_ITEMS = ("Drinking water", "Dry food", "Rice", "Medicine")
FEATURES = ("depth_score", "damage_score", "hh_size_score", "flood_freq_score")
REGRESSION_FEATURES = ("depth_score", "hh_size_score", "flood_freq_score")

DEPTH_SCORES = {
    "Below ankle level": 1,
    "Ankle to knee level": 2,
    "Knee to waist level": 3,
    "Waist to chest level": 4,
}
DAMAGE_SCORES = {
    "No damage": 0,
    "Low damage": 1,
    "Medium damage": 2,
    "Completely destroyed": 3,
}
HOUSEHOLD_SCORES = {
    "1–2 members": 1,
    "3–4 members": 2,
    "5–6 members": 3,
    "7–8 members": 4,
}
FLOOD_FREQUENCY_SCORES = {
    "Never": 0,
    "Once": 1,
    "2–3 times": 2,
    "4–5 times": 3,
}
REQUIRED_COLUMNS = {
    "area_type",
    "household_size",
    "flood_frequency",
    "water_depth",
    "damage_severity",
    "required_shelter",
    "relief_needed",
    "biggest_problem",
    "website_benefit",
    "trust_ai",
}


def _load_survey():
    if not DATA_FILE.is_file():
        raise FileNotFoundError(f"Survey dataset not found: {DATA_FILE}")

    frame = pd.read_csv(DATA_FILE)
    missing_columns = REQUIRED_COLUMNS.difference(frame.columns)
    if missing_columns:
        raise ValueError(
            f"Survey dataset is missing columns: {', '.join(sorted(missing_columns))}"
        )
    initial_count = len(frame)
    frame = frame.drop_duplicates(
        subset=[
            "area_type",
            "household_size",
            "water_depth",
            "damage_severity",
            "relief_needed",
        ]
    ).copy()
    duplicate_count = initial_count - len(frame)

    invalid_responses = frame["relief_needed"].str.contains(
        "playstation", case=False, na=False
    )
    frame = frame.loc[~invalid_responses].copy()
    invalid_count = int(invalid_responses.sum())
    if frame.empty:
        raise ValueError("No valid survey responses remain after cleaning.")

    missing_depth_count = int(frame["water_depth"].isna().sum())
    most_common_depth = frame["water_depth"].mode()
    if most_common_depth.empty:
        raise ValueError("Survey responses do not contain a usable water depth.")
    frame["water_depth"] = frame["water_depth"].fillna(most_common_depth.iloc[0])

    frame["target_shelter"] = frame["required_shelter"].map({"Yes": 1, "No": 0})
    if frame["target_shelter"].isna().any():
        raise ValueError("Survey has a shelter response other than Yes or No.")

    frame["depth_score"] = frame["water_depth"].map(DEPTH_SCORES).fillna(1)
    frame["damage_score"] = frame["damage_severity"].map(DAMAGE_SCORES).fillna(0)
    frame["hh_size_score"] = frame["household_size"].map(HOUSEHOLD_SCORES).fillna(2)
    frame["flood_freq_score"] = (
        frame["flood_frequency"].map(FLOOD_FREQUENCY_SCORES).fillna(0)
    )
    household_counts = {
        "1–2 members": 2,
        "3–4 members": 4,
        "5–6 members": 6,
        "7–8 members": 8,
    }
    flood_counts = {"Never": 0, "Once": 1, "2–3 times": 3, "4–5 times": 5}
    frame["household_members"] = frame["household_size"].map(household_counts).fillna(2)
    frame["flood_count"] = frame["flood_frequency"].map(flood_counts).fillna(0)
    cleaning = {
        "responses_before_cleaning": initial_count,
        "duplicates_removed": duplicate_count,
        "invalid_responses_removed": invalid_count,
        "missing_depth_values_filled": missing_depth_count,
        "responses_after_cleaning": len(frame),
    }
    return frame, cleaning


@lru_cache(maxsize=1)
def _build_analysis():
    frame, cleaning = _load_survey()
    features = frame.loc[:, FEATURES]
    target = frame["target_shelter"]
    if target.nunique() != 2 or target.value_counts().min() < 2:
        raise ValueError("At least two survey responses per shelter class are needed.")

    x_train, x_test, y_train, y_test = train_test_split(
        features,
        target,
        test_size=0.25,
        random_state=42,
        stratify=target,
    )
    random_forest = RandomForestClassifier(n_estimators=100, random_state=42)
    logistic_regression = LogisticRegression(random_state=42, max_iter=1000)
    random_forest.fit(x_train, y_train)
    logistic_regression.fit(x_train, y_train)
    forest_predictions = random_forest.predict(x_test)
    logistic_predictions = logistic_regression.predict(x_test)

    scaler = StandardScaler()
    x_train_scaled = scaler.fit_transform(x_train)
    x_test_scaled = scaler.transform(x_test)
    x_all_scaled = scaler.transform(features)

    supervised_models = {
        "Logistic Regression": (LogisticRegression(random_state=42, max_iter=1000), True),
        "Decision Tree": (DecisionTreeClassifier(max_depth=3, random_state=42), False),
        "Random Forest": (random_forest, False),
        "Support Vector Machine (SVM)": (
            SVC(kernel="rbf", probability=True, random_state=42),
            True,
        ),
        "K-Nearest Neighbors (KNN)": (KNeighborsClassifier(n_neighbors=3), True),
        "Gaussian Naive Bayes": (GaussianNB(), False),
    }

    benchmark = []

    for name, (model, use_scaled) in supervised_models.items():
        model_x_train = x_train_scaled if use_scaled else x_train
        model_x_test = x_test_scaled if use_scaled else x_test
        model.fit(
            model_x_train,
            y_train,
        )
        train_predictions = model.predict(model_x_train)
        predictions = model.predict(model_x_test)
        train_accuracy = round(
            float(accuracy_score(y_train, train_predictions)) * 100, 2
        )
        test_accuracy = round(float(accuracy_score(y_test, predictions)) * 100, 2)
        benchmark.append(
            {
                "model_name": name,
                "train_accuracy": train_accuracy,
                "accuracy": test_accuracy,
                "accuracy_gap": round(train_accuracy - test_accuracy, 2),
                "precision": round(float(precision_score(y_test, predictions, zero_division=0)), 2),
                "recall": round(float(recall_score(y_test, predictions, zero_division=0)), 2),
                "f1_score": round(float(f1_score(y_test, predictions, zero_division=0)), 2),
                "confusion_matrix": confusion_matrix(
                    y_test, predictions, labels=[0, 1]
                ).tolist(),
            }
        )

    regression_features = frame.loc[:, REGRESSION_FEATURES]
    regression_target = frame["damage_score"]
    x_reg_train, x_reg_test, y_reg_train, y_reg_test = train_test_split(
        regression_features,
        regression_target,
        test_size=0.25,
        random_state=42,
    )
    regression_models = {
        "Linear Regression": LinearRegression(),
        "Decision Tree Regressor": DecisionTreeRegressor(
            max_depth=3, random_state=42
        ),
        "Random Forest Regressor": RandomForestRegressor(
            n_estimators=100, max_depth=4, random_state=42
        ),
    }
    regression_benchmark = []
    for name, model in regression_models.items():
        model.fit(x_reg_train, y_reg_train)
        predictions = model.predict(x_reg_test)
        mse = float(mean_squared_error(y_reg_test, predictions))
        regression_benchmark.append(
            {
                "model_name": name,
                "mae": round(float(mean_absolute_error(y_reg_test, predictions)), 3),
                "mse": round(mse, 3),
                "rmse": round(mse**0.5, 3),
                "r2_score": round(float(r2_score(y_reg_test, predictions)), 3),
            }
        )
    regression_benchmark.sort(key=lambda result: result["rmse"])

    kmeans = KMeans(n_clusters=3, random_state=42, n_init=10)
    cluster_labels = kmeans.fit_predict(x_all_scaled)
    cluster_frame = frame.copy()
    cluster_frame["risk_cluster"] = cluster_labels
    damage_ranks = (
        cluster_frame.groupby("risk_cluster")["damage_score"].mean().sort_values().index
    )
    cluster_names = {
        damage_ranks[0]: "Tier 1: Low Risk (On-site Relief)",
        damage_ranks[1]: "Tier 2: Moderate Risk (Relief & Monitor)",
        damage_ranks[2]: "Tier 3: Critical Priority (Evacuate to Shelter)",
    }
    cluster_frame["vulnerability_tier"] = cluster_frame["risk_cluster"].map(
        cluster_names
    )
    cluster_summary = (
        cluster_frame.groupby("vulnerability_tier")
        .agg(
            average_water_depth=("depth_score", "mean"),
            average_damage=("damage_score", "mean"),
            average_household_size=("hh_size_score", "mean"),
            shelter_request_rate=("target_shelter", "mean"),
            households=("target_shelter", "size"),
        )
        .reset_index()
    )
    risk_segments = [
        {
            "tier": str(row.vulnerability_tier),
            "average_water_depth": round(float(row.average_water_depth), 2),
            "average_damage": round(float(row.average_damage), 2),
            "average_household_size": round(float(row.average_household_size), 2),
            "shelter_request_rate": round(float(row.shelter_request_rate) * 100, 1),
            "households": int(row.households),
        }
        for row in cluster_summary.itertuples(index=False)
    ]
    pca = PCA(n_components=2)
    pca.fit(x_all_scaled)

    model_metrics = {
        "test_responses": len(y_test),
        "random_forest_accuracy": float(accuracy_score(y_test, forest_predictions)),
        "logistic_regression_accuracy": float(
            accuracy_score(y_test, logistic_predictions)
        ),
        "random_forest_confusion_matrix": confusion_matrix(
            y_test, forest_predictions, labels=[0, 1]
        ).tolist(),
        "random_forest_report": classification_report(
            y_test,
            forest_predictions,
            labels=[0, 1],
            target_names=["No shelter needed", "Needs shelter"],
            output_dict=True,
            zero_division=0,
        ),
        "feature_importance": [
            {"feature": feature, "importance": float(importance)}
            for feature, importance in sorted(
                zip(FEATURES, random_forest.feature_importances_),
                key=lambda item: item[1],
                reverse=True,
            )
        ],
        "supervised_benchmark": benchmark,
        "regression_benchmark": regression_benchmark,
        "pca_explained_variance": [
            round(float(value), 4) for value in pca.explained_variance_ratio_
        ],
        "risk_segments": risk_segments,
    }
    fitted_models = {
        "shelter_classifier": random_forest,
        "supervised_classifiers": supervised_models,
        "regression_models": regression_models,
        "scaler": scaler,
        "kmeans": kmeans,
        "cluster_names": cluster_names,
    }
    return frame, cleaning, model_metrics, fitted_models


def analyze_survey():
    frame, cleaning, model_metrics, _ = _build_analysis()
    response_count = len(frame)

    relief_needs = []
    for item in RELIEF_ITEMS:
        households = int(
            frame["relief_needed"].str.contains(item, case=False, na=False).sum()
        )
        relief_needs.append(
            {
                "item": item,
                "households": households,
                "percentage": round(households * 100 / response_count, 1),
            }
        )

    problems = frame["biggest_problem"].value_counts()
    bottlenecks = [
        {"problem": str(problem), "households": int(count)}
        for problem, count in problems.items()
    ]

    depth_damage = (
        frame.groupby(["water_depth", "damage_severity"], sort=False)
        .size()
        .reset_index(name="households")
    )
    depth_damage_rows = [
        {
            "water_depth": str(row.water_depth),
            "damage_severity": str(row.damage_severity),
            "households": int(row.households),
        }
        for row in depth_damage.itertuples(index=False)
    ]

    area_counts = (
        frame.groupby("area_type", sort=False)
        .agg(
            households=("target_shelter", "size"),
            needs_shelter=("target_shelter", "sum"),
        )
        .reset_index()
    )
    shelter_by_area = [
        {
            "area_type": str(row.area_type),
            "households": int(row.households),
            "needs_shelter": int(row.needs_shelter),
            "shelter_percentage": round(
                int(row.needs_shelter) * 100 / int(row.households), 1
            ),
        }
        for row in area_counts.itertuples(index=False)
    ]

    relief_by_area = []
    for area_type, area_frame in frame.groupby("area_type", sort=False):
        relief_by_area.append(
            {
                "area_type": str(area_type),
                "households": int(len(area_frame)),
                "needs": {
                    item: int(
                        area_frame["relief_needed"]
                        .str.contains(item, case=False, na=False)
                        .sum()
                    )
                    for item in RELIEF_ITEMS
                },
            }
        )

    damage_summary = (
        frame.groupby("damage_severity", sort=False)
        .agg(
            average_water_depth=("depth_score", "mean"),
            average_household_size=("hh_size_score", "mean"),
            shelter_requests=("target_shelter", "sum"),
            households=("target_shelter", "size"),
        )
        .reset_index()
    )
    damage_summary_rows = [
        {
            "damage_severity": str(row.damage_severity),
            "average_water_depth": round(float(row.average_water_depth), 2),
            "average_household_size": round(float(row.average_household_size), 2),
            "shelter_requests": int(row.shelter_requests),
            "households": int(row.households),
            "shelter_percentage": round(
                int(row.shelter_requests) * 100 / int(row.households), 1
            ),
        }
        for row in damage_summary.itertuples(index=False)
    ]

    perception = pd.crosstab(
        frame["trust_ai"], frame["website_benefit"], margins=True
    )
    user_perception = [
        {
            "trust_level": str(trust_level),
            "benefit_counts": {
                str(benefit): int(count) for benefit, count in row.items()
            },
        }
        for trust_level, row in perception.iterrows()
    ]

    shelter_count = int(frame["target_shelter"].sum())
    return {
        "cleaning": cleaning,
        "summary": {
            "shelter_requests": shelter_count,
            "shelter_percentage": round(shelter_count * 100 / response_count, 1),
        },
        "relief_needs": relief_needs,
        "bottlenecks": bottlenecks,
        "depth_damage": depth_damage_rows,
        "shelter_by_area": shelter_by_area,
        "relief_by_area": relief_by_area,
        "damage_summary": damage_summary_rows,
        "user_perception": user_perception,
        "model_metrics": model_metrics,
    }


def assess_shelter_need(data):
    allowed = {
        "area_type": None,
        "water_depth": DEPTH_SCORES,
        "damage_severity": DAMAGE_SCORES,
        "household_size": HOUSEHOLD_SCORES,
        "flood_frequency": FLOOD_FREQUENCY_SCORES,
    }
    for field, categories in allowed.items():
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field.replace('_', ' ').capitalize()} is required.")
        if categories is not None and value not in categories:
            raise ValueError(f"Unsupported {field.replace('_', ' ')}.")

    sample = pd.DataFrame(
        [
            {
                "depth_score": DEPTH_SCORES[data["water_depth"]],
                "damage_score": DAMAGE_SCORES[data["damage_severity"]],
                "hh_size_score": HOUSEHOLD_SCORES[data["household_size"]],
                "flood_freq_score": FLOOD_FREQUENCY_SCORES[data["flood_frequency"]],
            }
        ]
    )
    _, _, _, models = _build_analysis()
    model = models["shelter_classifier"]
    shelter_probability = float(model.predict_proba(sample)[0][1])
    shelter_required = bool(model.predict(sample)[0])
    scaled_sample = models["scaler"].transform(sample)
    classifier_predictions = {}
    for name, (classifier, use_scaled) in models["supervised_classifiers"].items():
        classifier_input = scaled_sample if use_scaled else sample
        predicted_class = int(classifier.predict(classifier_input)[0])
        class_index = list(classifier.classes_).index(1)
        probability = float(classifier.predict_proba(classifier_input)[0][class_index])
        classifier_predictions[name] = {
            "shelter_required": bool(predicted_class),
            "probability": round(probability * 100, 1),
        }

    regression_sample = sample.loc[:, REGRESSION_FEATURES]
    predicted_damage = float(
        models["regression_models"]["Random Forest Regressor"].predict(
            regression_sample
        )[0]
    )
    risk_cluster = int(models["kmeans"].predict(scaled_sample)[0])
    return {
        "area_type": data["area_type"].strip(),
        "shelter_required": shelter_required,
        "probability": round(shelter_probability * 100, 1),
        "classifier_predictions": classifier_predictions,
        "predicted_damage_score": round(predicted_damage, 2),
        "vulnerability_tier": models["cluster_names"][risk_cluster],
        "priority_action": (
            "Urgent review: check nearby shelter availability."
            if shelter_required
            else "Standard review: confirm local needs and relief availability."
        ),
        "notice": "Demonstration estimate from a small survey sample; verify with relief workers.",
    }
