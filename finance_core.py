from datetime import datetime
import json
from pathlib import Path


def now_stamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def current_ym():
    return datetime.now().strftime("%Y-%m")


def current_year():
    return datetime.now().strftime("%Y")


def current_date_ymd():
    return datetime.now().strftime("%Y-%m-%d")


def is_valid_ym(ym_str):
    try:
        datetime.strptime((ym_str or "").strip(), "%Y-%m")
        return True
    except ValueError:
        return False


def is_valid_ymd(ymd_str):
    try:
        datetime.strptime((ymd_str or "").strip(), "%Y-%m-%d")
        return True
    except ValueError:
        return False


def get_loan_due(item):
    total = float(item.get("amount", 0) or 0)
    paid = float(item.get("paid_amount", 0) or 0)
    if item.get("settled"):
        return 0.0
    return round(max(0.0, total - paid), 2)


def normalize_record(rec):
    stamp = now_stamp()
    rec.setdefault("id", 0)
    rec.setdefault("type", "expense")
    rec["amount"] = round(float(rec.get("amount", 0) or 0), 2)
    rec["paid_amount"] = round(float(rec.get("paid_amount", 0) or 0), 2)
    if not isinstance(rec.get("payments"), list):
        rec["payments"] = []
    rec.setdefault("category", "")
    rec.setdefault("person", "")
    rec.setdefault("note", "")
    rec.setdefault("settled", rec["type"] in ["income", "expense"])
    rec.setdefault("salary_for", "")
    rec.setdefault("salary_month", "")
    rec.setdefault("received_date", "")
    base_date = rec.get("date") or stamp
    rec["created_at"] = rec.get("created_at") or base_date
    rec["updated_at"] = rec.get("updated_at") or rec["created_at"]
    rec["date"] = rec.get("date") or rec["created_at"]
    linked_m = rec.get("salary_for") or rec.get("salary_month") or rec.get("month") or base_date[:7]
    rec["month"] = rec.get("month") or linked_m
    rec["year"] = rec.get("year") or linked_m[:4]
    return rec


def load_data(data_file):
    path = Path(data_file)
    if not path.exists():
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            if not isinstance(data, list):
                return []
            return [normalize_record(x) for x in data if isinstance(x, dict)]
    except (json.JSONDecodeError, OSError):
        return []


def save_data(data_file, items):
    path = Path(data_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=4, ensure_ascii=False)


def clear_all_data(data_file, items):
    items.clear()
    save_data(data_file, items)


def next_id(items):
    if not items:
        return 1
    return max(int(item.get("id", 0) or 0) for item in items) + 1


def create_entry(
    data_file,
    items,
    tx_type,
    amount,
    category,
    person="",
    note="",
    settled=False,
    paid_amount=0.0,
    salary_for="",
    salary_month="",
    received_date="",
):
    stamp = now_stamp()
    today_ymd = stamp[:10]
    linked_sal_month = salary_for or salary_month or current_ym()
    year_key = linked_sal_month[:4]

    entry = {
        "id": next_id(items),
        "type": tx_type,
        "amount": round(float(amount), 2),
        "paid_amount": round(float(paid_amount), 2),
        "payments": [],
        "category": category.strip(),
        "person": person.strip(),
        "note": note.strip(),
        "settled": settled,
        "salary_for": salary_for.strip(),
        "salary_month": salary_month.strip(),
        "received_date": received_date.strip() or (today_ymd if tx_type == "income" else ""),
        "year": year_key,
        "month": linked_sal_month,
        "created_at": stamp,
        "updated_at": stamp,
        "date": stamp,
    }
    items.append(entry)
    save_data(data_file, items)
    return entry


def add_income_entry(data_file, items, amount, category, salary_for, received_date="", note=""):
    amt = round(float(amount), 2)
    if amt <= 0:
        raise ValueError("Amount must be greater than 0.")
    if not is_valid_ym(salary_for):
        raise ValueError("Salary month must be in YYYY-MM format.")
    rec_date = (received_date or current_date_ymd()).strip()
    if not is_valid_ymd(rec_date):
        raise ValueError("Received date must be in YYYY-MM-DD format.")
    cat = (category or "Salary").strip()
    return create_entry(
        data_file=data_file,
        items=items,
        tx_type="income",
        amount=amt,
        category=cat,
        note=note,
        settled=True,
        paid_amount=amt,
        salary_for=salary_for.strip(),
        received_date=rec_date,
    )


def add_expense_entry(data_file, items, amount, category, salary_month, note=""):
    amt = round(float(amount), 2)
    if amt <= 0:
        raise ValueError("Amount must be greater than 0.")
    cat = (category or "").strip()
    if not cat:
        raise ValueError("Category is required.")
    if not is_valid_ym(salary_month):
        raise ValueError("Salary month (YYYY-MM) is required.")
    return create_entry(
        data_file=data_file,
        items=items,
        tx_type="expense",
        amount=amt,
        category=cat,
        note=note,
        settled=True,
        paid_amount=amt,
        salary_month=salary_month.strip(),
    )


def add_loan_entry(data_file, items, tx_type, person, amount, salary_month, note=""):
    if tx_type not in ["lent", "borrowed"]:
        raise ValueError("Loan type must be 'lent' or 'borrowed'.")
    who = (person or "").strip()
    if not who:
        raise ValueError("Person's name is required.")
    amt = round(float(amount), 2)
    if amt <= 0:
        raise ValueError("Amount must be greater than 0.")
    if not is_valid_ym(salary_month):
        raise ValueError("Salary month (YYYY-MM) is required.")
    return create_entry(
        data_file=data_file,
        items=items,
        tx_type=tx_type,
        amount=amt,
        category="Loan",
        person=who,
        note=note,
        settled=False,
        paid_amount=0.0,
        salary_month=salary_month.strip(),
    )


def record_loan_payment(data_file, items, loan_id, pay_amount, salary_month):
    amt = round(float(pay_amount), 2)
    if amt <= 0:
        raise ValueError("Payment amount must be greater than 0.")
    if not is_valid_ym(salary_month):
        raise ValueError("Salary month (YYYY-MM) is required.")

    for x in items:
        if int(x.get("id", 0)) == int(loan_id) and x.get("type") in ["lent", "borrowed"]:
            due = get_loan_due(x)
            if due <= 0:
                raise ValueError("Loan is already fully settled.")
            if amt > due:
                raise ValueError(f"Amount cannot exceed remaining due ({due}).")

            stamp = now_stamp()
            new_paid = round(float(x.get("paid_amount", 0)) + amt, 2)
            new_due = round(max(0.0, float(x["amount"]) - new_paid), 2)
            x.setdefault("payments", []).append({
                "amount": amt,
                "salary_month": salary_month.strip(),
                "date": stamp,
            })
            x["paid_amount"] = new_paid
            x["updated_at"] = stamp
            if new_due == 0:
                x["settled"] = True
                x["settled_at"] = stamp
            else:
                x["settled"] = False
            save_data(data_file, items)
            return x

    raise ValueError(f"Loan ID #{loan_id} not found.")


def get_pending_loans(items):
    return [x for x in items if x.get("type") in ["lent", "borrowed"] and get_loan_due(x) > 0]


def get_salary_month_loan_payments(items, sal_month, loan_type):
    total = 0.0
    entries = []
    for x in items:
        if x.get("type") != loan_type:
            continue
        for p in x.get("payments", []):
            p_sal_m = p.get("salary_month") or x.get("salary_month") or x.get("month")
            if p_sal_m == sal_month:
                amt = round(float(p.get("amount", 0)), 2)
                total += amt
                entries.append({
                    "loan_id": x["id"],
                    "person": x.get("person", ""),
                    "amount": amt,
                    "date": p.get("date", x.get("updated_at", "")),
                })
    return round(total, 2), entries


def build_salary_month_summary_text(items, sal_month):
    sal_incomes = [
        x for x in items
        if x["type"] == "income" and (x.get("salary_for") or x.get("month")) == sal_month
    ]
    sal_expenses = [
        x for x in items
        if x["type"] == "expense" and (x.get("salary_month") or x.get("month")) == sal_month
    ]
    sal_lent = [
        x for x in items
        if x["type"] == "lent" and (x.get("salary_month") or x.get("month")) == sal_month
    ]
    sal_borrowed = [
        x for x in items
        if x["type"] == "borrowed" and (x.get("salary_month") or x.get("month")) == sal_month
    ]

    lent_returned_amt, _ = get_salary_month_loan_payments(items, sal_month, "lent")
    borrowed_paid_amt, _ = get_salary_month_loan_payments(items, sal_month, "borrowed")

    total_salary = round(sum(x["amount"] for x in sal_incomes), 2)
    total_expense = round(sum(x["amount"] for x in sal_expenses), 2)
    total_lent = round(sum(x["amount"] for x in sal_lent), 2)
    total_borrowed = round(sum(x["amount"] for x in sal_borrowed), 2)

    total_outflow = round(total_expense + total_lent + borrowed_paid_amt, 2)
    remaining_salary = round(total_salary - total_outflow, 2)

    lines = [
        f"=== SALARY MONTH SUMMARY ({sal_month}) ===",
        f"Total Salary Received : {total_salary} ({len(sal_incomes)} entry/installment)",
        f"Expense ({sal_month} Sal) : {total_expense}",
        f"Lent ({sal_month} Sal)    : {total_lent}",
        f"Borrowed ({sal_month})    : {total_borrowed}",
        f"Dena Paid ({sal_month} Sal): {borrowed_paid_amt}",
        f"Paona Returned ({sal_month}): {lent_returned_amt}",
        f"Total Outflow         : {total_outflow}",
        f"Remaining Balance     : {remaining_salary}",
    ]

    if sal_incomes:
        lines.append("\n-- Salary Installments --")
        for inc in sal_incomes:
            note_part = f" | {inc['note']}" if inc.get("note") else ""
            lines.append(
                f"#{inc['id']} [{inc['category']}] {inc['amount']} "
                f"(Rec: {inc.get('received_date')}, Upd: {inc.get('updated_at')}){note_part}"
            )

    if sal_expenses:
        lines.append("\n-- Expenses --")
        for exp in sal_expenses:
            note_part = f" | {exp['note']}" if exp.get("note") else ""
            lines.append(
                f"#{exp['id']} [{exp['category']}] {exp['amount']} "
                f"(Entry: {exp.get('created_at')}, Upd: {exp.get('updated_at')}){note_part}"
            )

    if sal_lent:
        lines.append("\n-- Lent (Paona) --")
        for ln in sal_lent:
            note_part = f" | {ln['note']}" if ln.get("note") else ""
            lines.append(
                f"#{ln['id']} {ln['person']}: {ln['amount']} (Due: {get_loan_due(ln)}){note_part}"
            )

    if sal_borrowed:
        lines.append("\n-- Borrowed (Dena) --")
        for ln in sal_borrowed:
            note_part = f" | {ln['note']}" if ln.get("note") else ""
            lines.append(
                f"#{ln['id']} {ln['person']}: {ln['amount']} (Due: {get_loan_due(ln)}){note_part}"
            )

    pending = get_pending_loans(items)
    if pending:
        lines.append("\n-- Open / Due Loans (For Pay Loan ID) --")
        for ln in pending:
            tag = "PAONA" if ln["type"] == "lent" else "DENA"
            lines.append(f"ID #{ln['id']} [{tag}] {ln['person']} -> Due: {get_loan_due(ln)}")

    return "\n".join(lines)