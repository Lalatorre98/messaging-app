"""Navy + teal desktop messaging interface. Compatible with existing core.py."""
import tkinter as tk
from tkinter import messagebox, colorchooser, filedialog, simpledialog
import base64
from collections import Counter
import json
from pathlib import Path
from queue import Queue, Empty
from datetime import datetime
import colorsys
import hashlib
import io
from PIL import Image, ImageTk, ImageDraw, ImageOps
from core import MessagingClient
from themes import THEMES, DEFAULT_THEME
from message_bubble import MessageBubble
from profile import ProfileWindow

NAVY = '#12243A'
NAVY_2 = '#1B344D'
TEAL = '#087F82'
TEAL_LIGHT = '#D9F1EF'
BG = '#F4F7FA'
INK = '#17283C'
MUTED = '#687A8E'
WHITE = '#FFFFFF'


class MessagingUI:

    def build_palette(self):
        """Adapt the new SYVO theme to the existing UI."""

        theme = self.base_theme.copy()

        theme["chat"] = theme["background"]
        theme["selected"] = theme["sidebar_alt"]
        return theme

    def change_appearance(self, theme_name):

        """Switch between SYVO's dark and light themes."""

        if theme_name not in THEMES:
            return

        self.theme_name = theme_name
        self.base_theme = THEMES[theme_name].copy()
        self.palette = self.build_palette()
        self.palette["accent"] = self.accent
        self.palette["outgoing"] = self.accent

        self.apply_theme()
        self.save_theme()

    def __init__(self, root):
        self.root = root
        self.root.title('SYVO • Messaging Demo')
        self.root.geometry('1000x680')
        self.root.minsize(700, 480)
        self.root.configure(bg=BG)
        self.events = Queue()
        self.client = None
        self.me = ''
        self.active = None
        self.history = {}
        self.deleted_chats = {}
        self.groups = {}
        self.read_sent = set()
        self.avatars = {}
        self.avatar_images = {}
        self.local_avatar_signature = None
        self.avatar_uploaded = False
        self.contacts = []
        self.unread = {}
        self.search_var = tk.StringVar(master=root)
        self.online_users = []
        self.presence_users = []
        # User Discovery privacy setting
        self.discovery_visible = False
        self.connected = False
        self.theme_name = DEFAULT_THEME
        self.accent = TEAL
        self.settings_file = Path.home() / '.syvo_theme.json'
        self.load_theme()
        self.base_theme = THEMES[self.theme_name].copy()
        self.palette = self.build_palette()
        self.palette["accent"] = self.accent
        self.palette["outgoing"] = self.accent

        header = tk.Frame(root, bg=WHITE, height=70)
        header.pack(side='top', fill='x')
        header.pack_propagate(False)

        self.logo = tk.Label(header, text="◈  SYVO", bg=WHITE, fg=NAVY, font=("Helvetica", 18, "bold")
                             )
        self.logo.pack(side="left", padx=(22, 18))

        self.username_label = tk.Label(header, text='Username', bg=WHITE, fg=MUTED, font=('Helvetica', 10))
        self.username_label.pack(side='left')
        self.username = tk.Entry(header, width=12, relief='flat', bg=BG, fg=INK, font=('Helvetica', 12),
                                 insertbackground=INK)
        self.username.pack(side='left', ipady=8, padx=(7, 14))
        self.server_label = tk.Label(header, text='Server', bg=WHITE, fg=MUTED, font=('Helvetica', 10))
        self.server_label.pack(side='left')
        self.host = tk.Entry(header, width=13, relief='flat', bg=BG, fg=INK, font=('Helvetica', 12),
                             insertbackground=INK)
        self.host.insert(0, '127.0.0.1')
        self.host.pack(side='left', ipady=8, padx=(7, 12))

        self.connect_btn = tk.Label(header, text="Connect", bg=self.accent, fg=WHITE, font=("Helvetica", 11, "bold"),
                                    padx=15, pady=10, cursor="hand2"
                                    )

        self.connect_btn.pack(side="left")
        self.connect_btn.bind("<Button-1>", lambda event: self.connect())

        self.status = tk.Label(header, text='● Offline', bg=WHITE, fg=MUTED, font=('Helvetica', 10))
        self.status.pack(side='right', padx=20)
        # Connection inputs are hidden after a successful connection.
        # The status label remains visible; the server address is not shown.

        main = tk.Frame(root, bg=BG)
        self.main = main
        main.pack(fill='both', expand=True)
        sidebar = tk.Frame(main, bg=NAVY, width=265)
        self.sidebar = sidebar
        sidebar.pack(side='left', fill='y')
        sidebar.pack_propagate(False)
        self.sidebar_title = tk.Label(sidebar, text='CONVERSATIONS', bg=NAVY, fg='#AFC5D4',
                                      font=('Helvetica', 10, 'bold'))
        self.sidebar_title.pack(anchor='w', padx=19, pady=(24, 12))
        new_row = tk.Frame(sidebar, bg=NAVY)
        self.new_row = new_row
        new_row.pack(fill='x', padx=15)
        self.recipient = tk.Entry(new_row, relief='flat', bg=NAVY_2, fg=WHITE, insertbackground=WHITE,
                                  font=('Helvetica', 12), width=13)
        self.recipient.pack(side='left', fill='x', expand=True, ipady=9)
        self.recipient.bind('<Return>', lambda e: self.new_conversation())

        self.new_btn = tk.Label(
            new_row,
            text="+",
            bg=self.accent,
            fg=WHITE,
            font=("Helvetica", 17, "bold"),
            width=3,
            pady=5,
            cursor="hand2"
        )

        self.new_btn.pack(side="left", padx=(7, 0))
        self.new_btn.bind(
            "<Button-1>",
            lambda event: self.new_conversation())

        self.new_btn.pack(side='left', padx=(7, 0))
        self.sidebar_help = tk.Label(sidebar, text='Type a username and press +', bg=NAVY, fg='#8DA8B9',
                                     font=('Helvetica', 9))
        self.sidebar_help.pack(anchor='w', padx=18, pady=(8, 18))

        # SYVO Group Chats — Step 9C.1
        self.create_group_btn = tk.Label(
            sidebar,
            text="+  Create Group",
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"],
            font=("Helvetica", 11, "bold"),
            padx=14,
            pady=6,
            anchor="w",
            cursor="hand2"
        )

        self.create_group_btn.pack(
            fill="x",
            padx=16,
            pady=(0, 5)
        )

        self.create_group_btn.bind(
            "<Button-1>",
            lambda event: self.open_create_group()
        )

        # SYVO User Discovery
        self.find_people_btn = tk.Label(
            sidebar,
            text="⌕  Find People",
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"],
            font=("Helvetica", 11, "bold"),
            padx=14,
            pady=6,
            anchor="w",
            cursor="hand2"
        )
        self.find_people_btn.pack(fill="x", padx=16, pady=(0, 5))
        self.find_people_btn.bind("<Button-1>", lambda event: self.open_find_people())

        self.privacy_btn = tk.Label(
            sidebar,
            text="🔒  Privacy Settings",
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"],
            font=("Helvetica", 11, "bold"),
            padx=14,
            pady=6,
            anchor="w",
            cursor="hand2"
        )
        self.privacy_btn.pack(fill="x", padx=16, pady=(0, 5))
        self.privacy_btn.bind(
            "<Button-1>",
            lambda event: self.open_privacy_settings()
        )

        theme_row = tk.Frame(sidebar, bg=NAVY)
        self.theme_row = theme_row
        theme_row.pack(fill='x', padx=16, pady=(0, 5))
        theme_row.pack_propagate(True)
        self.theme_label = tk.Label(theme_row, text='MY COLOR', bg=NAVY, fg='#AFC5D4', font=('Helvetica', 9, 'bold'))
        self.theme_label.pack(anchor="w", pady=(0, 3))
        self.settings_btn = tk.Label(theme_row, text="⚙  Appearance", bg=NAVY_2, fg=WHITE,
                                     font=('Helvetica', 11, 'bold'), padx=12, pady=10, cursor='hand2')
        self.settings_btn.pack(fill='x', expand=True)
        self.settings_btn.bind('<Button-1>', lambda e: self.open_settings())
        self.search_label = tk.Label(sidebar, text="SEARCH CHATS", font=("Helvetica", 9, "bold"))
        self.search_label.pack(anchor="w", padx=18, pady=(5, 2))
        self.search_entry = tk.Entry(sidebar, textvariable=self.search_var, relief="flat", font=("Helvetica", 11))
        self.search_entry.pack(fill="x", padx=16, ipady=5, pady=(0, 5))
        self.contact_area = tk.Frame(sidebar, bg=NAVY)
        self.contact_area.pack(fill='both', expand=True)
        self.search_var.trace_add("write", lambda *_: self.render_contacts())

        # My Profile section
        self.profile_row = tk.Frame(sidebar, bg=self.palette["sidebar"])
        self.profile_row.pack(side="bottom", fill="x", padx=16, pady=(4, 8), before=self.contact_area)

        self.profile_btn = tk.Label(
            self.profile_row,
            text="◉  My Profile",
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"],
            font=("Helvetica", 11, "bold"),
            padx=14,
            pady=12,
            anchor="w",
            cursor="hand2"
        )

        self.deleted_btn = tk.Button(self.profile_row, text="Recently Deleted", command=self.open_deleted_chats,
                                     relief="flat", cursor="hand2")
        self.deleted_btn.pack(fill="x", pady=(0, 5))
        self.profile_btn.pack(fill="x")

        self.profile_btn.bind("<Button-1>", lambda event: self.open_profile())

        right = tk.Frame(main, bg=BG)
        self.right = right
        right.pack(side='left', fill='both', expand=True)
        chat_header = tk.Frame(right, bg=WHITE, height=67)
        self.chat_header = chat_header
        self.header = header
        chat_header.pack(side='top', fill='x')
        chat_header.pack_propagate(False)
        self.chat_title = tk.Label(chat_header, text='Welcome to SYVO', bg=WHITE, fg=INK,
                                   font=('Helvetica', 17, 'bold'))
        self.chat_title.pack(side='left', padx=24)
        self.chat_hint = tk.Label(chat_header, text='Your messages, your space', bg=WHITE, fg=MUTED,
                                  font=('Helvetica', 10))
        self.chat_hint.pack(side='right', padx=24)

        # Reserve composer space before the expanding message area.
        composer = tk.Frame(right, bg=WHITE, height=82)
        self.composer = composer
        composer.pack(side='bottom', fill='x')
        # Allow the composer frame to follow the Text widget's requested height.
        composer_inner = tk.Frame(composer, bg=WHITE)
        self.composer_inner = composer_inner
        composer_inner.pack(fill='x', padx=18, pady=12)
        self.composer_shell = tk.Canvas(composer_inner, highlightthickness=0, bd=0, height=44)
        self.composer_shell.pack(side="left", fill="x", expand=True)
        self.message = tk.Text(self.composer_shell, font=("Helvetica", 12), height=1, width=12, wrap="word",
                               undo=True, padx=12, pady=10, bd=0, highlightthickness=0)
        self.composer_window = self.composer_shell.create_window(10, 4, anchor="nw", window=self.message)
        self.composer_shell.bind("<Configure>", self.draw_composer)
        self.message.bind("<Configure>", self.draw_composer, add="+")
        self.message.bind('<Return>', self.on_message_enter)
        self.message.bind('<<Modified>>', self.on_composer_modified)
        self.message.edit_modified(False)

        self.send_btn = tk.Label(
            composer_inner,
            text="Send  ➜",
            bg=self.accent,
            fg=WHITE,
            font=("Helvetica", 11, "bold"),
            padx=19,
            pady=10,
            cursor="hand2"
        )

        self.send_btn.pack(side="right", fill="y", padx=(10, 0))
        self.send_btn.bind("<Button-1>", lambda event: self.send())

        self.attach_btn = tk.Label(composer_inner, text="＋ Attach", bg=self.accent, fg=WHITE, cursor="hand2", padx=8,
                                   pady=10)
        self.attach_btn.pack(side="right", padx=5)
        self.attach_btn.bind("<Button-1>", lambda e: self.attach_file())
        self.emoji_btn = tk.Label(composer_inner, text="☺", font=("Helvetica", 18), cursor="hand2", padx=8)
        self.emoji_btn.pack(side="right", padx=3)
        self.emoji_btn.bind("<Button-1>", lambda e: self.open_emoji_picker())
        self.chat_title.bind("<Button-1>", lambda e: self.manage_group())
        chat_holder = tk.Frame(right, bg=BG)
        self.chat_holder = chat_holder
        chat_holder.pack(fill='both', expand=True)
        self.canvas = tk.Canvas(chat_holder, bg=BG, highlightthickness=0, bd=0)
        scrollbar = tk.Scrollbar(chat_holder, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.message_area = tk.Frame(self.canvas, bg=BG)
        self.window_id = self.canvas.create_window((0, 0), window=self.message_area, anchor='nw')
        self.message_area.bind('<Configure>', lambda e: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(self.window_id, width=e.width))
        self.render_chat()
        self.apply_theme()
        self.root.after(100, self.process_events)
        self.root.protocol('WM_DELETE_WINDOW', self.close)
        self.root.after(1000, self.sync_avatars)

    def load_theme(self):
        """Load saved appearance preferences."""
        try:
            data = json.loads(
                self.settings_file.read_text(encoding="utf-8")
            )

            saved_theme = data.get("theme", DEFAULT_THEME)
            if saved_theme in THEMES:
                self.theme_name = saved_theme

            saved_accent = data.get("accent", TEAL)
            if (
                    isinstance(saved_accent, str)
                    and len(saved_accent) == 7
                    and saved_accent.startswith("#")
            ):
                int(saved_accent[1:], 16)
                self.accent = saved_accent

        except (OSError, ValueError, TypeError):
            pass

    def save_theme(self):
        """Save appearance preferences."""
        data = {
            "theme": self.theme_name,
            "accent": self.accent
        }

        try:
            self.settings_file.write_text(
                json.dumps(data, indent=4),
                encoding="utf-8"
            )
        except OSError:
            pass

    def save_theme(self):
        """Save the user's appearance mode and accent color."""
        data = {
            "theme": self.theme_name,
            "accent": self.accent
        }

        try:
            self.settings_file.write_text(
                json.dumps(data, indent=4),
                encoding="utf-8"
            )
        except OSError:
            pass

    def pick_color(self):
        chosen = colorchooser.askcolor(color=self.accent, title='Choose your SYVO color')[1]
        if chosen:
            self.set_theme(chosen)

    @staticmethod
    def make_palette(accent):
        r, g, b = (int(accent[i:i + 2], 16) / 255 for i in (1, 3, 5))
        h, sat, val = colorsys.rgb_to_hsv(r, g, b)

        def hex_hsv(hue, saturation, value):
            rgb = colorsys.hsv_to_rgb(hue, saturation, value)
            return '#' + ''.join(f'{round(c * 255):02X}' for c in rgb)

        return {
            'accent': accent,
            'sidebar': hex_hsv(h, min(.60, max(.35, sat * .65)), .17),
            'sidebar_alt': hex_hsv(h, min(.55, max(.30, sat * .55)), .26),
            'chat': hex_hsv(h, min(.12, sat * .17), .975),
            'input': hex_hsv(h, min(.11, sat * .15), .95),
            'selected': hex_hsv(h, min(.50, max(.25, sat * .55)), .30),
        }

    def apply_theme(self):
        p = self.palette

        # Apply the selected accent to interactive controls
        self.connect_btn.configure(bg=self.accent, fg="#FFFFFF")
        self.new_btn.configure(bg=self.accent, fg="#FFFFFF")
        self.send_btn.configure(bg=self.accent, fg="#FFFFFF")
        self.attach_btn.configure(bg=self.accent, fg="#FFFFFF")

        self.logo.configure(bg=p["header"], fg=p["text"])
        self.username_label.configure(bg=p["header"], fg=p["secondary_text"])
        self.server_label.configure(bg=p["header"], fg=p["secondary_text"])
        self.status.configure(bg=p["header"], fg=p["accent"] if self.connected else p["secondary_text"])

        # Midnight Blue headers and message composer
        self.header.configure(bg=p["header"])
        self.chat_header.configure(bg=p["header"])
        self.composer.configure(bg=p["header"])
        self.composer_inner.configure(bg=p["header"])

        # Conversation header text
        self.chat_title.configure(bg=p["header"], fg=p["text"])

        self.chat_hint.configure(bg=p["header"], fg=p["secondary_text"])

        self.root.configure(bg=p['chat'])
        self.main.configure(bg=p['chat'])
        self.sidebar.configure(bg=p['sidebar'])
        self.sidebar_title.configure(bg=p["sidebar"], fg=p["secondary_text"])
        self.new_row.configure(bg=p['sidebar'])
        self.recipient.configure(bg=p["sidebar_alt"], fg=p["text"], insertbackground=p["text"])
        self.sidebar_help.configure(bg=p["sidebar"], fg=p["secondary_text"])
        self.theme_row.configure(bg=p['sidebar'])
        self.theme_label.configure(
            bg=p["sidebar"], fg=p["secondary_text"], text="PERSONALIZATION")
        self.settings_btn.configure(bg=p["sidebar_alt"], fg=p["text"])
        self.find_people_btn.configure(bg=p["sidebar_alt"], fg=p["text"])
        self.create_group_btn.configure(bg=p["sidebar_alt"], fg=p["text"])
        self.privacy_btn.configure(bg=p["sidebar_alt"], fg=p["text"])
        # Update My Profile colors when switching themes
        self.profile_row.configure(bg=p["sidebar"])
        self.deleted_btn.configure(bg=p["sidebar_alt"], fg=p["text"])
        self.profile_btn.configure(
            bg=p["sidebar_alt"],
            fg=p["text"]
        )

        self.contact_area.configure(bg=p['sidebar'])
        self.right.configure(bg=p['chat'])
        self.chat_holder.configure(bg=p['chat'])
        self.canvas.configure(bg=p['chat'])
        self.message_area.configure(bg=p['chat'])

        input_bg = (
            "#E8EEF5" if self.theme_name == "midnight_light" else "#233A55")

        self.message.configure(
            bg=input_bg, fg=p["text"],
            insertbackground=p["text"], highlightthickness=0, bd=0, relief="flat")

        self.search_label.configure(bg=p['sidebar'], fg=p['secondary_text'])
        self.search_entry.configure(bg=p['sidebar_alt'], fg=p['text'], insertbackground=p['text'])
        self.emoji_btn.configure(bg=p['header'], fg=p['text'])
        self.composer_shell.configure(bg=p['header'])
        self.draw_composer()
        self.status.configure(fg=p['accent'] if self.connected else p['secondary_text'])

        for entry in (self.username, self.host):
            entry.configure(
                bg=p["input"],
                fg=p["text"],
                insertbackground=p["text"],
                disabledforeground=p["secondary_text"],
                highlightthickness=0,
                bd=0
            )

        self.connect_btn.configure(highlightthickness=0, bd=0, relief='flat')
        self.send_btn.configure(highlightthickness=0, bd=0, relief='flat')
        self.new_btn.configure(highlightthickness=0, bd=0, relief='flat')
        self.render_contacts()
        self.render_chat()

    def set_theme(self, color):
        try:
            if len(color) != 7 or not color.startswith('#'):
                return
            int(color[1:], 16)
        except (TypeError, ValueError):
            return
        self.accent = color

        # Keep the selected Dark/Light appearance
        self.palette = self.build_palette()

        # Apply the selected accent color
        self.palette["accent"] = color
        self.palette["outgoing"] = color

        # Refresh the interface
        self.apply_theme()
        self.save_theme()

    def refresh_online_users(self):
        """Request the latest connected users from the server."""
        if self.client and self.connected:
            self.client.request_users()
        else:
            messagebox.showwarning(
                "Not connected",
                "Connect to SYVO before refreshing users."
            )

    def start_discovered_conversation(self, username):
        """Start a conversation with a discovered user."""

        self.recipient.delete(0, "end")
        self.recipient.insert(0, username)

        self.new_conversation()

        # Close Find People after selecting a user
        if hasattr(self, "find_people_list"):
            window = self.find_people_list.winfo_toplevel()
            if window.winfo_exists():
                window.destroy()

    def update_find_people_list(self):
        """Refresh the displayed online users."""

        if not hasattr(self, "find_people_list"):
            return

        if not self.find_people_list.winfo_exists():
            return

        for widget in self.find_people_list.winfo_children():
            widget.destroy()

        if not self.online_users:
            tk.Label(
                self.find_people_list,
                text="No other users are online yet.",
                bg=self.palette["background"],
                fg=self.palette["secondary_text"],
                font=("Helvetica", 11)
            ).pack(pady=30)
        else:
            for username in self.online_users:
                user_btn = tk.Label(
                    self.find_people_list,
                    text="●  " + username + "    →",
                    bg=self.palette["sidebar_alt"],
                    fg=self.palette["text"],
                    font=("Helvetica", 12),
                    anchor="w",
                    padx=12,
                    pady=12,
                    cursor="hand2")
                user_btn.pack(fill="x", pady=5)

                user_btn.bind("<Button-1>", lambda event, name=username:
                self.start_discovered_conversation(name))

    def open_find_people(self):
        """Open the SYVO user discovery window."""

        # Get the latest online users when opening Find People
        if self.client and self.connected:
            self.client.request_users()

        window = tk.Toplevel(self.root)
        window.title("SYVO • Find People")
        window.geometry("420x500")
        window.configure(bg=self.palette["background"])

        tk.Label(
            window,
            text="Find People",
            bg=self.palette["background"],
            fg=self.palette["text"],
            font=("Helvetica", 20, "bold")
        ).pack(anchor="w", padx=24, pady=(24, 8))

        tk.Label(
            window,
            text="Discover people connected to SYVO.",
            bg=self.palette["background"],
            fg=self.palette["secondary_text"],
            font=("Helvetica", 11)
        ).pack(anchor="w", padx=24)

        # Request an updated online users list

        # Refresh Users button (macOS-compatible)
        refresh_btn = tk.Label(
            window,
            text="↻  Refresh Users",
            bg=self.accent,
            fg="#FFFFFF",
            font=("Helvetica", 11, "bold"),
            padx=14,
            pady=12,
            cursor="hand2"
        )

        refresh_btn.pack(fill="x", padx=24, pady=(18, 12))

        refresh_btn.bind(
            "<Button-1>",
            lambda event: self.refresh_online_users()
        )

        # Display currently connected users

        # Container for the online users list
        self.find_people_list = tk.Frame(
            window,
            bg=self.palette["background"]
        )
        self.find_people_list.pack(fill="both", expand=True, padx=24)

        self.update_find_people_list()

    def open_privacy_settings(self):
        """Open SYVO's privacy settings window."""

        window = tk.Toplevel(self.root)
        window.title("SYVO • Privacy Settings")
        window.geometry("400x300")
        window.configure(bg=self.palette["background"])

        title = tk.Label(
            window,
            text="Privacy Settings",
            font=("Helvetica", 20, "bold"),
            bg=self.palette["background"],
            fg=self.palette["text"]
        )
        title.pack(anchor="w", padx=24, pady=(25, 10))

        description = tk.Label(
            window,
            text="Control how other users discover you on SYVO.",
            font=("Helvetica", 11),
            bg=self.palette["background"],
            fg=self.palette["secondary_text"],
            wraplength=340,
            justify="left"
        )
        description.pack(anchor="w", padx=24, pady=(0, 20))

        # Discovery visibility setting
        self.discovery_var = tk.BooleanVar(value=self.discovery_visible)

        def update_discovery_setting():
            """Send the discovery preference to the server."""
            if not self.client or not self.connected:
                self.discovery_var.set(self.discovery_visible)
                messagebox.showwarning(
                    "Not connected",
                    "Connect to SYVO before changing discovery settings."
                )
                return

            visible = self.discovery_var.get()
            self.client.set_discovery(visible)
            print("SYVO Discovery change requested:", visible)

        discovery_toggle = tk.Checkbutton(
            window,
            text="Appear in User Discovery",
            variable=self.discovery_var,
            bg=self.palette["background"],
            fg=self.palette["text"],
            selectcolor=self.palette["sidebar_alt"],
            activebackground=self.palette["background"],
            activeforeground=self.palette["text"],
            font=("Helvetica", 12, "bold"),
            anchor="w",
            command=update_discovery_setting
        )
        discovery_toggle.pack(fill="x", padx=24, pady=(10, 5))

        privacy_note = tk.Label(
            window,
            text="When disabled, other users cannot find you in Find People.",
            bg=self.palette["background"],
            fg=self.palette["secondary_text"],
            font=("Helvetica", 10),
            wraplength=340,
            justify="left"
        )
        privacy_note.pack(anchor="w", padx=24, pady=(0, 15))

    def open_profile(self):
        """Open one profile window at a time."""

        if getattr(self, "profile_window", None) is not None:
            try:
                if self.profile_window.window.winfo_exists():
                    self.profile_window.window.lift()
                    self.profile_window.window.focus_force()
                    return
            except tk.TclError:
                pass

        self.profile_window = ProfileWindow(
            parent=self.root,
            username=self.me,
            palette=self.palette,
            accent=self.accent
        )

    def open_settings(self):
        """Independent, local appearance settings; networking is unchanged."""
        if getattr(self, '_settings_window', None) is not None:
            try:
                if self._settings_window.winfo_exists():
                    self._settings_window.lift()
                    self._settings_window.focus_force()
                    return
            except tk.TclError:
                pass
        window = tk.Toplevel(self.root)
        self._settings_window = window
        window.title('SYVO • Appearance')
        window.geometry("520x680")
        window.minsize(480, 620)
        window.configure(bg=WHITE)
        window.transient(self.root)
        tk.Label(window, text='Appearance', font=('Helvetica', 21, 'bold'), bg=WHITE, fg=INK).pack(anchor='w', padx=26,
                                                                                                   pady=(25, 4))
        tk.Label(window, text='Make SYVO feel like yours. Changes apply instantly.', bg=WHITE,
                 fg=MUTED, font=('Helvetica', 11)).pack(anchor='w', padx=26, pady=(0, 20))

        # SYVO appearance mode selector
        mode_frame = tk.Frame(window, bg=WHITE)
        mode_frame.pack(fill="x", padx=26, pady=(0, 15))

        tk.Label(
            mode_frame,
            text="APPEARANCE MODE",
            bg=WHITE,
            fg=MUTED,
            font=("Helvetica", 10, "bold")
        ).pack(anchor="w", pady=(0, 8))

        mode_choice = tk.StringVar(value=self.theme_name)

        for label, theme_key in [
            ("🌙 Dark", "midnight_dark"),
            ("☀ Light", "midnight_light")
        ]:
            tk.Radiobutton(
                mode_frame,
                text=label,
                variable=mode_choice,
                value=theme_key,
                command=lambda: self.change_appearance(mode_choice.get()),
                bg=WHITE,
                fg=INK,
                selectcolor=WHITE,
                activebackground=WHITE,
                font=("Helvetica", 11)
            ).pack(side="left", padx=(0, 20))

        tk.Label(window, text='CHOOSE A THEME', bg=WHITE, fg=MUTED,
                 font=('Helvetica', 10, 'bold')).pack(anchor='w', padx=26, pady=(0, 8))
        colors = [('Ocean', '#087F82'), ('Midnight', '#2563EB'),
                  ('Lavender', '#8B5CF6'), ('Rose', '#D94683'), ('Sunset', '#EA580C')]
        preview = tk.Frame(window, bg=self.palette['chat'], height=150)
        preview.pack(side='bottom', fill='x', padx=26, pady=(12, 22))
        preview.pack_propagate(False)
        tk.Label(preview, text='LIVE PREVIEW', bg=self.palette['chat'], fg=MUTED,
                 font=('Helvetica', 9, 'bold')).pack(anchor='w', padx=15, pady=(12, 5))
        sample = tk.Label(preview, text='Your SYVO, your colors ✦', bg=self.accent,
                          fg=WHITE, font=('Helvetica', 11), padx=14, pady=10)
        sample.pack(anchor='e', padx=15, pady=8)
        selected_label = tk.Label(window, text='', bg=WHITE, fg=MUTED, font=('Helvetica', 10))
        selected_label.pack(side='bottom', anchor='w', padx=26)

        def refresh_preview():
            preview.configure(bg=self.palette['chat'])
            for child in preview.winfo_children():
                if child is not sample:
                    child.configure(bg=self.palette['chat'])
            sample.configure(bg=self.accent)
            selected_label.configure(text='Current accent: ' + self.accent.upper())

        grid = tk.Frame(window, bg=WHITE)
        grid.pack(fill='x', padx=22)
        theme_tiles = []

        def update_selection():
            for tile, color in theme_tiles:
                tile.configure(bg=INK if self.accent.lower() == color.lower() else WHITE)

        def choose_theme(color):
            self.set_theme(color)
            refresh_preview()
            update_selection()

        for index, (name, color) in enumerate(colors):
            # Labels inside frames avoid macOS native Button colors overriding fg/bg.
            tile = tk.Frame(grid, bg=WHITE, padx=3, pady=3)
            tile.grid(row=index // 3, column=index % 3, padx=4, pady=7, sticky='ew')
            swatch = tk.Label(tile, text='●  ' + name, bg=color, fg=WHITE,
                              font=('Helvetica', 10, 'bold'), padx=12, pady=12,
                              cursor='hand2', takefocus=1)
            swatch.pack(fill='x')
            swatch.bind('<Button-1>', lambda event, c=color: choose_theme(c))
            swatch.bind('<Return>', lambda event, c=color: choose_theme(c))
            swatch.bind('<space>', lambda event, c=color: choose_theme(c))
            theme_tiles.append((tile, color))
            grid.columnconfigure(index % 3, weight=1)

        def custom():
            self.pick_color()
            refresh_preview()
            update_selection()

        custom_btn = tk.Label(window, text='Choose custom color…', bg='#E9EEF4', fg=INK,
                              font=('Helvetica', 11), padx=14, pady=10,
                              cursor='hand2', takefocus=1)
        custom_btn.pack(anchor='w', padx=26, pady=(14, 0))
        custom_btn.bind('<Button-1>', lambda event: custom())
        custom_btn.bind('<Return>', lambda event: custom())
        custom_btn.bind('<space>', lambda event: custom())
        refresh_preview()
        update_selection()

    def add_group_participant(self):
        """Add a username to the temporary group list."""

        username = self.group_participant_var.get().strip()

        # Reject empty usernames.
        if not username:
            return

        # Prevent adding yourself.
        if username == self.me:
            messagebox.showwarning(
                "SYVO Group Chats",
                "You are already included in the group.",
                parent=self.group_window
            )
            return

        # Prevent duplicate participants.
        if username in self.group_participants:
            messagebox.showwarning(
                "SYVO Group Chats",
                "This participant has already been added.",
                parent=self.group_window
            )
            return

        # Maximum 19 participants plus the owner.
        if len(self.group_participants) >= 19:
            messagebox.showwarning(
                "SYVO Group Chats",
                "You have reached the group member limit.",
                parent=self.group_window
            )
            return

        # Add the participant.
        self.group_participants.append(username)
        self.group_members_list.insert(tk.END, username)

        # Update participant count.
        self.group_members_label.configure(
            text=f"Participants ({len(self.group_participants)}/19)"
        )

        # Clear the input.
        self.group_participant_var.set("")
        self.group_participant_entry.focus_set()

    def remove_group_participant(self):
        """Remove a selected participant from the group."""

        # Identify the selected participant.
        selected = self.group_members_list.curselection()

        # Do nothing if nobody is selected.
        if not selected:
            return

        index = selected[0]

        # Remove from the internal Python list.
        self.group_participants.pop(index)

        # Remove from the visible Tkinter list.
        self.group_members_list.delete(index)

        # Update the participant count.
        self.group_members_label.configure(
            text=f"Participants ({len(self.group_participants)}/19)"
        )

    def submit_group_creation(self):
        """Validate group information before submission."""

        group_name = self.group_name_var.get().strip()
        members = self.group_participants.copy()

        # Verify server connection.
        if not self.connected or self.client is None:
            messagebox.showwarning(
                "SYVO Group Chats",
                "Connect to the server first.",
                parent=self.group_window
            )
            return

        # Reject empty group names.
        if not group_name:
            messagebox.showwarning(
                "SYVO Group Chats",
                "Please enter a group name.",
                parent=self.group_window
            )
            return

        # Enforce the group name character limit.
        if len(group_name) > 50:
            messagebox.showwarning(
                "SYVO Group Chats",
                "Group names cannot exceed 50 characters.",
                parent=self.group_window
            )
            return

        # Require at least one additional participant.
        if not members:
            messagebox.showwarning(
                "SYVO Group Chats",
                "Please add at least one participant.",
                parent=self.group_window
            )
            return

        try:
            self.client.create_group(group_name, members)
        except OSError as exc:
            messagebox.showerror("Group creation failed", str(exc))

    def open_create_group(self):
        """Open the SYVO group creation interface."""

        if not self.connected:
            messagebox.showwarning(
                "Not connected",
                "Connect to the server first."
            )
            return

        # Prevent multiple group creation windows.
        existing = getattr(self, "group_window", None)

        if existing is not None and existing.winfo_exists():
            existing.lift()
            existing.focus_set()
            return

        # Create the popup window.
        self.group_window = tk.Toplevel()
        # Store selected group participants
        self.group_participants = []

        self.group_window.title("SYVO — Create Group")
        self.group_window.geometry("420x580")
        self.group_window.resizable(False, False)
        self.group_window.configure(
            bg=self.palette["sidebar_alt"]
        )

        # Window heading.
        tk.Label(
            self.group_window,
            text="Create a Group",
            font=("Helvetica", 22, "bold"),
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"]
        ).pack(pady=(24, 8))

        # Window description.
        tk.Label(
            self.group_window,
            text="Bring your people together.",
            font=("Helvetica", 11),
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"]
        ).pack(pady=(0, 20))

        # SYVO Group Chats — Step 9C.3
        tk.Label(
            self.group_window,
            text="Group Name",
            font=("Helvetica", 12, "bold"),
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"]
        ).pack(anchor="w", padx=24, pady=(10, 6))

        self.group_name_var = tk.StringVar(
            master=self.group_window
        )

        self.group_name_entry = tk.Entry(
            self.group_window,
            textvariable=self.group_name_var,
            font=("Helvetica", 13),
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"],
            insertbackground=self.palette["text"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=self.palette["text"],
            highlightcolor=self.palette["text"]
        )

        self.group_name_entry.pack(
            fill="x",
            padx=24,
            ipady=10
        )

        self.group_name_entry.focus_set()

        # SYVO Group Chats — Step 9C.4

        tk.Label(
            self.group_window,
            text="Add Participants",
            font=("Helvetica", 12, "bold"),
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"]
        ).pack(anchor="w", padx=24, pady=(20, 6))

        # Participant input container
        participant_frame = tk.Frame(
            self.group_window,
            bg=self.palette["sidebar_alt"]
        )

        participant_frame.pack(fill="x", padx=24)

        # Participant username variable
        self.group_participant_var = tk.StringVar(
            master=self.group_window
        )

        # Participant username input
        self.group_participant_entry = tk.Entry(
            participant_frame,
            textvariable=self.group_participant_var,
            font=("Helvetica", 13),
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"],
            insertbackground=self.palette["text"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=self.palette["text"],
            highlightcolor=self.palette["text"]
        )

        self.group_participant_entry.pack(
            side="left",
            fill="x",
            expand=True,
            ipady=10
        )

        # Add participant button
        self.group_add_btn = tk.Label(
            participant_frame,
            text="+ Add",
            font=("Helvetica", 11, "bold"),
            bg=self.palette["text"],
            fg=self.palette["sidebar_alt"],
            padx=14,
            pady=8,
            relief="flat",
            cursor="hand2"
        )

        self.group_add_btn.pack(
            side="right",
            padx=(8, 0),
            fill="y"
        )

        self.group_add_btn.bind(
            "<Button-1>",
            lambda event: self.add_group_participant()
        )

        self.group_participant_entry.bind(
            "<Return>",
            lambda event: self.add_group_participant()
        )

        # Selected participants heading
        self.group_members_label = tk.Label(
            self.group_window,
            text="Participants (0/19)",
            font=("Helvetica", 11, "bold"),
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"]
        )

        self.group_members_label.pack(
            anchor="w",
            padx=24,
            pady=(20, 6)
        )

        # Selected participants list
        self.group_members_list = tk.Listbox(
            self.group_window,
            height=5,
            font=("Helvetica", 12),
            bg=self.palette["sidebar_alt"],
            fg=self.palette["text"],
            selectbackground=self.palette["text"],
            selectforeground=self.palette["sidebar_alt"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=self.palette["text"],
            highlightcolor=self.palette["text"]
        )

        self.group_members_list.pack(
            fill="x",
            padx=24
        )

        # SYVO Group Chats — Remove participant button

        self.group_remove_btn = tk.Label(
            self.group_window,
            text="− Remove Selected",
            font=("Helvetica", 10, "bold"),
            bg=self.palette["text"],
            fg=self.palette["sidebar_alt"],
            padx=12,
            pady=6,
            cursor="hand2"
        )

        self.group_remove_btn.pack(
            anchor="e",
            padx=24,
            pady=(8, 0)
        )

        self.group_remove_btn.bind(
            "<Button-1>",
            lambda event: self.remove_group_participant()
        )

        # SYVO Group Chats — Create Group button

        self.group_create_btn = tk.Label(
            self.group_window,
            text="Create Group",
            font=("Helvetica", 13, "bold"),
            bg=self.palette["text"],
            fg=self.palette["sidebar_alt"],
            padx=16,
            pady=12,
            cursor="hand2"
        )

        self.group_create_btn.pack(
            side="bottom",
            fill="x",
            padx=24,
            pady=24
        )

        self.group_create_btn.bind(
            "<Button-1>",
            lambda event: self.submit_group_creation()
        )

    def new_conversation(self):
        peer = self.recipient.get().strip()
        if not peer:
            return
        if peer == self.me and self.me:
            messagebox.showwarning('Invalid recipient', 'Choose a different username')
            return
        self.restore_chat(peer, select=False)
        if peer not in self.history:
            self.history[peer] = []
            self.contacts.insert(0, peer)
        self.active = peer
        self.unread.pop(peer, None)
        self.recipient.delete(0, 'end')
        self.render_contacts()
        self.render_chat()
        self.message.focus_set()

    def avatar_image(self, username, size):
        """Return a cached circular profile picture, or None for initials."""
        group = self.groups.get(username)
        data = group.get('avatar', '') if group else self.avatars.get(username)
        if not data and group is not None:
            key = (username, size)
            if key not in self.avatar_images:
                image = Image.new('RGBA', (96, 96), (0, 0, 0, 0))
                draw = ImageDraw.Draw(image)
                draw.ellipse((0, 0, 95, 95), fill=self.accent)
                for x, y in ((32, 34), (64, 34)):
                    draw.ellipse((x - 10, y - 10, x + 10, y + 10), fill='white')
                    draw.rounded_rectangle((x - 16, y + 13, x + 16, y + 38), radius=10, fill='white')
                self.avatar_images[key] = ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS),
                                                             master=self.root)
            return self.avatar_images[key]
        if not data:
            return None
        key = (username, size)
        if key not in self.avatar_images:
            try:
                with Image.open(io.BytesIO(base64.b64decode(data, validate=True))) as source:
                    if source.size != (96, 96):
                        return None
                    image = source.convert('RGBA').resize((size, size), Image.Resampling.LANCZOS)
                mask = Image.new('L', (size, size), 0)
                ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
                image.putalpha(mask)
                self.avatar_images[key] = ImageTk.PhotoImage(image, master=self.root)
            except (OSError, ValueError):
                return None
        return self.avatar_images[key]

    def make_message_avatar(self, row, username, bg):
        avatar = tk.Canvas(row, width=30, height=30, bg=bg, highlightthickness=0, bd=0)
        photo = self.avatar_image(username, 28)
        if photo is not None:
            avatar.create_image(15, 15, image=photo)
            avatar.photo = photo
        else:
            avatar.create_oval(1, 1, 29, 29, fill=self.accent, outline='')
            avatar.create_text(15, 15, text=username[:1].upper(), fill=WHITE)
        avatar.pack(side='left', anchor='n', padx=(0, 7))

    def update_account_avatar(self):
        photo = self.avatar_image(self.me, 32) if self.connected else None
        self.status.configure(image=photo or '', compound='left')
        self.status.photo = photo

    def sync_avatars(self):
        """Publish local avatar changes and request pictures for known contacts."""
        try:
            if not self.connected or self.client is None or not self.me:
                return
            key = hashlib.sha256(self.me.encode('utf-8')).hexdigest()
            path = Path.home() / '.syvo_profiles' / key / 'avatar.png'
            try:
                stat = path.stat()
                signature = (stat.st_mtime_ns, stat.st_size)
            except FileNotFoundError:
                signature = None
            if not self.avatar_uploaded or signature != self.local_avatar_signature:
                data = ''
                if signature is not None:
                    with Image.open(path) as source:
                        image = ImageOps.fit(source.convert('RGB'), (96, 96), Image.Resampling.LANCZOS)
                    buffer = io.BytesIO()
                    image.save(buffer, format='PNG')
                    data = base64.b64encode(buffer.getvalue()).decode('ascii')
                self.client.action('set_avatar', data=data)
                self.local_avatar_signature = signature
                self.avatar_uploaded = True
            peers = {p for p in self.contacts if p not in self.groups and not p.startswith('group:')}
            for group in self.groups.values():
                peers.update(group.get('members', []))
            for username in peers - {self.me}:
                current = self.avatars.get(username, '')
                self.client.action('get_avatar', username=username,
                                   version=hashlib.sha256(current.encode('ascii')).hexdigest())
        except (OSError, ValueError):
            pass
        finally:
            self.root.after(2000, self.sync_avatars)

    def render_contacts(self):
        for child in self.contact_area.winfo_children():
            child.destroy()
        query = self.search_var.get().strip().casefold()
        for peer in self.contacts:
            display = self.groups.get(peer, {}).get("name", peer)
            if query and query not in (display + " " + peer).casefold():
                continue
            selected = peer == self.active
            # Adapt contact text colors to Dark and Light Mode
            name_color = self.palette["text"]
            preview_color = self.palette["secondary_text"]
            bg = self.palette['selected'] if selected else self.palette['sidebar']
            row = tk.Frame(self.contact_area, bg=bg, height=66, cursor='hand2')
            row.pack(fill='x', pady=2, padx=8)
            row.pack_propagate(False)
            avatar = tk.Canvas(row, width=38, height=38, bg=bg, highlightthickness=0, bd=0, cursor="hand2")
            photo = self.avatar_image(peer, 36)
            if photo is not None:
                avatar.create_image(19, 19, image=photo)
                avatar.photo = photo
            else:
                avatar.create_oval(1, 1, 37, 37, fill=self.accent, outline="")
                avatar.create_text(19, 19, text="G" if peer in self.groups else peer[:1].upper(), fill=WHITE,
                                   font=("Helvetica", 13, "bold"))
            avatar.pack(side='left', padx=(9, 8), pady=8)
            count = self.unread.get(peer, 0)
            if count:
                badge = tk.Label(row, text=str(min(count, 99)) + ("+" if count > 99 else ""), bg=self.accent, fg=WHITE,
                                 padx=5, pady=2, font=("Helvetica", 9, "bold"))
                badge.pack(side="right", padx=5)
                badge.bind("<Button-1>", lambda e, p=peer: self.select_contact(p))
            menu_btn = tk.Label(row, text="⋮", bg=bg, fg=name_color, cursor="hand2", padx=6,
                                font=("Helvetica", 14, "bold"))
            menu_btn.pack(side="right")
            menu_btn.bind("<Button-1>", lambda e, p=peer: self.conversation_menu(e, p))
            details = tk.Frame(row, bg=bg)
            details.pack(side='left', fill='both', expand=True, pady=9)
            name = tk.Label(details, text=self.groups.get(peer, {}).get("name", peer), bg=bg, fg=name_color,
                            font=('Helvetica', 12, 'bold'), anchor='w')
            name.pack(fill='x')
            preview = self.history[peer][-1]['text'] if self.history[peer] else 'Start a conversation'
            label = tk.Label(details, text=preview[:26], bg=bg, fg=preview_color, font=('Helvetica', 10), anchor='w')
            label.pack(fill='x')
            for widget in (row, avatar, details, name, label):
                widget.bind('<Button-1>', lambda e, p=peer: self.select_contact(p))
                widget.bind('<Button-3>', lambda e, p=peer: self.conversation_menu(e, p))

    def conversation_menu(self, event, peer):
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Mark as read", command=lambda: self.select_contact(peer))
        menu.add_command(label="Delete conversation", command=lambda: self.delete_chat(peer))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def delete_chat(self, peer):
        if peer not in self.history:
            return
        name = self.groups.get(peer, {}).get('name', peer)
        if not messagebox.askyesno('Delete conversation',
                                   f'Move {name} to Recently Deleted? This only affects your chat list.',
                                   parent=self.root):
            return
        self.deleted_chats[peer] = {'name': name, 'messages': self.history.pop(peer),
                                    'unread': self.unread.pop(peer, 0)}
        if peer in self.contacts:
            self.contacts.remove(peer)
        if self.active == peer:
            self.active = None
            self.message.delete('1.0', 'end')
        self.render_contacts()
        self.render_chat()

    def restore_chat(self, peer, select=True):
        record = self.deleted_chats.pop(peer, None)
        if record is None:
            return
        self.history[peer] = record['messages'] + self.history.get(peer, [])
        if peer not in self.contacts:
            self.contacts.insert(0, peer)
        if record['unread']:
            self.unread[peer] = self.unread.get(peer, 0) + record['unread']
        if select:
            self.select_contact(peer)

    def open_deleted_chats(self):
        window = tk.Toplevel(self.root)
        window.title('SYVO • Recently Deleted')
        window.geometry('460x420')
        window.transient(self.root)
        p = self.palette
        window.configure(bg=p['background'])
        tk.Label(window, text='Recently Deleted', bg=p['background'], fg=p['text'],
                 font=('Helvetica', 20, 'bold')).pack(pady=12)
        tk.Label(window, text='Deleted chats are recoverable during this session.', bg=p['background'],
                 fg=p['secondary_text'], wraplength=400).pack(pady=4)
        listing = tk.Listbox(window, bg=p['input'], fg=p['text'], exportselection=False)
        listing.pack(fill='both', expand=True, padx=18, pady=12)
        keys = []

        def refresh():
            keys[:] = reversed(list(self.deleted_chats))
            listing.delete(0, 'end')
            for peer in keys:
                record = self.deleted_chats[peer]
                listing.insert('end', f"{record['name']}  •  {len(record['messages'])} messages")

        def selected():
            selection = listing.curselection()
            return keys[selection[0]] if selection and selection[0] < len(keys) else None

        def restore():
            peer = selected()
            if peer in self.deleted_chats:
                self.restore_chat(peer)
                refresh()

        def purge():
            peer = selected()
            if peer in self.deleted_chats and messagebox.askyesno('Permanently delete',
                                                                  'Remove this local chat history permanently?',
                                                                  parent=window):
                self.deleted_chats.pop(peer, None)
                refresh()

        tk.Button(window, text='Restore', command=restore).pack(fill='x', padx=18, pady=3)
        tk.Button(window, text='Delete Permanently', command=purge).pack(fill='x', padx=18, pady=(3, 12))
        refresh()

    def select_contact(self, peer):
        self.active = peer
        self.unread.pop(peer, None)
        self.render_contacts()
        self.render_chat()

    def add_message(self, peer, sender, text):
        if peer not in self.history:
            self.history[peer] = []
            self.contacts.insert(0, peer)
        self.history[peer].append({'sender': sender, 'text': text, 'date': datetime.now().date().isoformat(),
                                   'time': datetime.now().strftime('%I:%M %p').lstrip('0')})
        self.render_contacts()
        if self.active == peer:
            self.render_chat()

    def render_chat(self):
        for child in self.message_area.winfo_children():
            child.destroy()
        chat_bg = self.palette['chat']
        if not self.active:
            self.chat_title.configure(text='Welcome to SYVO', image='')
            self.chat_hint.configure(text='Your messages, your space')
            tk.Label(self.message_area, text='✦', bg=chat_bg, fg=self.accent,
                     font=('Helvetica', 34, 'bold')).pack(pady=(78, 8))
            tk.Label(self.message_area, text='A better place to connect', bg=chat_bg, fg=self.palette["text"],
                     font=('Helvetica', 19, 'bold')).pack(pady=(0, 8))
            tk.Label(self.message_area, text='Start a conversation using the sidebar, or choose an existing chat.',
                     bg=chat_bg, fg=self.palette["secondary_text"], font=('Helvetica', 11), wraplength=440).pack()
            return

        photo = self.avatar_image(self.active, 36)
        self.chat_title.configure(
            text=('' if photo else '◉  ') + self.groups.get(self.active, {}).get('name', self.active),
            image=photo or '', compound='left', padx=6)
        self.chat_title.photo = photo

        if self.active in self.groups:
            self.chat_hint.configure(text=f"{len(self.groups[self.active]['members'])} members · click title to manage",
                                     fg=self.palette['secondary_text'])
        elif self.active in self.presence_users:
            self.chat_hint.configure(
                text="● Online",
                fg="#40C997"
            )
        else:
            self.chat_hint.configure(
                text="● Offline",
                fg=self.palette["secondary_text"]
            )

        items = self.history[self.active]
        if not items:
            tk.Label(self.message_area, text='Say hello 👋', bg=chat_bg, fg=self.palette["secondary_text"],
                     font=('Helvetica', 12)).pack(pady=75)
        previous_date = None
        for i, msg in enumerate(items):
            day = msg.get('date')
            if day and day != previous_date:
                caption = 'Today' if day == datetime.now().date().isoformat() else day
                tk.Label(self.message_area, text='────  ' + caption + '  ────', bg=chat_bg,
                         fg=self.palette['secondary_text'], font=('Helvetica', 10)).pack(pady=(12, 3))
                previous_date = day
            mine = msg['sender'] == 'me'
            changed = i == 0 or items[i - 1]['sender'] != msg['sender']
            row = tk.Frame(self.message_area, bg=chat_bg)
            row.pack(fill='x', padx=22, pady=(19 if changed else 5, 2))

            if not mine:
                self.make_message_avatar(row, msg['sender'], chat_bg)
            content = tk.Frame(row, bg=chat_bg)
            content.pack(side="right" if mine else "left")
            bubble = MessageBubble(content, text=msg["text"],
                                   background=self.palette["outgoing"] if mine else self.palette["incoming"],
                                   foreground="#FFFFFF" if mine else self.palette["text"], font=("Helvetica", 12))

            bubble.pack(anchor='e' if mine else 'w')
            attachment = msg.get('attachment')
            if attachment:
                self.show_image_preview(content, attachment, mine)

            last_in_group = i == len(items) - 1 or items[i + 1]['sender'] != msg['sender']
            if True:
                meta = tk.Frame(self.message_area, bg=chat_bg)
                meta.pack(fill='x', padx=25)
                tk.Label(meta,
                         text=('You' if mine else msg['sender']) + '  ·  ' + msg['time'] + self.message_status(msg),
                         bg=chat_bg, fg=self.palette["secondary_text"], font=('Helvetica', 9)).pack(
                    side='right' if mine else 'left')
            if msg.get('id'):
                actions = tk.Frame(content, bg=chat_bg)
                actions.pack(anchor='e' if mine else 'w')
                controls = tk.Frame(actions, bg=chat_bg)
                controls.pack(side='left')
                for label, callback in [('☺ React', lambda m=msg: self.react_message(m))] + (
                [('✎ Edit', lambda m=msg: self.edit_message(m))] if mine and not msg.get('attachment') else []) + (
                                       [('↓ Save', lambda m=msg: self.save_attachment(m))] if msg.get(
                                               'attachment') else []):
                    if label == '↓ Save':
                        control = tk.Button(controls, text=label, command=callback,
                                            bg=chat_bg, fg=self.palette['text'],
                                            activebackground=chat_bg, activeforeground=self.palette['text'],
                                            cursor='hand2', padx=6, relief='flat')
                        control.pack(side='left')
                    else:
                        control = tk.Label(controls, text=label, bg=chat_bg, fg=self.palette['text'], cursor='hand2',
                                           padx=6)
                        control.pack(side='left')
                        control.bind('<Button-1>', lambda e, cb=callback: cb())
                if msg.get('reactions'):
                    tk.Label(actions, text='  '.join(f'{k} {v}' for k, v in Counter(msg['reactions'].values()).items()),
                             bg=chat_bg, fg=self.palette['text']).pack(side='left')
                # Keep attachment actions visible so Save is always clickable.
                if not attachment:
                    self.install_hover(content, controls)
        self.root.after_idle(lambda: self.canvas.yview_moveto(1.0))

    def draw_composer(self, event=None):
        shell = self.composer_shell
        w = max(24, shell.winfo_width())
        h = max(36, self.message.winfo_reqheight() + 8)
        if int(shell.cget('height')) != h:
            shell.configure(height=h)
        shell.itemconfigure(self.composer_window, width=max(4, w - 20))
        shell.delete('rounded')
        r = min(15, w / 2, h / 2)
        points = [r, 0, w - r, 0, w, 0, w, r, w, h - r, w, h, w - r, h, r, h, 0, h, 0, h - r, 0, r, 0, 0]
        shell.create_polygon(points, smooth=True, splinesteps=24, fill=self.message.cget('bg'), outline='',
                             tags='rounded')
        shell.tag_lower('rounded')

    def install_hover(self, content, controls):
        # Reserve the action row so revealing controls does not shift messages.
        controls.update_idletasks()
        controls.configure(width=controls.winfo_reqwidth(), height=controls.winfo_reqheight())
        controls.pack_propagate(False)
        children = controls.winfo_children()

        def reveal(event=None):
            for child in children:
                if child.winfo_exists(): child.pack(side='left')

        def hide():
            if not content.winfo_exists(): return
            x, y = content.winfo_pointerxy()
            if content.winfo_rootx() <= x < content.winfo_rootx() + content.winfo_width() and content.winfo_rooty() <= y < content.winfo_rooty() + content.winfo_height(): return
            for child in children:
                if child.winfo_exists(): child.pack_forget()

        def leave(event=None):
            content.after(80, hide)

        def bind_tree(widget):
            widget.bind('<Enter>', reveal, add='+')
            widget.bind('<Leave>', leave, add='+')
            for child in widget.winfo_children(): bind_tree(child)

        bind_tree(content)
        for child in children: child.pack_forget()
        # Right-click provides an alternative to hover.
        content.bind('<Button-3>', reveal, add='+')

    def open_emoji_picker(self):
        existing = getattr(self, 'emoji_window', None)
        if existing is not None and existing.winfo_exists():
            existing.lift();
            return
        win = tk.Toplevel(self.root)
        self.emoji_window = win
        win.title('SYVO • Emoji')
        win.transient(self.root)
        win.configure(bg=self.palette['header'])
        emojis = '😀 😃 😂 🥹 😊 😍 😎 🤔 😭 😅 🙃 😴 😮 😬 😤 ❤️ 💙 💜 👍 👎 🙌 👏 🤝 👋 🎉 ✨ 🔥 💯 ✅ 🚀 🐶 🌙'.split()

        def choose(value):
            self.message.insert('insert', value)
            win.destroy()
            self.message.focus_set()

        for i, value in enumerate(emojis):
            tk.Button(win, text=value, font=('Helvetica', 20), bg=self.palette['input'], fg=self.palette['text'],
                      command=lambda v=value: choose(v), relief='flat').grid(row=i // 8, column=i % 8, padx=2, pady=2,
                                                                             sticky='nsew')
        win.bind('<Escape>', lambda e: win.destroy())

    def show_image_preview(self, row, attachment, mine):
        """Render bounded image thumbnails; retain the ordinary file fallback."""
        try:
            from PIL import Image, ImageTk, ImageOps
            from io import BytesIO
            if Path(attachment['name']).suffix.lower() not in {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'}:
                return
            data = base64.b64decode(attachment['data'], validate=True)
            with Image.open(BytesIO(data)) as source:
                if source.width * source.height > 20_000_000:
                    return
                source.draft('RGB', (320, 240))
                image = ImageOps.exif_transpose(source)
                image.thumbnail((320, 240))
                photo = ImageTk.PhotoImage(image.convert('RGBA'), master=row)
            preview = tk.Label(row, image=photo, bg=self.palette['chat'], bd=0)
            preview.image = photo
            preview.pack(anchor='e' if mine else 'w', pady=4, before=row.winfo_children()[0])
        except Exception:
            # Unsupported or damaged images remain downloadable attachments.
            return

    def connect(self):
        name = self.username.get().strip()
        if not name:
            messagebox.showwarning('Missing username', 'Enter a username first')
            return
        try:
            self.client = MessagingClient(self.host.get().strip(), 5050, name, self.events.put)
            self.me = name
            self.connected = True
            self.avatar_uploaded = False
            self.local_avatar_signature = None
            self.client.request_users()
            self.username.configure(state='disabled')
            self.host.configure(state='disabled')
            # The Connect control is a Label, not a Button; it has no state option.
            for widget in (self.username_label, self.username, self.server_label, self.host, self.connect_btn):
                widget.pack_forget()
            self.status.configure(text=f'● Connected as {name}', fg=self.accent)
        except OSError as exc:
            messagebox.showerror('Connection failed', str(exc))

    def on_message_enter(self, event):
        if event.state & 0x0001:
            return None  # Shift+Enter inserts a newline

        self.send()
        return "break"

    def resize_composer(self, event=None):
        """Resize to 1–4 displayed lines, including automatic word wrapping."""
        if not self.message.winfo_exists():
            return
        self.message.update_idletasks()
        # Text.count returns the number of display-line transitions; add one
        # for the first line.  This also handles Shift+Enter line breaks.
        result = self.message.count('1.0', 'end-1c', 'displaylines')
        lines = 1 + (result[0] if result else 0)
        lines = max(1, min(4, lines))
        if int(self.message.cget('height')) != lines:
            self.message.configure(height=lines)
            self.draw_composer()

    def on_composer_modified(self, event=None):
        if self.message.edit_modified():
            self.message.edit_modified(False)
            self.message.after_idle(self.resize_composer)

    def send(self):
        if not self.client or not self.connected:
            messagebox.showwarning('Not connected', 'Connect to the server first')
            return
        if not self.active:
            messagebox.showwarning('No conversation', 'Choose a conversation first')
            return
        text = self.message.get("1.0", "end-1c").strip()
        if not text:
            return
        try:
            self.client.send_message(self.active, text)
            self.message.delete("1.0", "end")
            self.message.configure(height=1)
        except OSError as exc:
            messagebox.showerror('Send failed', str(exc))

    def process_events(self):
        try:
            while True:
                event = self.events.get_nowait()
                kind = event.get('type')
                if kind == 'message':
                    sender = event.get('from', 'Unknown')
                    peer = 'group:' + event['group_id'] if event.get('group_id') else (
                        event.get('to') if sender == self.me else sender)
                    was_deleted = peer in self.deleted_chats
                    self.restore_chat(peer, select=False)
                    if peer not in self.history:
                        self.history[peer] = []
                        self.contacts.insert(0, peer)
                    attachment = event.get('attachment')
                    text = event.get('text', '') + (('\n📎 ' + attachment['name']) if attachment else '')
                    msg = {'sender': 'me' if sender == self.me else sender, 'text': text.strip(),
                           'date': datetime.now().date().isoformat(), 'time': datetime.now().strftime('%I:%M %p'),
                           'id': event.get('id'), 'attachment': attachment}
                    self.history[peer].append(msg)
                    if sender != self.me and msg['id']:
                        try:
                            self.client.action('delivered', id=msg['id'])
                        except OSError:
                            pass
                    if self.active is None and not was_deleted: self.active = peer
                    if sender != self.me and self.active != peer:
                        self.unread[peer] = self.unread.get(peer, 0) + 1
                    self.render_contacts()
                    if self.active == peer: self.render_chat()
                elif kind == 'avatar':
                    username = event.get('username')
                    data = event.get('data', '')
                    if isinstance(username, str) and isinstance(data, str):
                        if self.avatars.get(username, '') != data:
                            self.avatars[username] = data
                            self.avatar_images = {k: v for k, v in self.avatar_images.items() if k[0] != username}
                            self.update_account_avatar()
                            self.render_contacts()
                            self.render_chat()
                elif kind == 'group_created':
                    peer = 'group:' + event['group_id']
                    new = peer not in self.groups
                    self.avatar_images = {k: v for k, v in self.avatar_images.items() if k[0] != peer}
                    self.groups[peer] = event
                    if peer not in self.history and peer not in self.deleted_chats:
                        self.history[peer] = []
                        self.contacts.insert(0, peer)
                    if new and event.get('owner') == self.me:
                        self.active = peer
                        window = getattr(self, 'group_window', None)
                        if window is not None and window.winfo_exists(): window.destroy()
                    self.render_contacts();
                    self.render_chat()
                elif kind == 'group_removed':
                    peer = 'group:' + event['group_id']
                    self.unread.pop(peer, None)
                    self.avatar_images = {k: v for k, v in self.avatar_images.items() if k[0] != peer}
                    self.groups.pop(peer, None);
                    self.history.pop(peer, None)
                    self.deleted_chats.pop(peer, None)
                    if peer in self.contacts: self.contacts.remove(peer)
                    if self.active == peer: self.active = None
                    self.render_contacts();
                    self.render_chat()
                elif kind in ('receipt', 'edit', 'react'):
                    for items in list(self.history.values()) + [r['messages'] for r in self.deleted_chats.values()]:
                        for msg in items:
                            if msg.get('id') == event.get('id'):
                                if kind == 'receipt':
                                    msg.update({k: event[k] for k in ('delivered', 'read', 'total')})
                                elif kind == 'edit':
                                    msg.update(text=event['text'], edited=True)
                                else:
                                    msg['reactions'] = event['reactions']
                    self.render_contacts();
                    self.render_chat()
                elif kind == 'error':
                    messagebox.showwarning('SYVO', event.get('text', 'Request failed'))

                elif kind == 'users_list':
                    self.online_users = event.get('users', [])
                    print("SYVO online users:", self.online_users)
                    self.update_find_people_list()
                    self.render_chat()


                elif kind == 'presence_list':
                    self.presence_users = event.get('users', [])
                    self.render_chat()



                elif kind == 'discovery_updated':
                    self.discovery_visible = event.get('visible', False)

                    if hasattr(self, 'discovery_var'):
                        self.discovery_var.set(self.discovery_visible)

                    print(
                        "SYVO Discovery confirmed:",
                        self.discovery_visible
                    )


                elif kind == 'info':
                    info = str(event.get('text', ''))
                    if 'Disconnected from server' in info:
                        self.connected = False
                        self.update_account_avatar()
                        self.status.configure(text='● Disconnected', fg='#BD5555')
                    elif info.startswith('Connected as '):
                        self.status.configure(text='● ' + info, fg=self.accent)
                    else:
                        self.chat_hint.configure(text=info[:45])
        except Empty:
            pass
        self.refresh_read_receipts()
        self.root.after(100, self.process_events)

    def refresh_read_receipts(self):
        """Acknowledge incoming messages in the active, focused chat."""
        if not self.connected or self.client is None or not self.active:
            return
        if self.root.state() not in ('normal', 'zoomed') or not self.root.winfo_viewable():
            return
        focused = self.root.focus_get()
        if focused is None or focused.winfo_toplevel() != self.root:
            return
        for msg in self.history.get(self.active, []):
            message_id = msg.get('id')
            if msg.get('sender') == 'me' or not message_id or message_id in self.read_sent:
                continue
            try:
                self.client.action('read', id=message_id)
                self.read_sent.add(message_id)
            except OSError:
                return

    def close(self):
        if self.client:
            self.client.close()
        self.root.destroy()

    def message_status(self, msg):
        status = ' · Edited' if msg.get('edited') else ''
        if msg['sender'] == 'me' and msg.get('id'):
            total = msg.get('total', 1)
            if msg.get('read'):
                status += f" · ✓✓ Read {msg['read']}/{total}" if total > 1 else " · ✓✓ Read"
            elif msg.get('delivered'):
                status += f" · ✓✓ Delivered {msg['delivered']}/{total}" if total > 1 else " · ✓✓ Delivered"
            else:
                status += ' · ✓ Sent'
        return status

    def request_action(self, kind, **fields):
        if not self.connected or not self.client:
            messagebox.showwarning('SYVO', 'Connect first');
            return
        try:
            self.client.action(kind, **fields)
        except OSError as exc:
            messagebox.showerror('SYVO', str(exc))

    def manage_group(self):
        group = self.groups.get(self.active)
        if not group:
            return
        if self.me not in group['members']:
            return
        window = tk.Toplevel(self.root)
        window.title('Manage group')
        window.transient(self.root)
        gid = group['group_id']
        tk.Label(window, text=group['name'], font=('Helvetica', 16, 'bold')).pack(padx=24, pady=12)

        def edit_members():
            current = self.groups.get('group:' + gid, group)
            value = simpledialog.askstring('Group members', 'Enter comma-separated usernames (include yourself):',
                                           initialvalue=', '.join(current['members']), parent=window)
            if value is not None:
                self.request_action('group_members', group_id=gid,
                                    members=[n.strip() for n in value.split(',') if n.strip()])
                window.destroy()

        def change_picture():
            filename = filedialog.askopenfilename(parent=window, filetypes=[('Images', '*.png *.jpg *.jpeg')])
            if not filename:
                return
            try:
                with Image.open(filename) as source:
                    if source.width * source.height > 40_000_000:
                        raise ValueError('Choose an image smaller than 40 megapixels.')
                    image = ImageOps.fit(ImageOps.exif_transpose(source).convert('RGB'), (96, 96),
                                         Image.Resampling.LANCZOS)
                buffer = io.BytesIO()
                image.save(buffer, format='PNG')
                self.request_action('set_group_avatar', group_id=gid,
                                    data=base64.b64encode(buffer.getvalue()).decode('ascii'))
                window.destroy()
            except (OSError, ValueError) as exc:
                messagebox.showerror('Group picture', str(exc), parent=window)

        def remove_picture():
            self.request_action('set_group_avatar', group_id=gid, data='')
            window.destroy()

        for label, callback in [('Change group picture', change_picture), ('Remove group picture', remove_picture),
                                ('Manage members', edit_members)]:
            tk.Button(window, text=label, command=callback).pack(fill='x', padx=24, pady=6)

    def react_message(self, msg):
        choices = ['👍', '❤️', '😂', '🔥', '😮', '😢']
        window = tk.Toplevel(self.root);
        window.title('React')
        for emoji in choices:
            def choose(e=emoji):
                self.request_action('react', id=msg['id'], emoji=e);
                window.destroy()

            tk.Button(window, text=emoji, command=choose).pack(side='left', padx=4, pady=12)

    def edit_message(self, msg):
        value = simpledialog.askstring('Edit message', 'Message:', initialvalue=msg['text'], parent=self.root)
        if value and value.strip(): self.request_action('edit', id=msg['id'], text=value.strip())

    def attach_file(self):
        if not self.connected or not self.active:
            messagebox.showwarning('SYVO', 'Connect and select a conversation first');
            return
        filename = filedialog.askopenfilename(parent=self.root)
        if not filename: return
        try:
            path = Path(filename)
            with path.open('rb') as stream:
                data = stream.read(3 * 1024 * 1024 + 1)
            if not 0 < len(data) <= 3 * 1024 * 1024: raise ValueError('Choose a nonempty file up to 3 MiB.')
            self.request_action('message', to=self.active, text='',
                                attachment={'name': path.name, 'data': base64.b64encode(data).decode('ascii')})
        except (OSError, ValueError) as exc:
            messagebox.showerror('Attachment', str(exc))

    def save_attachment(self, msg):
        """Save a received attachment to a location selected by the user."""
        try:
            attachment = msg['attachment']
            name = Path(attachment['name']).name
            data = base64.b64decode(attachment['data'], validate=True)
            downloads = Path.home() / 'Downloads'
            path = filedialog.asksaveasfilename(
                title='Save SYVO attachment',
                initialdir=str(downloads if downloads.is_dir() else Path.home()),
                initialfile=name,
                defaultextension=Path(name).suffix,
                parent=self.root,
            )
            if not path:
                return
            Path(path).write_bytes(data)
            messagebox.showinfo('Attachment saved', f'File saved to:\n{path}', parent=self.root)
        except (OSError, ValueError, KeyError, TypeError, tk.TclError) as exc:
            messagebox.showerror('Attachment save failed', str(exc), parent=self.root)
