from pathlib import Path
from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.utils import get_color_from_hex

from finance_core import (
    add_expense_entry,
    add_income_entry,
    add_loan_entry,
    build_salary_month_summary_text,
    current_ym,
    get_loan_due,
    load_data,
    record_loan_payment,
)

BG_DARK = get_color_from_hex("#12161F")
CARD_BG = get_color_from_hex("#1C2230")
MENU_BTN_BG = get_color_from_hex("#242D40")
PRIMARY_BTN = get_color_from_hex("#2563EB")
SUCCESS_BTN = get_color_from_hex("#16A34A")
BACK_BTN = get_color_from_hex("#374151")
TEXT_MAIN = get_color_from_hex("#F9FAFB")
TEXT_MUTED = get_color_from_hex("#9CA3AF")
ERR_COLOR = get_color_from_hex("#F87171")
OK_COLOR = get_color_from_hex("#4ADE80")


def set_bg(widget, color):
    with widget.canvas.before:
        Color(*color)
        rect = Rectangle(pos=widget.pos, size=widget.size)

    def _update(_inst, _val):
        rect.pos = widget.pos
        rect.size = widget.size

    widget.bind(pos=_update, size=_update)


def make_label(text="", font_size="15sp", color=TEXT_MAIN, bold=False, height=36, halign="left"):
    lbl = Label(
        text=text,
        font_size=font_size,
        color=color,
        bold=bold,
        size_hint_y=None,
        height=height,
        halign=halign,
        valign="middle",
    )
    lbl.bind(width=lambda inst, val: setattr(inst, "text_size", (val, None)))
    return lbl


def make_input(hint="", default="", input_filter=None, height=46):
    ti = TextInput(
        text=default,
        hint_text=hint,
        input_filter=input_filter,
        multiline=False,
        size_hint_y=None,
        height=height,
        padding=[12, 12, 12, 12],
        background_color=get_color_from_hex("#1F2937"),
        foreground_color=TEXT_MAIN,
        hint_text_color=TEXT_MUTED,
        cursor_color=TEXT_MAIN,
    )
    return ti


def make_button(text, bg_color=PRIMARY_BTN, height=48, bold=True):
    btn = Button(
        text=text,
        size_hint_y=None,
        height=height,
        bold=bold,
        font_size="15sp",
        background_normal="",
        background_color=bg_color,
        color=TEXT_MAIN,
    )
    return btn


class MenuScreen(Screen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref

        outer = BoxLayout(orientation="vertical", padding=18, spacing=12)
        set_bg(outer, BG_DARK)

        header = make_label(
            "FINANCE & LOAN TRACKER",
            font_size="20sp",
            color=TEXT_MAIN,
            bold=True,
            height=42,
            halign="center",
        )
        self.sub_lbl = make_label(
            f"Month: {current_ym()}  |  Records: {len(self.app_ref.items)}",
            font_size="13sp",
            color=TEXT_MUTED,
            height=28,
            halign="center",
        )
        outer.add_widget(header)
        outer.add_widget(self.sub_lbl)

        center_wrap = BoxLayout(orientation="vertical", size_hint=(1, 1))
        center_wrap.add_widget(BoxLayout(size_hint_y=0.12))

        menu_box = GridLayout(cols=1, spacing=10, size_hint=(0.92, None))
        menu_box.pos_hint = {"center_x": 0.5}
        menu_box.bind(minimum_height=menu_box.setter("height"))

        menu_items = [
            ("1.  [💵]  Add Salary", "salary"),
            ("2.  [🧾]  Add Expense", "expense"),
            ("3.  [🤝]  Add Lent (Paona)", "lent"),
            ("4.  [📥]  Add Borrow (Dena)", "borrowed"),
            ("5.  [💳]  Pay / Settle Loan", "pay_loan"),
            ("6.  [📊]  Month Summary Report", "summary"),
            ("7.  [📋]  All Records & Due Loans", "records"),
        ]

        for label_text, target_screen in menu_items:
            b = make_button(label_text, bg_color=MENU_BTN_BG, height=48, bold=True)
            b.halign = "left"
            b.padding = [16, 0]
            b.bind(size=lambda inst, _val: setattr(inst, "text_size", (inst.width - 32, None)))
            b.bind(on_press=lambda _inst, scr=target_screen: self.app_ref.open_screen(scr))
            menu_box.add_widget(b)

        center_wrap.add_widget(menu_box)
        center_wrap.add_widget(BoxLayout(size_hint_y=0.18))
        outer.add_widget(center_wrap)

        self.add_widget(outer)

    def refresh_meta(self):
        self.sub_lbl.text = f"Month: {current_ym()}  |  Records: {len(self.app_ref.items)}"


class BaseActionScreen(Screen):
    def __init__(self, app_ref, title_text, **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref

        self.root_col = BoxLayout(orientation="vertical", padding=16, spacing=10)
        set_bg(self.root_col, BG_DARK)

        top_bar = BoxLayout(size_hint_y=None, height=44, spacing=10)
        back_btn = make_button("← Menu", bg_color=BACK_BTN, height=42, bold=True)
        back_btn.size_hint_x = None
        back_btn.width = 105
        back_btn.bind(on_press=lambda _i: self.app_ref.open_screen("menu"))

        title_lbl = make_label(title_text, font_size="18sp", bold=True, height=42)
        top_bar.add_widget(back_btn)
        top_bar.add_widget(title_lbl)
        self.root_col.add_widget(top_bar)

        self.msg_lbl = make_label("", font_size="13sp", color=OK_COLOR, height=34)
        self.root_col.add_widget(self.msg_lbl)

        self.form_box = BoxLayout(orientation="vertical", spacing=10, size_hint_y=None)
        self.form_box.bind(minimum_height=self.form_box.setter("height"))
        self.root_col.add_widget(self.form_box)

        self.root_col.add_widget(BoxLayout(size_hint=(1, 1)))
        self.add_widget(self.root_col)

    def set_status(self, text, is_error=False):
        self.msg_lbl.color = ERR_COLOR if is_error else OK_COLOR
        self.msg_lbl.text = text

    @staticmethod
    def parse_positive_amount(raw_text):
        cleaned = (raw_text or "").strip()
        if not cleaned:
            raise ValueError("Please enter an amount.")
        val = float(cleaned)
        if val <= 0:
            raise ValueError("Amount must be greater than 0.")
        return val


class SalaryScreen(BaseActionScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "1. Add Salary", **kwargs)
        self.amount_in = make_input("Amount (e.g., 25000)", input_filter="float")
        self.cat_in = make_input("Category (default: Salary)", default="Salary")
        self.sal_for_in = make_input("Salary For Month YYYY-MM", default=current_ym())
        self.rec_date_in = make_input("Received Date YYYY-MM-DD (optional)")
        self.note_in = make_input("Note (optional, e.g., Late / 1st Half)")
        save_btn = make_button("Save Salary", bg_color=SUCCESS_BTN)
        save_btn.bind(on_press=self.on_save)

        for w in [self.amount_in, self.cat_in, self.sal_for_in, self.rec_date_in, self.note_in, save_btn]:
            self.form_box.add_widget(w)

    def on_save(self, _inst):
        try:
            amt = self.parse_positive_amount(self.amount_in.text)
            entry = add_income_entry(
                data_file=self.app_ref.data_file,
                items=self.app_ref.items,
                amount=amt,
                category=self.cat_in.text or "Salary",
                salary_for=self.sal_for_in.text,
                received_date=self.rec_date_in.text,
                note=self.note_in.text,
            )
            self.amount_in.text = ""
            self.note_in.text = ""
            self.set_status(f"Saved Salary #{entry['id']} ({entry['amount']}) for {entry['salary_for']}")
        except Exception as exc:
            self.set_status(str(exc), is_error=True)


class ExpenseScreen(BaseActionScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "2. Add Expense", **kwargs)
        self.amount_in = make_input("Amount (e.g., 350)", input_filter="float")
        self.cat_in = make_input("Category (e.g., Food, Rent, Transport)")
        self.sal_month_in = make_input("Salary Month YYYY-MM (Required)", default=current_ym())
        self.note_in = make_input("Note (optional)")
        save_btn = make_button("Save Expense", bg_color=PRIMARY_BTN)
        save_btn.bind(on_press=self.on_save)

        for w in [self.amount_in, self.cat_in, self.sal_month_in, self.note_in, save_btn]:
            self.form_box.add_widget(w)

    def on_save(self, _inst):
        try:
            amt = self.parse_positive_amount(self.amount_in.text)
            entry = add_expense_entry(
                data_file=self.app_ref.data_file,
                items=self.app_ref.items,
                amount=amt,
                category=self.cat_in.text,
                salary_month=self.sal_month_in.text,
                note=self.note_in.text,
            )
            self.amount_in.text = ""
            self.cat_in.text = ""
            self.note_in.text = ""
            self.set_status(f"Saved Expense #{entry['id']} ({entry['amount']}) on {entry['salary_month']} salary")
        except Exception as exc:
            self.set_status(str(exc), is_error=True)


class LoanScreen(BaseActionScreen):
    def __init__(self, app_ref, loan_type, title_text, **kwargs):
        super().__init__(app_ref, title_text, **kwargs)
        self.loan_type = loan_type
        self.person_in = make_input("Person Name (Required)")
        self.amount_in = make_input("Amount (e.g., 1000)", input_filter="float")
        self.sal_month_in = make_input("Salary Month YYYY-MM (Required)", default=current_ym())
        self.note_in = make_input("Note (optional)")
        save_btn = make_button("Save Entry", bg_color=PRIMARY_BTN)
        save_btn.bind(on_press=self.on_save)

        for w in [self.person_in, self.amount_in, self.sal_month_in, self.note_in, save_btn]:
            self.form_box.add_widget(w)

    def on_save(self, _inst):
        try:
            amt = self.parse_positive_amount(self.amount_in.text)
            entry = add_loan_entry(
                data_file=self.app_ref.data_file,
                items=self.app_ref.items,
                tx_type=self.loan_type,
                person=self.person_in.text,
                amount=amt,
                salary_month=self.sal_month_in.text,
                note=self.note_in.text,
            )
            self.person_in.text = ""
            self.amount_in.text = ""
            self.note_in.text = ""
            self.set_status(f"Saved #{entry['id']} ({self.loan_type}) {entry['amount']} - {entry['person']}")
        except Exception as exc:
            self.set_status(str(exc), is_error=True)


class PayLoanScreen(BaseActionScreen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(app_ref, "5. Pay / Settle Loan", **kwargs)
        self.loan_id_in = make_input("Loan ID (e.g., 1)", input_filter="int")
        self.amount_in = make_input("Payment Amount", input_filter="float")
        self.sal_month_in = make_input("Salary Month YYYY-MM (Required)", default=current_ym())
        pay_btn = make_button("Record Payment", bg_color=SUCCESS_BTN)
        pay_btn.bind(on_press=self.on_pay)

        for w in [self.loan_id_in, self.amount_in, self.sal_month_in, pay_btn]:
            self.form_box.add_widget(w)

    def on_pay(self, _inst):
        try:
            raw_id = (self.loan_id_in.text or "").strip()
            if not raw_id:
                raise ValueError("Please enter a valid Loan ID.")
            amt = self.parse_positive_amount(self.amount_in.text)
            loan = record_loan_payment(
                data_file=self.app_ref.data_file,
                items=self.app_ref.items,
                loan_id=int(raw_id),
                pay_amount=amt,
                salary_month=self.sal_month_in.text,
            )
            self.loan_id_in.text = ""
            self.amount_in.text = ""
            self.set_status(f"Updated Loan #{loan['id']} ({loan['person']}) | Due: {get_loan_due(loan)}")
        except Exception as exc:
            self.set_status(str(exc), is_error=True)


class ReportScreen(Screen):
    def __init__(self, app_ref, mode, title_text, **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref
        self.mode = mode

        root = BoxLayout(orientation="vertical", padding=16, spacing=10)
        set_bg(root, BG_DARK)

        top_bar = BoxLayout(size_hint_y=None, height=44, spacing=10)
        back_btn = make_button("← Menu", bg_color=BACK_BTN, height=42, bold=True)
        back_btn.size_hint_x = None
        back_btn.width = 105
        back_btn.bind(on_press=lambda _i: self.app_ref.open_screen("menu"))
        top_bar.add_widget(back_btn)
        top_bar.add_widget(make_label(title_text, font_size="18sp", bold=True, height=42))
        root.add_widget(top_bar)

        if self.mode == "summary":
            ctrl = BoxLayout(size_hint_y=None, height=46, spacing=8)
            self.month_in = make_input("YYYY-MM", default=current_ym(), height=46)
            show_btn = make_button("Show", bg_color=PRIMARY_BTN, height=46)
            show_btn.size_hint_x = None
            show_btn.width = 100
            show_btn.bind(on_press=lambda _i: self.refresh_report())
            ctrl.add_widget(self.month_in)
            ctrl.add_widget(show_btn)
            root.add_widget(ctrl)

        self.report_lbl = Label(
            text="",
            font_size="14sp",
            color=TEXT_MAIN,
            size_hint_y=None,
            halign="left",
            valign="top",
        )
        self.report_lbl.bind(
            width=lambda inst, val: setattr(inst, "text_size", (val, None)),
            texture_size=lambda inst, val: setattr(inst, "height", val[1] + 24),
        )

        scroll = ScrollView(size_hint=(1, 1))
        scroll.add_widget(self.report_lbl)
        root.add_widget(scroll)
        self.add_widget(root)

    def refresh_report(self):
        if self.mode == "summary":
            ym = (self.month_in.text or "").strip() or current_ym()
            self.report_lbl.text = build_salary_month_summary_text(self.app_ref.items, ym)
        else:
            if not self.app_ref.items:
                self.report_lbl.text = "No records found yet."
                return
            lines = ["=== ALL RECORDS ==="]
            for x in self.app_ref.items:
                extra = f" | Due: {get_loan_due(x)}" if x.get("type") in ["lent", "borrowed"] else ""
                who = f" ({x['person']})" if x.get("person") else ""
                note = f" | {x['note']}" if x.get("note") else ""
                lines.append(
                    f"#{x['id']} [{x['type']}] {x['category']}{who}: {x['amount']}{extra}{note}\n"
                    f"   Created: {x.get('created_at')} | Updated: {x.get('updated_at')}"
                )
            self.report_lbl.text = "\n".join(lines)


class FinanceMobileApp(App):
    def build(self):
        self.title = "Finance Loan Tracker"
        Window.clearcolor = BG_DARK
        self.data_file = Path(self.user_data_dir) / "finance_data.json"
        self.items = load_data(self.data_file)

        self.sm = ScreenManager()
        self.menu_screen = MenuScreen(self, name="menu")
        self.summary_screen = ReportScreen(self, "summary", "6. Month Summary", name="summary")
        self.records_screen = ReportScreen(self, "records", "7. All Records", name="records")

        self.sm.add_widget(self.menu_screen)
        self.sm.add_widget(self.summary_screen)
        self.sm.add_widget(self.records_screen)
        self.sm.add_widget(SalaryScreen(self, name="salary"))
        self.sm.add_widget(ExpenseScreen(self, name="expense"))
        self.sm.add_widget(LoanScreen(self, "lent", "3. Add Lent (Paona)", name="lent"))
        self.sm.add_widget(LoanScreen(self, "borrowed", "4. Add Borrow (Dena)", name="borrowed"))
        self.sm.add_widget(PayLoanScreen(self, name="pay_loan"))

        return self.sm

    def open_screen(self, name):
        self.items = load_data(self.data_file)
        if name == "menu":
            self.menu_screen.refresh_meta()
        elif name == "summary":
            self.summary_screen.refresh_report()
        elif name == "records":
            self.records_screen.refresh_report()
        self.sm.current = name


if __name__ == "__main__":
    FinanceMobileApp().run()