import pandas as pd

from dq import run_all


def kinds(df, **kw):
    return {(i.check, i.column) for i in run_all(df, **kw)}


def test_missing_values_flagged():
    df = pd.DataFrame({"a": ["x", "", "y", None]})
    found = {i.check: i for i in run_all(df)}
    assert found["missing_values"].count == 2


def test_clean_data_has_no_issues():
    df = pd.DataFrame({"employee_id": ["E1", "E2", "E3"], "name": ["A", "B", "C"]})
    assert run_all(df) == []


def test_duplicate_key_and_rows_autodetected():
    ids = [f"E{i}" for i in range(20)] + ["E1", "E1"]
    df = pd.DataFrame({"employee_id": ids, "x": [str(i) for i in range(20)] + ["a", "a"]})
    df.loc[20, "x"] = df.loc[21, "x"] = "1"  # make rows 20 and 21 identical
    found = kinds(df)
    assert ("duplicate_keys", "employee_id") in found
    assert ("duplicate_rows", "(all)") in found


def test_explicit_key_column():
    df = pd.DataFrame({"code": ["A", "B", "A"], "x": ["1", "2", "3"]})
    assert ("duplicate_keys", "code") in kinds(df, key_columns=["code"])


def test_blank_end_dates_are_not_flagged_by_default():
    df = pd.DataFrame({"hire_date": ["2020-01-01"] * 3, "termination_date": ["", "", ""]})
    assert ("missing_values", "termination_date") not in kinds(df)
    assert ("missing_values", "termination_date") in kinds(df, optional_columns=[])


def test_outlier_detected():
    df = pd.DataFrame({"revenue": [str(100 + i) for i in range(30)] + ["500000"]})
    assert ("outlier", "revenue") in kinds(df)


def test_invalid_email():
    df = pd.DataFrame({"email": ["a@b.com", "nope", "c@d.org"]})
    assert ("invalid_email", "email") in kinds(df)


def test_dates_invalid_future_and_order():
    df = pd.DataFrame({
        "hire_date": ["2020-01-01", "2099-01-01", "31-31-2020", "2020-06-01"],
        "termination_date": ["", "", "", "2019-01-01"],
    })
    found = kinds(df)
    assert ("invalid_date", "hire_date") in found
    assert ("future_date", "hire_date") in found
    assert ("date_order", "termination_date < hire_date") in found


def test_negative_and_text_in_numeric_column():
    df = pd.DataFrame({"salary": ["50000", "-10", "60000", "TBC", "70000"]})
    found = kinds(df)
    assert ("negative_value", "salary") in found
    assert ("non_numeric_value", "salary") in found


def test_inconsistent_category_and_typo():
    vals = ["Finance"] * 8 + ["finance "] * 2 + ["Payroll"] * 8 + ["Fiannce"]
    df = pd.DataFrame({"department": vals})
    found = kinds(df)
    assert ("inconsistent_category", "department") in found
    assert ("possible_typo", "department") in found


def test_example_rows_match_spreadsheet_numbers():
    df = pd.DataFrame({"email": ["a@b.com", "bad", "c@d.com"]})
    issue = [i for i in run_all(df) if i.check == "invalid_email"][0]
    assert issue.example_rows == [3]  # header is row 1, so index 1 is row 3
