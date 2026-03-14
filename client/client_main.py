#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
sᴛʀᴀɴɢᴇ ᴄʜᴀᴛ - главный файл запуска с регистрацией и темой
"""

import tkinter as tk
from tkinter import ttk, messagebox
import sys
import os
import socket
import threading
import pickle
import asyncio
import websockets
from datetime import datetime

# Добавляем путь к модулям
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from client.core.messenger_client import MessengerClient
from client.core.user_auth import UserAuth
from client.core.device_id import DeviceID
from client.config import THEMES, FONTS

class UISettings:
    """Настройки интерфейса"""
    
    def __init__(self):
        # По умолчанию ЧЕРНАЯ тема
        self.theme = "Черно-оранжевая"
        self.colors = THEMES[self.theme].copy()
        self.main_font = FONTS["Средний"]
        self.bold_font = (self.main_font[0], self.main_font[1], 'bold')
        self.small_font = (self.main_font[0], self.main_font[1]-2)
        self.chat_width = 600
        self.show_timestamps = True
        self.show_notifications = True
        self.auto_scroll = True
        self.message_align = "left"
        self.message_spacing = 5
        self.bubble_radius = 10
        
    def load(self, username):
        """Загрузка настроек из файла пользователя"""
        try:
            settings_file = f'client_data/settings/{username}_chat.dat'
            if os.path.exists(settings_file):
                with open(settings_file, 'rb') as f:
                    data = pickle.load(f)
                    self.theme = data.get('theme', self.theme)
                    self.colors = THEMES[self.theme].copy()
                    font_name = data.get('font_name', "Средний")
                    self.main_font = FONTS.get(font_name, FONTS["Средний"])
                    self.bold_font = (self.main_font[0], self.main_font[1], 'bold')
                    self.small_font = (self.main_font[0], self.main_font[1]-2)
                    self.chat_width = data.get('chat_width', 600)
                    self.show_timestamps = data.get('show_timestamps', True)
                    self.auto_scroll = data.get('auto_scroll', True)
                    self.message_align = data.get('message_align', 'left')
                    self.message_spacing = data.get('message_spacing', 5)
                    return True
        except Exception as e:
            print(f"Ошибка загрузки настроек: {e}")
        return False
    
    def save(self, username):
        """Сохранение настроек в файл пользователя"""
        try:
            os.makedirs('client_data/settings', exist_ok=True)
            font_name = next((name for name, f in FONTS.items() if f == self.main_font), "Средний")
            data = {
                'theme': self.theme,
                'font_name': font_name,
                'chat_width': self.chat_width,
                'show_timestamps': self.show_timestamps,
                'auto_scroll': self.auto_scroll,
                'message_align': self.message_align,
                'message_spacing': self.message_spacing,
                'saved_at': datetime.now().isoformat()
            }
            with open(f'client_data/settings/{username}_chat.dat', 'wb') as f:
                pickle.dump(data, f)
            return True
        except Exception as e:
            print(f"Ошибка сохранения настроек: {e}")
            return False
    
    def set_theme(self, theme_name):
        """Установка темы"""
        if theme_name in THEMES:
            self.theme = theme_name
            self.colors = THEMES[theme_name].copy()


class ThemedTk(tk.Tk):
    """Tk окно с поддержкой темы"""
    def __init__(self, theme_name="Черно-оранжевая"):
        super().__init__()
        self.theme_name = theme_name
        self.colors = THEMES[theme_name]
        self.apply_theme()
    
    def apply_theme(self):
        """Применить тему к окну"""
        self.configure(bg=self.colors['bg'])
        
        # Настройка стилей для ttk виджетов
        style = ttk.Style()
        style.theme_use('default')
        
        style.configure('.', 
                       background=self.colors['bg'],
                       foreground=self.colors['fg'],
                       troughcolor=self.colors['scrollbar'],
                       selectbackground=self.colors['select'],
                       selectforeground=self.colors['fg'])
        
        style.configure('TLabel', 
                       background=self.colors['bg'],
                       foreground=self.colors['fg'])
        
        style.configure('TButton', 
                       background=self.colors['button'],
                       foreground=self.colors['button_fg'])
        
        style.map('TButton',
                 background=[('active', self.colors['button']),
                           ('pressed', self.colors['select'])])
        
        style.configure('TFrame', 
                       background=self.colors['bg'])
        
        style.configure('TLabelframe', 
                       background=self.colors['bg'],
                       foreground=self.colors['fg'])
        
        style.configure('TLabelframe.Label', 
                       background=self.colors['bg'],
                       foreground=self.colors['fg'])
        
        style.configure('TNotebook', 
                       background=self.colors['bg'],
                       foreground=self.colors['fg'])
        
        style.configure('TNotebook.Tab', 
                       background=self.colors['button'],
                       foreground=self.colors['button_fg'],
                       padding=[20, 5])
        
        style.map('TNotebook.Tab',
                 background=[('selected', self.colors['select']),
                           ('active', self.colors['button'])],
                 foreground=[('selected', self.colors['fg']),
                           ('active', self.colors['fg'])])
        
        style.configure('TEntry', 
                       fieldbackground=self.colors['entry'],
                       foreground=self.colors['entry_fg'],
                       insertcolor=self.colors['fg'])
        
        style.configure('Vertical.TScrollbar',
                       background=self.colors['scrollbar'],
                       troughcolor=self.colors['bg'],
                       arrowcolor=self.colors['fg'])
        
        style.map('Vertical.TScrollbar',
                 background=[('active', self.colors['scrollbar_active'])])


class ThemedToplevel(tk.Toplevel):
    """Всплывающее окно с поддержкой темы"""
    def __init__(self, parent, theme_colors):
        super().__init__(parent)
        self.colors = theme_colors
        self.apply_theme()
    
    def apply_theme(self):
        """Применить тему к окну"""
        self.configure(bg=self.colors['bg'])


class LoginWindow:
    """Окно входа/регистрации"""
    
    def __init__(self):
        self.ui_settings = UISettings()
        self.auth = UserAuth()
        self.device_id = DeviceID()
        self.window = ThemedTk(self.ui_settings.theme)
        self.window.title("Вход в Strange Chat")
        self.window.geometry("600x700")
        self.window.resizable(False, False)
        
        # Центрируем окно
        self.window.update_idletasks()
        width = self.window.winfo_width()
        height = self.window.winfo_height()
        x = (self.window.winfo_screenwidth() // 2) - (width // 2)
        y = (self.window.winfo_screenheight() // 2) - (height // 2)
        self.window.geometry(f'{width}x{height}+{x}+{y}')
        
        self.create_widgets()
        self.window.mainloop()
    
    def create_widgets(self):
        colors = self.ui_settings.colors
        
        # Заголовок
        title_frame = ttk.Frame(self.window)
        title_frame.pack(pady=20)
        
        title_label = tk.Label(title_frame, 
                               text="▼ sᴛʀᴀɴɢᴇ ᴄʜᴀᴛ ▼", 
                               font=("Arial Black", 22, "bold"),
                               bg=colors['bg'],
                               fg=colors['fg'])
        title_label.pack()
        
        subtitle_label = tk.Label(title_frame, 
                                  text="P2P-мессенджер", 
                                  font=("Arial", 12),
                                  bg=colors['bg'],
                                  fg=colors['timestamp'])
        subtitle_label.pack()
        
        # Информация об устройстве
        device_frame = ttk.LabelFrame(self.window, text="Устройство")
        device_frame.pack(fill=tk.X, padx=40, pady=5)
        
        device_id_short = self.device_id.get_id()[:16] + "..."
        ttk.Label(device_frame, text=f"ID устройства: {device_id_short}").pack(pady=5)
        ttk.Label(device_frame, text="Этот ID уникален для вашего компьютера",
                 font=('Arial', 8), foreground='gray').pack()
        
        # Notebook для вкладок
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill=tk.BOTH, expand=True, padx=40, pady=10)
        
        # Вкладка входа
        login_frame = ttk.Frame(notebook, padding=20)
        notebook.add(login_frame, text="🔐 Вход")
        self.create_login_tab(login_frame, colors)
        
        # Вкладка регистрации
        register_frame = ttk.Frame(notebook, padding=20)
        notebook.add(register_frame, text="📝 Регистрация")
        self.create_register_tab(register_frame, colors)
        
        # Вкладка добавления устройства
        add_device_frame = ttk.Frame(notebook, padding=20)
        notebook.add(add_device_frame, text="📱 Добавить устройство")
        self.create_add_device_tab(add_device_frame, colors)
        
        # Вкладка настроек сервера
        server_frame = ttk.Frame(notebook, padding=20)
        notebook.add(server_frame, text="🌐 Сервер")
        self.create_server_tab(server_frame, colors)
        
        # Нижняя панель
        bottom_frame = tk.Frame(self.window, bg=colors['bg'])
        bottom_frame.pack(fill=tk.X, padx=20, pady=10)
        
        self.status_label = tk.Label(bottom_frame, 
                                     text="✨ Добро пожаловать!", 
                                     font=("Arial", 10),
                                     bg=colors['bg'],
                                     fg=colors['success'])
        self.status_label.pack(side=tk.LEFT)
        
        version_label = tk.Label(bottom_frame, 
                                 text="v30.0", 
                                 font=("Arial", 9),
                                 bg=colors['bg'],
                                 fg=colors['timestamp'])
        version_label.pack(side=tk.RIGHT)
    
    def create_login_tab(self, parent, colors):
        """Вкладка входа"""
        # Используем canvas с прокруткой для длинного содержимого
        canvas = tk.Canvas(parent, bg=colors['bg'], highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Содержимое вкладки
        icon_label = tk.Label(scrollable_frame, text="🔐", font=("Arial", 48),
                              bg=colors['bg'], fg=colors['fg'])
        icon_label.pack(pady=(0, 20))
        
        tk.Label(scrollable_frame, text="Имя пользователя:", 
                 font=("Arial", 11),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(anchor='w', pady=(5, 2))
        
        self.login_username = ttk.Entry(scrollable_frame, width=30, font=("Arial", 12))
        self.login_username.pack(fill=tk.X, ipady=5, pady=(0, 10))
        self.login_username.focus()
        
        tk.Label(scrollable_frame, text="Пароль:", 
                 font=("Arial", 11),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(anchor='w', pady=(5, 2))
        
        self.login_password = ttk.Entry(scrollable_frame, width=30, 
                                        font=("Arial", 12), show="•")
        self.login_password.pack(fill=tk.X, ipady=5, pady=(0, 20))
        
        login_btn = tk.Button(scrollable_frame, text="🚀 Войти", 
                              font=("Arial", 14, "bold"),
                              bg=colors['success'],
                              fg="white",
                              activebackground=colors['select'],
                              activeforeground="white",
                              padx=30, pady=10,
                              bd=0,
                              command=self.do_login)
        login_btn.pack(pady=10)
        
        self.login_username.bind('<Return>', lambda e: self.login_password.focus())
        self.login_password.bind('<Return>', lambda e: self.do_login())
    
    def create_register_tab(self, parent, colors):
        """Вкладка регистрации"""
        # Используем canvas с прокруткой
        canvas = tk.Canvas(parent, bg=colors['bg'], highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Содержимое вкладки
        icon_label = tk.Label(scrollable_frame, text="📝", font=("Arial", 48),
                              bg=colors['bg'], fg=colors['fg'])
        icon_label.pack(pady=(0, 20))
        
        tk.Label(scrollable_frame, text="Имя пользователя:", 
                 font=("Arial", 11),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(anchor='w', pady=(5, 2))
        
        self.reg_username = ttk.Entry(scrollable_frame, width=30, font=("Arial", 12))
        self.reg_username.pack(fill=tk.X, ipady=5, pady=(0, 10))
        
        tk.Label(scrollable_frame, text="Пароль:", 
                 font=("Arial", 11),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(anchor='w', pady=(5, 2))
        
        self.reg_password = ttk.Entry(scrollable_frame, width=30, 
                                      font=("Arial", 12), show="•")
        self.reg_password.pack(fill=tk.X, ipady=5, pady=(0, 10))
        
        tk.Label(scrollable_frame, text="Подтверждение пароля:", 
                 font=("Arial", 11),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(anchor='w', pady=(5, 2))
        
        self.reg_confirm = ttk.Entry(scrollable_frame, width=30, 
                                      font=("Arial", 12), show="•")
        self.reg_confirm.pack(fill=tk.X, ipady=5, pady=(0, 15))
        
        # Требования к паролю
        req_frame = ttk.LabelFrame(scrollable_frame, text="Требования к паролю")
        req_frame.pack(fill=tk.X, pady=10)
        
        ttk.Label(req_frame, text="• Минимум 6 символов", 
                 font=("Arial", 9)).pack(anchor='w', padx=5, pady=2)
        ttk.Label(req_frame, text="• Не должен содержать пробелы", 
                 font=("Arial", 9)).pack(anchor='w', padx=5, pady=2)
        
        register_btn = tk.Button(scrollable_frame, text="📋 Зарегистрироваться", 
                                  font=("Arial", 14, "bold"),
                                  bg=colors['my_message'],
                                  fg="white",
                                  activebackground=colors['select'],
                                  activeforeground="white",
                                  padx=30, pady=10,
                                  bd=0,
                                  command=self.do_register)
        register_btn.pack(pady=15)
    
    def create_add_device_tab(self, parent, colors):
        """Вкладка добавления нового устройства"""
        # Используем canvas с прокруткой
        canvas = tk.Canvas(parent, bg=colors['bg'], highlightthickness=0)
        scrollbar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Содержимое вкладки
        icon_label = tk.Label(scrollable_frame, text="📱", font=("Arial", 48),
                              bg=colors['bg'], fg=colors['fg'])
        icon_label.pack(pady=(0, 20))
        
        info_text = "Добавьте это устройство к существующей учётной записи"
        tk.Label(scrollable_frame, text=info_text, 
                 font=("Arial", 10),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(pady=5)
        
        tk.Label(scrollable_frame, text="Имя пользователя:", 
                 font=("Arial", 11),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(anchor='w', pady=(10, 2))
        
        self.add_device_username = ttk.Entry(scrollable_frame, width=30, font=("Arial", 12))
        self.add_device_username.pack(fill=tk.X, ipady=5, pady=(0, 10))
        
        tk.Label(scrollable_frame, text="Пароль:", 
                 font=("Arial", 11),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(anchor='w', pady=(5, 2))
        
        self.add_device_password = ttk.Entry(scrollable_frame, width=30, 
                                            font=("Arial", 12), show="•")
        self.add_device_password.pack(fill=tk.X, ipady=5, pady=(0, 15))
        
        device_id_short = self.device_id.get_id()[:16] + "..."
        info_frame = ttk.LabelFrame(scrollable_frame, text="ID этого устройства")
        info_frame.pack(fill=tk.X, pady=10)
        
        tk.Label(info_frame, text=device_id_short, 
                font=("Courier", 10, "bold")).pack(pady=5)
        
        add_btn = tk.Button(scrollable_frame, text="➕ Добавить устройство", 
                            font=("Arial", 12, "bold"),
                            bg='#FF9800', fg="white",
                            activebackground=colors['select'],
                            activeforeground="white",
                            padx=20, pady=10,
                            bd=0,
                            command=self.do_add_device)
        add_btn.pack(pady=15)
    
    def create_server_tab(self, parent, colors):
        """Вкладка настроек сервера"""
        icon_label = tk.Label(parent, text="🌐", font=("Arial", 48),
                              bg=colors['bg'], fg=colors['fg'])
        icon_label.pack(pady=(0, 20))
        
        tk.Label(parent, text="IP адрес сервера:", 
                 font=("Arial", 11, "bold"),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(anchor='w', pady=(5, 2))
        
        self.server_ip = tk.StringVar(value=self.load_last_server_ip())
        
        ip_entry = ttk.Entry(parent, textvariable=self.server_ip, 
                             width=25, font=("Arial", 12))
        ip_entry.pack(fill=tk.X, ipady=5, pady=(0, 10))
        
        tk.Label(parent, text="Порт сервера:", 
                 font=("Arial", 11),
                 bg=colors['bg'],
                 fg=colors['fg']).pack(anchor='w', pady=(5, 2))
        
        port_frame = tk.Frame(parent, bg=colors['bg'])
        port_frame.pack(fill=tk.X, pady=(0, 15))
        
        self.server_port = tk.StringVar(value="8765")
        port_entry = ttk.Entry(port_frame, textvariable=self.server_port, 
                               width=10, font=("Arial", 12))
        port_entry.pack(side=tk.LEFT, ipady=5)
        
        tk.Label(port_frame, text="(стандартный: 8765)", 
                  font=("Arial", 10),
                  bg=colors['bg'],
                  fg=colors['timestamp']).pack(side=tk.LEFT, padx=10)
        
        self.scan_btn = tk.Button(parent, text="🔍 Найти сервер в локальной сети", 
                                   font=("Arial", 11),
                                   bg=colors['warning'],
                                   fg="white",
                                   activebackground=colors['select'],
                                   activeforeground="white",
                                   padx=20, pady=8,
                                   bd=0,
                                   command=self.scan_local_network)
        self.scan_btn.pack(pady=10)
    
    def load_last_server_ip(self):
        """Загрузить последний использованный IP"""
        try:
            if os.path.exists('client_data/server_last.dat'):
                with open('client_data/server_last.dat', 'r') as f:
                    return f.read().strip()
        except:
            pass
        return "127.0.0.1"
    
    def save_server_ip(self, ip):
        """Сохранить последний IP"""
        try:
            os.makedirs('client_data', exist_ok=True)
            with open('client_data/server_last.dat', 'w') as f:
                f.write(ip)
        except:
            pass
    
    def scan_local_network(self):
        """Сканирование локальной сети для поиска сервера"""
        colors = self.ui_settings.colors
        
        def scan():
            self.scan_btn.config(state='disabled', text="🔍 Сканирование...")
            self.status_label.config(text="⏳ Поиск серверов...", foreground=colors['warning'])
            
            try:
                # Получаем свой IP
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                s.connect(("8.8.8.8", 80))
                local_ip = s.getsockname()[0]
                s.close()
                
                # Получаем подсеть
                ip_parts = local_ip.split('.')
                network = f"{ip_parts[0]}.{ip_parts[1]}.{ip_parts[2]}."
                
                found_servers = []
                
                # Сканируем последний октет от 1 до 254
                for i in range(1, 255):
                    ip = f"{network}{i}"
                    try:
                        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                        sock.settimeout(0.05)
                        result = sock.connect_ex((ip, int(self.server_port.get())))
                        if result == 0:
                            found_servers.append(ip)
                        sock.close()
                    except:
                        pass
                
                if found_servers:
                    self.server_ip.set(found_servers[0])
                    self.status_label.config(text=f"✅ Найдено {len(found_servers)} серверов", 
                                            foreground=colors['success'])
                    
                    # Показываем все найденные
                    if len(found_servers) > 1:
                        self.show_server_selection(found_servers)
                    else:
                        messagebox.showinfo("Найден сервер", 
                                          f"Сервер найден: {found_servers[0]}")
                else:
                    self.status_label.config(text="❌ Серверы не найдены", foreground=colors['error'])
                    messagebox.showinfo("Поиск", "Серверы не найдены в локальной сети")
                    
            except Exception as e:
                self.status_label.config(text=f"❌ Ошибка: {str(e)[:30]}", foreground=colors['error'])
                messagebox.showerror("Ошибка", f"Ошибка сканирования:\n{str(e)}")
            finally:
                self.scan_btn.config(state='normal', text="🔍 Найти сервер в локальной сети")
        
        threading.Thread(target=scan, daemon=True).start()
    
    def show_server_selection(self, servers):
        """Показать окно выбора сервера"""
        select_window = ThemedToplevel(self.window, self.ui_settings.colors)
        select_window.title("Выберите сервер")
        select_window.geometry("300x400")
        select_window.transient(self.window)
        select_window.grab_set()
        
        colors = self.ui_settings.colors
        
        tk.Label(select_window, text="Найденные серверы:", 
                  font=("Arial", 12, "bold"),
                  bg=colors['bg'],
                  fg=colors['fg']).pack(pady=10)
        
        listbox = tk.Listbox(select_window, 
                             font=("Arial", 11),
                             bg=colors['entry'],
                             fg=colors['entry_fg'],
                             selectbackground=colors['select'],
                             selectforeground=colors['fg'])
        listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        for server in servers:
            listbox.insert(tk.END, server)
        
        def select():
            selection = listbox.curselection()
            if selection:
                self.server_ip.set(listbox.get(selection[0]))
                select_window.destroy()
                messagebox.showinfo("Выбрано", f"Выбран сервер: {self.server_ip.get()}")
        
        tk.Button(select_window, text="Выбрать", 
                   font=("Arial", 11),
                   bg=colors['button'],
                   fg=colors['button_fg'],
                   activebackground=colors['select'],
                   activeforeground=colors['fg'],
                   padx=20, pady=5,
                   command=select).pack(pady=10)
    
    def do_login(self):
        """Выполнить вход"""
        colors = self.ui_settings.colors
        username = self.login_username.get().strip()
        password = self.login_password.get()
        
        if not username or not password:
            messagebox.showerror("Ошибка", "Заполните все поля!")
            return
        
        # Получаем ID устройства
        device_id = self.device_id.get_id()
        
        # Вместо локальной аутентификации отправляем на сервер
        self.status_label.config(text="⏳ Подключение к серверу...", foreground=colors['warning'])
        
        # Здесь будет подключение к серверу с передачей device_id
        self.start_client_with_auth(username, password, device_id)
    
    def do_register(self):
        """Выполнить регистрацию"""
        colors = self.ui_settings.colors
        username = self.reg_username.get().strip()
        password = self.reg_password.get()
        confirm = self.reg_confirm.get()
        
        if not username or not password or not confirm:
            messagebox.showerror("Ошибка", "Заполните все поля!")
            return
        
        if len(password) < 6:
            messagebox.showerror("Ошибка", "Пароль должен быть не менее 6 символов!")
            return
        
        if ' ' in password:
            messagebox.showerror("Ошибка", "Пароль не должен содержать пробелы!")
            return
        
        if password != confirm:
            messagebox.showerror("Ошибка", "Пароли не совпадают!")
            return
        
        device_id = self.device_id.get_id()
        
        # Отправляем запрос на регистрацию на сервер
        self.status_label.config(text="⏳ Регистрация...", foreground=colors['warning'])
        self.register_on_server(username, password, device_id)
    
    def do_add_device(self):
        """Добавить новое устройство"""
        colors = self.ui_settings.colors
        username = self.add_device_username.get().strip()
        password = self.add_device_password.get()
        
        if not username or not password:
            messagebox.showerror("Ошибка", "Заполните все поля!")
            return
        
        device_id = self.device_id.get_id()
        
        self.status_label.config(text="⏳ Добавление устройства...", foreground=colors['warning'])
        self.add_device_on_server(username, password, device_id)
    
    def register_on_server(self, username, password, device_id):
        """Регистрация на сервере через WebSocket"""
        import asyncio
        import websockets
        import json
        
        async def register():
            try:
                uri = f"ws://{self.server_ip.get().strip()}:{self.server_port.get().strip()}"
                print(f"🔌 Подключение к {uri} для регистрации...")
                
                async with websockets.connect(uri, timeout=10) as websocket:
                    # Отправляем запрос на регистрацию
                    await websocket.send(json.dumps({
                        'type': 'register',
                        'username': username,
                        'password': password,
                        'device_id': device_id
                    }))
                    
                    # Получаем ответ
                    response = await asyncio.wait_for(websocket.recv(), timeout=10)
                    data = json.loads(response)
                    
                    if data.get('type') == 'register_success':
                        self.status_label.config(text="✅ Регистрация успешна", foreground='green')
                        self.window.after(0, lambda: messagebox.showinfo(
                            "Успех", 
                            "Регистрация успешна!\n\nТеперь войдите в систему."
                        ))
                        # Переключаемся на вкладку входа
                        notebook = self.window.children['!notebook']
                        notebook.select(0)
                    else:
                        error_msg = data.get('message', 'Ошибка регистрации')
                        self.status_label.config(text=f"❌ {error_msg}", foreground='red')
                        self.window.after(0, lambda: messagebox.showerror("Ошибка", error_msg))
                        
            except asyncio.TimeoutError:
                self.status_label.config(text="❌ Таймаут подключения", foreground='red')
                self.window.after(0, lambda: messagebox.showerror(
                    "Ошибка", 
                    "Таймаут подключения к серверу.\nПроверьте, запущен ли сервер."
                ))
            except ConnectionRefusedError:
                self.status_label.config(text="❌ Сервер недоступен", foreground='red')
                self.window.after(0, lambda: messagebox.showerror(
                    "Ошибка", 
                    "Сервер недоступен.\nУбедитесь, что сервер запущен по указанному адресу."
                ))
            except Exception as e:
                self.status_label.config(text="❌ Ошибка подключения", foreground='red')
                self.window.after(0, lambda: messagebox.showerror(
                    "Ошибка", 
                    f"Не удалось подключиться к серверу:\n{str(e)}"
                ))
        
        # Запускаем асинхронную функцию
        asyncio.run(register())
    
    def add_device_on_server(self, username, password, device_id):
        """Добавление устройства на сервере через WebSocket"""
        import asyncio
        import websockets
        import json
        
        async def add_device():
            try:
                uri = f"ws://{self.server_ip.get().strip()}:{self.server_port.get().strip()}"
                print(f"🔌 Подключение к {uri} для добавления устройства...")
                
                async with websockets.connect(uri, timeout=10) as websocket:
                    # Отправляем запрос на добавление устройства
                    await websocket.send(json.dumps({
                        'type': 'add_device',
                        'username': username,
                        'password': password,
                        'device_id': device_id
                    }))
                    
                    # Получаем ответ
                    response = await asyncio.wait_for(websocket.recv(), timeout=10)
                    data = json.loads(response)
                    
                    if data.get('type') == 'add_device_success':
                        self.status_label.config(text="✅ Устройство добавлено", foreground='green')
                        self.window.after(0, lambda: messagebox.showinfo(
                            "Успех", 
                            "Устройство успешно добавлено!\n\nТеперь вы можете войти с этого устройства."
                        ))
                        # Переключаемся на вкладку входа
                        notebook = self.window.children['!notebook']
                        notebook.select(0)
                    else:
                        error_msg = data.get('message', 'Ошибка добавления устройства')
                        self.status_label.config(text=f"❌ {error_msg}", foreground='red')
                        self.window.after(0, lambda: messagebox.showerror("Ошибка", error_msg))
                        
            except asyncio.TimeoutError:
                self.status_label.config(text="❌ Таймаут подключения", foreground='red')
                self.window.after(0, lambda: messagebox.showerror(
                    "Ошибка", 
                    "Таймаут подключения к серверу.\nПроверьте, запущен ли сервер."
                ))
            except ConnectionRefusedError:
                self.status_label.config(text="❌ Сервер недоступен", foreground='red')
                self.window.after(0, lambda: messagebox.showerror(
                    "Ошибка", 
                    "Сервер недоступен.\nУбедитесь, что сервер запущен по указанному адресу."
                ))
            except Exception as e:
                self.status_label.config(text="❌ Ошибка подключения", foreground='red')
                self.window.after(0, lambda: messagebox.showerror(
                    "Ошибка", 
                    f"Не удалось подключиться к серверу:\n{str(e)}"
                ))
        
        # Запускаем асинхронную функцию
        asyncio.run(add_device())
    
    def start_client_with_auth(self, username, password, device_id):
        """Запуск клиента с аутентификацией"""
        ip = self.server_ip.get().strip()
        port = self.server_port.get().strip()
        
        if not ip:
            messagebox.showerror("Ошибка", "Введите IP сервера!")
            return
        
        try:
            port = int(port)
        except:
            messagebox.showerror("Ошибка", "Некорректный порт!")
            return
        
        self.save_server_ip(ip)
        
        ui_settings = UISettings()
        ui_settings.load(username)
        
        self.window.destroy()
        
        # Передаём все данные для аутентификации
        client = MessengerClient(
            username=username,
            server_ip=ip,
            ui_settings=ui_settings,
            server_port=port,
            password=password,
            device_id=device_id
        )            

def main():                                                                                                                                                                 #⠀⠀ ⠀⠀⠀⡀⠀⠀⠀⠀
    """Главная функция"""                                                                                                                                                   #⠀⠀ ⠀⠀⠀⡇⠀⠀⠀⠀
    # Создаем необходимые папки                                                                                                                                             #⠀ ⠀⠀⠠⠊⠁⢂⠀⠀⠀
    os.makedirs('client_data/users', exist_ok=True)                                                                                                                         #⠀ ⠀⠀⠐⢀⣀⠜⠀⠀⠀
    os.makedirs('client_data/settings', exist_ok=True)                                                                                                                      #⠀ ⠀⠀⠀⡠⡧⠀⠀⠀⠀
    os.makedirs('client_data/history', exist_ok=True)                                                                                                                       #⠀ ⠀⠠⠊⠀⡇⠑⢄⠀⠀
                                                                                                                                                                            #⠀ ⠀⠀⠀⠀⡇⠀⠀⠀⠀
    # Запускаем окно входа                                                                                                                                                  #⠀ ⠀⠀⢀⠌⠐⡄⠀⠀⠀
    LoginWindow()                                                                                                                                                           #⠀⠀⢀⠎⠀⠀  ⠘⠄⠀⠀
    
def restart_client():
    """Перезапуск клиента"""
    python = sys.executable
    os.execl(python, python, *sys.argv)

# В классе LoginWindow добавьте метод:
def on_connection_failed(self, error_message):
    """Обработка неудачного подключения"""
    messagebox.showerror("Ошибка подключения", error_message)
    # Остаемся в окне входа
    self.login_password.delete(0, tk.END)
    self.login_password.focus()

if __name__ == "__main__":
    main()
