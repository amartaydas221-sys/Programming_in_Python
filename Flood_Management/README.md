# Flood Management System

## Run locally without XAMPP

1. In PowerShell, change to the project folder and install the Python dependencies:

   ```powershell
   cd "C:\Users\User\OneDrive\Desktop\Amartay's Profile or CV\PYTHON\Flood_Management"
   py -m pip install -r requirements.txt
   ```

2. Start the Python web server:

   ```powershell
   py app.py
   ```

3. Open `http://127.0.0.1:8000` and select **Survey Analysis** to view the notebook-based calculations and try the shelter-need assessment.

The app uses Python's built-in SQLite support. On first startup it creates `data/flood_management.sqlite3` and imports the sample records from `data/*.json`; subsequent changes are saved in the SQLite database. Set `FLOOD_DB_PATH` to use a different database file.

The analysis code and its survey dataset are kept in `flood_analysis/`. The module cleans and encodes the notebook survey, creates relief and community-perception summaries, benchmarks six shelter classifiers and three damage regressors, applies K-Means and PCA for risk analysis, and provides an integrated shelter-need assessment. The Survey Analysis page renders the model results as charts, tables, one held-out-test confusion matrix per classifier, and a train/test accuracy-gap table. Saved notebook PNG figures from the `Image/` folder are also displayed in a responsive gallery. The survey is a small demonstration sample; its model scores are not suitable for real emergency decisions.