# Onboarding Insights

![Python](https://img.shields.io/badge/Python-3776AB?style=flat-square) ![SQLite](https://img.shields.io/badge/SQLite-003B57?style=flat-square) [![CI](https://github.com/nanarii1/onboarding-insights/actions/workflows/tests.yml/badge.svg)](https://github.com/nanarii1/onboarding-insights/actions/workflows/tests.yml)

![Department completion rates from the synthetic report](media/department-kpis.jpg)

An end-to-end data analytics project that turns fictional employee onboarding records into actionable KPIs. Built with Python, SQL and SQLite, it validates CSV data, calculates metrics by department and cohort, and generates a portable HTML dashboard.

> Independent portfolio demonstration with synthetic data. This is not an Oracle or PwC system, and contains no employer data. The initial implementation was prepared with AI assistance as a learning project.

## Business question

Which departments require attention to improve employee onboarding completion rates and avoid overdue tasks?


### Department analysis

The department and start-cohort tables now also display average completion duration; a dash indicates that no employee in the group has completed onboarding. Completion rate uses started employees as its denominator. Tests cover a department with zero completions.

## Sample results

The reproducible sample includes 120 fictional records, 115 of which had started by November 30, 2026. The illustrative target is 14 calendar days.

| KPI | Result |
| --- | ---: |
| Started employees | 115 |
| Completed | 82 (71.3%) |
| In progress | 14 |
| Overdue | 19 |
| Average completion time | 14.1 days |

Finance has the largest number of overdue employees (10), while Engineering has the highest completion rate (81.8%). These are simulated results, not observations about any actual company.

- [Sample dashboard (HTML source; download and open locally)](example/dashboard.html)
- [Sample metrics (JSON)](example/summary.json)
- [Synthetic CSV dataset](data/onboarding.csv)

## Architecture

```mermaid
flowchart LR
    A[Synthetic CSV] --> B[Python validation and ETL]
    B --> C[SQLite]
    B --> D[Rejected rows JSON]
    C --> E[SQL metrics]
    E --> F[HTML dashboard]
    E --> G[JSON summary]
```

## Run locally

Python 3.10 or newer; no third-party dependencies.

```bash
python pipeline.py
python -m unittest discover -s tests -v
```

Open `output/dashboard.html` in your browser. The pipeline also produces a SQLite database, a JSON summary and a rejected-record log.

```bash
# Customize the reporting cutoff, target and output directory
python pipeline.py --as-of 2026-11-30 --target-days 14 --output output
# Regenerate the synthetic dataset
python data/generate.py
```

## Metrics and validation

- Completion rate: completed employees / employees who have started by the cutoff.
- In progress: incomplete and within the target, including the last target day.
- Overdue: incomplete after the target.
- Average completion duration: completed records only.
- Results are grouped by department and monthly start cohort.
- Invalid dates, missing fields, duplicate employee IDs and completions before start are rejected. Future events do not count at the reporting cutoff.

The six unit tests cover data quality, reporting cutoff, empty populations, invalid targets, repeatable loads and HTML escaping.

## Design decisions and next steps

SQLite and Python's standard library keep this project reproducible without cloud infrastructure or paid services. The dashboard is static; authentication, live filters and scheduled pipelines are outside this MVP. Future improvements include a Power BI visualization, scheduled ETL, and integration tests.

## Resumo em português

Projeto demonstrativo de análise de indicadores de onboarding, com dados inteiramente fictícios. Utiliza Python para ETL e validação, SQL para cálculo de métricas, SQLite para armazenamento e HTML para visualização. O objetivo é praticar análise de dados, automação e comunicação de resultados de negócio.
