"""Data integration: mapping a Naukri HF JSON record onto the staging columns."""

from datetime import date

from etl.extract import hf_record_to_row, html_to_text


def test_html_to_text_strips_tags_and_whitespace():
    assert html_to_text("Python<br><br><b>SQL</b>  skills") == "Python SQL skills"
    assert html_to_text("") is None


def test_hf_record_to_row_maps_fields_and_rating():
    record = {
        "jobId": "010421006391",
        "title": "Data Scientist",
        "companyName": "Acme",
        "location": "Hybrid - Pune",
        "tagsAndSkills": "Python,SQL",
        "experience": "0-2 Yrs",
        "jobDescription": "<p>Build models</p>",
        "salary": "Not disclosed",
        "createdDate": "2024-12-23 06:51:32",
        "ambitionBoxData": {"AggregateRating": "3.9", "ReviewsCount": 120},
    }
    row = hf_record_to_row(record)
    assert row["posted_date"] == date(2024, 12, 23)
    assert row["ambitionbox_rating"] == 3.9 and row["ambitionbox_reviews"] == 120
    assert row["job_description"] == "Build models"
    assert row["is_consultant"] is False
    assert hf_record_to_row({"jobId": 1})["ambitionbox_rating"] is None
