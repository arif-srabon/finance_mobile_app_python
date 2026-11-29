from pathlib import Path
from kivy.app import App
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from finance_core import (
    add_expense_entry,
    add_income_entry,
    add_loan_entry,
    build_salary_month_summary_text,
    current_ym,
    load_data,
    record_loan_payment,
)


class FinanceMobileApp(App):
    def build(self):
        self.title = "Finance & Loan Tracker"
        self.data_file = Path(self.user_data_dir) / "finance_data.json"
        self.items = load_data(self.data_file)

        root = BoxLayout(orientation="vertical", padding=12, spacing=8)

        self.status_lbl = Label(
            text=f"Records: {len(self.items)} | Current Month: {current_ym()}",
            size_hint_y=None,
            height=36,
        )
        root.add_widget(self.status_lbl)

        self.amount_in = TextInput(
            hint_text="Amount (e.g., 15000 or 250)",
            input_filter="float",
            multiline=False,
            size_hint_y=None,
            height=44,
        )
        self.category_or_person_in = TextInput(
            hint_text="Category (Salary/Food) OR Person Name (for Lent/Borrow)",
            multiline=False,
            size_hint_y=None,
            height=44,
        )
        self.sal_month_in = TextInput(
            text=current_ym(),
            hint_text="Salary Month YYYY-MM (Required for Expense/Loan/Pay)",
            multiline=False,
            size_hint_y=None,
            height=44,
        )
        self.loan_id_in = TextInput(
            hint_text="Loan ID (only for Pay Loan, e.g., 1)",
            input_filter="int",
            multiline=False,
            size_hint_y=None,
            height=44,
        )
        self.note_in = TextInput(
            hint_text="Note (optional)",
            multiline=False,
            size_hint_y=None,
            height=44,
        )

        for widget in [
            self.amount_in,
            self.category_or_person_in,
            self.sal_month_in,
            self.loan_id_in,
            self.note_in,
        ]:
            root.add_widget(widget)

        row1 = BoxLayout(size_hint_y=None, height=44, spacing=6)
        btn_sal = Button(text="Add Salary")
        btn_exp = Button(text="Add Expense")
        btn_sum = Button(text="Summary")
        btn_sal.bind(on_press=self.on_add_salary)
        btn_exp.bind(on_press=self.on_add_expense)
        btn_sum.bind(on_press=self.on_summary)
        row1.add_widget(btn_sal)
        row1.add_widget(btn_exp)
        row1.add_widget(btn_sum)
        root.add_widget(row1)

        row2 = BoxLayout(size_hint_y=None, height=44, spacing=6)
        btn_lent = Button(text="Add Lent")
        btn_borrow = Button(text="Add Borrow")
        btn_pay = Button(text="Pay Loan")
        btn_lent.bind(on_press=lambda _i: self.on_add_loan("lent"))
        btn_borrow.bind(on_press=lambda _i: self.on_add_loan("borrowed"))
        btn_pay.bind(on_press=self.on_pay_loan)
        row2.add_widget(btn_lent)
        row2.add_widget(btn_borrow)
        row2.add_widget(btn_pay)
        root.add_widget(row2)

        self.output_lbl = Label(
            text=build_salary_month_summary_text(self.items, current_ym()),
            size_hint_y=None,
            halign="left",
            valign="top",
        )
        self.output_lbl.bind(
            width=lambda instance, value: setattr(instance, "text_size", (value, None)),
            texture_size=lambda instance, value: setattr(instance, "height", value[1] + 24),
        )

        scroll = ScrollView(size_hint=(1, 1))
        scroll.add_widget(self.output_lbl)
        root.add_widget(scroll)

        return root

    def _clear_inputs(self):
        self.amount_in.text = ""
        self.category_or_person_in.text = ""
        self.loan_id_in.text = ""
        self.note_in.text = ""

    def _refresh_summary(self, msg=None):
        if msg:
            self.status_lbl.text = msg
        ym = self.sal_month_in.text.strip() or current_ym()
        self.output_lbl.text = build_salary_month_summary_text(self.items, ym)

    def on_add_salary(self, _instance):
        try:
            entry = add_income_entry(
                data_file=self.data_file,
                items=self.items,
                amount=self.amount_in.text,
                category=self.category_or_person_in.text or "Salary",
                salary_for=self.sal_month_in.text,
                note=self.note_in.text,
            )
            self._clear_inputs()
            self._refresh_summary(f"Saved Salary #{entry['id']} ({entry['amount']}) for {entry['salary_for']}")
        except Exception as exc:
            self.status_lbl.text = f"Error: {exc}"

    def on_add_expense(self, _instance):
        try:
            entry = add_expense_entry(
                data_file=self.data_file,
                items=self.items,
                amount=self.amount_in.text,
                category=self.category_or_person_in.text,
                salary_month=self.sal_month_in.text,
                note=self.note_in.text,
            )
            self._clear_inputs()
            self._refresh_summary(f"Saved Expense #{entry['id']} ({entry['amount']}) from {entry['salary_month']}")
        except Exception as exc:
            self.status_lbl.text = f"Error: {exc}"

    def on_add_loan(self, loan_type):
        try:
            entry = add_loan_entry(
                data_file=self.data_file,
                items=self.items,
                tx_type=loan_type,
                person=self.category_or_person_in.text,
                amount=self.amount_in.text,
                salary_month=self.sal_month_in.text,
                note=self.note_in.text,
            )
            self._clear_inputs()
            self._refresh_summary(f"Saved {loan_type.upper()} #{entry['id']} ({entry['amount']}) for {entry['person']}")
        except Exception as exc:
            self.status_lbl.text = f"Error: {exc}"

    def on_pay_loan(self, _instance):
        try:
            if not self.loan_id_in.text.strip():
                raise ValueError("Loan ID is required for Pay Loan.")
            loan = record_loan_payment(
                data_file=self.data_file,
                items=self.items,
                loan_id=int(self.loan_id_in.text.strip()),
                pay_amount=self.amount_in.text,
                salary_month=self.sal_month_in.text,
            )
            self._clear_inputs()
            self._refresh_summary(f"Payment recorded on Loan #{loan['id']} ({loan['person']})")
        except Exception as exc:
            self.status_lbl.text = f"Error: {exc}"

    def on_summary(self, _instance):
        self._refresh_summary()


if __name__ == "__main__":
    FinanceMobileApp().run()