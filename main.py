from pathlib import Path

from kivy.app import App
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Rectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import get_color_from_hex, metrics

from finance_core import (
    add_expense_entry,
    add_income_entry,
    add_loan_entry,
    current_ym,
    get_loan_due,
    get_salary_month_loan_payments,
    load_data,
    record_loan_payment,
)

BG_DARK = get_color_from_hex("#12161F")
FOOTER_BG = get_color_from_hex("#0D1017")
MENU_BTN_BG = get_color_from_hex("#242D40")
ROW_CARD_BG = get_color_from_hex("#19202E")
PRIMARY_BTN = get_color_from_hex("#2563EB")
SUCCESS_BTN = get_color_from_hex("#16A34A")
BACK_BTN = get_color_from_hex("#374151")
DIVIDER_COLOR = get_color_from_hex("#38BDF8")
TEXT_MAIN = get_color_from_hex("#F9FAFB")
TEXT_MUTED = get_color_from_hex("#9CA3AF")
ERR_COLOR = get_color_from_hex("#F87171")
OK_COLOR = get_color_from_hex("#4ADE80")

CHART_COLORS = [
    get_color_from_hex("#3B82F6"),  # Expense - Blue
    get_color_from_hex("#F59E0B"),  # LNT - Amber
    get_color_from_hex("#C084FC"),  # BRW - Purple
]


def dp(val):
    return metrics.dp(val)


def sp(val):
    return metrics.sp(val)


def is_compact_screen():
    return Window.width < dp(380)


def set_bg(widget, color):
    with widget.canvas.before:
        Color(*color)
        rect = Rectangle(pos=widget.pos, size=widget.size)

    def _update(_inst, _val):
        rect.pos = widget.pos
        rect.size = widget.size

    widget.bind(pos=_update, size=_update)


def make_label(text="", font_size=15, color=TEXT_MAIN, bold=False, min_height=34, halign="left"):
    lbl = Label(
        text=text,
        font_size=sp(font_size),
        color=color,
        bold=bold,
        size_hint_y=None,
        height=dp(min_height),
        halign=halign,
        valign="middle",
    )

    def _sync(inst, _val):
        w = max(dp(20), inst.width)
        inst.text_size = (w, None)
        if inst.texture_size[1] > 0:
            inst.height = max(dp(min_height), inst.texture_size[1] + dp(4))

    lbl.bind(width=_sync, text=_sync, texture_size=_sync)
    return lbl


def make_input(hint="", default="", input_filter=None, height=46, font_size=14, padding=None, halign="left"):
    pad = padding or [dp(12), dp(10), dp(12), dp(10)]
    return TextInput(
        text=default,
        hint_text=hint,
        input_filter=input_filter,
        multiline=False,
        font_size=sp(font_size),
        halign=halign,
        size_hint_y=None,
        height=dp(height),
        padding=pad,
        background_color=get_color_from_hex("#1F2937"),
        foreground_color=TEXT_MAIN,
        hint_text_color=TEXT_MUTED,
        cursor_color=TEXT_MAIN,
    )


def make_button(text, bg_color=PRIMARY_BTN, height=44, bold=True, font_size=14):
    return Button(
        text=text,
        size_hint_y=None,
        height=dp(height),
        bold=bold,
        font_size=sp(font_size),
        background_normal="",
        background_color=bg_color,
        color=TEXT_MAIN,
    )


def make_footer():
    footer = BoxLayout(
        orientation="vertical",
        size_hint_y=None,
        padding=[dp(10), dp(6), dp(10), dp(8)],
        spacing=dp(2),
    )
    set_bg(footer, FOOTER_BG)

    lines = [
        (
            "[b][color=#38BDF8][ASR][/color][/b] "
            "[color=#9CA3AF]Design & Developed By: [/color]"
            "[b][color=#FBBF24]Md. Ariful Islam Srabon[/color][/b]",
            11.5,
            18,
        ),
        ("[color=#9CA3AF]Mobile: [/color][color=#38BDF8]01920869772[/color]", 11, 16),
        ("[color=#9CA3AF]Email: [/color][color=#34D399]arif.arifulislamsrabon@gmail.com[/color]", 11, 16),
    ]

    total_h = dp(14)
    for markup_txt, fsize, min_h in lines:
        lbl = Label(
            text=markup_txt,
            markup=True,
            font_size=sp(fsize),
            size_hint_y=None,
            height=dp(min_h),
            halign="center",
            valign="middle",
        )

        def _sync_line(inst, _val, mh=min_h):
            w = max(dp(40), inst.width)
            inst.text_size = (w, None)
            if inst.texture_size[1] > 0:
                inst.height = max(dp(mh), inst.texture_size[1] + dp(2))

        lbl.bind(width=_sync_line, texture_size=_sync_line)
        footer.add_widget(lbl)
        total_h += dp(min_h) + dp(2)

    footer.height = max(dp(68), total_h)
    return footer


class PieChartWidget(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.slices = []
        self.bind(pos=self._redraw, size=self._redraw)

    def set_data(self, slices):
        self.slices = [(lbl, float(val), col) for lbl, val, col in slices if float(val or 0) > 0]
        self._redraw()

    def _redraw(self, *_args):
        self.canvas.clear()
        total = sum(v for _, v, _ in self.slices)
        diameter = min(self.width, self.height) - dp(6)
        if diameter < dp(24):
            return
        cx = self.x + self.width / 2.0
        cy = self.y + self.height / 2.0
        ex = cx - diameter / 2.0
        ey = cy - diameter / 2.0

        with self.canvas:
            if total <= 0 or not self.slices:
                Color(0.22, 0.26, 0.34, 1)
                Ellipse(pos=(ex, ey), size=(diameter, diameter))
                return

            angle_start = 90.0
            for _lbl, val, col in self.slices:
                sweep = (val / total) * 360.0
                angle_end = angle_start - sweep
                Color(*col)
                Ellipse(
                    pos=(ex, ey),
                    size=(diameter, diameter),
                    angle_start=angle_end,
                    angle_end=angle_start,
                )
                angle_start = angle_end


class MenuScreen(Screen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref
        self.selected_ym = current_ym()[:4]

        screen_root = BoxLayout(orientation="vertical")
        set_bg(screen_root, BG_DARK)

        page_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False, do_scroll_y=True)
        self.outer = BoxLayout(
            orientation="vertical",
            padding=[dp(14), dp(10), dp(14), dp(18)],
            spacing=dp(8),
            size_hint_y=None,
        )
        self.outer.bind(minimum_height=self.outer.setter("height"))

        header = make_label(
            "ASR FINANCE",
            font_size=19,
            color=TEXT_MAIN,
            bold=True,
            min_height=26,
            halign="center",
        )
        self.sub_lbl = make_label(
            "Ariful Islam Srabon Finance | Salary & Loan Tracker",
            font_size=11,
            color=TEXT_MUTED,
            min_height=18,
            halign="center",
        )
        self.outer.add_widget(header)
        self.outer.add_widget(self.sub_lbl)

        divider = Widget(size_hint=(1, None), height=dp(2))
        set_bg(divider, DIVIDER_COLOR)
        self.outer.add_widget(divider)

        # Top Menu Section (natural height inside ScrollView so nothing clips on small/tall screens)
        menu_box = GridLayout(cols=1, spacing=dp(6), size_hint=(1, None), padding=[0, dp(6), 0, dp(2)])
        menu_box.bind(minimum_height=menu_box.setter("height"))

        menu_items = [
            ("1.  [SAL]  Add Salary", "salary"),
            ("2.  [EXP]  Add Expense", "expense"),
            ("3.  [LNT]  Add Lent (Paona)", "lent"),
            ("4.  [BRW]  Add Borrow (Dena)", "borrowed"),
            ("5.  [PAY]  Pay / Settle Loan", "pay_loan"),
            ("6.  [SUM]  Month Summary Report", "summary"),
            ("7.  [ALL]  All Records & Due Loans", "records"),
        ]

        for label_text, target_screen in menu_items:
            b = make_button(label_text, bg_color=MENU_BTN_BG, height=44, bold=True, font_size=14)
            b.size_hint_x = 1
            b.halign = "left"
            b.padding = [dp(14), 0]
            b.bind(size=lambda inst, _val: setattr(inst, "text_size", (max(dp(40), inst.width - dp(28)), None)))
            b.bind(on_press=lambda _inst, scr=target_screen: self.app_ref.open_screen(scr))
            menu_box.add_widget(b)

        self.outer.add_widget(menu_box)

        # Chart Card Section with generous bottom spacing
        self.chart_card = BoxLayout(
            orientation="vertical",
            size_hint=(1, None),
            padding=[dp(12), dp(10), dp(12), dp(12)],
            spacing=dp(8),
        )
        self.chart_card.bind(minimum_height=self.chart_card.setter("height"))
        set_bg(self.chart_card, ROW_CARD_BG)

        # Filter Row
        filter_box = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(40), spacing=dp(6))

        filter_lbl = Label(
            text="Filter:",
            font_size=sp(13),
            color=TEXT_MAIN,
            bold=True,
            size_hint=(None, 1),
            width=dp(54),
            halign="left",
            valign="middle",
        )
        filter_lbl.bind(size=lambda inst, val: setattr(inst, "text_size", val))

        self.ym_input = make_input(
            hint="YYYY or YYYY-MM",
            default=self.selected_ym,
            height=40,
            font_size=13,
            padding=[dp(8), dp(8), dp(8), dp(8)],
            halign="center",
        )
        self.ym_input.size_hint_x = 1

        apply_btn = make_button("Apply", bg_color=PRIMARY_BTN, height=40, bold=True, font_size=13)
        apply_btn.size_hint_x = None
        apply_btn.width = dp(76)
        apply_btn.bind(on_press=lambda _i: self.apply_filter())

        filter_box.add_widget(filter_lbl)
        filter_box.add_widget(self.ym_input)
        filter_box.add_widget(apply_btn)
        self.chart_card.add_widget(filter_box)

        # Responsive Pie Chart Container
        self.pie_holder = BoxLayout(
            orientation="horizontal",
            size_hint=(1, None),
            height=dp(175),
        )
        self.pie_holder.add_widget(BoxLayout(size_hint_x=1))
        self.pie = PieChartWidget(size_hint=(None, None), size=(dp(165), dp(165)))
        self.pie_holder.add_widget(self.pie)
        self.pie_holder.add_widget(BoxLayout(size_hint_x=1))
        self.chart_card.add_widget(self.pie_holder)

        # Outflow Summary
        self.outflow_hdr = make_label(
            f"Outflow ({self.selected_ym}) | Balance: 0.0",
            font_size=12.5,
            color="#FBBF24",
            bold=True,
            min_height=22,
            halign="center",
        )
        self.chart_card.add_widget(self.outflow_hdr)

        # Totals (stacks cleanly on very narrow screens < 380dp)
        self.stats_grid = GridLayout(cols=2, spacing=dp(6), size_hint=(1, None))
        self.stats_grid.bind(minimum_height=self.stats_grid.setter("height"))

        self.sal_lbl = make_label("Total Salary: 0.0", font_size=12, color="#4ADE80", bold=True, min_height=20, halign="left")
        self.exp_lbl = make_label("Expense: 0.0", font_size=12, color=CHART_COLORS[0], bold=True, min_height=20, halign="right")
        self.lnt_lbl = make_label("LNT: 0.0", font_size=12, color=CHART_COLORS[1], bold=True, min_height=20, halign="left")
        self.brw_lbl = make_label("BRW: 0.0", font_size=12, color=CHART_COLORS[2], bold=True, min_height=20, halign="right")

        for w in [self.sal_lbl, self.exp_lbl, self.lnt_lbl, self.brw_lbl]:
            self.stats_grid.add_widget(w)

        self.chart_card.add_widget(self.stats_grid)
        self.outer.add_widget(self.chart_card)

        page_scroll.add_widget(self.outer)
        screen_root.add_widget(page_scroll)
        screen_root.add_widget(make_footer())

        self.add_widget(screen_root)
        Window.bind(size=self._update_responsive_layout)
        self._update_responsive_layout(Window, Window.size)
        self.refresh_meta(reset_to_current_year=True)

    def _update_responsive_layout(self, _inst, size):
        w, h = size
        compact = w < dp(380)
        pad_x = dp(10) if compact else dp(16)
        self.outer.padding = [pad_x, dp(10), pad_x, dp(20)]

        pie_side = max(dp(120), min(dp(190), min(w - dp(68), h * 0.24)))
        self.pie.size = (pie_side, pie_side)
        self.pie_holder.height = pie_side + dp(8)

        if compact:
            self.stats_grid.cols = 1
            for lbl in [self.sal_lbl, self.exp_lbl, self.lnt_lbl, self.brw_lbl]:
                lbl.halign = "left"
        else:
            self.stats_grid.cols = 2
            self.sal_lbl.halign = "left"
            self.lnt_lbl.halign = "left"
            self.exp_lbl.halign = "right"
            self.brw_lbl.halign = "right"

    @staticmethod
    def _matches_period(item, period_str, field_names):
        if not period_str:
            return True
        for fname in field_names:
            val = str(item.get(fname) or "").strip()
            if val:
                if len(period_str) == 4 and period_str.isdigit():
                    return val.startswith(period_str)
                return val == period_str
        return False

    def apply_filter(self):
        typed = (self.ym_input.text or "").strip()
        self.selected_ym = typed if typed else current_ym()[:4]
        self.ym_input.text = self.selected_ym
        self.refresh_meta(reset_to_current_year=False)

    def refresh_meta(self, reset_to_current_year=True):
        items = self.app_ref.items
        if reset_to_current_year:
            self.selected_ym = current_ym()[:4]
            self.ym_input.text = self.selected_ym

        period = self.selected_ym or current_ym()[:4]

        sal_total = round(
            sum(
                float(x.get("amount", 0) or 0)
                for x in items
                if x.get("type") == "income" and self._matches_period(x, period, ["salary_for", "month"])
            ),
            2,
        )
        exp_total = round(
            sum(
                float(x.get("amount", 0) or 0)
                for x in items
                if x.get("type") == "expense" and self._matches_period(x, period, ["salary_month", "month"])
            ),
            2,
        )
        lnt_total = round(
            sum(
                float(x.get("amount", 0) or 0)
                for x in items
                if x.get("type") == "lent" and self._matches_period(x, period, ["salary_month", "month"])
            ),
            2,
        )
        brw_total = round(
            sum(
                float(x.get("amount", 0) or 0)
                for x in items
                if x.get("type") == "borrowed" and self._matches_period(x, period, ["salary_month", "month"])
            ),
            2,
        )

        if len(period) == 7 and "-" in period:
            dena_paid, _ = get_salary_month_loan_payments(items, period, "borrowed")
            outflow_total = round(exp_total + lnt_total + dena_paid, 2)
        else:
            months_in_year = sorted(
                {
                    str(x.get("salary_month") or x.get("month") or "").strip()
                    for x in items
                    if str(x.get("salary_month") or x.get("month") or "").strip().startswith(period)
                }
            )
            dena_paid_yr = sum(get_salary_month_loan_payments(items, m, "borrowed")[0] for m in months_in_year)
            outflow_total = round(exp_total + lnt_total + dena_paid_yr, 2)

        balance_val = round(sal_total - outflow_total, 2)

        self.outflow_hdr.text = f"Outflow ({period}) | Balance: {balance_val}"
        self.sal_lbl.text = f"Total Salary: {sal_total}"
        self.exp_lbl.text = f"Expense: {exp_total}"
        self.lnt_lbl.text = f"LNT: {lnt_total}"
        self.brw_lbl.text = f"BRW: {brw_total}"

        slices = [
            ("Expense", exp_total, CHART_COLORS[0]),
            ("LNT", lnt_total, CHART_COLORS[1]),
            ("BRW", brw_total, CHART_COLORS[2]),
        ]
        self.pie.set_data(slices)


class BaseActionScreen(Screen):
    def __init__(self, app_ref, title_text, with_bottom_spacer=True, **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref

        screen_wrap = BoxLayout(orientation="vertical")
        set_bg(screen_wrap, BG_DARK)

        body_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False, do_scroll_y=True)
        self.root_col = BoxLayout(
            orientation="vertical",
            padding=[dp(14), dp(12), dp(14), dp(16)],
            spacing=dp(8),
            size_hint_y=None,
        )
        self.root_col.bind(minimum_height=self.root_col.setter("height"))

        top_bar = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        back_btn = make_button("<- Menu", bg_color=BACK_BTN, height=42, bold=True, font_size=13)
        back_btn.size_hint_x = None
        back_btn.width = dp(96)
        back_btn.bind(on_press=lambda _i: self.app_ref.open_screen("menu"))

        title_lbl = make_label(title_text, font_size=17, bold=True, min_height=42)
        top_bar.add_widget(back_btn)
        top_bar.add_widget(title_lbl)
        self.root_col.add_widget(top_bar)

        self.msg_lbl = make_label("", font_size=12.5, color=OK_COLOR, min_height=24)
        self.root_col.add_widget(self.msg_lbl)

        self.form_box = BoxLayout(orientation="vertical", spacing=dp(8), size_hint_y=None)
        self.form_box.bind(minimum_height=self.form_box.setter("height"))
        self.root_col.add_widget(self.form_box)

        body_scroll.add_widget(self.root_col)
        screen_wrap.add_widget(body_scroll)

        self.footer_slot = make_footer()
        screen_wrap.add_widget(self.footer_slot)
        self.add_widget(screen_wrap)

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
        save_btn = make_button("Save Salary", bg_color=SUCCESS_BTN, height=48)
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
        save_btn = make_button("Save Expense", bg_color=PRIMARY_BTN, height=48)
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
        save_btn = make_button("Save Entry", bg_color=PRIMARY_BTN, height=48)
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


def make_markup_label(markup_text, font_size=12.5, pad_y=6):
    lbl = Label(
        text=markup_text,
        markup=True,
        font_size=sp(font_size),
        size_hint_y=None,
        halign="left",
        valign="top",
    )

    def _sync(inst, _val):
        w = max(dp(30), inst.width)
        inst.text_size = (w, None)
        if inst.texture_size[1] > 0:
            inst.height = inst.texture_size[1] + dp(pad_y)

    lbl.bind(width=_sync, text=_sync, texture_size=_sync)
    return lbl


def add_table_row(container, cells, col_hints, bg_color=ROW_CARD_BG, min_height=34):
    row = BoxLayout(
        orientation="horizontal",
        size_hint_y=None,
        height=dp(min_height),
        padding=[dp(8), dp(5), dp(8), dp(5)],
        spacing=dp(6),
    )
    set_bg(row, bg_color)

    cell_labels = []
    for text_markup, hint_x, halign in zip(cells, col_hints, ["left"] * len(cells)):
        lbl = Label(
            text=text_markup,
            markup=True,
            font_size=sp(11.5),
            size_hint_x=hint_x,
            halign=halign,
            valign="middle",
        )
        cell_labels.append(lbl)
        row.add_widget(lbl)

    def _recalc_row(*_args):
        max_h = dp(min_height)
        for lbl, hint_x in zip(cell_labels, col_hints):
            avail_w = max(dp(24), (row.width - dp(16) - dp(6) * (len(cells) - 1)) * hint_x)
            lbl.text_size = (avail_w, None)
            if lbl.texture_size[1] > 0:
                max_h = max(max_h, lbl.texture_size[1] + dp(10))
        row.height = max_h

    for lbl in cell_labels:
        lbl.bind(texture_size=_recalc_row)
    row.bind(width=_recalc_row)
    _recalc_row()

    container.add_widget(row)


class PayLoanScreen(Screen):
    def __init__(self, app_ref, **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref

        root_col = BoxLayout(
            orientation="vertical",
            padding=[dp(14), dp(12), dp(14), dp(6)],
            spacing=dp(6),
        )
        set_bg(root_col, BG_DARK)

        top_bar = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        back_btn = make_button("<- Menu", bg_color=BACK_BTN, height=42, bold=True, font_size=13)
        back_btn.size_hint_x = None
        back_btn.width = dp(96)
        back_btn.bind(on_press=lambda _i: self.app_ref.open_screen("menu"))

        top_bar.add_widget(back_btn)
        top_bar.add_widget(make_label("5. Pay / Settle Loan", font_size=17, bold=True, min_height=42))
        root_col.add_widget(top_bar)

        self.msg_lbl = make_label("", font_size=12.5, color=OK_COLOR, min_height=22)
        root_col.add_widget(self.msg_lbl)

        form_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        form_box.bind(minimum_height=form_box.setter("height"))

        self.loan_id_in = make_input("Loan ID (e.g., 1)", input_filter="int", height=42)
        self.amount_in = make_input("Payment Amount", input_filter="float", height=42)
        self.sal_month_in = make_input("Salary Month YYYY-MM (Required)", default=current_ym(), height=42)
        pay_btn = make_button("Record Payment", bg_color=SUCCESS_BTN, height=44)
        pay_btn.bind(on_press=self.on_pay)

        for w in [self.loan_id_in, self.amount_in, self.sal_month_in, pay_btn]:
            form_box.add_widget(w)
        root_col.add_widget(form_box)

        list_hdr = make_label(
            "All Loans (LNT & BRW) — Tap Loan ID above to settle",
            font_size=12,
            color="#FBBF24",
            bold=True,
            min_height=24,
        )
        root_col.add_widget(list_hdr)

        self.loans_box = BoxLayout(orientation="vertical", spacing=dp(5), size_hint_y=None)
        self.loans_box.bind(minimum_height=self.loans_box.setter("height"))

        loans_scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        loans_scroll.add_widget(self.loans_box)
        root_col.add_widget(loans_scroll)
        root_col.add_widget(make_footer())
        self.add_widget(root_col)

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

    def refresh_loans(self):
        self.loans_box.clear_widgets()
        loan_items = [x for x in (self.app_ref.items or []) if x.get("type") in ["lent", "borrowed"]]
        if not loan_items:
            self.loans_box.add_widget(make_markup_label("[color=#9CA3AF]No LNT or BRW records found.[/color]"))
            return

        add_table_row(
            self.loans_box,
            [
                "[b][color=#93C5FD]ID / Type[/color][/b]",
                "[b][color=#93C5FD]Person & Note[/color][/b]",
                "[b][color=#93C5FD]Amt / Due[/color][/b]",
            ],
            [0.24, 0.48, 0.28],
            bg_color=get_color_from_hex("#1E293B"),
            min_height=30,
        )

        for idx, x in enumerate(loan_items):
            t = x.get("type")
            is_lent = t == "lent"
            tag = "[LNT]" if is_lent else "[BRW]"
            col = "#FBBF24" if is_lent else "#C084FC"
            person = x.get("person") or "Unknown"
            note = f" ({x['note']})" if x.get("note") else ""
            amt = x.get("amount", 0)
            due = get_loan_due(x)
            due_col = "#F87171" if float(due or 0) > 0 else "#4ADE80"
            bg = ROW_CARD_BG if idx % 2 == 0 else BG_DARK

            add_table_row(
                self.loans_box,
                [
                    f"[b][color=#F9FAFB]#{x['id']}[/color][/b] [b][color={col}]{tag}[/color][/b]",
                    f"[color=#F9FAFB]{person}[/color][color=#9CA3AF]{note}[/color]",
                    f"[b][color={col}]{amt}[/color][/b]\n[color={due_col}]Due: {due}[/color]",
                ],
                [0.24, 0.48, 0.28],
                bg_color=bg,
                min_height=38,
            )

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
            self.refresh_loans()
        except Exception as exc:
            self.set_status(str(exc), is_error=True)


class ReportScreen(Screen):
    def __init__(self, app_ref, mode, title_text, **kwargs):
        super().__init__(**kwargs)
        self.app_ref = app_ref
        self.mode = mode

        root = BoxLayout(
            orientation="vertical",
            padding=[dp(14), dp(12), dp(14), dp(6)],
            spacing=dp(8),
        )
        set_bg(root, BG_DARK)

        top_bar = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        back_btn = make_button("<- Menu", bg_color=BACK_BTN, height=42, bold=True, font_size=13)
        back_btn.size_hint_x = None
        back_btn.width = dp(96)
        back_btn.bind(on_press=lambda _i: self.app_ref.open_screen("menu"))
        top_bar.add_widget(back_btn)
        top_bar.add_widget(make_label(title_text, font_size=17, bold=True, min_height=42))
        root.add_widget(top_bar)

        if self.mode == "summary":
            ctrl = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
            self.month_in = make_input("YYYY-MM", default=current_ym(), height=46)
            show_btn = make_button("Show", bg_color=PRIMARY_BTN, height=46)
            show_btn.size_hint_x = None
            show_btn.width = dp(92)
            show_btn.bind(on_press=lambda _i: self.refresh_report())
            ctrl.add_widget(self.month_in)
            ctrl.add_widget(show_btn)
            root.add_widget(ctrl)

        self.content_box = BoxLayout(orientation="vertical", spacing=dp(6), size_hint_y=None)
        self.content_box.bind(minimum_height=self.content_box.setter("height"))

        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        scroll.add_widget(self.content_box)
        root.add_widget(scroll)
        root.add_widget(make_footer())
        self.add_widget(root)

    def _clear_content(self):
        self.content_box.clear_widgets()

    def refresh_report(self):
        self._clear_content()
        items = self.app_ref.items

        if self.mode == "summary":
            ym = (self.month_in.text or "").strip() or current_ym()
            sal_items = [x for x in items if x.get("type") == "income" and (x.get("salary_for") or x.get("month")) == ym]
            exp_items = [x for x in items if x.get("type") == "expense" and (x.get("salary_month") or x.get("month")) == ym]
            lent_items = [x for x in items if x.get("type") == "lent" and (x.get("salary_month") or x.get("month")) == ym]
            bor_items = [x for x in items if x.get("type") == "borrowed" and (x.get("month") or x.get("salary_month")) == ym]

            sal_total = round(sum(float(x.get("amount", 0) or 0) for x in sal_items), 2)
            exp_total = round(sum(float(x.get("amount", 0) or 0) for x in exp_items), 2)
            lent_total = round(sum(float(x.get("amount", 0) or 0) for x in lent_items), 2)
            bor_total = round(sum(float(x.get("amount", 0) or 0) for x in bor_items), 2)
            dena_paid, dena_pay_rows = get_salary_month_loan_payments(items, ym, "borrowed")
            paona_ret, paona_ret_rows = get_salary_month_loan_payments(items, ym, "lent")

            outflow = round(exp_total + lent_total + dena_paid, 2)
            rem_bal = round(sal_total - outflow, 2)
            rem_color = "#4ADE80" if rem_bal >= 0 else "#F87171"

            title_card = BoxLayout(
                orientation="vertical",
                size_hint_y=None,
                height=dp(34),
                padding=[dp(8), dp(4), dp(8), dp(4)],
            )
            set_bg(title_card, get_color_from_hex("#1E293B"))
            title_card.add_widget(
                make_markup_label(f"[b][color=#FBBF24]SALARY MONTH SUMMARY ({ym})[/color][/b]", font_size=13, pad_y=2)
            )
            self.content_box.add_widget(title_card)

            add_table_row(
                self.content_box,
                ["[b][color=#93C5FD]Metric[/color][/b]", "[b][color=#93C5FD]Amount[/color][/b]"],
                [0.58, 0.42],
                bg_color=get_color_from_hex("#1E293B"),
                min_height=30,
            )

            rows = [
                ("[color=#E5E7EB]Salary Received[/color]", f"[b][color=#4ADE80]{sal_total}[/color][/b] [color=#9CA3AF]({len(sal_items)})[/color]", ROW_CARD_BG),
                ("[color=#E5E7EB]Expense[/color]", f"[b][color=#60A5FA]{exp_total}[/color][/b]", BG_DARK),
                ("[color=#E5E7EB]Lent (Paona)[/color]", f"[b][color=#FBBF24]{lent_total}[/color][/b]", ROW_CARD_BG),
                ("[color=#E5E7EB]Borrowed (Dena)[/color]", f"[b][color=#C084FC]{bor_total}[/color][/b]", BG_DARK),
                ("[color=#E5E7EB]Dena Paid[/color]", f"[b][color=#F87171]{dena_paid}[/color][/b]", ROW_CARD_BG),
                ("[color=#E5E7EB]Paona Returned[/color]", f"[b][color=#34D399]{paona_ret}[/color][/b]", BG_DARK),
                ("[color=#E5E7EB]Total Outflow[/color]", f"[b][color=#FB923C]{outflow}[/color][/b]", ROW_CARD_BG),
                ("[b][color=#F9FAFB]Remaining Balance[/color][/b]", f"[b][color={rem_color}]{rem_bal}[/color][/b]", get_color_from_hex("#1E293B")),
            ]
            for left_txt, right_txt, bg in rows:
                add_table_row(self.content_box, [left_txt, right_txt], [0.56, 0.44], bg_color=bg, min_height=32)

            if sal_items:
                self.content_box.add_widget(make_markup_label("[b][color=#4ADE80]Salary Installments[/color][/b]", font_size=12.5, pad_y=2))
                for s in sal_items:
                    note_part = f" | {s['note']}" if s.get("note") else ""
                    add_table_row(
                        self.content_box,
                        [
                            f"[color=#F9FAFB]#{s['id']} {s['category']}[/color][color=#9CA3AF]{note_part}[/color]",
                            f"[b][color=#4ADE80]{s['amount']}[/color][/b]",
                        ],
                        [0.68, 0.32],
                        bg_color=ROW_CARD_BG,
                        min_height=30,
                    )

            if dena_pay_rows:
                self.content_box.add_widget(make_markup_label("[b][color=#F87171]Dena Payments (This Salary)[/color][/b]", font_size=12.5, pad_y=2))
                for p in dena_pay_rows:
                    add_table_row(
                        self.content_box,
                        [f"[color=#F9FAFB]Loan #{p['loan_id']} ({p['person']})[/color]", f"[b][color=#F87171]{p['amount']}[/color][/b]"],
                        [0.68, 0.32],
                        bg_color=ROW_CARD_BG,
                        min_height=30,
                    )

            if paona_ret_rows:
                self.content_box.add_widget(make_markup_label("[b][color=#34D399]Paona Returns (This Month)[/color][/b]", font_size=12.5, pad_y=2))
                for r in paona_ret_rows:
                    add_table_row(
                        self.content_box,
                        [f"[color=#F9FAFB]Loan #{r['loan_id']} ({r['person']})[/color]", f"[b][color=#34D399]{r['amount']}[/color][/b]"],
                        [0.68, 0.32],
                        bg_color=ROW_CARD_BG,
                        min_height=30,
                    )

        else:
            if not items:
                self.content_box.add_widget(make_markup_label("[color=#9CA3AF]No records found yet.[/color]"))
                return

            add_table_row(
                self.content_box,
                [
                    "[b][color=#93C5FD]ID / Type[/color][/b]",
                    "[b][color=#93C5FD]Details[/color][/b]",
                    "[b][color=#93C5FD]Amount[/color][/b]",
                ],
                [0.24, 0.50, 0.26],
                bg_color=get_color_from_hex("#1E293B"),
                min_height=32,
            )

            type_colors = {
                "income": "#4ADE80",
                "expense": "#60A5FA",
                "lent": "#FBBF24",
                "borrowed": "#C084FC",
                "loan_payment": "#38BDF8",
            }
            type_tags = {
                "income": "SAL",
                "expense": "EXP",
                "lent": "LNT",
                "borrowed": "BRW",
                "loan_payment": "PAY",
            }

            for idx, x in enumerate(items):
                t = x.get("type", "")
                t_col = type_colors.get(t, "#E5E7EB")
                t_tag = type_tags.get(t, t.upper()[:3])
                who = f" - {x['person']}" if x.get("person") else ""
                note = f" ({x['note']})" if x.get("note") else ""
                due_txt = f"\n[color=#F87171]Due: {get_loan_due(x)}[/color]" if t in ["lent", "borrowed"] else ""
                bg = ROW_CARD_BG if idx % 2 == 0 else BG_DARK

                add_table_row(
                    self.content_box,
                    [
                        f"[b][color=#F9FAFB]#{x['id']}[/color][/b]\n[b][color={t_col}][{t_tag}][/color][/b]",
                        f"[color=#F9FAFB]{x.get('category', '')}{who}[/color][color=#9CA3AF]{note}[/color]",
                        f"[b][color={t_col}]{x.get('amount', 0)}[/color][/b]{due_txt}",
                    ],
                    [0.24, 0.50, 0.26],
                    bg_color=bg,
                    min_height=38,
                )


class FinanceMobileApp(App):
    def build(self):
        self.title = "ASR Finance"
        Window.clearcolor = BG_DARK
        self.data_file = Path(self.user_data_dir) / "finance_data.json"
        self.items = load_data(self.data_file)

        self.sm = ScreenManager()
        self.menu_screen = MenuScreen(self, name="menu")
        self.summary_screen = ReportScreen(self, "summary", "6. Month Summary", name="summary")
        self.records_screen = ReportScreen(self, "records", "7. All Records", name="records")
        self.pay_loan_screen = PayLoanScreen(self, name="pay_loan")

        self.sm.add_widget(self.menu_screen)
        self.sm.add_widget(self.summary_screen)
        self.sm.add_widget(self.records_screen)
        self.sm.add_widget(self.pay_loan_screen)
        self.sm.add_widget(SalaryScreen(self, name="salary"))
        self.sm.add_widget(ExpenseScreen(self, name="expense"))
        self.sm.add_widget(LoanScreen(self, "lent", "3. Add Lent (Paona)", name="lent"))
        self.sm.add_widget(LoanScreen(self, "borrowed", "4. Add Borrow (Dena)", name="borrowed"))

        return self.sm

    def open_screen(self, name):
        self.items = load_data(self.data_file)
        if name == "menu":
            self.menu_screen.refresh_meta(reset_to_current_year=True)
        elif name == "summary":
            self.summary_screen.refresh_report()
        elif name == "records":
            self.records_screen.refresh_report()
        elif name == "pay_loan":
            self.pay_loan_screen.refresh_loans()
        self.sm.current = name


if __name__ == "__main__":
    FinanceMobileApp().run()