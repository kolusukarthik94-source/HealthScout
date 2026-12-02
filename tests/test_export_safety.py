"""Hospital export text must stay text when opened in a spreadsheet."""
import csv
import io

import openpyxl

from backend.app.models.database import db


def test_public_hospital_exports_neutralize_formula_text(client):
    with db.get_connection() as conn:
        conn.execute("UPDATE hospitals SET name='=1+1',district='@SUM(1,2)' WHERE id=1")

    response = client.get('/api/v1/export/csv')
    assert response.status_code == 200
    row = next(row for row in csv.DictReader(io.StringIO(response.text)) if row['Hospital ID'] == '1')
    assert row['Name'] == "'=1+1"
    assert row['District'] == "'@SUM(1,2)"

    response = client.get('/api/v1/export/excel')
    assert response.status_code == 200
    workbook = openpyxl.load_workbook(io.BytesIO(response.content), data_only=False)
    cells = next(row for row in workbook['Bed Census'].iter_rows(min_row=2) if row[0].value == 1)
    assert cells[1].value == "'=1+1" and cells[1].data_type == 's'
    assert cells[2].value == "'@SUM(1,2)" and cells[2].data_type == 's'
    assert cells[0].data_type == 'n'
