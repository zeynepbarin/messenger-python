# gui.py - Graphical IRC Chat Client built on top of client.py
# Usage:  python3 gui.py               -> connect to localhost
#         python3 gui.py 192.168.0.12  -> connect to server on another machine
import socket
import threading
import sys
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, simpledialog
from datetime import datetime

# Direkt aus eurer client.py importiert:
from client import SERVER_PORT, CHANNEL, send_line

DEFAULT_SERVER = "localhost"
if len(sys.argv) > 1:
    DEFAULT_SERVER = sys.argv[1]


class IRCClientGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Socket Chat")
        self.root.geometry("800x610")
        self.root.configure(bg="#1e1e2e")

        self.client_socket = None
        self.nickname = ""
        self.pending_nick = ""
        self.online_users = []

        # Chat state:
        # chat_id: "#general" | "<username>" | "grp:<group_name>"
        self.active_chat = CHANNEL
        self.chat_histories = {CHANNEL: []}
        self.unread_chats = set()

        # Private groups: group_name -> set of member nicknames (including self)
        self.groups = {}

        # Currently selected message for reply: {"sender": str, "body": str} or None
        self.reply_target = None
        self.msg_counter = 0

        self.build_login_screen()
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    # --- 1. LOGIN SCREEN ---
    def build_login_screen(self):
        self.login_frame = tk.Frame(self.root, bg="#1e1e2e")
        self.login_frame.pack(expand=True)

        tk.Label(
            self.login_frame, text="Socket Chat",
            font=("Helvetica", 22, "bold"), fg="#89b4fa", bg="#1e1e2e"
        ).pack(pady=(0, 6))

        tk.Label(
            self.login_frame, text="RFC 2812 Subset (NICK, PRIVMSG, NAMES, QUIT)",
            font=("Helvetica", 10), fg="#a6adc8", bg="#1e1e2e"
        ).pack(pady=(0, 22))

        tk.Label(
            self.login_frame, text="Connection Mode:",
            font=("Helvetica", 11, "bold"), fg="#cdd6f4", bg="#1e1e2e", anchor="w"
        ).pack(fill=tk.X, pady=(0, 4))

        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Dark.TCombobox",
            fieldbackground="#313244",
            background="#313244",
            foreground="#cdd6f4",
            arrowcolor="#89b4fa",
            bordercolor="#313244",
            lightcolor="#313244",
            darkcolor="#313244",
            padding=6
        )
        style.map(
            "Dark.TCombobox",
            fieldbackground=[("readonly", "#313244")],
            foreground=[("readonly", "#cdd6f4")],
            selectbackground=[("readonly", "#313244")],
            selectforeground=[("readonly", "#cdd6f4")]
        )

        self.conn_options = ["Localhost (This PC)", "Server IP (Network / WLAN)"]
        self.conn_mode_var = tk.StringVar()
        self.conn_combo = ttk.Combobox(
            self.login_frame,
            textvariable=self.conn_mode_var,
            values=self.conn_options,
            state="readonly",
            font=("Helvetica", 11),
            width=25,
            style="Dark.TCombobox"
        )
        self.conn_combo.pack(pady=(0, 12))
        self.conn_combo.bind("<<ComboboxSelected>>", self.on_conn_mode_change)

        self.host_label = tk.Label(
            self.login_frame, text="Server IP Address:",
            font=("Helvetica", 11, "bold"), fg="#cdd6f4", bg="#1e1e2e", anchor="w"
        )
        self.host_label.pack(fill=tk.X, pady=(0, 4))

        self.host_entry = tk.Entry(
            self.login_frame, font=("Helvetica", 12), width=26,
            bg="#313244", fg="#cdd6f4", insertbackground="white", relief="flat",
            disabledbackground="#252636", disabledforeground="#7f849c"
        )
        self.host_entry.pack(ipady=6, pady=(0, 14))

        if DEFAULT_SERVER != "localhost":
            self.conn_combo.current(1)
            self.host_entry.insert(0, DEFAULT_SERVER)
        else:
            self.conn_combo.current(0)
            self.host_entry.insert(0, "localhost")
            self.host_entry.config(state="disabled")

        tk.Label(
            self.login_frame, text="Nickname (no spaces):",
            font=("Helvetica", 11, "bold"), fg="#cdd6f4", bg="#1e1e2e", anchor="w"
        ).pack(fill=tk.X, pady=(0, 4))

        self.nick_entry = tk.Entry(
            self.login_frame, font=("Helvetica", 12), width=26,
            bg="#313244", fg="#cdd6f4", insertbackground="white", relief="flat"
        )
        self.nick_entry.pack(ipady=6, pady=(0, 18))
        self.nick_entry.focus()
        self.nick_entry.bind("<Return>", lambda e: self.connect_to_server())

        tk.Button(
            self.login_frame, text="Connect", font=("Helvetica", 12, "bold"),
            bg="#89b4fa", fg="#11111b", activebackground="#74c7ec",
            relief="flat", padx=28, pady=7, cursor="hand2",
            command=self.connect_to_server
        ).pack()

    def on_conn_mode_change(self, event=None):
        if self.conn_combo.current() == 0:
            self.host_entry.config(state="normal")
            self.host_entry.delete(0, tk.END)
            self.host_entry.insert(0, "localhost")
            self.host_entry.config(state="disabled")
            self.nick_entry.focus()
        else:
            self.host_entry.config(state="normal")
            if self.host_entry.get().strip() == "localhost":
                self.host_entry.delete(0, tk.END)
            self.host_entry.focus()

    def send_irc(self, line):
        # Nutzt direkt send_line() aus client.py
        if self.client_socket:
            send_line(self.client_socket, line)

    def connect_to_server(self):
        if self.conn_combo.current() == 0:
            host = "localhost"
        else:
            host = self.host_entry.get().strip()
            if not host:
                messagebox.showwarning("Missing Server IP", "Please enter the Server IP address.")
                self.host_entry.focus()
                return

        nick = self.nick_entry.get().strip()

        if not nick or " " in nick:
            messagebox.showwarning("Invalid Nickname", "Please enter a nickname without spaces.")
            return

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((host, SERVER_PORT))
            sock.settimeout(None)
            self.client_socket = sock
        except OSError as e:
            messagebox.showerror("Connection Error", f"Could not connect to {host}:{SERVER_PORT}\n{e}")
            return

        self.nickname = nick
        self.pending_nick = nick

        self.login_frame.destroy()
        self.build_chat_screen(host)

        threading.Thread(target=self.receive_loop, daemon=True).start()

        try:
            self.send_irc(f"NICK {nick}")
            self.send_irc(f"NAMES {CHANNEL}")
        except OSError:
            pass

    # --- 2. MAIN CHAT UI ---
    def build_chat_screen(self, host):
        self.root.title(f"Socket Chat — {self.nickname} ({host}:{SERVER_PORT})")

        container = tk.Frame(self.root, bg="#1e1e2e")
        container.pack(fill=tk.BOTH, expand=True)

        # LEFT SIDEBAR
        sidebar = tk.Frame(container, width=230, bg="#181825")
        sidebar.pack(side=tk.LEFT, fill=tk.Y)
        sidebar.pack_propagate(False)

        profile_bar = tk.Frame(sidebar, bg="#11111b", pady=12, padx=12)
        profile_bar.pack(fill=tk.X)

        self.profile_label = tk.Label(
            profile_bar, text=f"● {self.nickname}",
            font=("Helvetica", 12, "bold"), fg="#a6e3a1", bg="#11111b", anchor="w"
        )
        self.profile_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        nick_btn = tk.Label(
            profile_bar, text=" /nick ", font=("Helvetica", 9, "bold"),
            bg="#313244", fg="#f9e2af", cursor="hand2", pady=2
        )
        nick_btn.pack(side=tk.RIGHT)
        nick_btn.bind("<Button-1>", lambda e: self.change_nickname_dialog())

        # Section header + "+ Group" button
        section_bar = tk.Frame(sidebar, bg="#181825")
        section_bar.pack(fill=tk.X, padx=12, pady=(12, 6))

        tk.Label(
            section_bar, text="CHATS & GROUPS",
            font=("Helvetica", 9, "bold"), fg="#7f849c", bg="#181825", anchor="w"
        ).pack(side=tk.LEFT)

        new_grp_btn = tk.Label(
            section_bar, text=" + Group ", font=("Helvetica", 9, "bold"),
            bg="#313244", fg="#89b4fa", cursor="hand2", pady=1
        )
        new_grp_btn.pack(side=tk.RIGHT)
        new_grp_btn.bind("<Button-1>", lambda e: self.open_create_group_dialog())

        self.chat_listbox = tk.Listbox(
            sidebar, bg="#181825", fg="#cdd6f4",
            selectbackground="#313244", selectforeground="#89b4fa",
            font=("Helvetica", 11), relief="flat", highlightthickness=0,
            activestyle="none", bd=0
        )
        self.chat_listbox.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))
        self.chat_listbox.bind("<<ListboxSelect>>", self.on_select_chat)
        self.listbox_targets = []

        # RIGHT CHAT PANEL
        right_panel = tk.Frame(container, bg="#1e1e2e")
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        header = tk.Frame(right_panel, bg="#181825", pady=10, padx=14)
        header.pack(fill=tk.X)

        self.header_label = tk.Label(
            header, text=f"{CHANNEL}  (Public Channel)",
            font=("Helvetica", 13, "bold"), fg="#cdd6f4", bg="#181825", anchor="w"
        )
        self.header_label.pack(side=tk.LEFT)

        self.leave_grp_btn = tk.Label(
            header, text=" Leave Group ", font=("Helvetica", 9, "bold"),
            bg="#313244", fg="#f38ba8", cursor="hand2", pady=2
        )
        self.leave_grp_btn.bind("<Button-1>", lambda e: self.leave_current_group())

        self.chat_area = scrolledtext.ScrolledText(
            right_panel, wrap=tk.WORD, state="disabled",
            font=("Helvetica", 11), bg="#1e1e2e", fg="#cdd6f4",
            relief="flat", highlightthickness=0, bd=0,
            padx=14, pady=12, cursor="arrow"
        )
        self.chat_area.pack(fill=tk.BOTH, expand=True)

        # WhatsApp-style alignment & bubble styling
        self.chat_area.tag_config(
            "self_msg",
            justify="right",
            foreground="#89dceb",
            background="#263248",
            lmargin1=140,
            lmargin2=140,
            rmargin=10,
            spacing1=2,
            spacing3=4
        )
        self.chat_area.tag_config(
            "self_quote",
            justify="right",
            foreground="#94e2d5",
            background="#1f293b",
            font=("Helvetica", 9, "italic"),
            lmargin1=140,
            lmargin2=140,
            rmargin=10,
            spacing1=4,
            spacing3=1
        )
        self.chat_area.tag_config(
            "incoming_msg",
            justify="left",
            foreground="#cdd6f4",
            background="#2a2b3d",
            lmargin1=10,
            lmargin2=10,
            rmargin=140,
            spacing1=2,
            spacing3=4
        )
        self.chat_area.tag_config(
            "incoming_quote",
            justify="left",
            foreground="#a6adc8",
            background="#222333",
            font=("Helvetica", 9, "italic"),
            lmargin1=10,
            lmargin2=10,
            rmargin=140,
            spacing1=4,
            spacing3=1
        )
        self.chat_area.tag_config(
            "system",
            justify="center",
            foreground="#a6e3a1",
            font=("Helvetica", 10, "italic"),
            spacing1=5,
            spacing3=5
        )
        self.chat_area.tag_config(
            "error",
            justify="center",
            foreground="#f38ba8",
            font=("Helvetica", 10, "bold"),
            spacing1=5,
            spacing3=5
        )

        # REPLY PREVIEW BAR (hidden by default, shown when replying)
        self.reply_bar = tk.Frame(right_panel, bg="#262738", pady=6, padx=12)
        self.reply_bar_label = tk.Label(
            self.reply_bar, text="", font=("Helvetica", 10, "italic"),
            fg="#f9e2af", bg="#262738", anchor="w"
        )
        self.reply_bar_label.pack(side=tk.LEFT, fill=tk.X, expand=True)

        cancel_reply_btn = tk.Label(
            self.reply_bar, text=" ✕ ", font=("Helvetica", 11, "bold"),
            bg="#313244", fg="#f38ba8", cursor="hand2"
        )
        cancel_reply_btn.pack(side=tk.RIGHT)
        cancel_reply_btn.bind("<Button-1>", lambda e: self.clear_reply())

        # INPUT BAR
        input_bar = tk.Frame(right_panel, bg="#181825", pady=10, padx=12)
        input_bar.pack(fill=tk.X)

        self.msg_entry = tk.Entry(
            input_bar, font=("Helvetica", 12),
            bg="#313244", fg="#cdd6f4", insertbackground="white", relief="flat"
        )
        self.msg_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=7, padx=(0, 8))
        self.msg_entry.focus()
        self.msg_entry.bind("<Return>", lambda e: self.send_message())
        self.msg_entry.bind("<Escape>", lambda e: self.clear_reply())

        tk.Button(
            input_bar, text="Send", font=("Helvetica", 11, "bold"),
            bg="#89b4fa", fg="#11111b", activebackground="#74c7ec",
            relief="flat", padx=18, pady=6, cursor="hand2",
            command=self.send_message
        ).pack(side=tk.RIGHT)

        self.refresh_sidebar()

    # --- 3. GROUP CREATION & MANAGEMENT ---
    def open_create_group_dialog(self):
        other_users = sorted([u for u in self.online_users if u != self.nickname])
        if not other_users:
            messagebox.showinfo("No Users Online", "There are no other online users to add to a group yet.")
            return

        dlg = tk.Toplevel(self.root)
        dlg.title("Create Private Group")
        dlg.geometry("330x380")
        dlg.configure(bg="#1e1e2e")
        dlg.transient(self.root)
        dlg.grab_set()

        tk.Label(
            dlg, text="Group Name:", font=("Helvetica", 11, "bold"),
            fg="#cdd6f4", bg="#1e1e2e", anchor="w"
        ).pack(fill=tk.X, padx=18, pady=(16, 4))

        name_entry = tk.Entry(
            dlg, font=("Helvetica", 11),
            bg="#313244", fg="#cdd6f4", insertbackground="white", relief="flat"
        )
        name_entry.pack(fill=tk.X, padx=18, ipady=5)
        name_entry.focus()

        tk.Label(
            dlg, text="Select Members:", font=("Helvetica", 11, "bold"),
            fg="#cdd6f4", bg="#1e1e2e", anchor="w"
        ).pack(fill=tk.X, padx=18, pady=(14, 6))

        list_frame = tk.Frame(dlg, bg="#181825")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=18)

        check_vars = {}
        for user in other_users:
            var = tk.BooleanVar(value=False)
            check_vars[user] = var
            cb = tk.Checkbutton(
                list_frame, text=f"  @ {user}", variable=var,
                font=("Helvetica", 11), fg="#cdd6f4", bg="#181825",
                selectcolor="#313244", activebackground="#181825",
                activeforeground="#89b4fa", anchor="w"
            )
            cb.pack(fill=tk.X, padx=10, pady=4)

        def create_group():
            raw_name = name_entry.get().strip().replace("|", "-")
            if not raw_name:
                messagebox.showwarning("Missing Name", "Please enter a group name.", parent=dlg)
                return
            selected = [u for u, v in check_vars.items() if v.get()]
            if not selected:
                messagebox.showwarning("No Members", "Please select at least one member.", parent=dlg)
                return

            members = set(selected) | {self.nickname}
            self.groups[raw_name] = members
            chat_id = f"grp:{raw_name}"
            self.chat_histories.setdefault(chat_id, [])

            ts = datetime.now().strftime("%H:%M")
            members_csv = ",".join(sorted(members))

            for member in selected:
                try:
                    self.send_irc(f"PRIVMSG {member} :[GRP_INIT|{raw_name}|{members_csv}]")
                except OSError:
                    pass

            self.store_entry(chat_id, {
                "sender": None,
                "body": f"*** Group '{raw_name}' created ({', '.join(sorted(members))})",
                "ts": ts,
                "quote": None,
                "type": "system",
            })

            dlg.destroy()
            self.switch_to_chat(chat_id)

        tk.Button(
            dlg, text="Create Group", font=("Helvetica", 11, "bold"),
            bg="#89b4fa", fg="#11111b", relief="flat", padx=20, pady=6,
            cursor="hand2", command=create_group
        ).pack(pady=14)

    def leave_current_group(self):
        if not self.active_chat.startswith("grp:"):
            return
        group_name = self.active_chat[4:]
        members = self.groups.get(group_name, set())

        for member in members:
            if member != self.nickname:
                try:
                    self.send_irc(f"PRIVMSG {member} :[GRP_LEAVE|{group_name}]")
                except OSError:
                    pass

        self.groups.pop(group_name, None)
        self.chat_histories.pop(self.active_chat, None)
        self.unread_chats.discard(self.active_chat)
        self.switch_to_chat(CHANNEL)

    # --- 4. REPLY SELECTION & PREVIEW ---
    def format_quote_for_display(self, quote_str):
        if quote_str and quote_str.startswith(f"{self.nickname}: "):
            return "You: " + quote_str[len(self.nickname) + 2:]
        return quote_str

    def set_reply(self, sender, body):
        self.reply_target = {"sender": sender, "body": body}
        display_sender = "You" if sender == self.nickname else sender
        short_body = body if len(body) <= 55 else body[:52] + "..."
        self.reply_bar_label.config(text=f"↩ Replying to {display_sender}: \"{short_body}\"")
        if not self.reply_bar.winfo_ismapped():
            self.reply_bar.pack(fill=tk.X, before=self.msg_entry.master)
        self.root.after(10, self.msg_entry.focus_set)

    def clear_reply(self):
        self.reply_target = None
        if self.reply_bar.winfo_ismapped():
            self.reply_bar.pack_forget()
        self.msg_entry.focus_set()

    # --- 5. SIDEBAR & CHAT SWITCHING ---
    def refresh_sidebar(self):
        self.chat_listbox.delete(0, tk.END)
        self.listbox_targets = []

        # 1. Public Channel
        badge = "● " if CHANNEL in self.unread_chats else "  "
        self.chat_listbox.insert(tk.END, f"{badge}{CHANNEL}")
        self.listbox_targets.append(CHANNEL)

        # 2. Private Groups
        for grp_name in sorted(self.groups.keys()):
            chat_id = f"grp:{grp_name}"
            badge = "● " if chat_id in self.unread_chats else "  "
            self.chat_listbox.insert(tk.END, f"{badge}# {grp_name}")
            self.listbox_targets.append(chat_id)

        # 3. Direct Messages (Online Users)
        for user in sorted(self.online_users):
            if user == self.nickname:
                continue
            badge = "● " if user in self.unread_chats else "  "
            self.chat_listbox.insert(tk.END, f"{badge}@ {user}")
            self.listbox_targets.append(user)

        if self.active_chat in self.listbox_targets:
            idx = self.listbox_targets.index(self.active_chat)
            self.chat_listbox.selection_set(idx)

    def render_entry_to_widget(self, entry):
        etype = entry["type"]
        if etype in ("system", "error"):
            self.chat_area.insert(tk.END, f"{entry['body']}\n", etype)
            return

        self.msg_counter += 1
        click_tag = f"msg_click_{self.msg_counter}"
        sender = entry["sender"]
        body = entry["body"]
        ts = entry["ts"]
        display_quote = self.format_quote_for_display(entry.get("quote"))

        if etype == "self":
            if display_quote:
                self.chat_area.insert(tk.END, f"  ↩ {display_quote}  \n", ("self_quote", click_tag))
            self.chat_area.insert(tk.END, f"  {body}  [{ts}]  \n", ("self_msg", click_tag))
        else:
            if display_quote:
                self.chat_area.insert(tk.END, f"  ↩ {display_quote}  \n", ("incoming_quote", click_tag))
            if self.active_chat == CHANNEL or self.active_chat.startswith("grp:"):
                line_text = f"  [{ts}] {sender}: {body}  \n"
            else:
                line_text = f"  [{ts}] {body}  \n"
            self.chat_area.insert(tk.END, line_text, ("incoming_msg", click_tag))

        self.chat_area.tag_bind(
            click_tag, "<Button-1>",
            lambda e, s=sender, b=body: (self.set_reply(s, b), "break")[1]
        )
        self.chat_area.tag_bind(
            click_tag, "<Enter>",
            lambda e: self.chat_area.config(cursor="hand2")
        )
        self.chat_area.tag_bind(
            click_tag, "<Leave>",
            lambda e: self.chat_area.config(cursor="arrow")
        )

    def switch_to_chat(self, target):
        self.clear_reply()
        self.active_chat = target
        self.unread_chats.discard(target)
        self.chat_histories.setdefault(target, [])

        if target == CHANNEL:
            self.header_label.config(text=f"{CHANNEL}  (Public Channel)")
            self.leave_grp_btn.pack_forget()
        elif target.startswith("grp:"):
            grp_name = target[4:]
            members = sorted(self.groups.get(grp_name, []))
            self.header_label.config(text=f"# {grp_name}  ({', '.join(members)})")
            self.leave_grp_btn.pack(side=tk.RIGHT)
        else:
            self.header_label.config(text=f"Direct Chat with {target}")
            self.leave_grp_btn.pack_forget()

        self.chat_area.configure(state="normal")
        self.chat_area.delete("1.0", tk.END)
        for entry in self.chat_histories[target]:
            self.render_entry_to_widget(entry)
        self.chat_area.configure(state="disabled")
        self.chat_area.see(tk.END)

        self.refresh_sidebar()
        self.msg_entry.focus()

    def on_select_chat(self, event):
        sel = self.chat_listbox.curselection()
        if not sel:
            return
        target = self.listbox_targets[sel[0]]
        if target == self.active_chat:
            return
        self.switch_to_chat(target)

    def store_entry(self, chat_id, entry):
        self.chat_histories.setdefault(chat_id, []).append(entry)
        if chat_id == self.active_chat:
            self.chat_area.configure(state="normal")
            self.render_entry_to_widget(entry)
            self.chat_area.configure(state="disabled")
            self.chat_area.see(tk.END)
        else:
            self.unread_chats.add(chat_id)
            self.refresh_sidebar()

    # --- 6. SENDING MESSAGES & COMMANDS ---
    def change_nickname_dialog(self):
        new_nick = simpledialog.askstring("Change Nickname", "Enter new nickname (no spaces):", parent=self.root)
        if not new_nick:
            return
        new_nick = new_nick.strip()
        if " " in new_nick:
            messagebox.showwarning("Invalid Nickname", "Nickname cannot contain spaces.")
            return
        self.pending_nick = new_nick
        try:
            self.send_irc(f"NICK {new_nick}")
        except OSError:
            pass

    def send_message(self):
        text = self.msg_entry.get().strip()
        if not text:
            return
        self.msg_entry.delete(0, tk.END)

        if text.lower() in ("quit", "/quit"):
            self.on_close()
            return

        if text.startswith("/nick "):
            new_nick = text[6:].strip()
            if new_nick and " " not in new_nick:
                self.pending_nick = new_nick
                self.send_irc(f"NICK {new_nick}")
            return
        elif text == "/users":
            self.send_irc(f"NAMES {CHANNEL}")
            return

        quote_str = None
        wire_text = text
        if self.reply_target:
            q_sender = self.reply_target["sender"]
            q_body = self.reply_target["body"]
            short_q = q_body if len(q_body) <= 45 else q_body[:42] + "..."
            quote_str = f"{q_sender}: {short_q}"
            wire_text = f"↩ [{quote_str}] {text}"
            self.clear_reply()

        ts = datetime.now().strftime("%H:%M")
        try:
            if self.active_chat.startswith("grp:"):
                grp_name = self.active_chat[4:]
                members = self.groups.get(grp_name, set()) | {self.nickname}
                members_csv = ",".join(sorted(members))
                for member in members:
                    if member != self.nickname:
                        self.send_irc(f"PRIVMSG {member} :[GRP|{grp_name}|{members_csv}] {wire_text}")
                self.store_entry(self.active_chat, {
                    "sender": self.nickname,
                    "body": text,
                    "ts": ts,
                    "quote": quote_str,
                    "type": "self",
                })
            else:
                target = CHANNEL if self.active_chat == CHANNEL else self.active_chat
                self.send_irc(f"PRIVMSG {target} :{wire_text}")
                self.store_entry(target, {
                    "sender": self.nickname,
                    "body": text,
                    "ts": ts,
                    "quote": quote_str,
                    "type": "self",
                })
        except OSError:
            self.store_entry(self.active_chat, {
                "sender": None,
                "body": "*** Connection lost, message not sent.",
                "ts": ts,
                "quote": None,
                "type": "error",
            })

    # --- 7. RECEIVING & PARSING IRC LINES ---
    def parse_wire_text(self, raw_text):
        if raw_text.startswith("↩ [") and "] " in raw_text:
            end_idx = raw_text.index("] ")
            quote_part = raw_text[3:end_idx]
            body_part = raw_text[end_idx + 2:]
            return quote_part, body_part
        return None, raw_text

    def receive_loop(self):
        buffer = b""
        try:
            while True:
                data = self.client_socket.recv(1024)
                if data == b"":
                    self.root.after(0, self.store_entry, self.active_chat, {
                        "sender": None, "body": "*** Server closed the connection.",
                        "ts": "", "quote": None, "type": "error"
                    })
                    break
                buffer += data
                while b"\r\n" in buffer:
                    line, buffer = buffer.split(b"\r\n", 1)
                    decoded = line.decode(errors="replace")
                    self.root.after(0, self.handle_irc_line, decoded)
        except OSError:
            self.root.after(0, self.store_entry, self.active_chat, {
                "sender": None, "body": "*** Connection to server lost.",
                "ts": "", "quote": None, "type": "error"
            })

    def handle_irc_line(self, message):
        if not message.startswith(":"):
            self.store_entry(self.active_chat, {
                "sender": None, "body": f"*** {message}", "ts": "", "quote": None, "type": "system"
            })
            return

        parts = message[1:].split(" ", 2)
        if len(parts) < 3:
            self.store_entry(self.active_chat, {
                "sender": None, "body": f"*** {message}", "ts": "", "quote": None, "type": "system"
            })
            return

        sender, command, params = parts
        ts = datetime.now().strftime("%H:%M")

        if command == "PRIVMSG" and " :" in params:
            target, raw_text = params.split(" :", 1)

            # 1. Group creation notification: [GRP_INIT|GroupName|user1,user2]
            if raw_text.startswith("[GRP_INIT|") and raw_text.endswith("]"):
                meta = raw_text[10:-1].split("|", 1)
                if len(meta) == 2:
                    grp_name, members_csv = meta
                    members = set(m for m in members_csv.split(",") if m) | {self.nickname}
                    self.groups[grp_name] = members
                    chat_id = f"grp:{grp_name}"
                    self.store_entry(chat_id, {
                        "sender": None,
                        "body": f"*** {sender} added you to group '{grp_name}' ({', '.join(sorted(members))})",
                        "ts": ts,
                        "quote": None,
                        "type": "system",
                    })
                    self.refresh_sidebar()
                return

            # 2. Group leave notification: [GRP_LEAVE|GroupName]
            if raw_text.startswith("[GRP_LEAVE|") and raw_text.endswith("]"):
                grp_name = raw_text[11:-1]
                if grp_name in self.groups:
                    self.groups[grp_name].discard(sender)
                    chat_id = f"grp:{grp_name}"
                    self.store_entry(chat_id, {
                        "sender": None,
                        "body": f"*** {sender} left the group",
                        "ts": ts,
                        "quote": None,
                        "type": "system",
                    })
                    if self.active_chat == chat_id:
                        members = sorted(self.groups[grp_name])
                        self.header_label.config(text=f"# {grp_name}  ({', '.join(members)})")
                return

            # 3. Group chat message: [GRP|GroupName|user1,user2] actual text
            if raw_text.startswith("[GRP|") and "] " in raw_text:
                end_idx = raw_text.index("] ")
                meta = raw_text[5:end_idx].split("|", 1)
                actual_wire = raw_text[end_idx + 2:]
                if len(meta) == 2:
                    grp_name, members_csv = meta
                    members = set(m for m in members_csv.split(",") if m) | {self.nickname}
                    self.groups[grp_name] = members
                    chat_id = f"grp:{grp_name}"
                    quote_part, body_part = self.parse_wire_text(actual_wire)
                    self.store_entry(chat_id, {
                        "sender": sender,
                        "body": body_part,
                        "ts": ts,
                        "quote": quote_part,
                        "type": "incoming",
                    })
                    self.refresh_sidebar()
                return

            # 4. Standard public channel or direct message
            quote_part, body_part = self.parse_wire_text(raw_text)
            entry = {
                "sender": sender,
                "body": body_part,
                "ts": ts,
                "quote": quote_part,
                "type": "incoming",
            }
            if target == CHANNEL:
                self.store_entry(CHANNEL, entry)
            else:
                self.chat_histories.setdefault(sender, [])
                if sender not in self.online_users:
                    self.online_users.append(sender)
                    self.refresh_sidebar()
                self.store_entry(sender, entry)

        elif command == "JOIN":
            if sender == self.pending_nick:
                self.nickname = sender
                self.profile_label.config(text=f"● {self.nickname}")
                self.root.title(f"Socket Chat — {self.nickname}")
            if sender not in self.online_users:
                self.online_users.append(sender)
                self.refresh_sidebar()
            self.store_entry(CHANNEL, {
                "sender": None, "body": f"*** {sender} joined {CHANNEL}",
                "ts": ts, "quote": None, "type": "system"
            })

        elif command == "QUIT":
            if sender in self.online_users:
                self.online_users.remove(sender)
                self.refresh_sidebar()
            self.store_entry(CHANNEL, {
                "sender": None, "body": f"*** {sender} left the chat",
                "ts": ts, "quote": None, "type": "system"
            })

        elif command == "NICK":
            new_nick = params.strip()
            if sender == self.nickname:
                self.nickname = new_nick
                self.profile_label.config(text=f"● {self.nickname}")
                self.root.title(f"Socket Chat — {self.nickname}")
            if sender in self.online_users:
                self.online_users.remove(sender)
            if new_nick not in self.online_users:
                self.online_users.append(new_nick)
            if sender in self.chat_histories:
                self.chat_histories[new_nick] = self.chat_histories.pop(sender)
            for members in self.groups.values():
                if sender in members:
                    members.remove(sender)
                    members.add(new_nick)
            if self.active_chat == sender:
                self.active_chat = new_nick
                self.header_label.config(text=f"Direct Chat with {new_nick}")
            elif self.active_chat.startswith("grp:"):
                grp_name = self.active_chat[4:]
                members = sorted(self.groups.get(grp_name, []))
                self.header_label.config(text=f"# {grp_name}  ({', '.join(members)})")
            self.refresh_sidebar()
            self.store_entry(CHANNEL, {
                "sender": None, "body": f"*** {sender} is now known as '{new_nick}'",
                "ts": ts, "quote": None, "type": "system"
            })

        elif command == "353":  # RPL_NAMREPLY
            names_part = params.split(" :", 1)[-1]
            self.online_users = [n for n in names_part.split(" ") if n]
            self.refresh_sidebar()

        elif command == "366":  # RPL_ENDOFNAMES
            pass

        elif command == "433":  # ERR_NICKNAMEINUSE
            self.store_entry(self.active_chat, {
                "sender": None, "body": f"*** Error: {params}",
                "ts": ts, "quote": None, "type": "error"
            })
            messagebox.showwarning("Nickname Taken", f"Nickname is already in use:\n{params}")

        else:
            self.store_entry(self.active_chat, {
                "sender": None, "body": f"*** Server ({command}): {params}",
                "ts": ts, "quote": None, "type": "error"
            })

    def on_close(self):
        if self.client_socket:
            try:
                self.send_irc("QUIT :Bye")
                self.client_socket.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                self.client_socket.close()
            except OSError:
                pass
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    app = IRCClientGUI(root)
    root.mainloop()