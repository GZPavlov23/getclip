import dataclasses
import datetime
import os
import platform
import queue as queue_module
import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, ttk

import customtkinter as ctk
from PIL import Image, ImageTk

from getclip.core.config import APP_NAME, APP_VERSION, DEFAULT_OUTPUT_DIR, resource_path
from getclip.core.models import DownloadJob, MediaFormat, Playlist, Quality, QueueItem, QueueStatus
from getclip.core.errors import friendly_error
from getclip.core.settings import (
    load_settings, save_settings, add_recent_folder, add_history_entry, clear_history, save_preferences, save_queue,
)
from getclip.core.timecode import format_timestamp, parse_timestamp
from getclip.core.url_utils import (
    detect_source_type, is_playlist_url, is_supported_url, SOURCE_HINTS, SUPPORTED_SITES_MESSAGE,
)
from getclip.services.downloader import (
    DownloadCancelledError, describe_progress, fetch_playlist, fetch_preview, open_file, reveal_in_file_manager,
    run_download,
    send_notification,
)
from getclip.services.updater import (
    InstallKind, UpdateCancelled, UpdateError, asset_name, check_can_install, cleanup_after_update, download,
    install, install_kind, is_newer, latest_release, new_work_folder,
)
from getclip.ui.thumbnail import load_cached, load_thumbnail, placeholder, rounded, save_cached

PREVIEW_DEBOUNCE_MS = 700
THUMB_SIZE = (176, 99)  # 16:9, shown at this size; loaded at 2x for sharp HiDPI screens
ROW_THUMB = (80, 45)    # thumbnails in the Queue and History lists

REVEAL_LABEL = {
    "Darwin": "Show in Finder",
    "Windows": "Show in Explorer",
}.get(platform.system(), "Show in Files")

# Colours as (light mode, dark mode) pairs, the form CustomTkinter takes.
WINDOW_BG = ("#F2F2F5", "#18181B")
SIDEBAR_BG = ("#E7E7EC", "#111113")
CARD_BG = ("#FFFFFF", "#222226")
CARD_BORDER = ("#DCDCE2", "#2F2F35")
FIELD_BG = ("#F6F6F9", "#1A1A1E")
NAV_ACTIVE = ("#D6D6DD", "#2A2A30")
NAV_HOVER = ("#DEDEE4", "#1F1F24")
SEGMENT_BG = ("#E4E4EA", "#18181B")
SEGMENT_SELECTED = ("#FFFFFF", "#3F3F46")
TEXT = ("#18181B", "#F4F4F5")
MUTED = ("#60606A", "#A1A1AA")
ACCENT = ("#2563EB", "#3B82F6")
ACCENT_HOVER = ("#1D4ED8", "#2563EB")
SUCCESS = ("#15803D", "#4ADE80")
DANGER = ("#DC2626", "#F87171")

PAGES = ("Download", "Queue", "History", "Settings")

# Preview-card titles that aren't a video's real title, so never used to name a download.
LOADING_TITLE = "Loading preview…"
PLAYLIST_HINT = "YouTube playlist detected — you'll pick which videos to download."
UNSUPPORTED_TITLE = "This site isn't supported"
PREVIEW_FAILED_TITLE = "Couldn't load this video"
PLACEHOLDER_TITLES = {LOADING_TITLE, UNSUPPORTED_TITLE, PREVIEW_FAILED_TITLE}


class GetClipApp:
    def __init__(self, root: ctk.CTk):
        self.root = root
        self.root.title(APP_NAME)
        self.root.geometry("960x780")
        self.root.minsize(880, 740)
        self.root.configure(fg_color=WINDOW_BG)

        self._settings = load_settings()

        self.font_brand = ctk.CTkFont(size=19, weight="bold")
        self.font_title = ctk.CTkFont(size=26, weight="bold")
        self.font_heading = ctk.CTkFont(size=15, weight="bold")
        self.font_body = ctk.CTkFont(size=14)
        self.font_label = ctk.CTkFont(size=13, weight="bold")
        self.font_small = ctk.CTkFont(size=12)

        self.url_var = tk.StringVar()
        self.hint_var = tk.StringVar(value="")
        self._last_downloaded_path = None
        self.preview_title_var = tk.StringVar(value="")
        self.preview_meta_var = tk.StringVar(value="")
        # Format, quality, file name and subtitles start as they were for the last download.
        prefs = self._settings.get("preferences", {})
        self.format_var = tk.StringVar(value=prefs.get("format", MediaFormat.MP4.value))
        self.quality_var = tk.StringVar(value=prefs.get("quality", Quality.BEST.value))
        self.subtitles_var = tk.BooleanVar(value=prefs.get("subtitles", False))
        self.trim_var = tk.BooleanVar(value=False)
        self.start_var = tk.StringVar(value="0:00")
        self.end_var = tk.StringVar(value="")

        initial_folder = self._settings["recent_folders"][0] if self._settings["recent_folders"] else DEFAULT_OUTPUT_DIR
        self.output_dir_var = tk.StringVar(value=initial_folder)
        self.filename_template_var = tk.StringVar(value=prefs.get("filename_template", "{title}"))
        self.status_var = tk.StringVar(value="Ready")
        self.dark_mode_var = tk.BooleanVar(value=ctk.get_appearance_mode() == "Dark")
        self.update_status_var = tk.StringVar(value="")
        self.check_updates_var = tk.BooleanVar(value=prefs.get("check_updates", True))
        self._available_release = None  # a newer release, once a check has found one

        self._debounce_id = None
        self._thumbnail_image = None
        self._preview_duration = None   # seconds, for the link in the box, once its preview loads
        self._autofilled_end = None     # the end time GetClip filled in, so it can be cleared again
        self._cancel_event = None       # set to stop the running download or queue
        self.queue: list[QueueItem] = self._load_saved_queue()
        self._row_images = {}                       # video link -> list-row thumbnail
        self._thumbnails_requested = set()          # links whose thumbnail is being, or was, fetched
        self._thumbnail_jobs = queue_module.Queue()  # (video link, thumbnail link or None), for the workers
        self._thumbnail_workers_started = False
        self._thumbnail_refresh_pending = False
        self._playlist: Playlist | None = None     # the playlist in the link box, once it's listed
        self._picker = None                         # the "Choose videos" window while it's open
        self._busy = False

        self._build_layout()
        self._style_tables()
        self.url_var.trace_add("write", self._on_url_changed)

        cleanup_after_update()
        if self.check_updates_var.get():
            # A few seconds in, so opening the app isn't slowed down by it.
            self.root.after(4000, lambda: self._check_for_updates(quiet=True))

    def _load_saved_queue(self) -> list[QueueItem]:
        items = []
        for data in self._settings.get("queue", []):
            try:
                items.append(QueueItem.from_dict(data))
            except (KeyError, ValueError, TypeError):
                pass  # skip an entry from an older or damaged settings file
        return items

    # ---------- layout ----------

    def _build_layout(self):
        self.root.grid_columnconfigure(1, weight=1)
        self.root.grid_rowconfigure(0, weight=1)

        self._build_sidebar()

        content = ctk.CTkFrame(self.root, fg_color="transparent", corner_radius=0)
        content.grid(row=0, column=1, sticky="nsew")
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(0, weight=1)

        builders = {
            "Download": self._build_download_page,
            "Queue": self._build_queue_page,
            "History": self._build_history_page,
            "Settings": self._build_settings_page,
        }
        self.pages = {}
        for name in PAGES:
            page = ctk.CTkFrame(content, fg_color="transparent", corner_radius=0)
            page.grid(row=0, column=0, sticky="nsew", padx=36, pady=(32, 0))
            page.grid_columnconfigure(0, weight=1)
            builders[name](page)
            self.pages[name] = page

        self._build_status_bar(content)
        self._build_banner(content)
        self._show_page("Download")

    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(self.root, width=210, corner_radius=0, fg_color=SIDEBAR_BG)
        sidebar.grid(row=0, column=0, sticky="nsw")
        sidebar.pack_propagate(False)

        brand = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand.pack(fill="x", padx=20, pady=(28, 28))
        icon = Image.open(resource_path("assets/icon.png"))
        self._brand_icon = ctk.CTkImage(light_image=icon, dark_image=icon, size=(30, 30))
        ctk.CTkLabel(brand, text="", image=self._brand_icon).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(brand, text=APP_NAME, font=self.font_brand, text_color=TEXT).pack(side="left")

        self.nav_buttons = {}
        for name in PAGES:
            button = ctk.CTkButton(
                sidebar, text=name, anchor="w", height=40, corner_radius=8,
                fg_color="transparent", hover_color=NAV_HOVER, text_color=TEXT,
                font=self.font_body, command=lambda n=name: self._show_page(n),
            )
            button.pack(fill="x", padx=12, pady=2)
            self.nav_buttons[name] = button

        ctk.CTkLabel(
            sidebar, text=f"v{APP_VERSION}", font=self.font_small, text_color=MUTED,
        ).pack(side="bottom", anchor="w", padx=24, pady=20)

    def _show_page(self, name: str):
        self.pages[name].tkraise()
        self.banner.lift()  # a message stays on top of whichever page is showing
        for page_name, button in self.nav_buttons.items():
            button.configure(fg_color=NAV_ACTIVE if page_name == name else "transparent")

    # ---------- shared building blocks ----------

    def _page_header(self, parent, title: str, subtitle: str):
        header = ctk.CTkFrame(parent, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 22))
        ctk.CTkLabel(header, text=title, font=self.font_title, text_color=TEXT).pack(anchor="w")
        ctk.CTkLabel(header, text=subtitle, font=self.font_body, text_color=MUTED).pack(anchor="w", pady=(2, 0))

    def _card(self, parent, **grid_options):
        card = ctk.CTkFrame(
            parent, fg_color=CARD_BG, border_color=CARD_BORDER, border_width=1, corner_radius=12,
        )
        card.grid(column=0, sticky="nsew", **grid_options)
        return card

    def _entry(self, parent, variable, **options):
        return ctk.CTkEntry(
            parent, textvariable=variable, height=38, corner_radius=8, border_width=1,
            fg_color=FIELD_BG, border_color=CARD_BORDER, text_color=TEXT, font=self.font_body,
            **options,
        )

    def _secondary_button(self, parent, text, command, text_color=TEXT, **options):
        options = {"height": 38, "font": self.font_body, **options}
        return ctk.CTkButton(
            parent, text=text, command=command, corner_radius=8,
            fg_color="transparent", hover_color=NAV_HOVER, border_width=1, border_color=CARD_BORDER,
            text_color=text_color, **options,
        )

    def _primary_button(self, parent, text, command, **options):
        options = {"height": 38, "font": self.font_label, **options}
        return ctk.CTkButton(
            parent, text=text, command=command, corner_radius=8,
            fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="#FFFFFF", text_color_disabled=MUTED,
            **options,
        )

    def _field_label(self, parent, text, row):
        ctk.CTkLabel(parent, text=text, font=self.font_label, text_color=TEXT).grid(
            row=row, column=0, sticky="nw", padx=(22, 18), pady=(18, 0),
        )

    def _table(self, parent, columns, headings, widths, displaycolumns=None, stretch_column=None, row=2):
        """A ttk.Treeview inside a card, with a matching scrollbar and an empty-state message."""
        card = self._card(parent, row=row, pady=(0, 14))
        parent.grid_rowconfigure(row, weight=1)
        card.grid_columnconfigure(0, weight=1)
        card.grid_rowconfigure(0, weight=1)

        tree = ttk.Treeview(
            card, columns=columns, displaycolumns=displaycolumns or columns,
            show="tree headings", style="GetClip.Treeview",
        )
        # The tree column (#0) holds each row's thumbnail.
        tree.column("#0", width=ROW_THUMB[0] + 18, minwidth=ROW_THUMB[0] + 18, stretch=False)
        tree.heading("#0", text="")
        for column, heading, width in zip(columns, headings, widths):
            if width is None:
                continue
            tree.heading(column, text=heading, anchor="w")
            if column == (stretch_column or columns[0]):
                # The title column takes whatever room is left; the others keep their width.
                tree.column(column, width=width, minwidth=120, anchor="w", stretch=True)
            else:
                tree.column(column, width=width, minwidth=width, anchor="w", stretch=False)
        tree.grid(row=0, column=0, sticky="nsew", padx=(12, 0), pady=10)

        scrollbar = ctk.CTkScrollbar(card, command=tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(0, 6), pady=10)
        tree.configure(yscrollcommand=scrollbar.set)

        empty_label = ctk.CTkLabel(card, text="", font=self.font_body, text_color=MUTED)
        return tree, empty_label

    @staticmethod
    def _show_empty(label, message: str, is_empty: bool):
        if is_empty:
            label.configure(text=message)
            label.place(relx=0.5, rely=0.5, anchor="center")
        else:
            label.place_forget()

    def _style_tables(self):
        """ttk tables don't follow CustomTkinter's light/dark mode on their own, so colour them by hand."""
        i = 1 if ctk.get_appearance_mode() == "Dark" else 0
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.layout("GetClip.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
        style.configure(
            "GetClip.Treeview", background=CARD_BG[i], fieldbackground=CARD_BG[i],
            foreground=TEXT[i], rowheight=ROW_THUMB[1] + 14, borderwidth=0, font=("", 13), indent=0,
        )
        style.map(
            "GetClip.Treeview",
            background=[("selected", NAV_ACTIVE[i])], foreground=[("selected", TEXT[i])],
        )
        style.configure(
            "GetClip.Treeview.Heading", background=CARD_BG[i], foreground=MUTED[i],
            relief="flat", borderwidth=0, font=("", 12, "bold"), padding=(4, 6),
        )
        style.map("GetClip.Treeview.Heading", background=[("active", CARD_BG[i])])

        for tree in (self.queue_tree, self.history_tree):
            tree.tag_configure("downloading", foreground=ACCENT[i])
            tree.tag_configure("done", foreground=SUCCESS[i])
            tree.tag_configure("failed", foreground=DANGER[i])
            tree.tag_configure("cancelled", foreground=MUTED[i])

    # ---------- download page ----------

    def _build_download_page(self, page):
        self._page_header(page, "Download", "Paste a link from YouTube, TikTok, Instagram or Twitch.")

        url_row = ctk.CTkFrame(page, fg_color="transparent")
        url_row.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        url_row.grid_columnconfigure(0, weight=1)
        self.url_entry = ctk.CTkEntry(
            url_row, textvariable=self.url_var, height=48, corner_radius=10, border_width=1,
            fg_color=CARD_BG, border_color=CARD_BORDER, text_color=TEXT,
            font=ctk.CTkFont(size=15),
        )
        self.url_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self._secondary_button(url_row, "Paste", self._paste_url, width=96, height=48).grid(row=0, column=1)

        self._build_preview_card(page)
        self._build_options_card(page)

        actions = ctk.CTkFrame(page, fg_color="transparent")
        actions.grid(row=4, column=0, sticky="ew", pady=(18, 0))
        actions.grid_columnconfigure(0, weight=1)
        self.download_now_btn = self._primary_button(
            actions, "Download", self._download_now, height=48, font=ctk.CTkFont(size=15, weight="bold"),
        )
        self.download_now_btn.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.add_queue_btn = self._secondary_button(
            actions, "Add to queue", self._add_to_queue, width=150, height=48,
        )
        self.add_queue_btn.grid(row=0, column=1)

    def _build_preview_card(self, page):
        self.preview_card = self._card(page, row=2, pady=(0, 14))
        self.preview_card.grid_columnconfigure(1, weight=1)

        self.thumbnail_label = ctk.CTkLabel(
            self.preview_card, text="", width=THUMB_SIZE[0], height=THUMB_SIZE[1],
            fg_color=FIELD_BG, corner_radius=8,
        )
        self.thumbnail_label.grid(row=0, column=0, rowspan=3, padx=14, pady=14, sticky="nw")

        ctk.CTkLabel(
            self.preview_card, textvariable=self.preview_title_var, font=self.font_heading,
            text_color=TEXT, wraplength=440, justify="left", anchor="w",
        ).grid(row=0, column=1, sticky="ew", padx=(0, 16), pady=(16, 0))
        ctk.CTkLabel(
            self.preview_card, textvariable=self.preview_meta_var, font=self.font_body,
            text_color=MUTED, anchor="w",
        ).grid(row=1, column=1, sticky="ew", padx=(0, 16), pady=(2, 0))
        ctk.CTkLabel(
            self.preview_card, textvariable=self.hint_var, font=self.font_small,
            text_color=ACCENT, wraplength=440, justify="left", anchor="w",
        ).grid(row=2, column=1, sticky="new", padx=(0, 16), pady=(8, 14))

        self.preview_card.grid_remove()  # shown once a link is pasted

    def _build_options_card(self, page):
        card = self._card(page, row=3)
        card.grid_columnconfigure(1, weight=1)

        self._field_label(card, "Format", 0)
        format_row = ctk.CTkFrame(card, fg_color="transparent")
        format_row.grid(row=0, column=1, sticky="w", padx=(0, 22), pady=(14, 0))
        self.format_switch = ctk.CTkSegmentedButton(
            format_row, values=["MP4", "MP3"], command=self._on_format_changed,
            height=34, corner_radius=8, font=self.font_label,
            fg_color=SEGMENT_BG, unselected_color=SEGMENT_BG, unselected_hover_color=SEGMENT_BG,
            selected_color=SEGMENT_SELECTED, selected_hover_color=SEGMENT_SELECTED, text_color=TEXT,
        )
        self.format_switch.set(self.format_var.get().upper())
        self.format_switch.pack(side="left")
        ctk.CTkLabel(format_row, text="Quality", font=self.font_label, text_color=TEXT).pack(side="left", padx=(28, 12))
        self.quality_menu = ctk.CTkOptionMenu(
            format_row, variable=self.quality_var, values=[q.value for q in Quality],
            width=130, height=34, corner_radius=8, font=self.font_body,
            fg_color=FIELD_BG, button_color=FIELD_BG, button_hover_color=NAV_HOVER, text_color=TEXT,
        )
        self.quality_menu.pack(side="left")
        if self.format_var.get() == MediaFormat.MP3.value:
            self.quality_menu.configure(state="disabled")

        self._field_label(card, "Extras", 1)
        extras = ctk.CTkFrame(card, fg_color="transparent")
        extras.grid(row=1, column=1, sticky="w", padx=(0, 22), pady=(18, 0))
        ctk.CTkSwitch(
            extras, text="Trim to part of the video", variable=self.trim_var,
            command=self._on_trim_toggled, font=self.font_body, text_color=TEXT, progress_color=ACCENT,
        ).pack(side="left")
        ctk.CTkSwitch(
            extras, text="Subtitles (.srt)", variable=self.subtitles_var,
            font=self.font_body, text_color=TEXT, progress_color=ACCENT,
        ).pack(side="left", padx=(28, 0))

        self.trim_row = ctk.CTkFrame(card, fg_color="transparent")
        self.trim_row.grid(row=2, column=1, sticky="w", padx=(0, 22), pady=(10, 0))
        self._entry(self.trim_row, self.start_var, width=100, justify="center").pack(side="left")
        ctk.CTkLabel(self.trim_row, text="to", font=self.font_body, text_color=MUTED).pack(side="left", padx=10)
        self._entry(self.trim_row, self.end_var, width=100, justify="center").pack(side="left")
        self.trim_hint_label = ctk.CTkLabel(
            self.trim_row, text="Like 1:30 or 1:02:03", font=self.font_small, text_color=MUTED,
        )
        self.trim_hint_label.pack(side="left", padx=(14, 0))
        self.trim_row.grid_remove()

        self._field_label(card, "Save to", 3)
        save_row = ctk.CTkFrame(card, fg_color="transparent")
        save_row.grid(row=3, column=1, sticky="ew", padx=(0, 22), pady=(12, 0))
        save_row.grid_columnconfigure(0, weight=1)
        self.recent_folders_combo = ctk.CTkComboBox(
            save_row, variable=self.output_dir_var, values=self._settings["recent_folders"],
            height=38, corner_radius=8, border_width=1, font=self.font_body,
            fg_color=FIELD_BG, border_color=CARD_BORDER, button_color=CARD_BORDER,
            button_hover_color=NAV_ACTIVE, text_color=TEXT,
        )
        self.recent_folders_combo.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self._secondary_button(save_row, "Browse…", self._choose_output_dir, width=100).grid(row=0, column=1)

        self._field_label(card, "File name", 4)
        name_col = ctk.CTkFrame(card, fg_color="transparent")
        name_col.grid(row=4, column=1, sticky="ew", padx=(0, 22), pady=(12, 18))
        self._entry(name_col, self.filename_template_var).pack(fill="x")
        ctk.CTkLabel(
            name_col, text="You can use {title}, {channel} and {date}", font=self.font_small, text_color=MUTED,
        ).pack(anchor="w", pady=(4, 0))

    # ---------- queue page ----------

    def _build_queue_page(self, page):
        self._page_header(page, "Queue", "Videos added here download one after another. The queue is kept when you quit.")

        toolbar = ctk.CTkFrame(page, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.queue_edit_buttons = []
        for text, command, side in (
            ("Move up", lambda: self._move_queue_item(-1), "left"),
            ("Move down", lambda: self._move_queue_item(1), "left"),
            ("Remove", self._remove_queue_item, "left"),
            ("Clear finished", self._clear_finished, "right"),
            ("Retry failed", self._retry_failed, "right"),
        ):
            button = self._secondary_button(toolbar, text, command, width=0, height=34)
            button.pack(side=side, padx=(0, 8) if side == "left" else (8, 0))
            self.queue_edit_buttons.append(button)

        self.queue_tree, self.queue_empty_label = self._table(
            page, ("label", "format", "status"), ("Video", "Format", "Status"), (240, 80, 120),
        )
        self.queue_tree.configure(selectmode="browse")
        self.queue_tree.bind("<<TreeviewSelect>>", self._on_queue_selection)
        self.start_queue_btn = self._primary_button(page, "Start queue", self._start_queue, height=44)
        self.start_queue_btn.grid(row=3, column=0, sticky="ew")
        self._refresh_queue_view()

    # ---------- list thumbnails ----------

    def _row_image(self, video_url: str, thumbnail_url: str | None = None):
        """The thumbnail for a list row: from the cache if it's there, otherwise a placeholder
        while it's fetched in the background."""
        if not video_url:
            return self._placeholder_photo()
        if video_url not in self._row_images:
            cached = load_cached(video_url)
            if cached is None:
                self._fetch_row_thumbnail(video_url, thumbnail_url)
                return self._placeholder_photo()
            self._row_images[video_url] = ImageTk.PhotoImage(rounded(cached, ROW_THUMB, 6))
        return self._row_images[video_url]

    def _placeholder_photo(self):
        if "" not in self._row_images:
            self._row_images[""] = ImageTk.PhotoImage(placeholder(ROW_THUMB, 6))
        return self._row_images[""]

    def _fetch_row_thumbnail(self, video_url: str, thumbnail_url: str | None = None):
        if video_url in self._thumbnails_requested or not is_supported_url(video_url):
            return
        self._thumbnails_requested.add(video_url)
        self._thumbnail_jobs.put((video_url, thumbnail_url))
        if not self._thumbnail_workers_started:
            self._thumbnail_workers_started = True
            for _ in range(3):  # three at a time is quick without hammering the site
                threading.Thread(target=self._thumbnail_worker, daemon=True).start()

    def _thumbnail_worker(self):
        while True:
            video_url, thumbnail_url = self._thumbnail_jobs.get()
            try:
                # A playlist already gave us the picture's link; a lone video needs a lookup first.
                source = thumbnail_url or fetch_preview(video_url).thumbnail_url
                if source:
                    save_cached(video_url, load_thumbnail(source, (ROW_THUMB[0] * 4, ROW_THUMB[1] * 4)))
                    self.root.after(0, self._schedule_row_image_refresh)
            except Exception:
                pass  # the placeholder stays; nothing else depends on the thumbnail

    def _schedule_row_image_refresh(self):
        """Thumbnails arrive one by one; update the lists at most a few times a second."""
        if not self._thumbnail_refresh_pending:
            self._thumbnail_refresh_pending = True
            self.root.after(250, self._refresh_row_images)

    def _refresh_row_images(self):
        self._thumbnail_refresh_pending = False
        trees = [
            (self.queue_tree, lambda iid: self.queue[int(iid)].job.url),
            (self.history_tree, lambda iid: self.history_tree.set(iid, "url")),
        ]
        if self._picker is not None:
            entries = self._picker["playlist"].entries
            trees.append((self._picker["tree"], lambda iid: entries[int(iid)].url))
        for tree, url_of in trees:
            for iid in tree.get_children():
                try:
                    tree.item(iid, image=self._row_image(url_of(iid)))
                except (IndexError, tk.TclError):
                    pass  # the row went away while thumbnails were loading

    # ---------- history page ----------

    def _build_history_page(self, page):
        self._page_header(page, "History", "Everything you've downloaded. Double-click a row to find the file.")

        # No textvariable: CustomTkinter hides the placeholder text on entries that have one.
        self.history_search = self._entry(page, None, placeholder_text="Search by title")
        self.history_search.grid(row=1, column=0, sticky="ew", pady=(0, 14))
        self.history_search.bind("<KeyRelease>", self._on_history_search_changed)

        self.history_tree, self.history_empty_label = self._table(
            page, ("title", "format", "date", "path", "url"), ("Video", "Format", "Downloaded", None, None),
            (240, 80, 150, None, None), displaycolumns=("title", "format", "date"),
        )
        self.history_tree.bind("<Double-1>", self._on_history_row_double_click)

        self._secondary_button(
            page, "Clear history", self._clear_history, text_color=DANGER, width=140,
        ).grid(row=3, column=0, sticky="w")

        self._refresh_history_view()

    def _on_history_search_changed(self, *args):
        self._refresh_history_view(self.history_search.get())

    def _refresh_history_view(self, filter_text: str = ""):
        self.history_tree.delete(*self.history_tree.get_children())
        settings = load_settings()
        filter_text = filter_text.strip().lower()
        for entry in settings.get("history", []):
            if filter_text and filter_text not in entry["title"].lower():
                continue
            self.history_tree.insert(
                "", "end", image=self._row_image(entry.get("url", "")),
                values=(entry["title"], entry["format"], entry["date"], entry.get("path", ""), entry.get("url", "")),
            )
        message = "No matches." if filter_text else "Nothing downloaded yet."
        self._show_empty(self.history_empty_label, message, not self.history_tree.get_children())

    def _on_history_row_double_click(self, event):
        selected = self.history_tree.selection()
        if not selected:
            return
        values = self.history_tree.item(selected[0], "values")
        path = values[3] if len(values) > 3 else ""
        if path:
            reveal_in_file_manager(path)
        else:
            self.show_message("No saved file location", "This download is from before GetClip kept track of where files went.")

    def _clear_history(self):
        clear_history()
        self._refresh_history_view()

    # ---------- settings page ----------

    def _build_settings_page(self, page):
        self._page_header(page, "Settings", "Appearance, save folders and updates.")

        appearance = self._card(page, row=1, pady=(0, 14))
        ctk.CTkLabel(appearance, text="Appearance", font=self.font_heading, text_color=TEXT).pack(
            anchor="w", padx=22, pady=(18, 10),
        )
        ctk.CTkSwitch(
            appearance, text="Dark mode", variable=self.dark_mode_var, command=self._toggle_theme,
            font=self.font_body, text_color=TEXT, progress_color=ACCENT,
        ).pack(anchor="w", padx=22, pady=(0, 20))

        folders = self._card(page, row=2, pady=(0, 14))
        ctk.CTkLabel(folders, text="Recent save folders", font=self.font_heading, text_color=TEXT).pack(
            anchor="w", padx=22, pady=(18, 8),
        )
        self.settings_folders_list = ctk.CTkFrame(folders, fg_color="transparent")
        self.settings_folders_list.pack(fill="x", padx=22)
        self._secondary_button(
            folders, "Clear recent folders", self._clear_recent_folders, text_color=DANGER, width=180,
        ).pack(anchor="w", padx=22, pady=(12, 20))

        about = self._card(page, row=3)
        ctk.CTkLabel(about, text="About", font=self.font_heading, text_color=TEXT).pack(
            anchor="w", padx=22, pady=(18, 4),
        )
        ctk.CTkLabel(about, text=f"{APP_NAME} v{APP_VERSION}", font=self.font_body, text_color=MUTED).pack(
            anchor="w", padx=22,
        )
        ctk.CTkSwitch(
            about, text="Check for updates when GetClip opens", variable=self.check_updates_var,
            command=self._on_check_updates_toggled, font=self.font_body, text_color=TEXT, progress_color=ACCENT,
        ).pack(anchor="w", padx=22, pady=(14, 0))
        update_row = ctk.CTkFrame(about, fg_color="transparent")
        update_row.pack(anchor="w", padx=22, pady=(12, 6))
        self._secondary_button(update_row, "Check for updates", self._check_for_updates, width=170).pack(side="left")
        self._secondary_button(
            update_row, "Open-source licenses", lambda: open_file(resource_path("THIRD-PARTY-NOTICES.txt")), width=190,
        ).pack(side="right", padx=(10, 0))
        self.update_now_btn = self._primary_button(update_row, "Update now", self._start_update, width=170)
        ctk.CTkLabel(
            about, textvariable=self.update_status_var, font=self.font_small, text_color=MUTED,
            wraplength=520, justify="left",
        ).pack(anchor="w", padx=22, pady=(0, 16))

        self._refresh_settings_folders()

    def _refresh_settings_folders(self):
        for child in self.settings_folders_list.winfo_children():
            child.destroy()
        folders = load_settings().get("recent_folders", [])
        for folder in folders:
            ctk.CTkLabel(
                self.settings_folders_list, text=folder, font=self.font_body, text_color=TEXT, anchor="w",
            ).pack(fill="x", pady=1)
        if not folders:
            ctk.CTkLabel(
                self.settings_folders_list, text="None yet.", font=self.font_body, text_color=MUTED,
            ).pack(anchor="w")

    def _clear_recent_folders(self):
        settings = load_settings()
        settings["recent_folders"] = []
        save_settings(settings)
        self.recent_folders_combo.configure(values=[])
        self._refresh_settings_folders()

    def _toggle_theme(self):
        dark = self.dark_mode_var.get()
        ctk.set_appearance_mode("dark" if dark else "light")
        self._style_tables()
        settings = load_settings()
        # Keep the old ttkbootstrap theme names so existing settings files carry over.
        settings["theme"] = "darkly" if dark else "flatly"
        save_settings(settings)

    def _on_check_updates_toggled(self):
        self._settings["preferences"] = save_preferences(check_updates=self.check_updates_var.get())

    def _check_for_updates(self, quiet: bool = False):
        """Ask GitHub for the newest release. quiet (the check at start-up) says nothing unless
        there's an update."""
        if not quiet:
            self.update_status_var.set("Checking…")
        thread = threading.Thread(target=self._check_for_updates_in_background, args=(quiet,), daemon=True)
        thread.start()

    def _check_for_updates_in_background(self, quiet: bool):
        try:
            release = latest_release()
        except Exception:
            if not quiet:
                self.root.after(0, lambda: self.update_status_var.set(
                    "Couldn't reach GitHub. Check your internet connection and try again."))
            return
        self.root.after(0, lambda: self._show_update_result(release, quiet))

    def _show_update_result(self, release, quiet: bool):
        if not is_newer(release.version, APP_VERSION):
            self._available_release = None
            self.update_now_btn.pack_forget()
            self.update_status_var.set(f"You're up to date: v{APP_VERSION} is the newest version.")
            return

        self._available_release = release
        self.update_status_var.set(f"GetClip v{release.version} is available. You have v{APP_VERSION}.")
        self.update_now_btn.configure(text=f"Update to v{release.version}")
        self.update_now_btn.pack(side="left", padx=(10, 0))
        if quiet and self._busy:
            return  # don't cover a running download's messages; Settings shows it
        self.show_message(
            f"GetClip v{release.version} is available",
            "Updating takes about a minute. GetClip closes and opens again by itself.",
            action=("Update now", self._start_update), timeout_ms=0,
        )

    def _start_update(self):
        release = self._available_release
        if release is None:
            return
        if self._busy:
            self.show_message("Finish the download first", "GetClip can update once nothing is downloading.")
            return

        kind = install_kind()
        if kind == InstallKind.SOURCE:
            self.show_message(
                "Update with git", "You're running GetClip from its source code, so get the new version with git pull.",
            )
            return
        name = asset_name(kind)
        open_page = ("Open download page", lambda: webbrowser.open(release.page_url))
        if name not in release.assets:
            webbrowser.open(release.page_url)
            self.show_message("Download it from GitHub", "The new version's page is open in your browser.")
            return
        try:
            check_can_install(kind)
        except UpdateError as e:
            self.show_message("GetClip can't update itself here", str(e), kind="error", action=open_page)
            return

        self.hide_message()
        self._cancel_event = threading.Event()
        self._set_busy(True)
        self._set_result_links_visible(False)
        self.progress.set(0)
        self.progress.grid()
        self.status_var.set(f"Downloading GetClip v{release.version}…")
        thread = threading.Thread(target=self._run_update, args=(release, kind, name), daemon=True)
        thread.start()

    def _run_update(self, release, kind: InstallKind, name: str):
        try:
            path = download(
                release.assets[name], new_work_folder() / name,
                on_progress=lambda done, total: self.root.after(
                    0, lambda: self._show_update_progress(release.version, done, total)),
                cancel_event=self._cancel_event,
                sha256=release.digests[name],
            )
            self.root.after(0, lambda: self._install_update(release, kind, path))
        except UpdateCancelled:
            self.root.after(0, self._on_update_cancelled)
        except Exception as e:
            self.root.after(0, lambda err=e: self._on_update_failed(release, err))

    def _show_update_progress(self, version: str, done: int, total: int):
        if total:
            self.progress.set(done / total)
            self.status_var.set(
                f"Downloading GetClip v{version}… {done * 100 // total}% of {total / 1_000_000:.0f} MB")

    def _install_update(self, release, kind: InstallKind, path):
        self.cancel_btn.grid_remove()  # past the point where stopping helps
        self.status_var.set("Installing the update…")
        self.show_message("Installing the update", "GetClip will close and open again in a moment.", timeout_ms=0)

        def finish():
            try:
                install(kind, path)
            except Exception as e:
                self._on_update_failed(release, e)
                return
            self.root.destroy()

        self.root.after(1200, finish)  # long enough to read the message

    def _on_update_failed(self, release, error: Exception):
        self.progress.grid_remove()
        self._set_busy(False)
        self.status_var.set("The update didn't finish")
        text = str(error) if isinstance(error, UpdateError) else (
            "Check your internet connection and try again, or download it yourself.")
        self.show_message(
            "The update didn't finish", text, kind="error",
            action=("Open download page", lambda: webbrowser.open(release.page_url)),
        )

    def _on_update_cancelled(self):
        self.progress.grid_remove()
        self._set_busy(False)
        self.status_var.set("Update cancelled")

    # ---------- in-window messages ----------

    def _build_banner(self, parent):
        """A message card that floats over the top of the page, used instead of pop-up dialogs."""
        self.banner = ctk.CTkFrame(
            parent, fg_color=CARD_BG, border_color=CARD_BORDER, border_width=1, corner_radius=12,
        )
        self.banner.grid_columnconfigure(1, weight=1)
        self.banner_stripe = ctk.CTkFrame(self.banner, width=5, height=10, corner_radius=3, fg_color=ACCENT)
        self.banner_stripe.grid(row=0, column=0, rowspan=2, sticky="ns", padx=(12, 14), pady=12)
        self.banner_title = ctk.CTkLabel(self.banner, text="", font=self.font_label, text_color=TEXT, anchor="w")
        self.banner_title.grid(row=0, column=1, sticky="ew", pady=(12, 0))
        self.banner_text = ctk.CTkLabel(
            self.banner, text="", font=self.font_body, text_color=MUTED, anchor="w", justify="left", wraplength=520,
        )
        self.banner_text.grid(row=1, column=1, sticky="ew", pady=(2, 12))
        self.banner_action = self._secondary_button(self.banner, "", None, width=0, height=32)
        ctk.CTkButton(
            self.banner, text="✕", width=32, height=32, corner_radius=8, fg_color="transparent",
            hover_color=NAV_HOVER, text_color=MUTED, font=self.font_body, command=self.hide_message,
        ).grid(row=0, column=3, rowspan=2, padx=(6, 10))
        self._banner_timer = None

    def show_message(self, title: str, text: str = "", kind: str = "info", action=None, timeout_ms=None):
        """Show a message at the top of the window.

        kind is "info", "success" or "error". Errors stay until closed; the others go away after
        a few seconds. action is an optional (button label, callback) pair.
        """
        self.banner_stripe.configure(fg_color={"error": DANGER, "success": SUCCESS}.get(kind, ACCENT))
        self.banner_title.configure(text=title)
        if text:
            self.banner_text.configure(text=text)
            self.banner_text.grid()
            self.banner_title.grid_configure(pady=(12, 0))
        else:
            self.banner_text.grid_remove()
            self.banner_title.grid_configure(pady=12)
        if action:
            label, callback = action
            self.banner_action.configure(text=label, command=lambda: (self.hide_message(), callback()))
            self.banner_action.grid(row=0, column=2, rowspan=2, padx=(12, 0))
        else:
            self.banner_action.grid_remove()

        if self._banner_timer is not None:
            self.root.after_cancel(self._banner_timer)
            self._banner_timer = None
        if timeout_ms is None and kind != "error":
            timeout_ms = 5000
        if timeout_ms:
            self._banner_timer = self.root.after(timeout_ms, self.hide_message)

        self.banner.place(relx=0.5, y=14, anchor="n", relwidth=0.88)
        self.banner.lift()

    def hide_message(self):
        if self._banner_timer is not None:
            self.root.after_cancel(self._banner_timer)
            self._banner_timer = None
        self.banner.place_forget()

    # ---------- status bar ----------

    def _build_status_bar(self, parent):
        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", padx=36, pady=(18, 22))
        bar.grid_columnconfigure(0, weight=1)

        self.progress = ctk.CTkProgressBar(
            bar, height=6, corner_radius=3, progress_color=ACCENT, fg_color=CARD_BORDER,
        )
        self.progress.set(0)
        self.progress.grid(row=0, column=0, columnspan=4, sticky="ew", pady=(0, 10))
        self.progress.grid_remove()  # shown once a download starts

        ctk.CTkLabel(bar, textvariable=self.status_var, font=self.font_body, text_color=MUTED, anchor="w").grid(
            row=1, column=0, sticky="w",
        )
        link_style = dict(
            fg_color="transparent", hover_color=NAV_HOVER, text_color=ACCENT,
            font=self.font_body, height=30, width=0, corner_radius=6,
        )
        self.copy_path_btn = ctk.CTkButton(bar, text="Copy path", command=self._copy_last_path, **link_style)
        self.show_in_finder_btn = ctk.CTkButton(bar, text=REVEAL_LABEL, command=self._show_last_in_finder, **link_style)
        self._set_result_links_visible(False)
        self.cancel_btn = self._secondary_button(bar, "Cancel", self._cancel, text_color=DANGER, width=90, height=30)

    def _set_result_links_visible(self, visible: bool):
        if visible:
            self.copy_path_btn.grid(row=1, column=1, padx=(0, 4))
            self.show_in_finder_btn.grid(row=1, column=2)
        else:
            self.copy_path_btn.grid_remove()
            self.show_in_finder_btn.grid_remove()

    # ---------- behavior ----------

    def _paste_url(self):
        try:
            self.url_var.set(self.root.clipboard_get().strip())
        except tk.TclError:
            pass  # clipboard empty or not text

    def _on_format_changed(self, value: str):
        self.format_var.set(value.lower())
        # Quality only applies to video.
        self.quality_menu.configure(state="disabled" if value == "MP3" else "normal")

    def _on_trim_toggled(self):
        if self.trim_var.get():
            self.trim_row.grid()
            self._autofill_trim_end()
        else:
            self.trim_row.grid_remove()

    def _autofill_trim_end(self):
        """Once the video's length is known, start the end time there so only the start needs typing."""
        if self.trim_var.get() and self._preview_duration and not self.end_var.get().strip():
            self._autofilled_end = format_timestamp(self._preview_duration)
            self.end_var.set(self._autofilled_end)

    def _update_trim_hint(self):
        if self._preview_duration:
            text = f"The video is {format_timestamp(self._preview_duration)} long"
        else:
            text = "Like 1:30 or 1:02:03"
        self.trim_hint_label.configure(text=text)

    def _choose_output_dir(self):
        chosen = filedialog.askdirectory(parent=self.root)
        if chosen:
            self.output_dir_var.set(chosen)
            self._update_recent_folders(chosen)

    def _update_recent_folders(self, folder: str):
        recent = add_recent_folder(folder)
        self.recent_folders_combo.configure(values=recent)
        self._refresh_settings_folders()

    def _on_url_changed(self, *args):
        source = detect_source_type(self.url_var.get())
        self.hint_var.set(SOURCE_HINTS[source])

        if self._debounce_id is not None:
            self.root.after_cancel(self._debounce_id)

        self.preview_title_var.set("")
        self.preview_meta_var.set("")
        self.thumbnail_label.configure(image=None)
        self._thumbnail_image = None
        self._preview_duration = None
        self._show_playlist_mode(None)
        if self._autofilled_end is not None and self.end_var.get() == self._autofilled_end:
            self.end_var.set("")  # it was the previous video's length
        self._autofilled_end = None
        self._update_trim_hint()

        url = self.url_var.get().strip()
        if not url:
            self.preview_card.grid_remove()
            return

        self.preview_card.grid()
        self._debounce_id = None
        if not is_supported_url(url):
            self.preview_title_var.set(UNSUPPORTED_TITLE)
            self.preview_meta_var.set(SUPPORTED_SITES_MESSAGE)
            return

        if is_playlist_url(url):
            self.hint_var.set(PLAYLIST_HINT)
        self.preview_title_var.set(LOADING_TITLE)
        self._debounce_id = self.root.after(PREVIEW_DEBOUNCE_MS, lambda: self._start_preview_fetch(url))

    def _start_preview_fetch(self, url: str):
        thread = threading.Thread(target=self._fetch_preview_in_background, args=(url,), daemon=True)
        thread.start()

    def _fetch_preview_in_background(self, url: str):
        if is_playlist_url(url):
            self._fetch_playlist_in_background(url)
            return
        try:
            preview = fetch_preview(url)
            thumbnail = None
            if preview.thumbnail_url:
                try:
                    thumbnail = load_thumbnail(preview.thumbnail_url, (THUMB_SIZE[0] * 2, THUMB_SIZE[1] * 2))
                    save_cached(url, thumbnail)
                except Exception:
                    pass  # a missing thumbnail shouldn't hide the title
            meta = self._format_duration(preview.duration_seconds)
            self.root.after(0, lambda: self._show_preview(url, preview.title, meta, thumbnail, preview.duration_seconds))
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._show_preview_failed(url, err))

    def _show_preview(self, url: str, title: str, meta: str, thumbnail, duration=None):
        if self.url_var.get().strip() != url:
            return  # the link changed while this was loading

        self.preview_title_var.set(title)
        self.preview_meta_var.set(meta)
        self._preview_duration = int(duration) if duration else None
        self._update_trim_hint()
        self._autofill_trim_end()

        if thumbnail is not None:
            self._thumbnail_image = ctk.CTkImage(light_image=thumbnail, dark_image=thumbnail, size=THUMB_SIZE)
            self.thumbnail_label.configure(image=self._thumbnail_image)

    def _fetch_playlist_in_background(self, url: str):
        try:
            playlist = fetch_playlist(url)
            thumbnail = None
            first = next((e for e in playlist.entries if e.thumbnail_url), None)
            if first is not None:
                try:
                    thumbnail = load_thumbnail(first.thumbnail_url, (THUMB_SIZE[0] * 2, THUMB_SIZE[1] * 2))
                except Exception:
                    pass
            self.root.after(0, lambda: self._show_playlist(url, playlist, thumbnail))
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._show_preview_failed(url, err))

    def _show_playlist(self, url: str, playlist: Playlist, thumbnail):
        if self.url_var.get().strip() != url:
            return
        if not playlist.entries:
            self._show_preview_failed(url, "This playlist is empty, or none of its videos can be watched.")
            return
        self.preview_title_var.set(playlist.title)
        self.preview_meta_var.set(self._playlist_summary(playlist))
        if thumbnail is not None:
            self._thumbnail_image = ctk.CTkImage(light_image=thumbnail, dark_image=thumbnail, size=THUMB_SIZE)
            self.thumbnail_label.configure(image=self._thumbnail_image)
        self._show_playlist_mode(playlist)

    @staticmethod
    def _playlist_summary(playlist: Playlist) -> str:
        count = len(playlist.entries)
        parts = [f"Playlist · {count} video{'s' if count != 1 else ''}"]
        if playlist.total_seconds:
            parts.append(format_timestamp(playlist.total_seconds))
        text = " · ".join(parts)
        if playlist.total_count:
            text += f" (the first {count} of {playlist.total_count})"
        return text

    def _show_playlist_mode(self, playlist: Playlist | None):
        """A playlist link turns the two buttons into one that opens the video picker."""
        self._playlist = playlist
        if playlist is not None:
            self.add_queue_btn.grid_remove()
            self.download_now_btn.grid_configure(padx=0)
        else:
            self.add_queue_btn.grid()
            self.download_now_btn.grid_configure(padx=(0, 10))
        self._refresh_download_button()

    def _refresh_download_button(self):
        if self._playlist is not None:
            # Picking videos only adds them to the queue, so it's fine while something downloads.
            self.download_now_btn.configure(state="normal", text="Choose videos…", fg_color=ACCENT)
        elif self._busy:
            self.download_now_btn.configure(state="disabled", text="Downloading…", fg_color=NAV_ACTIVE)
        else:
            self.download_now_btn.configure(state="normal", text="Download", fg_color=ACCENT)

    def _show_preview_failed(self, url: str, error: str):
        if self.url_var.get().strip() == url:
            self.preview_title_var.set(PREVIEW_FAILED_TITLE)
            self.preview_meta_var.set(friendly_error(error))

    @staticmethod
    def _format_duration(seconds) -> str:
        if not seconds:
            return ""
        seconds = int(seconds)
        h, remainder = divmod(seconds, 3600)
        m, s = divmod(remainder, 60)
        if h:
            return f"Duration {h}:{m:02d}:{s:02d}"
        return f"Duration {m}:{s:02d}"

    def _add_to_queue(self):
        if self._waiting_for_playlist():
            return
        job = self._build_job_from_inputs()
        if job is None:
            return

        self.queue.append(QueueItem(job=job, label=self._current_label(job)))
        self._refresh_queue_view()
        self.url_var.set("")
        count = len(self.queue)
        self.status_var.set(f"Added to queue ({count} item{'s' if count != 1 else ''})")
        self.show_message(
            "Added to the queue", self.queue[-1].label, kind="success", timeout_ms=3000,
            action=("Show queue", lambda: self._show_page("Queue")),
        )

    def _waiting_for_playlist(self) -> bool:
        """For a playlist link, open the picker; True means the buttons' usual action shouldn't run."""
        if self._playlist is not None:
            self._open_playlist_picker()
            return True
        if is_playlist_url(self.url_var.get()):
            self.show_message("The playlist is still loading", "Its videos will be listed in a moment.")
            return True
        return False

    def _download_now(self):
        if self._playlist is not None:
            self._open_playlist_picker()  # the picker can add to the queue even while something downloads
            return
        if self._busy:
            self.show_message("A download is already running", "Wait for it to finish, or press Cancel.")
            return

        if self._waiting_for_playlist():
            return
        job = self._build_job_from_inputs()
        if job is None:
            return

        label = self._current_label(job)
        self.url_var.set("")
        self._start_single_download(job, label)

    # ---------- playlist picker ----------

    def _open_playlist_picker(self):
        if self._picker is not None:
            self._picker["window"].lift()
            return
        playlist = self._playlist
        # The picked videos use the options on the Download page; check them now, so a problem
        # (like a missing folder) shows before any picking. Trimming is per video, so it's off here.
        base_job = self._build_job_from_inputs(allow_trim=False)
        if base_job is None:
            return

        window = ctk.CTkToplevel(self.root)
        window.title("Choose videos")
        window.configure(fg_color=WINDOW_BG)
        window.geometry("760x600")
        window.minsize(600, 440)
        window.transient(self.root)

        body = ctk.CTkFrame(window, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=26, pady=(22, 20))
        body.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(body, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(0, 14))
        ctk.CTkLabel(
            header, text=playlist.title, font=self.font_heading, text_color=TEXT, anchor="w",
        ).pack(anchor="w")
        ctk.CTkLabel(
            header, text=f"{self._playlist_summary(playlist)}. Click a video to leave it out.",
            font=self.font_body, text_color=MUTED, anchor="w",
        ).pack(anchor="w", pady=(2, 0))

        toolbar = ctk.CTkFrame(body, fg_color="transparent")
        toolbar.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        count_label = ctk.CTkLabel(toolbar, text="", font=self.font_body, text_color=MUTED)
        count_label.pack(side="right")

        tree, _ = self._table(
            body, ("check", "title", "length"), ("", "Video", "Length"), (34, 240, 80),
            stretch_column="title", row=2,
        )
        tree.configure(selectmode="none")
        i = 1 if ctk.get_appearance_mode() == "Dark" else 0
        tree.tag_configure("unchecked", foreground=MUTED[i])

        checked = set(range(len(playlist.entries)))

        def draw_row(index):
            entry = playlist.entries[index]
            is_checked = index in checked
            tree.item(
                str(index),
                values=("✓" if is_checked else "", entry.title,
                        format_timestamp(entry.duration_seconds) if entry.duration_seconds else ""),
                tags=() if is_checked else ("unchecked",),
            )

        for index, entry in enumerate(playlist.entries):
            tree.insert("", "end", iid=str(index), image=self._row_image(entry.url, entry.thumbnail_url))
            draw_row(index)

        footer = ctk.CTkFrame(body, fg_color="transparent")
        footer.grid(row=3, column=0, sticky="ew")
        footer.grid_columnconfigure(0, weight=1)
        note = f"Saved as {base_job.media_format.value.upper()}"
        if base_job.media_format == MediaFormat.MP4:
            note += f" ({base_job.quality.value})"
        folder = base_job.output_dir
        home = os.path.expanduser("~")
        if folder.startswith(home + os.sep):
            folder = "~" + folder[len(home):]
        note += f" in {folder}"
        if self.trim_var.get():
            note += ". Trimming is left off for playlists"
        ctk.CTkLabel(
            footer, text=note + ".", font=self.font_small, text_color=MUTED, anchor="w",
            wraplength=300, justify="left",
        ).grid(row=0, column=0, sticky="w", padx=(0, 12))

        def close():
            self._picker = None
            window.destroy()

        def confirm(start_now: bool):
            job = self._build_job_from_inputs(allow_trim=False)  # the options may have changed meanwhile
            if job is None:
                return
            chosen = [playlist.entries[i] for i in sorted(checked)]
            close()
            self._add_playlist_entries(job, chosen, start_now)

        self._secondary_button(footer, "Cancel", close, width=90).grid(row=0, column=1, padx=(0, 8))
        add_btn = self._secondary_button(footer, "Add to queue", lambda: confirm(False), width=130)
        add_btn.grid(row=0, column=2, padx=(0, 8))
        download_btn = self._primary_button(footer, "", lambda: confirm(True), width=160)
        download_btn.grid(row=0, column=3)

        def update_counts():
            n = len(checked)
            count_label.configure(text=f"{n} of {len(playlist.entries)} selected")
            download_btn.configure(text=f"Download {n}" if n else "Download")
            state = "normal" if n else "disabled"
            add_btn.configure(state=state)
            download_btn.configure(state=state, fg_color=ACCENT if n else NAV_ACTIVE)

        def set_all(value: bool):
            checked.clear()
            if value:
                checked.update(range(len(playlist.entries)))
            for index in range(len(playlist.entries)):
                draw_row(index)
            update_counts()

        def toggle(event):
            row = tree.identify_row(event.y)
            if row:
                checked.symmetric_difference_update({int(row)})
                draw_row(int(row))
                update_counts()
            return "break"

        self._secondary_button(toolbar, "Select all", lambda: set_all(True), width=100).pack(side="left", padx=(0, 8))
        self._secondary_button(toolbar, "Select none", lambda: set_all(False), width=110).pack(side="left")
        tree.bind("<Button-1>", toggle)
        update_counts()

        window.protocol("WM_DELETE_WINDOW", close)
        window.bind("<Escape>", lambda e: close())
        self._picker = {"window": window, "tree": tree, "playlist": playlist}
        window.focus_set()

    def _add_playlist_entries(self, base_job: DownloadJob, entries, start_now: bool):
        for entry in entries:
            job = dataclasses.replace(base_job, url=entry.url)
            self.queue.append(QueueItem(job=job, label=self._short_label(entry.title)))
        self._refresh_queue_view()
        self.url_var.set("")

        count = len(entries)
        videos = f"{count} video{'s' if count != 1 else ''}"
        if start_now and not self._busy:
            self._show_page("Queue")
            self._start_queue()
            return
        queue_running = any(item.status == QueueStatus.DOWNLOADING for item in self.queue)
        if queue_running:
            text = "They'll download after the videos already in line."
        elif self._busy:
            text = "Press Start queue once the current download finishes."
        else:
            text = "Press Start queue when you're ready."
        self.show_message(
            f"Added {videos} to the queue", text, kind="success",
            action=("Show queue", lambda: self._show_page("Queue")),
        )

    def _start_single_download(self, job: DownloadJob, label: str):
        self.hide_message()
        self._cancel_event = threading.Event()
        self._set_busy(True)
        self._set_result_links_visible(False)
        self.status_var.set(f"Starting: {label}")
        self.progress.set(0)
        self.progress.grid()

        thread = threading.Thread(target=self._run_single_download, args=(job, label), daemon=True)
        thread.start()

    def _run_single_download(self, job: DownloadJob, label: str):
        try:
            path = run_download(
                job, on_progress=lambda d: self._handle_single_progress(label, d), cancel_event=self._cancel_event,
            )
            self.root.after(0, lambda: self._on_single_download_finished(label, job, path))
        except DownloadCancelledError:
            self.root.after(0, self._on_single_download_cancelled)
        except Exception as e:
            self.root.after(0, lambda err=str(e): self._on_single_download_failed(err, job, label))

    @staticmethod
    def _percent_from(progress_data: dict) -> float:
        percent_text = progress_data.get("_percent_str", "0%").strip().replace("%", "")
        try:
            return float(percent_text)
        except ValueError:
            return 0.0

    def _handle_single_progress(self, label: str, progress_data: dict):
        if progress_data["status"] == "downloading":
            percent = self._percent_from(progress_data)
            detail = describe_progress(progress_data)
            self.root.after(0, lambda p=percent, d=detail: self._update_single_progress(label, p, d))
        elif progress_data["status"] == "finished":
            self.root.after(0, lambda: self.status_var.set(f"Converting: {label}"))

    def _update_single_progress(self, label: str, percent: float, detail: str = ""):
        self.progress.set(percent / 100)
        self.status_var.set(f"{label} — {percent:.0f}%" + (f" · {detail}" if detail else ""))

    def _on_single_download_finished(self, label: str, job: DownloadJob, path: str):
        self.progress.set(1)
        self.status_var.set(f"Done: {label}")
        self._last_downloaded_path = path
        self._set_result_links_visible(True)
        self._set_busy(False)
        send_notification("GetClip", f"Finished: {label}")
        self.show_message("Download finished", label, kind="success", action=(REVEAL_LABEL, self._show_last_in_finder))
        add_history_entry({
            "title": label,
            "format": job.media_format.value.upper(),
            "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "path": path,
            "url": job.url,
        })
        self._refresh_history_view(self.history_search.get())

    def _on_single_download_failed(self, error_message: str, job: DownloadJob, label: str):
        self.status_var.set("Download failed")
        self.progress.grid_remove()
        self._set_busy(False)
        self.show_message(
            "Download failed", friendly_error(error_message), kind="error",
            action=("Try again", lambda: self._start_single_download(job, label)),
        )

    def _on_single_download_cancelled(self):
        self.status_var.set("Download cancelled")
        self.progress.grid_remove()
        self._set_busy(False)

    def _cancel(self):
        if self._cancel_event is not None:
            self._cancel_event.set()
            self.status_var.set("Cancelling…")
            self.cancel_btn.configure(state="disabled")

    def _show_last_in_finder(self):
        if self._last_downloaded_path:
            reveal_in_file_manager(self._last_downloaded_path)

    def _copy_last_path(self):
        if self._last_downloaded_path:
            self.root.clipboard_clear()
            self.root.clipboard_append(self._last_downloaded_path)
            self.status_var.set("Path copied to clipboard")

    def _set_busy(self, busy: bool):
        self._busy = busy
        state = "disabled" if busy else "normal"
        # Grey out the blue buttons, so they don't look pressable while a download runs.
        primary_colour = NAV_ACTIVE if busy else ACCENT
        self._refresh_download_button()
        self.start_queue_btn.configure(state=state, fg_color=primary_colour)
        # The queue can't be rearranged while it's being worked through.
        for button in self.queue_edit_buttons:
            button.configure(state=state)
        if busy:
            self.cancel_btn.configure(state="normal")
            self.cancel_btn.grid(row=1, column=3, padx=(8, 0))
        else:
            self.cancel_btn.grid_remove()

    def _current_label(self, job: DownloadJob) -> str:
        title = self.preview_title_var.get().strip()
        if title in PLACEHOLDER_TITLES:
            title = ""
        return self._short_label(title or job.url)

    @staticmethod
    def _short_label(text: str) -> str:
        return text if len(text) <= 55 else text[:52] + "..."

    def _refresh_queue_view(self):
        self.queue_tree.delete(*self.queue_tree.get_children())
        for index, item in enumerate(self.queue):
            self.queue_tree.insert(
                "", "end", iid=str(index), image=self._row_image(item.job.url),
                values=(item.label, item.job.media_format.value.upper(), item.status.value),
                tags=(item.status.name.lower(),),
            )
        self._show_empty(
            self.queue_empty_label, "The queue is empty. Use “Add to queue” on the Download page.",
            not self.queue,
        )
        pending = sum(1 for item in self.queue if item.status == QueueStatus.PENDING)
        self.nav_buttons["Queue"].configure(text=f"Queue  ·  {pending}" if pending else "Queue")
        save_queue([item.to_dict() for item in self.queue])

    def _selected_queue_index(self):
        selected = self.queue_tree.selection()
        return int(selected[0]) if selected else None

    def _select_queue_row(self, index: int):
        if 0 <= index < len(self.queue):
            self.queue_tree.selection_set(str(index))
            self.queue_tree.see(str(index))

    def _on_queue_selection(self, event=None):
        index = self._selected_queue_index()
        if index is not None and self.queue[index].error:
            self.status_var.set(f"Why it failed: {friendly_error(self.queue[index].error)}")

    def _move_queue_item(self, delta: int):
        index = self._selected_queue_index()
        if index is None or not 0 <= index + delta < len(self.queue):
            return
        self.queue[index], self.queue[index + delta] = self.queue[index + delta], self.queue[index]
        self._refresh_queue_view()
        self._select_queue_row(index + delta)

    def _remove_queue_item(self):
        index = self._selected_queue_index()
        if index is None:
            self.status_var.set("Select a video in the queue first")
            return
        del self.queue[index]
        self._refresh_queue_view()
        self._select_queue_row(min(index, len(self.queue) - 1))

    def _retry_failed(self):
        retried = 0
        for item in self.queue:
            if item.status in (QueueStatus.FAILED, QueueStatus.CANCELLED):
                item.status, item.error = QueueStatus.PENDING, None
                retried += 1
        self._refresh_queue_view()
        self.status_var.set(f"{retried} video{'s' if retried != 1 else ''} will be tried again" if retried
                            else "Nothing to retry")

    def _clear_finished(self):
        self.queue = [item for item in self.queue if item.status != QueueStatus.DONE]
        self._refresh_queue_view()

    def _build_job_from_inputs(self, allow_trim: bool = True) -> DownloadJob | None:
        url = self.url_var.get().strip()
        if not url:
            self.show_message("Paste a link first", "Copy a video's link, then click Paste.", kind="error")
            self.url_entry.focus_set()
            return None

        if not is_supported_url(url):
            self.show_message("This site isn't supported", SUPPORTED_SITES_MESSAGE, kind="error")
            return None

        try:
            os.makedirs(self.output_dir_var.get(), exist_ok=True)
        except OSError as e:
            self.show_message(
                "Can't save to that folder",
                f"{self.output_dir_var.get()} isn't available. If it's on an external drive, check it's connected.",
                kind="error", action=("Choose folder", self._choose_output_dir),
            )
            return None

        start_seconds = None
        end_seconds = None
        if allow_trim and self.trim_var.get():
            try:
                start_seconds = parse_timestamp(self.start_var.get() or "0")
                end_seconds = parse_timestamp(self.end_var.get())
            except ValueError:
                self.show_message("Check the trim times", "Type them like 1:30 or 1:02:03.", kind="error")
                return None
            if end_seconds <= start_seconds:
                self.show_message("Check the trim times", "The end time must be after the start time.", kind="error")
                return None
            if self._preview_duration and end_seconds > self._preview_duration:
                self.show_message(
                    "Check the trim times",
                    f"The video is only {format_timestamp(self._preview_duration)} long. Choose an end time before that.",
                    kind="error",
                )
                return None

        self._update_recent_folders(self.output_dir_var.get())
        self._settings["preferences"] = save_preferences(
            format=self.format_var.get(), quality=self.quality_var.get(),
            filename_template=self.filename_template_var.get(), subtitles=self.subtitles_var.get(),
        )

        return DownloadJob(
            url=url,
            output_dir=self.output_dir_var.get(),
            media_format=MediaFormat(self.format_var.get()),
            quality=Quality(self.quality_var.get()),
            start_seconds=start_seconds,
            end_seconds=end_seconds,
            filename_template=self.filename_template_var.get(),
            subtitles=self.subtitles_var.get(),
        )

    def _start_queue(self):
        if self._busy:
            self.show_message("A download is already running", "Wait for it to finish, or press Cancel.")
            return

        pending = [item for item in self.queue if item.status == QueueStatus.PENDING]
        if not pending:
            self.show_message("Nothing to download", "Add videos with “Add to queue” on the Download page, or retry failed ones.")
            return

        self._cancel_event = threading.Event()
        self._set_busy(True)
        self._set_result_links_visible(False)
        self.progress.set(0)
        self.progress.grid()
        thread = threading.Thread(target=self._process_queue, daemon=True)
        thread.start()

    def _process_queue(self):
        total = len([item for item in self.queue if item.status == QueueStatus.PENDING])
        completed = 0

        for item in self.queue:
            if item.status != QueueStatus.PENDING:
                continue

            completed += 1
            self.root.after(0, lambda i=item, c=completed, t=total: self._mark_item_downloading(i, c, t))

            try:
                path = run_download(
                    item.job,
                    on_progress=lambda d, i=item, c=completed, t=total: self._handle_queue_progress(i, c, t, d),
                    cancel_event=self._cancel_event,
                )
                self.root.after(0, lambda i=item, p=path: self._mark_item_done(i, p))
            except DownloadCancelledError:
                self.root.after(0, lambda i=item: self._mark_item_cancelled(i))
                self.root.after(0, lambda: self._on_queue_finished(cancelled=True))
                return
            except Exception as e:
                self.root.after(0, lambda i=item, err=str(e): self._mark_item_failed(i, err))

        self.root.after(0, self._on_queue_finished)

    def _mark_item_downloading(self, item: QueueItem, completed: int, total: int):
        item.status = QueueStatus.DOWNLOADING
        self._refresh_queue_view()
        self.progress.set(0)
        self.status_var.set(f"[{completed}/{total}] Starting: {item.label}")

    def _handle_queue_progress(self, item: QueueItem, completed: int, total: int, progress_data: dict):
        if progress_data["status"] == "downloading":
            percent = self._percent_from(progress_data)
            detail = describe_progress(progress_data)
            self.root.after(0, lambda p=percent, d=detail: self._update_progress(p, item.label, completed, total, d))
        elif progress_data["status"] == "finished":
            self.root.after(0, lambda: self.status_var.set(f"[{completed}/{total}] Converting: {item.label}"))

    def _update_progress(self, percent: float, label: str, completed: int, total: int, detail: str = ""):
        self.progress.set(percent / 100)
        self.status_var.set(f"[{completed}/{total}] {label} — {percent:.0f}%" + (f" · {detail}" if detail else ""))

    def _mark_item_done(self, item: QueueItem, path: str = ""):
        item.status = QueueStatus.DONE
        self._last_downloaded_path = path
        self._refresh_queue_view()
        add_history_entry({
            "title": item.label,
            "format": item.job.media_format.value.upper(),
            "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "path": path,
            "url": item.job.url,
        })
        self._refresh_history_view(self.history_search.get())

    def _mark_item_failed(self, item: QueueItem, error: str):
        item.status = QueueStatus.FAILED
        item.error = error
        self._refresh_queue_view()

    def _mark_item_cancelled(self, item: QueueItem):
        item.status = QueueStatus.CANCELLED
        self._refresh_queue_view()

    def _on_queue_finished(self, cancelled: bool = False):
        self._set_busy(False)
        self.progress.set(1)
        if self._last_downloaded_path:
            self._set_result_links_visible(True)
        if cancelled:
            self.progress.grid_remove()
            self.status_var.set("Queue stopped. Use “Retry failed” to try the cancelled video again.")
            return

        failed = [item for item in self.queue if item.status == QueueStatus.FAILED]
        if failed:
            self.status_var.set(f"Queue finished with {len(failed)} error(s)")
            count = len(failed)
            self.show_message(
                f"{count} download{'s' if count != 1 else ''} failed",
                "Click a failed video on the Queue page to see why, or retry it.", kind="error",
                action=("Show queue", lambda: self._show_page("Queue")),
            )
            send_notification("GetClip", f"Queue finished with {count} error(s)")
        else:
            self.status_var.set("Queue finished")
            self.show_message("Queue finished", "All downloads are done.", kind="success")
            send_notification("GetClip", "Queue finished — all downloads complete")


def main():
    settings = load_settings()
    ctk.set_appearance_mode("light" if settings.get("theme") == "flatly" else "dark")

    root = ctk.CTk()
    icon_image = tk.PhotoImage(file=resource_path("assets/icon.png"))
    root.iconphoto(True, icon_image)
    # On Windows CustomTkinter swaps in its own window icon shortly after start-up; put ours back.
    root.after(300, lambda: root.iconphoto(True, icon_image))
    app = GetClipApp(root)
    app._icon_ref = icon_image
    root.mainloop()


if __name__ == "__main__":
    main()
