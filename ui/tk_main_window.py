from __future__ import annotations

from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from constants.date_utils import format_express_pv_date, is_complete_express_date, mask_express_pv_date
from constants.routes import (
    MENU_BUTTON_IPADY,
    PAGE_CONFIG,
    PAGE_INCOME,
    PAGE_KA_SOB,
    PAGE_KA_TAM,
    PAGE_MENU,
    PAGE_PND1,
    PAGE_BT40,
    PAGE_PND2,
    PAGE_PND3,
    PAGE_PND30,
    PAGE_PP30,
    PAGE_SSO,
    PAGE_WCF,
    PAGE_PAYROLL,
    INCOME_LOCK_NONE,
    INCOME_LOCK_PASSWORD,
    BT40_MODE_ALL,
    BT40_MODE_PV,
    BT40_MODE_RV,
    PP30_MODE_NORMAL,
    PP30_MODE_SPECIAL,
    UI_TEXT,
)
from constants.topic_menu import TOPIC_MENU_ITEMS
from constants.version import __version__
from models.app_config import AppConfig
from models.income_form_config import IncomeFormConfig
from models.income_lock_mode import IncomeLockMode
from models.ka_sob_form_config import KaSobFormConfig
from models.ka_sob_voucher_mode import KaSobVoucherMode
from models.ka_tam_form_config import KaTamFormConfig
from models.month_year_period import MonthYearPeriod
from models.pnd1_form_config import Pnd1FormConfig
from models.bt40_form_config import Bt40FormConfig
from models.bt40_voucher_mode import Bt40VoucherMode
from models.pnd2_form_config import Pnd2FormConfig
from models.pnd3_form_config import Pnd3FormConfig
from models.pnd30_form_config import Pnd30FormConfig
from models.pp30_form_config import Pp30FormConfig
from models.sso_form_config import SsoFormConfig
from models.wcf_form_config import WcfFormConfig
from models.payroll_form_config import PayrollFormConfig
from models.pp30_run_mode import Pp30RunMode
from models.topic_menu_item import TopicMenuItem
from services.app_config_service import AppConfigService
from services.express_shop_index_service import ExpressShopIndexService
from services.ka_sob_excel_service import KaSobExcelService
from services.ka_tam_excel_service import KaTamExcelService
from services.income_match_run_service import IncomeMatchRunService
from services.ka_sob_match_run_service import KaSobMatchRunService
from services.ka_tam_match_run_service import KaTamMatchRunService
from services.pnd1_match_run_service import Pnd1MatchRunService
from services.bt40_match_run_service import Bt40MatchRunService
from services.pnd2_match_run_service import Pnd2MatchRunService
from services.pnd3_match_run_service import Pnd3MatchRunService
from services.pnd30_match_run_service import Pnd30MatchRunService
from services.pp30_folder_service import Pp30FolderService
from services.pp30_match_run_service import Pp30MatchRunService
from services.sso_match_run_service import SsoMatchRunService
from services.wcf_excel_service import WcfExcelService
from services.wcf_match_run_service import WcfMatchRunService
from services.payroll_excel_service import PayrollExcelService
from services.payroll_match_run_service import PayrollMatchRunService
from ui.app_icon import apply_window_icon, load_title_photo

WIN_W = 560
MENU_WIN_H = 720
CONFIG_WIN_H = 320
PP30_WIN_H = 660
KA_TAM_WIN_H = 660
KA_SOB_WIN_H = 610
PND30_WIN_H = 600
PND3_WIN_H = 600
PND1_WIN_H = 600
PND2_WIN_H = 600
BT40_WIN_H = 680
SSO_WIN_H = 600
WCF_WIN_H = 560
PAYROLL_WIN_H = 640
INCOME_WIN_H = 720


def _bind_period_mask(variable: tk.StringVar, entry: ttk.Entry) -> None:
    def mask(*_args) -> None:
        current = variable.get()
        masked = MonthYearPeriod.mask(current)
        if masked != current:
            variable.set(masked)
            entry.after_idle(lambda: entry.icursor("end"))

    variable.trace_add("write", mask)


def _bind_date_mask(variable: tk.StringVar, entry: ttk.Entry) -> None:
    def mask(*_args) -> None:
        current = variable.get()
        masked = mask_express_pv_date(current)
        if masked != current:
            variable.set(masked)
            entry.after_idle(lambda: entry.icursor("end"))

    variable.trace_add("write", mask)


def _apply_date_var(variable: tk.StringVar) -> None:
    current = variable.get()
    formatted = format_express_pv_date(current)
    if formatted != current:
        variable.set(formatted)


class MainWindow:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title(f"{UI_TEXT['app_title']} v{__version__}")
        self.root.geometry(f"{WIN_W}x{MENU_WIN_H}")
        self.root.resizable(False, False)
        apply_window_icon(self.root)
        self.app_config_service = AppConfigService()
        self.app_config = self.app_config_service.load()
        self.express_data_dir = tk.StringVar(value=str(self.app_config.express_data_dir).strip())
        self.express_data_summary = tk.StringVar(value=UI_TEXT["express_data_dir_empty"])
        self.pp30_run_mode = tk.StringVar(value=PP30_MODE_NORMAL)
        self.pp30_pdf_folder = tk.StringVar(value="")
        self.pp30_pdf_summary = tk.StringVar(value=UI_TEXT["pp30_pdf_summary_empty"])
        self.pp30_jv_date = tk.StringVar(value="")
        self.pp30_jv_period = tk.StringVar(value="")
        self.pp30_pv_period = tk.StringVar(value="")
        self.pp30_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.pp30_pdf_files: list[Path] = []
        self._pp30_running = False
        self.ka_tam_excel_path = tk.StringVar(value="")
        self.ka_tam_excel_summary = tk.StringVar(value=UI_TEXT["ka_tam_excel_empty"])
        self.ka_tam_pv_date = tk.StringVar(value="")
        self.ka_tam_period = tk.StringVar(value="")
        self.ka_tam_tax_payer = tk.StringVar(value="")
        self.ka_tam_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.ka_tam_rows_count = 0
        self._ka_tam_running = False
        self.ka_sob_excel_path = tk.StringVar(value="")
        self.ka_sob_excel_summary = tk.StringVar(value=UI_TEXT["ka_sob_excel_empty"])
        self.ka_sob_include_jv = tk.BooleanVar(value=True)
        self.ka_sob_include_misc = tk.BooleanVar(value=False)
        self.ka_sob_include_pay = tk.BooleanVar(value=False)
        self.ka_sob_jv_date = tk.StringVar(value="")
        self.ka_sob_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.ka_sob_rows_count = 0
        self._ka_sob_running = False
        self.pnd30_pdf_folder = tk.StringVar(value="")
        self.pnd30_pdf_summary = tk.StringVar(value=UI_TEXT["pp30_pdf_summary_empty"])
        self.pnd30_period = tk.StringVar(value="")
        self.pnd30_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.pnd30_pdf_files: list[Path] = []
        self._pnd30_running = False
        self.pnd3_pdf_folder = tk.StringVar(value="")
        self.pnd3_pdf_summary = tk.StringVar(value=UI_TEXT["pp30_pdf_summary_empty"])
        self.pnd3_period = tk.StringVar(value="")
        self.pnd3_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.pnd3_pdf_files: list[Path] = []
        self._pnd3_running = False
        self.pnd1_pdf_folder = tk.StringVar(value="")
        self.pnd1_pdf_summary = tk.StringVar(value=UI_TEXT["pp30_pdf_summary_empty"])
        self.pnd1_period = tk.StringVar(value="")
        self.pnd1_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.pnd1_pdf_files: list[Path] = []
        self._pnd1_running = False
        self.pnd2_pdf_folder = tk.StringVar(value="")
        self.pnd2_pdf_summary = tk.StringVar(value=UI_TEXT["pp30_pdf_summary_empty"])
        self.pnd2_period = tk.StringVar(value="")
        self.pnd2_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.pnd2_pdf_files: list[Path] = []
        self._pnd2_running = False
        self.bt40_pdf_folder = tk.StringVar(value="")
        self.bt40_pdf_summary = tk.StringVar(value=UI_TEXT["pp30_pdf_summary_empty"])
        self.bt40_voucher_mode = tk.StringVar(value=BT40_MODE_ALL)
        self.bt40_rv_date = tk.StringVar(value="")
        self.bt40_period = tk.StringVar(value="")
        self.bt40_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.bt40_pdf_files: list[Path] = []
        self._bt40_running = False
        self.sso_pdf_folder = tk.StringVar(value="")
        self.sso_pdf_summary = tk.StringVar(value=UI_TEXT["pp30_pdf_summary_empty"])
        self.sso_period = tk.StringVar(value="")
        self.sso_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.sso_pdf_files: list[Path] = []
        self._sso_running = False
        self.wcf_excel_path = tk.StringVar(value="")
        self.wcf_excel_summary = tk.StringVar(value=UI_TEXT["wcf_excel_empty"])
        self.wcf_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.wcf_rows_count = 0
        self._wcf_running = False
        self.payroll_excel_path = tk.StringVar(value="")
        self.payroll_excel_summary = tk.StringVar(value=UI_TEXT["payroll_excel_empty"])
        self.payroll_pv_date = tk.StringVar(value="")
        self.payroll_period = tk.StringVar(value="")
        self.payroll_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.payroll_rows_count = 0
        self._payroll_running = False
        self.income_lock = tk.StringVar(value=INCOME_LOCK_NONE)
        self.income_pdf_folder = tk.StringVar(value="")
        self.income_pdf_summary = tk.StringVar(value=UI_TEXT["pp30_pdf_summary_empty"])
        self.income_report_folder = tk.StringVar(value="")
        self.income_start_date = tk.StringVar(value="")
        self.income_progress_text = tk.StringVar(value=UI_TEXT["pp30_progress"].format(done=0, total=0, percent=0))
        self.income_pdf_files: list[Path] = []
        self._income_running = False
        self._current_page = PAGE_MENU
        self._build_ui()
        self._show_page(PAGE_MENU)

    def _build_ui(self) -> None:
        self.menu_frame = ttk.Frame(self.root)
        self.config_frame = ttk.Frame(self.root)
        self.pp30_frame = ttk.Frame(self.root)
        self.ka_tam_frame = ttk.Frame(self.root)
        self.ka_sob_frame = ttk.Frame(self.root)
        self.pnd30_frame = ttk.Frame(self.root)
        self.pnd3_frame = ttk.Frame(self.root)
        self.pnd1_frame = ttk.Frame(self.root)
        self.pnd2_frame = ttk.Frame(self.root)
        self.bt40_frame = ttk.Frame(self.root)
        self.sso_frame = ttk.Frame(self.root)
        self.wcf_frame = ttk.Frame(self.root)
        self.payroll_frame = ttk.Frame(self.root)
        self.income_frame = ttk.Frame(self.root)
        self._build_menu_page(self.menu_frame)
        self._build_config_page(self.config_frame)
        self._build_pp30_page(self.pp30_frame)
        self._build_ka_tam_page(self.ka_tam_frame)
        self._build_ka_sob_page(self.ka_sob_frame)
        self._build_pnd30_page(self.pnd30_frame)
        self._build_pnd3_page(self.pnd3_frame)
        self._build_pnd1_page(self.pnd1_frame)
        self._build_pnd2_page(self.pnd2_frame)
        self._build_bt40_page(self.bt40_frame)
        self._build_sso_page(self.sso_frame)
        self._build_wcf_page(self.wcf_frame)
        self._build_payroll_page(self.payroll_frame)
        self._build_income_page(self.income_frame)

    def _build_menu_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=16, pady=(20, 0))
        self._menu_title_icon = load_title_photo(44)
        if self._menu_title_icon is not None:
            ttk.Label(header, image=self._menu_title_icon).pack(side="left", padx=(0, 10))
        ttk.Label(
            header,
            text=f"{UI_TEXT['app_title']} v{__version__}",
            font=("Tahoma", 13, "bold"),
        ).pack(side="left")
        ttk.Button(
            header,
            text=UI_TEXT["menu_config"],
            command=lambda: self._show_page(PAGE_CONFIG),
        ).pack(side="right")

        ttk.Label(page, text=UI_TEXT["menu_title"], font=("Tahoma", 12, "bold")).pack(
            anchor="w", padx=20, pady=(16, 8)
        )

        body = ttk.Frame(page)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        canvas = tk.Canvas(body, highlightthickness=0, borderwidth=0)
        scroll = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        window_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=scroll.set)

        def _sync_scroll(_event=None) -> None:
            canvas.configure(scrollregion=canvas.bbox("all"))
            canvas.itemconfigure(window_id, width=max(canvas.winfo_width(), 1))

        inner.bind("<Configure>", _sync_scroll)
        canvas.bind("<Configure>", _sync_scroll)

        def _wheel(event) -> None:
            if self._current_page != PAGE_MENU:
                return
            steps = int(-event.delta) if event.delta else 0
            if steps:
                canvas.yview_scroll(steps, "units")

        canvas.bind("<MouseWheel>", _wheel)
        inner.bind("<MouseWheel>", _wheel)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        for item in TOPIC_MENU_ITEMS:
            button = ttk.Button(
                inner,
                text=item.title,
                command=lambda selected=item: self._open_topic(selected),
            )
            button.pack(fill="x", pady=(0, 8), ipady=MENU_BUTTON_IPADY)
            button.bind("<MouseWheel>", _wheel)
        self._menu_canvas = canvas

    def _build_config_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["config_title"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(24, 0))
        ttk.Label(form, text=UI_TEXT["express_data_dir"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.express_data_dir, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_express_data_dir).grid(row=0, column=2)
        ttk.Label(form, text=UI_TEXT["express_data_dir_hint"], foreground="#555555").grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(6, 0)
        )
        ttk.Label(form, textvariable=self.express_data_summary, wraplength=500).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(8, 0)
        )
        form.columnconfigure(1, weight=1)
        ttk.Button(page, text=UI_TEXT["save"], command=self._save_config).pack(anchor="w", padx=20, pady=16)

    def _build_pp30_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_pp30"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["pp30_run_mode"]).grid(row=0, column=0, sticky="w")
        mode_row = ttk.Frame(form)
        mode_row.grid(row=0, column=1, columnspan=2, sticky="w")
        ttk.Radiobutton(
            mode_row, text=UI_TEXT["pp30_mode_normal"], variable=self.pp30_run_mode, value=PP30_MODE_NORMAL
        ).pack(side="left")
        ttk.Radiobutton(
            mode_row, text=UI_TEXT["pp30_mode_special"], variable=self.pp30_run_mode, value=PP30_MODE_SPECIAL
        ).pack(side="left", padx=(16, 0))

        ttk.Label(form, text=UI_TEXT["pp30_pdf_folder"]).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(form, textvariable=self.pp30_pdf_folder, width=42).grid(
            row=1, column=1, sticky="ew", padx=(8, 8), pady=(8, 0)
        )
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_pp30_folder).grid(
            row=1, column=2, pady=(8, 0)
        )
        ttk.Label(form, textvariable=self.pp30_pdf_summary, wraplength=500).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["pp30_jv_date"]).grid(row=3, column=0, sticky="w", pady=(8, 0))
        jv_date_entry = ttk.Entry(form, textvariable=self.pp30_jv_date, width=14)
        jv_date_entry.grid(row=3, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        jv_date_entry.bind("<FocusOut>", self._format_pp30_jv_date)
        _bind_date_mask(self.pp30_jv_date, jv_date_entry)
        ttk.Label(form, text=UI_TEXT["pp30_jv_period"]).grid(row=4, column=0, sticky="w", pady=(8, 0))
        jv_period_entry = ttk.Entry(form, textvariable=self.pp30_jv_period, width=14)
        jv_period_entry.grid(row=4, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.pp30_jv_period, jv_period_entry)
        ttk.Label(form, text=UI_TEXT["pp30_pv_period"]).grid(row=5, column=0, sticky="w", pady=(8, 0))
        pv_period_entry = ttk.Entry(form, textvariable=self.pp30_pv_period, width=14)
        pv_period_entry.grid(row=5, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.pp30_pv_period, pv_period_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_pp30).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.pp30_progress = ttk.Progressbar(progress_row, maximum=100)
        self.pp30_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.pp30_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_pp30_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.pp30_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.pp30_log_box.yview)
        self.pp30_log_box.configure(yscrollcommand=scroll.set)
        self.pp30_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.pp30_log_box.insert("end", UI_TEXT["pp30_welcome_log"] + "\n")

    def _build_ka_tam_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_ka_tam"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["ka_tam_excel"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.ka_tam_excel_path, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_file"], command=self._choose_ka_tam_excel).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.ka_tam_excel_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["ka_tam_pv_date"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
        date_entry = ttk.Entry(form, textvariable=self.ka_tam_pv_date, width=14)
        date_entry.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        date_entry.bind("<FocusOut>", self._format_ka_tam_pv_date)
        _bind_date_mask(self.ka_tam_pv_date, date_entry)
        ttk.Label(form, text=UI_TEXT["ka_tam_period"]).grid(row=3, column=0, sticky="w", pady=(8, 0))
        period_entry = ttk.Entry(form, textvariable=self.ka_tam_period, width=14)
        period_entry.grid(row=3, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.ka_tam_period, period_entry)
        ttk.Label(form, text=UI_TEXT["ka_tam_tax_payer"]).grid(row=4, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(form, textvariable=self.ka_tam_tax_payer, width=42).grid(
            row=4, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=(8, 0)
        )
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_ka_tam).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.ka_tam_progress = ttk.Progressbar(progress_row, maximum=100)
        self.ka_tam_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.ka_tam_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_ka_tam_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.ka_tam_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.ka_tam_log_box.yview)
        self.ka_tam_log_box.configure(yscrollcommand=scroll.set)
        self.ka_tam_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.ka_tam_log_box.insert("end", UI_TEXT["ka_tam_welcome_log"] + "\n")

    def _build_ka_sob_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_ka_sob"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["ka_sob_excel"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.ka_sob_excel_path, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_file"], command=self._choose_ka_sob_excel).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.ka_sob_excel_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["ka_sob_voucher_mode"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
        mode_row = ttk.Frame(form)
        mode_row.grid(row=2, column=1, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Checkbutton(mode_row, text=UI_TEXT["ka_sob_mode_jv"], variable=self.ka_sob_include_jv).pack(side="left")
        ttk.Checkbutton(mode_row, text=UI_TEXT["ka_sob_mode_misc"], variable=self.ka_sob_include_misc).pack(
            side="left", padx=(16, 0)
        )
        ttk.Checkbutton(mode_row, text=UI_TEXT["ka_sob_mode_pay"], variable=self.ka_sob_include_pay).pack(
            side="left", padx=(16, 0)
        )
        ttk.Label(form, text=UI_TEXT["ka_sob_jv_date"]).grid(row=3, column=0, sticky="w", pady=(8, 0))
        jv_date_entry = ttk.Entry(form, textvariable=self.ka_sob_jv_date, width=14)
        jv_date_entry.grid(row=3, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        jv_date_entry.bind("<FocusOut>", self._format_ka_sob_jv_date)
        _bind_date_mask(self.ka_sob_jv_date, jv_date_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_ka_sob).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.ka_sob_progress = ttk.Progressbar(progress_row, maximum=100)
        self.ka_sob_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.ka_sob_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_ka_sob_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.ka_sob_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.ka_sob_log_box.yview)
        self.ka_sob_log_box.configure(yscrollcommand=scroll.set)
        self.ka_sob_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.ka_sob_log_box.insert("end", UI_TEXT["ka_sob_welcome_log"] + "\n")

    def _build_pnd30_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_pnd30"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["pp30_pdf_folder"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.pnd30_pdf_folder, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_pnd30_folder).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.pnd30_pdf_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["pnd30_period"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
        period_entry = ttk.Entry(form, textvariable=self.pnd30_period, width=14)
        period_entry.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.pnd30_period, period_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_pnd30).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.pnd30_progress = ttk.Progressbar(progress_row, maximum=100)
        self.pnd30_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.pnd30_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_pnd30_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.pnd30_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.pnd30_log_box.yview)
        self.pnd30_log_box.configure(yscrollcommand=scroll.set)
        self.pnd30_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.pnd30_log_box.insert("end", UI_TEXT["pnd30_welcome_log"] + "\n")

    def _build_pnd3_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_pnd3"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["pp30_pdf_folder"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.pnd3_pdf_folder, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_pnd3_folder).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.pnd3_pdf_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["pnd3_period"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
        period_entry = ttk.Entry(form, textvariable=self.pnd3_period, width=14)
        period_entry.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.pnd3_period, period_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_pnd3).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.pnd3_progress = ttk.Progressbar(progress_row, maximum=100)
        self.pnd3_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.pnd3_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_pnd3_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.pnd3_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.pnd3_log_box.yview)
        self.pnd3_log_box.configure(yscrollcommand=scroll.set)
        self.pnd3_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.pnd3_log_box.insert("end", UI_TEXT["pnd3_welcome_log"] + "\n")


    def _build_pnd1_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_pnd1"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["pp30_pdf_folder"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.pnd1_pdf_folder, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_pnd1_folder).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.pnd1_pdf_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["pnd1_period"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
        period_entry = ttk.Entry(form, textvariable=self.pnd1_period, width=14)
        period_entry.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.pnd1_period, period_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_pnd1).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.pnd1_progress = ttk.Progressbar(progress_row, maximum=100)
        self.pnd1_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.pnd1_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_pnd1_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.pnd1_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.pnd1_log_box.yview)
        self.pnd1_log_box.configure(yscrollcommand=scroll.set)
        self.pnd1_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.pnd1_log_box.insert("end", UI_TEXT["pnd1_welcome_log"] + "\n")


    def _build_pnd2_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_pnd2"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["pp30_pdf_folder"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.pnd2_pdf_folder, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_pnd2_folder).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.pnd2_pdf_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["pnd2_period"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
        period_entry = ttk.Entry(form, textvariable=self.pnd2_period, width=14)
        period_entry.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.pnd2_period, period_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_pnd2).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.pnd2_progress = ttk.Progressbar(progress_row, maximum=100)
        self.pnd2_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.pnd2_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_pnd2_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.pnd2_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.pnd2_log_box.yview)
        self.pnd2_log_box.configure(yscrollcommand=scroll.set)
        self.pnd2_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.pnd2_log_box.insert("end", UI_TEXT["pnd2_welcome_log"] + "\n")

    def _build_bt40_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_bt40"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["pp30_pdf_folder"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.bt40_pdf_folder, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_bt40_folder).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.bt40_pdf_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["bt40_voucher_mode"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
        mode_row = ttk.Frame(form)
        mode_row.grid(row=2, column=1, columnspan=2, sticky="w", pady=(8, 0))
        ttk.Radiobutton(
            mode_row, text=UI_TEXT["bt40_mode_pv"], variable=self.bt40_voucher_mode, value=BT40_MODE_PV
        ).pack(side="left")
        ttk.Radiobutton(
            mode_row, text=UI_TEXT["bt40_mode_rv"], variable=self.bt40_voucher_mode, value=BT40_MODE_RV
        ).pack(side="left", padx=(16, 0))
        ttk.Radiobutton(
            mode_row, text=UI_TEXT["bt40_mode_all"], variable=self.bt40_voucher_mode, value=BT40_MODE_ALL
        ).pack(side="left", padx=(16, 0))
        ttk.Label(form, text=UI_TEXT["bt40_rv_date"]).grid(row=3, column=0, sticky="w", pady=(8, 0))
        date_entry = ttk.Entry(form, textvariable=self.bt40_rv_date, width=14)
        date_entry.grid(row=3, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        date_entry.bind("<FocusOut>", self._format_bt40_rv_date)
        _bind_date_mask(self.bt40_rv_date, date_entry)
        ttk.Label(form, text=UI_TEXT["bt40_period"]).grid(row=4, column=0, sticky="w", pady=(8, 0))
        period_entry = ttk.Entry(form, textvariable=self.bt40_period, width=14)
        period_entry.grid(row=4, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.bt40_period, period_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_bt40).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.bt40_progress = ttk.Progressbar(progress_row, maximum=100)
        self.bt40_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.bt40_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_bt40_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.bt40_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.bt40_log_box.yview)
        self.bt40_log_box.configure(yscrollcommand=scroll.set)
        self.bt40_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.bt40_log_box.insert("end", UI_TEXT["bt40_welcome_log"] + "\n")

    def _build_sso_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_sso"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["pp30_pdf_folder"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.sso_pdf_folder, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_sso_folder).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.sso_pdf_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["sso_period"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
        period_entry = ttk.Entry(form, textvariable=self.sso_period, width=14)
        period_entry.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.sso_period, period_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_sso).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.sso_progress = ttk.Progressbar(progress_row, maximum=100)
        self.sso_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.sso_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_sso_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.sso_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.sso_log_box.yview)
        self.sso_log_box.configure(yscrollcommand=scroll.set)
        self.sso_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.sso_log_box.insert("end", UI_TEXT["sso_welcome_log"] + "\n")

    def _build_wcf_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_wcf"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["wcf_excel"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.wcf_excel_path, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_file"], command=self._choose_wcf_excel).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.wcf_excel_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_wcf).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.wcf_progress = ttk.Progressbar(progress_row, maximum=100)
        self.wcf_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.wcf_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_wcf_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.wcf_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.wcf_log_box.yview)
        self.wcf_log_box.configure(yscrollcommand=scroll.set)
        self.wcf_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.wcf_log_box.insert("end", UI_TEXT["wcf_welcome_log"] + "\n")

    def _build_payroll_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_payroll"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["payroll_excel"]).grid(row=0, column=0, sticky="w")
        ttk.Entry(form, textvariable=self.payroll_excel_path, width=42).grid(row=0, column=1, sticky="ew", padx=(8, 8))
        ttk.Button(form, text=UI_TEXT["choose_file"], command=self._choose_payroll_excel).grid(row=0, column=2)
        ttk.Label(form, textvariable=self.payroll_excel_summary, wraplength=500).grid(
            row=1, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["payroll_pv_date"]).grid(row=2, column=0, sticky="w", pady=(8, 0))
        date_entry = ttk.Entry(form, textvariable=self.payroll_pv_date, width=14)
        date_entry.grid(row=2, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        date_entry.bind("<FocusOut>", self._format_payroll_pv_date)
        _bind_date_mask(self.payroll_pv_date, date_entry)
        ttk.Label(form, text=UI_TEXT["payroll_period"]).grid(row=3, column=0, sticky="w", pady=(8, 0))
        period_entry = ttk.Entry(form, textvariable=self.payroll_period, width=14)
        period_entry.grid(row=3, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        _bind_period_mask(self.payroll_period, period_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_payroll).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.payroll_progress = ttk.Progressbar(progress_row, maximum=100)
        self.payroll_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.payroll_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_payroll_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.payroll_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.payroll_log_box.yview)
        self.payroll_log_box.configure(yscrollcommand=scroll.set)
        self.payroll_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.payroll_log_box.insert("end", UI_TEXT["payroll_welcome_log"] + "\n")

    def _build_income_page(self, page: ttk.Frame) -> None:
        header = ttk.Frame(page)
        header.pack(fill="x", padx=12, pady=(10, 0))
        ttk.Button(header, text=f"← {UI_TEXT['back_to_menu']}", command=lambda: self._show_page(PAGE_MENU)).pack(
            side="left"
        )
        ttk.Label(header, text=UI_TEXT["menu_income"], font=("Tahoma", 12, "bold")).pack(side="left", padx=12)

        form = ttk.Frame(page)
        form.pack(fill="x", padx=20, pady=(16, 0))
        ttk.Label(form, text=UI_TEXT["income_lock"]).grid(row=0, column=0, sticky="w")
        lock_row = ttk.Frame(form)
        lock_row.grid(row=0, column=1, columnspan=2, sticky="w", padx=(8, 0))
        ttk.Radiobutton(
            lock_row,
            text=UI_TEXT["income_lock_none"],
            variable=self.income_lock,
            value=INCOME_LOCK_NONE,
        ).pack(side="left")
        ttk.Radiobutton(
            lock_row,
            text=UI_TEXT["income_lock_password"],
            variable=self.income_lock,
            value=INCOME_LOCK_PASSWORD,
        ).pack(side="left", padx=(16, 0))
        ttk.Label(form, text=UI_TEXT["pp30_pdf_folder"]).grid(row=1, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(form, textvariable=self.income_pdf_folder, width=42).grid(
            row=1, column=1, sticky="ew", padx=(8, 8), pady=(8, 0)
        )
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_income_folder).grid(
            row=1, column=2, pady=(8, 0)
        )
        ttk.Label(form, textvariable=self.income_pdf_summary, wraplength=500).grid(
            row=2, column=0, columnspan=3, sticky="w", pady=(4, 0)
        )
        ttk.Label(form, text=UI_TEXT["income_report_folder"]).grid(row=3, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(form, textvariable=self.income_report_folder, width=42).grid(
            row=3, column=1, sticky="ew", padx=(8, 8), pady=(8, 0)
        )
        ttk.Button(form, text=UI_TEXT["choose_folder"], command=self._choose_income_report_folder).grid(
            row=3, column=2, pady=(8, 0)
        )
        ttk.Label(form, text=UI_TEXT["income_start_date"]).grid(row=4, column=0, sticky="w", pady=(8, 0))
        start_entry = ttk.Entry(form, textvariable=self.income_start_date, width=14)
        start_entry.grid(row=4, column=1, sticky="w", padx=(8, 0), pady=(8, 0))
        start_entry.bind("<FocusOut>", self._format_income_date)
        _bind_date_mask(self.income_start_date, start_entry)
        form.columnconfigure(1, weight=1)

        ttk.Button(page, text=f"▶ {UI_TEXT['start']}", command=self._start_income).pack(anchor="w", padx=20, pady=12)

        status = ttk.LabelFrame(page, text=UI_TEXT["status_frame"])
        status.pack(fill="both", expand=True, padx=12, pady=(0, 12))
        progress_row = ttk.Frame(status)
        progress_row.pack(fill="x", padx=8, pady=(8, 4))
        self.income_progress = ttk.Progressbar(progress_row, maximum=100)
        self.income_progress.pack(side="left", fill="x", expand=True)
        ttk.Label(progress_row, textvariable=self.income_progress_text, width=16).pack(side="left", padx=(8, 0))
        ttk.Button(status, text=UI_TEXT["copy_log"], command=self._copy_income_log).pack(anchor="e", padx=8)
        log_row = ttk.Frame(status)
        log_row.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        log_row.rowconfigure(0, weight=1)
        log_row.columnconfigure(0, weight=1)
        self.income_log_box = tk.Text(log_row, height=10, wrap="word")
        scroll = ttk.Scrollbar(log_row, orient="vertical", command=self.income_log_box.yview)
        self.income_log_box.configure(yscrollcommand=scroll.set)
        self.income_log_box.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")
        self.income_log_box.insert("end", UI_TEXT["income_welcome_log"] + "\n")

    def _open_topic(self, item: TopicMenuItem) -> None:
        if item.page_route == PAGE_PP30:
            self._show_page(PAGE_PP30)
            return
        if item.page_route == PAGE_KA_TAM:
            self._show_page(PAGE_KA_TAM)
            return
        if item.page_route == PAGE_KA_SOB:
            self._show_page(PAGE_KA_SOB)
            return
        if item.page_route == PAGE_PND30:
            self._show_page(PAGE_PND30)
            return
        if item.page_route == PAGE_PND3:
            self._show_page(PAGE_PND3)
            return
        if item.page_route == PAGE_PND1:
            self._show_page(PAGE_PND1)
            return
        if item.page_route == PAGE_PND2:
            self._show_page(PAGE_PND2)
            return
        if item.page_route == PAGE_BT40:
            self._show_page(PAGE_BT40)
            return
        if item.page_route == PAGE_SSO:
            self._show_page(PAGE_SSO)
            return
        if item.page_route == PAGE_WCF:
            self._show_page(PAGE_WCF)
            return
        if item.page_route == PAGE_PAYROLL:
            self._show_page(PAGE_PAYROLL)
            return
        if item.page_route == PAGE_INCOME:
            self._show_page(PAGE_INCOME)
            return
        messagebox.showinfo(UI_TEXT["app_title"], UI_TEXT["menu_unavailable"])

    def _choose_express_data_dir(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["express_data_dir"])
        if not selected:
            return
        self.express_data_dir.set(selected)
        self._save_config()

    def _choose_pp30_folder(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["pp30_pdf_folder"])
        if not selected:
            return
        self.pp30_pdf_folder.set(selected)
        self._load_pp30_folder()

    def _load_pp30_folder(self) -> None:
        folder = Path(self.pp30_pdf_folder.get().strip()).expanduser()
        self.pp30_pdf_files = Pp30FolderService.list_pdfs(folder)
        if self.pp30_pdf_files:
            self.pp30_pdf_summary.set(UI_TEXT["pp30_pdf_total"].format(count=len(self.pp30_pdf_files)))
        else:
            self.pp30_pdf_summary.set(UI_TEXT["pp30_pdf_summary_empty"])

    def _pp30_form_config(self) -> Pp30FormConfig:
        return Pp30FormConfig(
            pdf_folder=Path(self.pp30_pdf_folder.get().strip()).expanduser(),
            jv_period=MonthYearPeriod.parse(self.pp30_jv_period.get()),
            pv_period=MonthYearPeriod.parse(self.pp30_pv_period.get()),
            jv_date=format_express_pv_date(self.pp30_jv_date.get()),
            pdf_files=list(self.pp30_pdf_files),
            run_mode=Pp30RunMode.parse(self.pp30_run_mode.get()),
        )

    def _format_pp30_jv_date(self, _event=None) -> None:
        _apply_date_var(self.pp30_jv_date)

    def _choose_ka_tam_excel(self) -> None:
        selected = filedialog.askopenfilename(
            title=UI_TEXT["ka_tam_excel"],
            filetypes=[("Excel", "*.xlsx *.xls"), ("All", "*.*")],
        )
        if not selected:
            return
        self.ka_tam_excel_path.set(selected)
        self._load_ka_tam_excel()

    def _load_ka_tam_excel(self) -> None:
        path = Path(self.ka_tam_excel_path.get().strip()).expanduser()
        if not path.exists():
            self.ka_tam_rows_count = 0
            self.ka_tam_excel_summary.set(UI_TEXT["ka_tam_excel_empty"])
            return
        try:
            rows = KaTamExcelService.load_rows(path)
        except Exception as exc:
            self.ka_tam_rows_count = 0
            self.ka_tam_excel_summary.set(str(exc))
            return
        self.ka_tam_rows_count = len(rows)
        self.ka_tam_excel_summary.set(UI_TEXT["ka_tam_excel_total"].format(count=len(rows)))

    def _ka_tam_form_config(self) -> KaTamFormConfig:
        return KaTamFormConfig(
            excel_path=Path(self.ka_tam_excel_path.get().strip()).expanduser(),
            pv_date=format_express_pv_date(self.ka_tam_pv_date.get()),
            period=MonthYearPeriod.parse(self.ka_tam_period.get()),
            tax_payer_id=self.ka_tam_tax_payer.get().strip(),
        )

    def _format_ka_tam_pv_date(self, _event=None) -> None:
        _apply_date_var(self.ka_tam_pv_date)

    def _start_ka_tam(self) -> None:
        if self._ka_tam_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_ka_tam_excel()
        errors = self.app_config.validate()
        errors.extend(self._ka_tam_form_config().validate())
        if self.ka_tam_rows_count == 0 and not errors:
            errors.append(UI_TEXT["ka_tam_excel_none"])
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = self.ka_tam_rows_count
        self._set_ka_tam_progress(0, total)
        self._append_ka_tam_log(UI_TEXT["ka_tam_excel_total"].format(count=total))
        form_config = self._ka_tam_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._ka_tam_running = True
        threading.Thread(
            target=self._run_ka_tam,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_ka_tam(self, form_config: KaTamFormConfig, express_data_dir: Path) -> None:
        try:
            KaTamMatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_ka_tam_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_ka_tam_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._ka_tam_finished)

    def _ka_tam_finished(self) -> None:
        self._ka_tam_running = False

    def _set_ka_tam_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.ka_tam_progress["value"] = percent
        self.ka_tam_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_ka_tam_log(self, message: str) -> None:
        self.ka_tam_log_box.insert("end", message + "\n")
        self.ka_tam_log_box.see("end")

    def _choose_ka_sob_excel(self) -> None:
        selected = filedialog.askopenfilename(
            title=UI_TEXT["ka_sob_excel"],
            filetypes=[("Excel", "*.xlsx *.xls"), ("All", "*.*")],
        )
        if not selected:
            return
        self.ka_sob_excel_path.set(selected)
        self._load_ka_sob_excel()

    def _load_ka_sob_excel(self) -> None:
        path = Path(self.ka_sob_excel_path.get().strip()).expanduser()
        if not path.exists():
            self.ka_sob_rows_count = 0
            self.ka_sob_excel_summary.set(UI_TEXT["ka_sob_excel_empty"])
            return
        try:
            rows = KaSobExcelService.load_rows(path)
        except Exception as exc:
            self.ka_sob_rows_count = 0
            self.ka_sob_excel_summary.set(str(exc))
            return
        self.ka_sob_rows_count = len(rows)
        self.ka_sob_excel_summary.set(UI_TEXT["ka_sob_excel_total"].format(count=len(rows)))

    def _ka_sob_form_config(self) -> KaSobFormConfig:
        return KaSobFormConfig(
            excel_path=Path(self.ka_sob_excel_path.get().strip()).expanduser(),
            jv_date=format_express_pv_date(self.ka_sob_jv_date.get()),
            mode=KaSobVoucherMode(
                include_jv=self.ka_sob_include_jv.get(),
                include_misc=self.ka_sob_include_misc.get(),
                include_pay=self.ka_sob_include_pay.get(),
            ),
        )

    def _format_ka_sob_jv_date(self, _event=None) -> None:
        _apply_date_var(self.ka_sob_jv_date)

    def _start_ka_sob(self) -> None:
        if self._ka_sob_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_ka_sob_excel()
        errors = self.app_config.validate()
        errors.extend(self._ka_sob_form_config().validate())
        if self.ka_sob_rows_count == 0 and not errors:
            errors.append(UI_TEXT["ka_sob_excel_none"])
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = self.ka_sob_rows_count
        self._set_ka_sob_progress(0, total)
        self._append_ka_sob_log(UI_TEXT["ka_sob_excel_total"].format(count=total))
        form_config = self._ka_sob_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._ka_sob_running = True
        threading.Thread(
            target=self._run_ka_sob,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_ka_sob(self, form_config: KaSobFormConfig, express_data_dir: Path) -> None:
        try:
            KaSobMatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_ka_sob_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_ka_sob_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._ka_sob_finished)

    def _ka_sob_finished(self) -> None:
        self._ka_sob_running = False

    def _set_ka_sob_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.ka_sob_progress["value"] = percent
        self.ka_sob_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_ka_sob_log(self, message: str) -> None:
        self.ka_sob_log_box.insert("end", message + "\n")
        self.ka_sob_log_box.see("end")

    def _copy_ka_sob_log(self) -> None:
        text = self.ka_sob_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _copy_ka_tam_log(self) -> None:
        text = self.ka_tam_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _choose_pnd30_folder(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["pp30_pdf_folder"])
        if not selected:
            return
        self.pnd30_pdf_folder.set(selected)
        self._load_pnd30_folder()

    def _load_pnd30_folder(self) -> None:
        folder = Path(self.pnd30_pdf_folder.get().strip()).expanduser()
        self.pnd30_pdf_files = Pp30FolderService.list_pdfs(folder)
        if self.pnd30_pdf_files:
            self.pnd30_pdf_summary.set(UI_TEXT["pp30_pdf_total"].format(count=len(self.pnd30_pdf_files)))
        else:
            self.pnd30_pdf_summary.set(UI_TEXT["pp30_pdf_summary_empty"])

    def _pnd30_form_config(self) -> Pnd30FormConfig:
        return Pnd30FormConfig(
            pdf_folder=Path(self.pnd30_pdf_folder.get().strip()).expanduser(),
            period=MonthYearPeriod.parse(self.pnd30_period.get()),
            pdf_files=list(self.pnd30_pdf_files),
        )

    def _start_pnd30(self) -> None:
        if self._pnd30_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_pnd30_folder()
        errors = self.app_config.validate()
        errors.extend(self._pnd30_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = len(self.pnd30_pdf_files)
        self._set_pnd30_progress(0, total)
        self._append_pnd30_log(UI_TEXT["pp30_pdf_total"].format(count=total))
        form_config = self._pnd30_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._pnd30_running = True
        threading.Thread(
            target=self._run_pnd30,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_pnd30(self, form_config: Pnd30FormConfig, express_data_dir: Path) -> None:
        try:
            Pnd30MatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_pnd30_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_pnd30_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._pnd30_finished)

    def _pnd30_finished(self) -> None:
        self._pnd30_running = False

    def _set_pnd30_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.pnd30_progress["value"] = percent
        self.pnd30_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_pnd30_log(self, message: str) -> None:
        self.pnd30_log_box.insert("end", message + "\n")
        self.pnd30_log_box.see("end")

    def _copy_pnd30_log(self) -> None:
        text = self.pnd30_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _choose_pnd3_folder(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["pp30_pdf_folder"])
        if not selected:
            return
        self.pnd3_pdf_folder.set(selected)
        self._load_pnd3_folder()

    def _load_pnd3_folder(self) -> None:
        folder = Path(self.pnd3_pdf_folder.get().strip()).expanduser()
        self.pnd3_pdf_files = Pp30FolderService.list_pdfs(folder)
        if self.pnd3_pdf_files:
            self.pnd3_pdf_summary.set(UI_TEXT["pp30_pdf_total"].format(count=len(self.pnd3_pdf_files)))
        else:
            self.pnd3_pdf_summary.set(UI_TEXT["pp30_pdf_summary_empty"])

    def _pnd3_form_config(self) -> Pnd3FormConfig:
        return Pnd3FormConfig(
            pdf_folder=Path(self.pnd3_pdf_folder.get().strip()).expanduser(),
            period=MonthYearPeriod.parse(self.pnd3_period.get()),
            pdf_files=list(self.pnd3_pdf_files),
        )

    def _start_pnd3(self) -> None:
        if self._pnd3_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_pnd3_folder()
        errors = self.app_config.validate()
        errors.extend(self._pnd3_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = len(self.pnd3_pdf_files)
        self._set_pnd3_progress(0, total)
        self._append_pnd3_log(UI_TEXT["pp30_pdf_total"].format(count=total))
        form_config = self._pnd3_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._pnd3_running = True
        threading.Thread(
            target=self._run_pnd3,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_pnd3(self, form_config: Pnd3FormConfig, express_data_dir: Path) -> None:
        try:
            Pnd3MatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_pnd3_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_pnd3_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._pnd3_finished)

    def _pnd3_finished(self) -> None:
        self._pnd3_running = False

    def _set_pnd3_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.pnd3_progress["value"] = percent
        self.pnd3_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_pnd3_log(self, message: str) -> None:
        self.pnd3_log_box.insert("end", message + "\n")
        self.pnd3_log_box.see("end")

    def _copy_pnd3_log(self) -> None:
        text = self.pnd3_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)


    def _choose_pnd1_folder(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["pp30_pdf_folder"])
        if not selected:
            return
        self.pnd1_pdf_folder.set(selected)
        self._load_pnd1_folder()

    def _load_pnd1_folder(self) -> None:
        folder = Path(self.pnd1_pdf_folder.get().strip()).expanduser()
        self.pnd1_pdf_files = Pp30FolderService.list_pdfs(folder)
        if self.pnd1_pdf_files:
            self.pnd1_pdf_summary.set(UI_TEXT["pp30_pdf_total"].format(count=len(self.pnd1_pdf_files)))
        else:
            self.pnd1_pdf_summary.set(UI_TEXT["pp30_pdf_summary_empty"])

    def _pnd1_form_config(self) -> Pnd1FormConfig:
        return Pnd1FormConfig(
            pdf_folder=Path(self.pnd1_pdf_folder.get().strip()).expanduser(),
            period=MonthYearPeriod.parse(self.pnd1_period.get()),
            pdf_files=list(self.pnd1_pdf_files),
        )

    def _start_pnd1(self) -> None:
        if self._pnd1_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_pnd1_folder()
        errors = self.app_config.validate()
        errors.extend(self._pnd1_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = len(self.pnd1_pdf_files)
        self._set_pnd1_progress(0, total)
        self._append_pnd1_log(UI_TEXT["pp30_pdf_total"].format(count=total))
        form_config = self._pnd1_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._pnd1_running = True
        threading.Thread(
            target=self._run_pnd1,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_pnd1(self, form_config: Pnd1FormConfig, express_data_dir: Path) -> None:
        try:
            Pnd1MatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_pnd1_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_pnd1_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._pnd1_finished)

    def _pnd1_finished(self) -> None:
        self._pnd1_running = False

    def _set_pnd1_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.pnd1_progress["value"] = percent
        self.pnd1_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_pnd1_log(self, message: str) -> None:
        self.pnd1_log_box.insert("end", message + "\n")
        self.pnd1_log_box.see("end")

    def _copy_pnd1_log(self) -> None:
        text = self.pnd1_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _choose_bt40_folder(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["pp30_pdf_folder"])
        if not selected:
            return
        self.bt40_pdf_folder.set(selected)
        self._load_bt40_folder()

    def _load_bt40_folder(self) -> None:
        folder = Path(self.bt40_pdf_folder.get().strip()).expanduser()
        self.bt40_pdf_files = Pp30FolderService.list_pdfs(folder)
        if self.bt40_pdf_files:
            self.bt40_pdf_summary.set(UI_TEXT["pp30_pdf_total"].format(count=len(self.bt40_pdf_files)))
        else:
            self.bt40_pdf_summary.set(UI_TEXT["pp30_pdf_summary_empty"])

    def _bt40_form_config(self) -> Bt40FormConfig:
        return Bt40FormConfig(
            pdf_folder=Path(self.bt40_pdf_folder.get().strip()).expanduser(),
            rv_date=format_express_pv_date(self.bt40_rv_date.get()),
            period=MonthYearPeriod.parse(self.bt40_period.get()),
            pdf_files=list(self.bt40_pdf_files),
            voucher_mode=Bt40VoucherMode.parse(self.bt40_voucher_mode.get()),
        )

    def _format_bt40_rv_date(self, _event=None) -> None:
        _apply_date_var(self.bt40_rv_date)

    def _start_bt40(self) -> None:
        if self._bt40_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_bt40_folder()
        errors = self.app_config.validate()
        errors.extend(self._bt40_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = len(self.bt40_pdf_files)
        self._set_bt40_progress(0, total)
        self._append_bt40_log(UI_TEXT["pp30_pdf_total"].format(count=total))
        form_config = self._bt40_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._bt40_running = True
        threading.Thread(
            target=self._run_bt40,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_bt40(self, form_config: Bt40FormConfig, express_data_dir: Path) -> None:
        try:
            Bt40MatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_bt40_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_bt40_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._bt40_finished)

    def _bt40_finished(self) -> None:
        self._bt40_running = False

    def _set_bt40_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.bt40_progress["value"] = percent
        self.bt40_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_bt40_log(self, message: str) -> None:
        self.bt40_log_box.insert("end", message + "\n")
        self.bt40_log_box.see("end")

    def _copy_bt40_log(self) -> None:
        text = self.bt40_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _choose_sso_folder(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["pp30_pdf_folder"])
        if not selected:
            return
        self.sso_pdf_folder.set(selected)
        self._load_sso_folder()

    def _load_sso_folder(self) -> None:
        folder = Path(self.sso_pdf_folder.get().strip()).expanduser()
        self.sso_pdf_files = Pp30FolderService.list_pdfs(folder)
        if self.sso_pdf_files:
            self.sso_pdf_summary.set(UI_TEXT["pp30_pdf_total"].format(count=len(self.sso_pdf_files)))
        else:
            self.sso_pdf_summary.set(UI_TEXT["pp30_pdf_summary_empty"])

    def _sso_form_config(self) -> SsoFormConfig:
        return SsoFormConfig(
            pdf_folder=Path(self.sso_pdf_folder.get().strip()).expanduser(),
            period=MonthYearPeriod.parse(self.sso_period.get()),
            pdf_files=list(self.sso_pdf_files),
        )

    def _start_sso(self) -> None:
        if self._sso_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_sso_folder()
        errors = self.app_config.validate()
        errors.extend(self._sso_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = len(self.sso_pdf_files)
        self._set_sso_progress(0, total)
        self._append_sso_log(UI_TEXT["pp30_pdf_total"].format(count=total))
        form_config = self._sso_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._sso_running = True
        threading.Thread(
            target=self._run_sso,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_sso(self, form_config: SsoFormConfig, express_data_dir: Path) -> None:
        try:
            SsoMatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_sso_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_sso_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._sso_finished)

    def _sso_finished(self) -> None:
        self._sso_running = False

    def _set_sso_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.sso_progress["value"] = percent
        self.sso_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_sso_log(self, message: str) -> None:
        self.sso_log_box.insert("end", message + "\n")
        self.sso_log_box.see("end")

    def _copy_sso_log(self) -> None:
        text = self.sso_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _choose_wcf_excel(self) -> None:
        selected = filedialog.askopenfilename(
            title=UI_TEXT["wcf_excel"],
            filetypes=[("Excel", "*.xlsx *.xls"), ("All", "*.*")],
        )
        if not selected:
            return
        self.wcf_excel_path.set(selected)
        self._load_wcf_excel()

    def _load_wcf_excel(self) -> None:
        path = Path(self.wcf_excel_path.get().strip()).expanduser()
        if not path.exists():
            self.wcf_rows_count = 0
            self.wcf_excel_summary.set(UI_TEXT["wcf_excel_empty"])
            return
        try:
            rows = WcfExcelService.load_rows(path)
        except Exception as exc:
            self.wcf_rows_count = 0
            self.wcf_excel_summary.set(str(exc))
            return
        self.wcf_rows_count = len(rows)
        self.wcf_excel_summary.set(UI_TEXT["wcf_excel_total"].format(count=len(rows)))

    def _wcf_form_config(self) -> WcfFormConfig:
        return WcfFormConfig(
            excel_path=Path(self.wcf_excel_path.get().strip()).expanduser(),
            row_count=self.wcf_rows_count,
        )

    def _start_wcf(self) -> None:
        if self._wcf_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_wcf_excel()
        errors = self.app_config.validate()
        errors.extend(self._wcf_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = self.wcf_rows_count
        self._set_wcf_progress(0, total)
        self._append_wcf_log(UI_TEXT["wcf_excel_total"].format(count=total))
        form_config = self._wcf_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._wcf_running = True
        threading.Thread(
            target=self._run_wcf,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_wcf(self, form_config: WcfFormConfig, express_data_dir: Path) -> None:
        try:
            WcfMatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_wcf_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_wcf_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._wcf_finished)

    def _wcf_finished(self) -> None:
        self._wcf_running = False

    def _set_wcf_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.wcf_progress["value"] = percent
        self.wcf_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_wcf_log(self, message: str) -> None:
        self.wcf_log_box.insert("end", message + "\n")
        self.wcf_log_box.see("end")

    def _copy_wcf_log(self) -> None:
        text = self.wcf_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _choose_payroll_excel(self) -> None:
        selected = filedialog.askopenfilename(
            title=UI_TEXT["payroll_excel"],
            filetypes=[("Excel", "*.xlsx *.xls"), ("All", "*.*")],
        )
        if not selected:
            return
        self.payroll_excel_path.set(selected)
        self._load_payroll_excel()

    def _load_payroll_excel(self) -> None:
        path = Path(self.payroll_excel_path.get().strip()).expanduser()
        if not path.exists():
            self.payroll_rows_count = 0
            self.payroll_excel_summary.set(UI_TEXT["payroll_excel_empty"])
            return
        try:
            self.payroll_rows_count = PayrollExcelService.count_rows(path)
        except Exception as exc:
            self.payroll_rows_count = 0
            self.payroll_excel_summary.set(str(exc))
            return
        if self.payroll_rows_count:
            self.payroll_excel_summary.set(UI_TEXT["payroll_excel_total"].format(count=self.payroll_rows_count))
        else:
            self.payroll_excel_summary.set(UI_TEXT["payroll_excel_empty"])

    def _payroll_form_config(self) -> PayrollFormConfig:
        return PayrollFormConfig(
            excel_path=Path(self.payroll_excel_path.get().strip()).expanduser(),
            pv_date=format_express_pv_date(self.payroll_pv_date.get()),
            period=MonthYearPeriod.parse(self.payroll_period.get()),
            row_count=self.payroll_rows_count,
        )

    def _format_payroll_pv_date(self, _event=None) -> None:
        _apply_date_var(self.payroll_pv_date)

    def _start_payroll(self) -> None:
        if self._payroll_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_payroll_excel()
        errors = self.app_config.validate()
        errors.extend(self._payroll_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = self.payroll_rows_count
        self._set_payroll_progress(0, total)
        self._append_payroll_log(UI_TEXT["payroll_excel_total"].format(count=total))
        form_config = self._payroll_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._payroll_running = True
        threading.Thread(
            target=self._run_payroll,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_payroll(self, form_config: PayrollFormConfig, express_data_dir: Path) -> None:
        try:
            PayrollMatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_payroll_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_payroll_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._payroll_finished)

    def _payroll_finished(self) -> None:
        self._payroll_running = False

    def _set_payroll_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.payroll_progress["value"] = percent
        self.payroll_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_payroll_log(self, message: str) -> None:
        self.payroll_log_box.insert("end", message + "\n")
        self.payroll_log_box.see("end")

    def _copy_payroll_log(self) -> None:
        text = self.payroll_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _choose_pnd2_folder(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["pp30_pdf_folder"])
        if not selected:
            return
        self.pnd2_pdf_folder.set(selected)
        self._load_pnd2_folder()

    def _load_pnd2_folder(self) -> None:
        folder = Path(self.pnd2_pdf_folder.get().strip()).expanduser()
        self.pnd2_pdf_files = Pp30FolderService.list_pdfs(folder)
        if self.pnd2_pdf_files:
            self.pnd2_pdf_summary.set(UI_TEXT["pp30_pdf_total"].format(count=len(self.pnd2_pdf_files)))
        else:
            self.pnd2_pdf_summary.set(UI_TEXT["pp30_pdf_summary_empty"])

    def _pnd2_form_config(self) -> Pnd2FormConfig:
        return Pnd2FormConfig(
            pdf_folder=Path(self.pnd2_pdf_folder.get().strip()).expanduser(),
            period=MonthYearPeriod.parse(self.pnd2_period.get()),
            pdf_files=list(self.pnd2_pdf_files),
        )

    def _start_pnd2(self) -> None:
        if self._pnd2_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_pnd2_folder()
        errors = self.app_config.validate()
        errors.extend(self._pnd2_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = len(self.pnd2_pdf_files)
        self._set_pnd2_progress(0, total)
        self._append_pnd2_log(UI_TEXT["pp30_pdf_total"].format(count=total))
        form_config = self._pnd2_form_config()
        express_data_dir = self.app_config.express_data_dir
        self._pnd2_running = True
        threading.Thread(
            target=self._run_pnd2,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_pnd2(self, form_config: Pnd2FormConfig, express_data_dir: Path) -> None:
        try:
            Pnd2MatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_pnd2_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_pnd2_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._pnd2_finished)

    def _pnd2_finished(self) -> None:
        self._pnd2_running = False

    def _set_pnd2_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.pnd2_progress["value"] = percent
        self.pnd2_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_pnd2_log(self, message: str) -> None:
        self.pnd2_log_box.insert("end", message + "\n")
        self.pnd2_log_box.see("end")

    def _copy_pnd2_log(self) -> None:
        text = self.pnd2_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)



    def _choose_income_folder(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["pp30_pdf_folder"])
        if not selected:
            return
        self.income_pdf_folder.set(selected)
        self._load_income_folder()

    def _choose_income_report_folder(self) -> None:
        selected = filedialog.askdirectory(title=UI_TEXT["income_report_folder"])
        if selected:
            self.income_report_folder.set(selected)

    def _load_income_folder(self) -> None:
        folder = Path(self.income_pdf_folder.get().strip()).expanduser()
        self.income_pdf_files = Pp30FolderService.list_pdfs(folder)
        if self.income_pdf_files:
            self.income_pdf_summary.set(UI_TEXT["pp30_pdf_total"].format(count=len(self.income_pdf_files)))
        else:
            self.income_pdf_summary.set(UI_TEXT["pp30_pdf_summary_empty"])

    def _format_income_date(self, _event=None) -> None:
        _apply_date_var(self.income_start_date)

    def _income_form_config(self) -> IncomeFormConfig:
        return IncomeFormConfig(
            pdf_folder=Path(self.income_pdf_folder.get().strip()).expanduser(),
            start_date=format_express_pv_date(self.income_start_date.get()),
            pdf_files=list(self.income_pdf_files),
            lock=IncomeLockMode.parse(self.income_lock.get()),
            report_folder=Path(self.income_report_folder.get().strip()),
        )

    def _start_income(self) -> None:
        if self._income_running:
            return
        self.app_config = self.app_config_service.load()
        self._load_income_folder()
        self._format_income_date()
        errors = self.app_config.validate()
        errors.extend(self._income_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = len(self.income_pdf_files)
        self._set_income_progress(0, total)
        form_config = self._income_form_config()
        self._append_income_log(UI_TEXT["pp30_pdf_total"].format(count=total))
        express_data_dir = self.app_config.express_data_dir
        self._income_running = True
        threading.Thread(
            target=self._run_income,
            args=(form_config, express_data_dir),
            daemon=True,
        ).start()

    def _run_income(self, form_config: IncomeFormConfig, express_data_dir: Path) -> None:
        try:
            IncomeMatchRunService.run(
                form_config,
                express_data_dir,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_income_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_income_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._income_finished)

    def _income_finished(self) -> None:
        self._income_running = False

    def _set_income_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.income_progress["value"] = percent
        self.income_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_income_log(self, message: str) -> None:
        self.income_log_box.insert("end", message + "\n")
        self.income_log_box.see("end")

    def _copy_income_log(self) -> None:
        text = self.income_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _start_pp30(self) -> None:
        if self._pp30_running:
            return
        self.app_config = self.app_config_service.load()
        errors = self.app_config.validate()
        self._load_pp30_folder()
        errors.extend(self._pp30_form_config().validate())
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        total = len(self.pp30_pdf_files)
        self._set_pp30_progress(0, total)
        self._append_pp30_log(UI_TEXT["pp30_pdf_total"].format(count=total))
        pdf_files = list(self.pp30_pdf_files)
        express_data_dir = self.app_config.express_data_dir
        form_config = self._pp30_form_config()
        self._pp30_running = True
        threading.Thread(
            target=self._run_pp30_match,
            args=(pdf_files, express_data_dir, form_config),
            daemon=True,
        ).start()

    def _run_pp30_match(self, pdf_files: list[Path], express_data_dir: Path, form_config) -> None:
        try:
            Pp30MatchRunService.run(
                pdf_files,
                express_data_dir,
                form_config=form_config,
                on_status=lambda message: self.root.after(0, lambda m=message: self._append_pp30_log(m)),
                on_progress=lambda done, total: self.root.after(
                    0, lambda d=done, t=total: self._set_pp30_progress(d, t)
                ),
            )
        except ValueError as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showwarning(UI_TEXT["app_title"], text))
        except Exception as exc:
            self.root.after(0, lambda text=str(exc): messagebox.showerror(UI_TEXT["app_title"], text))
        finally:
            self.root.after(0, self._pp30_match_finished)

    def _pp30_match_finished(self) -> None:
        self._pp30_running = False

    def _set_pp30_progress(self, done: int, total: int) -> None:
        percent = 0 if total <= 0 else int(round(done * 100 / total))
        self.pp30_progress["value"] = percent
        self.pp30_progress_text.set(UI_TEXT["pp30_progress"].format(done=done, total=total, percent=percent))

    def _append_pp30_log(self, message: str) -> None:
        self.pp30_log_box.insert("end", message + "\n")
        self.pp30_log_box.see("end")

    def _copy_pp30_log(self) -> None:
        text = self.pp30_log_box.get("1.0", "end-1c")
        if not text.strip():
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def _save_config(self) -> None:
        config = AppConfig(express_data_dir=Path(self.express_data_dir.get().strip()).expanduser())
        errors = config.validate()
        if errors:
            messagebox.showwarning(UI_TEXT["app_title"], "\n".join(errors))
            return
        self.app_config_service.save(config)
        self.app_config = config
        count = len(ExpressShopIndexService().write_from_dir(config.express_data_dir))
        self._refresh_config_summary()
        if count:
            messagebox.showinfo(
                UI_TEXT["app_title"],
                UI_TEXT["express_data_dir_saved"].format(count=count),
            )
        else:
            messagebox.showinfo(UI_TEXT["app_title"], UI_TEXT["express_data_dir_none"])

    def _refresh_config_summary(self) -> None:
        path = self.express_data_dir.get().strip()
        if not path:
            self.express_data_summary.set(UI_TEXT["express_data_dir_empty"])
            return
        count = ExpressShopIndexService().count()
        if count:
            self.express_data_summary.set(UI_TEXT["express_data_dir_saved"].format(count=count))
        else:
            self.express_data_summary.set(UI_TEXT["express_data_dir_none"])

    def _show_page(self, page_route: str) -> None:
        self._current_page = page_route
        self.menu_frame.pack_forget()
        self.config_frame.pack_forget()
        self.pp30_frame.pack_forget()
        self.ka_tam_frame.pack_forget()
        self.ka_sob_frame.pack_forget()
        self.pnd30_frame.pack_forget()
        self.pnd3_frame.pack_forget()
        self.pnd1_frame.pack_forget()
        self.pnd2_frame.pack_forget()
        self.bt40_frame.pack_forget()
        self.sso_frame.pack_forget()
        self.wcf_frame.pack_forget()
        self.payroll_frame.pack_forget()
        self.income_frame.pack_forget()
        if page_route == PAGE_CONFIG:
            self.root.geometry(f"{WIN_W}x{CONFIG_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['config_title']} v{__version__}")
            self.express_data_dir.set(str(self.app_config.express_data_dir).strip())
            self._refresh_config_summary()
            self.config_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_PP30:
            self.root.geometry(f"{WIN_W}x{PP30_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_pp30']} v{__version__}")
            self.pp30_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_KA_TAM:
            self.root.geometry(f"{WIN_W}x{KA_TAM_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_ka_tam']} v{__version__}")
            self.ka_tam_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_KA_SOB:
            self.root.geometry(f"{WIN_W}x{KA_SOB_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_ka_sob']} v{__version__}")
            self.ka_sob_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_PND30:
            self.root.geometry(f"{WIN_W}x{PND30_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_pnd30']} v{__version__}")
            self.pnd30_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_PND3:
            self.root.geometry(f"{WIN_W}x{PND3_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_pnd3']} v{__version__}")
            self.pnd3_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_PND1:
            self.root.geometry(f"{WIN_W}x{PND1_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_pnd1']} v{__version__}")
            self.pnd1_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_PND2:
            self.root.geometry(f"{WIN_W}x{PND2_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_pnd2']} v{__version__}")
            self.pnd2_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_BT40:
            self.root.geometry(f"{WIN_W}x{BT40_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_bt40']} v{__version__}")
            self.bt40_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_SSO:
            self.root.geometry(f"{WIN_W}x{SSO_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_sso']} v{__version__}")
            self.sso_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_WCF:
            self.root.geometry(f"{WIN_W}x{WCF_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_wcf']} v{__version__}")
            self.wcf_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_PAYROLL:
            self.root.geometry(f"{WIN_W}x{PAYROLL_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_payroll']} v{__version__}")
            self.payroll_frame.pack(fill="both", expand=True)
            return
        if page_route == PAGE_INCOME:
            self.root.geometry(f"{WIN_W}x{INCOME_WIN_H}")
            self.root.title(f"{UI_TEXT['app_title']} — {UI_TEXT['menu_income']} v{__version__}")
            self.income_frame.pack(fill="both", expand=True)
            return
        self.root.geometry(f"{WIN_W}x{MENU_WIN_H}")
        self.root.title(f"{UI_TEXT['app_title']} v{__version__}")
        self.menu_frame.pack(fill="both", expand=True)

    def run(self) -> None:
        self.root.mainloop()
