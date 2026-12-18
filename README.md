# Excel to Diagram

**Turn Excel and CSV data into clear, presentation-ready charts with a Django web application.**

Excel to Diagram lets you upload a spreadsheet, preview its data, choose the columns you want to analyze, and generate a chart from your browser.

## Features

- Upload Excel files (`.xlsx`, `.xls`) and CSV files (`.csv`).
- Preview uploaded data, column names, data types, and row counts.
- Select X-axis, Y-axis, and an optional category column.
- Aggregate data using Sum, Average, Count, Minimum, or Maximum.
- Generate 8 chart types:
  - Bar chart
  - Line chart
  - Pie chart
  - Scatter plot
  - Histogram
  - Area chart
  - Box plot
  - Heatmap
- Save generated chart images to the configured Django media storage.

## Technology Stack

- Python
- Django 5.2
- Pandas and NumPy
- Matplotlib and Seaborn
- Scikit-learn
- OpenPyXL and xlrd
- SQLite (default development database)

## Project Structure

```text
excel-to-diagram/
├── config/
│   ├── settings.py
│   ├── urls.py
│   ├── asgi.py
│   └── wsgi.py
├── datasets/
│   ├── migrations/
│   ├── models.py
│   ├── forms.py
│   ├── views.py
│   ├── services.py
│   ├── chart_services.py
│   └── urls.py
├── static/
│   ├── css/
│   └── js/
├── templates/
│   └── datasets/
├── media/
├── requirements.txt
└── manage.py
```

## Requirements

- Python 3.10 or newer
- pip
- Git

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/MinZawHtay/excel-to-diagram.git
cd excel-to-diagram
```

### 2. Create and activate a virtual environment

Linux / macOS:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Apply database migrations

```bash
python manage.py migrate
```

### 5. Start the development server

```bash
python manage.py runserver
```

Open **http://127.0.0.1:8000/** in your browser.

## Usage

1. Open the application in your browser.
2. Upload an Excel or CSV file.
3. Review the uploaded dataset preview.
4. Choose the X-axis and numeric Y-axis columns.
5. Optionally select a category column.
6. Choose an aggregation method and chart type.
7. Enter a chart title and submit the chart configuration.
8. View the generated chart.

## Upload Limits

The current application code enforces these limits:

- Maximum file size: 10 MB
- Maximum rows: 100,000
- Maximum columns: 100
- Supported formats: XLSX, XLS, CSV

## Development Notes

- The default database is SQLite.
- Uploaded files and generated charts use Django's configured media storage.
- The current settings are intended for local development.

### Before deploying to production

Do not deploy with the development settings unchanged. In particular:

- Set `DEBUG = False`.
- Use a strong secret key supplied through an environment variable.
- Configure `ALLOWED_HOSTS` for your deployment domain.
- Configure HTTPS, secure cookies, and production static/media storage.
- Review upload validation and resource limits for your deployment environment.

## Contributing

Suggestions and improvements are welcome. Please open an issue to discuss a bug or feature before submitting a pull request.

## Author

**Min Zaw Htay**

- GitHub: [@MinZawHtay](https://github.com/MinZawHtay)

## Repository

[https://github.com/MinZawHtay/excel-to-diagram](https://github.com/MinZawHtay/excel-to-diagram)
