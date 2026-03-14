import tkinter as tk
from tkinter import ttk
import time
from client.config import THEMES

class MainWindow:
    """Главное окно приложения"""
    
    def __init__(self, root, ui_settings, username, server_ip, server_port="",
                 on_user_select=None, on_send_message=None, on_start_call=None,
                 on_record_voice=None, on_send_file=None, on_open_ui_settings=None,
                 on_open_audio_settings=None, on_reconnect=None, on_refresh_users=None,
                 on_show_help=None, on_show_about=None, on_emoji_picker=None,
                 on_increase_font=None, on_decrease_font=None, on_set_theme=None,
                 on_clear_chat=None, on_sync_group_rooms=None):
        
        self.root = root
        self.ui_settings = ui_settings
        self.username = username
        self.server_ip = server_ip
        self.server_port = server_port
        self.on_user_select = on_user_select
        self.on_send_message = on_send_message
        self.on_start_call = on_start_call
        self.on_record_voice = on_record_voice
        self.on_send_file = on_send_file
        self.on_open_ui_settings = on_open_ui_settings
        self.on_open_audio_settings = on_open_audio_settings
        self.on_reconnect = on_reconnect
        self.on_refresh_users = on_refresh_users
        self.on_show_help = on_show_help
        self.on_show_about = on_show_about
        self.on_emoji_picker = on_emoji_picker
        self.on_increase_font = on_increase_font
        self.on_decrease_font = on_decrease_font
        self.on_set_theme = on_set_theme
        self.on_clear_chat = on_clear_chat
        self.on_sync_group_rooms = on_sync_group_rooms
        
        # Атрибуты для групповых звонков
        self.on_create_group_room = None
        self.on_join_group_room = None
        self.on_load_older_messages = None
        
        # Для хранения сообщений
        self.all_messages = []
        self.current_chat_user = None
        self.client = None
        self.message_widgets = {}
        self.message_heights = {}
        self.total_height = 10
        
        # Эти атрибуты будут созданы в _create_widgets
        self.canvas = None
        self.scrollable_frame = None
        self.v_scrollbar = None
        
        self.emoji_picker = None
        self.message_bubbles = {}
        
        # Устанавливаем заголовок окна
        if server_port:
            root.title(f"Мессенджер - {username} (сервер: {server_ip}{server_port})")
        else:
            root.title(f"Мессенджер - {username} (сервер: {server_ip})")
        
        root.geometry("1100x750")
        
        # Центрируем окно
        root.update_idletasks()
        width = root.winfo_width()
        height = root.winfo_height()
        x = (root.winfo_screenwidth() // 2) - (width // 2)
        y = (root.winfo_screenheight() // 2) - (height // 2)
        root.geometry(f'{width}x{height}+{x}+{y}')
        
        self._create_menu()
        self._create_widgets()
        self._apply_theme()
        self._bind_events()

    def _bind_events(self):
        """Привязка событий"""
        try:
            # Привязываем события к canvas
            if hasattr(self, 'canvas') and self.canvas:
                self.canvas.bind("<MouseWheel>", self._on_mousewheel)
                self.canvas.bind("<Button-4>", self._on_mousewheel)
                self.canvas.bind("<Button-5>", self._on_mousewheel)
            
            # Привязываем события к scrollable_frame
            if hasattr(self, 'scrollable_frame') and self.scrollable_frame:
                self.scrollable_frame.bind("<MouseWheel>", self._on_mousewheel)
                self.scrollable_frame.bind("<Button-4>", self._on_mousewheel)
                self.scrollable_frame.bind("<Button-5>", self._on_mousewheel)
            
            print("✅ События привязаны")
        except Exception as e:
            print(f"❌ Ошибка привязки событий: {e}")

    def _on_mousewheel(self, event):
        """Обработка колесика мыши"""
        try:
            if hasattr(self, 'canvas') and self.canvas:
                # Определяем направление прокрутки
                if event.num == 4 or (hasattr(event, 'delta') and event.delta > 0):
                    self.canvas.yview_scroll(-1, "units")
                else:
                    self.canvas.yview_scroll(1, "units")
            return "break"
        except Exception as e:
            print(f"Ошибка прокрутки: {e}")
        
    def _create_menu(self):
        """Создание меню"""
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # Меню "Файл"
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Файл", menu=file_menu)
        file_menu.add_command(label="Настройки интерфейса", command=self.on_open_ui_settings)
        file_menu.add_command(label="Настройки аудио", command=self.on_open_audio_settings)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", command=self.root.quit)
        
        # Меню "Вид"
        view_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Вид", menu=view_menu)
        
        # Подменю с темами
        theme_menu = tk.Menu(view_menu, tearoff=0)
        view_menu.add_cascade(label="Темы", menu=theme_menu)
        
        # Добавляем все темы
        for theme_name in THEMES.keys():
            theme_menu.add_command(
                label=theme_name,
                command=lambda t=theme_name: self.on_set_theme(t)
            )
        
        view_menu.add_separator()
        view_menu.add_command(label="Увеличить шрифт", command=self.on_increase_font)
        view_menu.add_command(label="Уменьшить шрифт", command=self.on_decrease_font)
        
        # Меню "Помощь"
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="Помощь", menu=help_menu)
        help_menu.add_command(label="Помощь", command=self.on_show_help)
        help_menu.add_command(label="О программе", command=self.on_show_about)
    
    def _create_widgets(self):
        """Создание виджетов"""
        # Главный контейнер
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Левая панель
        left_frame = ttk.Frame(main_frame, width=250)
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 5))
        left_frame.pack_propagate(False)
        
        self._create_left_panel(left_frame)
        
        # Правая панель
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        self._create_right_panel(right_frame)
        self._create_bottom_panel(right_frame)
        
        # После создания всех виджетов, убедимся что canvas существует
        if not hasattr(self, 'canvas') or not self.canvas:
            print("⚠️ Canvas не был создан в _create_right_panel")
            self.canvas = self._find_canvas()
    
    def _create_left_panel(self, parent):
        """Создание левой панели"""
        # Информация о сервере
        server_frame = ttk.LabelFrame(parent, text="Сервер", padding=5)
        server_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(server_frame, text=f"IP: {self.server_ip}", 
                 font=self.ui_settings.bold_font).pack(anchor='w')
        ttk.Label(server_frame, text=f"Порт: 8765",
                 font=self.ui_settings.main_font).pack(anchor='w')
        
        # Статус
        status_frame = ttk.LabelFrame(parent, text="Статус", padding=5)
        status_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.status_label = ttk.Label(status_frame, text="Подключение...", 
                                      foreground="orange", font=self.ui_settings.bold_font)
        self.status_label.pack(anchor='w')
        
        # Индикатор звонка
        self.call_indicator = tk.Label(status_frame, text="", 
                                       font=('Arial', 10),
                                       bg=self.ui_settings.colors['bg'])
        self.call_indicator.pack(anchor='w', pady=(5, 0))
        
        # Пользователи онлайн
        users_frame = ttk.LabelFrame(parent, text="Пользователи онлайн", padding=5)
        users_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        self.users_listbox = tk.Listbox(users_frame, width=25, height=15,
                                        font=self.ui_settings.main_font,
                                        selectbackground=self.ui_settings.colors['select'],
                                        bg=self.ui_settings.colors['entry'],
                                        fg=self.ui_settings.colors['entry_fg'])
        self.users_listbox.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
        self.users_listbox.bind('<<ListboxSelect>>', self._on_user_select)
        self.users_listbox.bind('<Double-Button-1>', lambda e: self.on_start_call())
        
        # Кнопки для обычных звонков
        btn_frame = ttk.Frame(users_frame)
        btn_frame.pack(fill=tk.X, pady=5)
        
        self.refresh_btn = ttk.Button(btn_frame, text="Обновить", command=self.on_refresh_users)
        self.refresh_btn.pack(side=tk.LEFT, padx=2)
        
        # Кнопка переподключения
        self.reconnect_btn = ttk.Button(btn_frame, text="Переподкл.", command=self._on_reconnect)
        self.reconnect_btn.pack(side=tk.LEFT, padx=2)
        
        self.call_btn = ttk.Button(users_frame, text="📞 Позвонить", command=self.on_start_call, state='disabled')
        self.call_btn.pack(pady=5)
        
        # Система групповых звонков
        group_frame = ttk.LabelFrame(parent, text="Групповые звонки", padding=5)
        group_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.create_room_btn = ttk.Button(group_frame, text="➕ Создать комнату", 
                                          command=self._on_create_group_room)
        self.create_room_btn.pack(fill=tk.X, pady=2)
        
        self.join_room_btn = ttk.Button(group_frame, text="🔗 Присоединиться", 
                                        command=self._on_join_group_room)
        self.join_room_btn.pack(fill=tk.X, pady=2)
        
        self.sync_btn = ttk.Button(group_frame, text="🔄 Обновить список", 
                                    command=self._on_sync_rooms)
        self.sync_btn.pack(fill=tk.X, pady=2)
        
        self.active_rooms_label = ttk.Label(group_frame, text="Активных комнат: 0",
                                            font=self.ui_settings.small_font)
        self.active_rooms_label.pack(anchor='w', pady=2)
        
        # Профиль
        profile_frame = ttk.LabelFrame(parent, text="Профиль", padding=5)
        profile_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(profile_frame, text=f"Имя: {self.username}", 
                 font=self.ui_settings.bold_font).pack(anchor='w')
        ttk.Label(profile_frame, text=f"Файлы до 10 ГБ | Статусы | Реакции",
                 font=self.ui_settings.small_font).pack(anchor='w')
    
    def _create_right_panel(self, parent):
        """Создание правой панели (чат)"""
        # Заголовок чата с кнопками очистки
        chat_header = ttk.Frame(parent)
        chat_header.pack(fill=tk.X, pady=5)
        
        self.chat_title = ttk.Label(chat_header, text="Выберите пользователя", 
                                    font=self.ui_settings.bold_font)
        self.chat_title.pack(side=tk.LEFT, padx=5)
        
        self.clear_chat_frame = ttk.Frame(chat_header)
        self.clear_chat_frame.pack(side=tk.RIGHT, padx=5)
        
        self.clear_self_btn = ttk.Button(
            self.clear_chat_frame, 
            text="🗑️ Очистить у себя", 
            command=self._on_clear_self,
            state='disabled'
        )
        self.clear_self_btn.pack(side=tk.LEFT, padx=2)
        
        self.clear_both_btn = ttk.Button(
            self.clear_chat_frame, 
            text="🗑️ Очистить у всех", 
            command=self._on_clear_both,
            state='disabled'
        )
        self.clear_both_btn.pack(side=tk.LEFT, padx=2)
        
        # Прогресс бар
        self.progress_frame = ttk.Frame(parent)
        self.progress_frame.pack(fill=tk.X, padx=5, pady=2)
        
        self.progress_label = ttk.Label(self.progress_frame, text="", font=self.ui_settings.small_font)
        self.progress_label.pack(side=tk.LEFT)
        
        self.progress_bar = ttk.Progressbar(self.progress_frame, length=200, mode='determinate')
        self.progress_bar.pack(side=tk.RIGHT, padx=5)
        self.progress_bar.pack_forget()
        
        # Область сообщений
        chat_frame = ttk.Frame(parent)
        chat_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # ВАЖНО: принудительно задаем минимальный размер
        chat_frame.update_idletasks()
        
        # Создаем холст с прокруткой
        self.canvas = tk.Canvas(chat_frame, bg=self.ui_settings.colors['canvas'],
                               highlightthickness=0)
        
        # Вертикальный скроллбар
        self.v_scrollbar = ttk.Scrollbar(chat_frame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.v_scrollbar.set)
        
        # Фрейм для сообщений
        self.scrollable_frame = ttk.Frame(self.canvas)
        
        # Размещаем с правильными весами
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.v_scrollbar.grid(row=0, column=1, sticky="ns")
        
        # Настраиваем веса для растягивания
        chat_frame.grid_rowconfigure(0, weight=1)
        chat_frame.grid_columnconfigure(0, weight=1)
        
        # Создаем окно на холсте
        self.canvas_window = self.canvas.create_window((0, 0), window=self.scrollable_frame, 
                                                       anchor="nw")
        
        # ВАЖНО: принудительно устанавливаем размер canvas после размещения
        def configure_canvas(event):
            # Обновляем ширину окна при изменении размера холста
            self.canvas.itemconfig(self.canvas_window, width=event.width)
            print(f"📐 Canvas изменён: {event.width}x{event.height}")
        
        self.canvas.bind('<Configure>', configure_canvas)
        
        # Настраиваем прокрутку
        def configure_frame(event):
            """Обновление области прокрутки при изменении размера фрейма"""
            self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        
        self.scrollable_frame.bind('<Configure>', configure_frame)
        
        # Принудительно обновляем
        self.root.update_idletasks()
        
        print(f"✅ Canvas создан, начальный размер: {self.canvas.winfo_width()}x{self.canvas.winfo_height()}")
    
    def _create_bottom_panel(self, parent):
        """Создание нижней панели"""
        bottom_frame = ttk.Frame(parent)
        bottom_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # Поле ввода
        input_frame = ttk.Frame(bottom_frame)
        input_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Кнопка эмодзи
        emoji_btn = ttk.Button(input_frame, text="😊", width=3,
                               command=self.on_emoji_picker)
        emoji_btn.pack(side=tk.LEFT, padx=(0, 2))
        
        self.message_entry = tk.Text(input_frame, height=3,
                                     font=self.ui_settings.main_font,
                                     state='disabled',
                                     bg=self.ui_settings.colors['entry'],
                                     fg=self.ui_settings.colors['entry_fg'],
                                     wrap=tk.WORD)
        self.message_entry.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        self.message_entry.bind('<Control-Return>', lambda e: self._send_message())
                
        # Кнопки
        btn_frame = ttk.Frame(bottom_frame)
        btn_frame.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.send_btn = ttk.Button(btn_frame, text="Отправить", 
                                   command=self._send_message,
                                   state='disabled')
        self.send_btn.pack(pady=2)
        
        self.voice_btn = ttk.Button(btn_frame, text="Г.С.", 
                                    command=self.on_record_voice, state='disabled')
        self.voice_btn.pack(pady=2)

        self.audio_file_btn = ttk.Button(btn_frame, text="🎵 Аудио", 
                                         command=lambda: self.on_send_file('audio'), 
                                         state='disabled')
        self.audio_file_btn.pack(pady=2)
        
        self.image_btn = ttk.Button(btn_frame, text="Картинка", 
                                    command=lambda: self.on_send_file('image'), state='disabled')
        self.image_btn.pack(pady=2)
        
        self.video_btn = ttk.Button(btn_frame, text="Видео", 
                                    command=lambda: self.on_send_file('video'), state='disabled')
        self.video_btn.pack(pady=2)
        
        self.file_btn = ttk.Button(btn_frame, text=" Файл", 
                                   command=lambda: self.on_send_file('file'), state='disabled')
        self.file_btn.pack(pady=2)
    
    def _on_user_select(self, event):
        """Обработка выбора пользователя из списка"""
        selection = self.users_listbox.curselection()
        if selection:
            user = self.users_listbox.get(selection[0])
            if self.on_user_select:
                self.on_user_select(user)
                self.call_btn.config(state='normal')
                print(f"✅ Выбран пользователь: {user}")
    
    def _send_message(self):
        """Отправка сообщения"""
        message = self.message_entry.get(1.0, tk.END).strip()
        if message:
            if self.on_send_message:
                self.on_send_message(message)
                self.message_entry.delete(1.0, tk.END)
    
    def _apply_theme(self):
        """Применение темы"""
        self.root.configure(bg=self.ui_settings.colors['bg'])
        
        style = ttk.Style()
        style.theme_use('default')
        
        style.configure('.', 
                       background=self.ui_settings.colors['bg'],
                       foreground=self.ui_settings.colors['fg'],
                       troughcolor=self.ui_settings.colors['scrollbar'],
                       selectbackground=self.ui_settings.colors['select'],
                       selectforeground=self.ui_settings.colors['fg'])
        
        style.configure('TLabel', 
                       background=self.ui_settings.colors['bg'],
                       foreground=self.ui_settings.colors['fg'])
        
        style.configure('TButton', 
                       background=self.ui_settings.colors['button'],
                       foreground=self.ui_settings.colors['button_fg'])
        
        style.map('TButton',
                 background=[('active', self.ui_settings.colors['button']),
                           ('pressed', self.ui_settings.colors['select'])])
        
        style.configure('TFrame', 
                       background=self.ui_settings.colors['bg'])
        
        style.configure('TLabelframe', 
                       background=self.ui_settings.colors['bg'],
                       foreground=self.ui_settings.colors['fg'])
        
        style.configure('TLabelframe.Label', 
                       background=self.ui_settings.colors['bg'],
                       foreground=self.ui_settings.colors['fg'])
        
        style.configure('Vertical.TScrollbar',
                       background=self.ui_settings.colors['scrollbar'],
                       troughcolor=self.ui_settings.colors['bg'],
                       arrowcolor=self.ui_settings.colors['fg'])

        style.configure('Accent.TButton',
                       background='#FF9800',
                       foreground='white',
                       font=('Arial', 9, 'bold'))
        style.map('Accent.TButton',
                 background=[('active', '#F57C00'),
                           ('pressed', '#EF6C00')])
        
        style.map('Vertical.TScrollbar',
                 background=[('active', self.ui_settings.colors['scrollbar_active'])])
        
        if hasattr(self, 'message_entry'):
            self.message_entry.config(
                font=self.ui_settings.main_font,
                bg=self.ui_settings.colors['entry'],
                fg=self.ui_settings.colors['entry_fg']
            )
        
        if hasattr(self, 'users_listbox'):
            self.users_listbox.config(
                font=self.ui_settings.main_font,
                selectbackground=self.ui_settings.colors['select'],
                bg=self.ui_settings.colors['entry'],
                fg=self.ui_settings.colors['entry_fg']
            )
        
        if hasattr(self, 'status_label'):
            self.status_label.config(font=self.ui_settings.bold_font)
        
        if hasattr(self, 'chat_title'):
            self.chat_title.config(font=self.ui_settings.bold_font)
        
        if hasattr(self, 'progress_label'):
            self.progress_label.config(font=self.ui_settings.small_font)
        
        if hasattr(self, 'call_indicator'):
            self.call_indicator.config(bg=self.ui_settings.colors['bg'])
    
    def refresh_ui(self):
        """Обновление интерфейса после изменения настроек"""
        self._apply_theme()
    
    def update_connection_status(self, text, color):
        """Обновление статуса подключения"""
        self.status_label.config(text=f"Статус: {text}", foreground=color)
        
        if text == "Ошибка" or text == "Переподключение...":
            self.reconnect_btn.config(text="🔄 Переподключиться", 
                                       style='Accent.TButton')
        else:
            self.reconnect_btn.config(text="Переподкл.", style='TButton')
    
    def update_call_status(self, is_in_call, with_user=None):
        """Обновление статуса звонка"""
        if hasattr(self, 'call_indicator'):
            if is_in_call and with_user:
                self.call_indicator.config(
                    text=f"📞 В звонке с {with_user}",
                    foreground='green'
                )
                if hasattr(self, 'call_btn'):
                    self.call_btn.config(state='disabled', text='📞 В звонке')
            else:
                self.call_indicator.config(text="", foreground='black')
                if hasattr(self, 'call_btn'):
                    selection = self.users_listbox.curselection() if hasattr(self, 'users_listbox') else None
                    if selection:
                        self.call_btn.config(state='normal', text='📞 Позвонить')
                    else:
                        self.call_btn.config(state='disabled', text='📞 Позвонить')
    
    def update_users_list(self, users):
        """Обновление списка пользователей"""
        self.users_listbox.delete(0, tk.END)
        for user in sorted(users):
            self.users_listbox.insert(tk.END, user)

    def disable_chat(self):
        """Блокировка чата при потере соединения"""
        self.message_entry.config(state='disabled')
        self.send_btn.config(state='disabled')
        self.voice_btn.config(state='disabled')
        self.audio_file_btn.config(state='disabled')
        self.image_btn.config(state='disabled')
        self.video_btn.config(state='disabled')
        self.file_btn.config(state='disabled')
        self.call_btn.config(state='disabled')
        self.create_room_btn.config(state='disabled')
        self.join_room_btn.config(state='disabled')
        self.sync_btn.config(state='disabled')
    
    def enable_chat(self):
        """Активация элементов чата"""
        self.message_entry.config(state='normal')
        self.send_btn.config(state='normal')
        self.voice_btn.config(state='normal')
        self.audio_file_btn.config(state='normal')
        self.image_btn.config(state='normal')
        self.video_btn.config(state='normal')
        self.file_btn.config(state='normal')
    
    def set_chat_title(self, title):
        """Установка заголовка чата"""
        self.chat_title.config(text=title)
        self.clear_self_btn.config(state='normal')
        self.clear_both_btn.config(state='normal')
    
    def _on_clear_self(self):
        """Очистка чата только у себя"""
        if self.on_clear_chat:
            self.on_clear_chat(only_self=True)
    
    def _on_clear_both(self):
        """Очистка чата у обоих пользователей"""
        if self.on_clear_chat:
            self.on_clear_chat(only_self=False)
    
    def disable_clear_buttons(self):
        """Отключение кнопок очистки"""
        self.clear_self_btn.config(state='disabled')
        self.clear_both_btn.config(state='disabled')
    
    def _on_reconnect(self):
        """Обработчик переподключения"""
        if self.on_reconnect:
            self.on_reconnect()
    
    def _on_create_group_room(self):
        """Обработчик создания комнаты"""
        if self.on_create_group_room:
            self.on_create_group_room()
        else:
            print("❌ on_create_group_room не установлен")
    
    def _on_join_group_room(self):
        """Обработчик присоединения к комнате"""
        if self.on_join_group_room:
            self.on_join_group_room()
        else:
            print("❌ on_join_group_room не установлен")
    
    def _on_sync_rooms(self):
        """Обработчик синхронизации комнат"""
        if self.on_sync_group_rooms:
            self.on_sync_group_rooms()
        else:
            print("❌ on_sync_group_rooms не установлен")
    
    def update_active_rooms(self, count):
        """Обновить счетчик активных комнат"""
        self.active_rooms_label.config(text=f"Активных комнат: {count}")
    
    def clear_messages(self):
        """Очистка сообщений"""
        if hasattr(self, 'virtual_list'):
            self.virtual_list.clear()
        self.message_bubbles.clear()
    
    def display_message(self, user, message, client):
        """Отобразить одно новое сообщение (в конец)"""
        print(f"📨 display_message: добавление нового сообщения")
        
        # Проверяем, что это сообщение для текущего чата
        if user != self.current_chat_user:
            print(f"⚠️ Сообщение для другого чата: {user} != {self.current_chat_user}")
            return
        
        # Проверяем, что canvas существует
        if not hasattr(self, 'canvas') or not self.canvas:
            print("❌ Canvas не инициализирован")
            return
        
        # Добавляем в массив всех сообщений
        if self.all_messages is None:
            self.all_messages = []
        
        self.all_messages.append(message)
        msg_index = len(self.all_messages) - 1
        
        # Создаём ID
        msg_id = message.get('message_id')
        if not msg_id:
            msg_id = f"msg_{msg_index}_{int(time.time())}"
            message['message_id'] = msg_id
        
        # Создаём виджет
        from client.ui.message_bubble import MessageBubble
        is_own = message['from'] == self.username
        
        try:
            bubble = MessageBubble(
                self.scrollable_frame,
                message,
                self.ui_settings,
                is_own=is_own,
                on_image_click=client.show_image if hasattr(client, 'show_image') else None,
                on_video_click=client.play_video if hasattr(client, 'play_video') else None,
                on_reaction_click=client.add_reaction if hasattr(client, 'add_reaction') else None,
                on_voice_play=client.play_voice_message if hasattr(client, 'play_voice_message') else None,
                on_audio_file_click=client.play_audio_file if hasattr(client, 'play_audio_file') else None,
                message_id=msg_id,
                status_manager=client.status_manager if is_own else None,
                current_username=self.username
            )
            
            # Вычисляем позицию для нового сообщения (в самом низу)
            y_pos = self.total_height if self.total_height else 10
            
            # Измеряем высоту
            bubble.update_idletasks()
            height = bubble.winfo_reqheight()
            
            # Сохраняем
            self.message_widgets[msg_id] = bubble
            self.message_heights[msg_id] = height
            
            # Позиционируем
            bubble.place(x=5, y=y_pos, width=self.canvas.winfo_width()-10, anchor='nw')
            
            # Обновляем общую высоту
            self.total_height = y_pos + height
            self.scrollable_frame.configure(height=self.total_height)
            self.canvas.configure(scrollregion=(0, 0, 0, self.total_height))
            
            print(f"✅ Новое сообщение добавлено на y={y_pos}, высота={height}")
            
            # Прокручиваем вниз, если нужно
            if self.ui_settings.auto_scroll:
                self.root.after(50, self.scroll_to_bottom)
            
        except Exception as e:
            print(f"❌ Ошибка создания сообщения: {e}")
            import traceback
            traceback.print_exc()

    def display_all_messages(self, user, messages, client):
        """Отобразить все сообщения"""
        print(f"\n📊 ОТОБРАЖЕНИЕ {len(messages)} СООБЩЕНИЙ")
        
        self.all_messages = messages
        self.current_chat_user = user
        self.client = client
        
        # Очищаем всё
        self._clear_all()
        
        if not messages:
            print("📭 Нет сообщений для отображения")
            return
        
        # Получаем ширину canvas
        canvas_width = self.canvas.winfo_width()
        if canvas_width < 100:
            canvas_width = 400
            print(f"⚠️ Canvas ширина мала ({canvas_width}), используем {canvas_width}")
        
        print(f"📏 Canvas ширина: {canvas_width}px")
        
        # Создаём виджеты для всех сообщений
        print("📋 Создание виджетов для всех сообщений...")
        
        total_height = 10
        self.message_heights = {}
        self.message_widgets = {}
        
        for i, msg in enumerate(messages):
            try:
                # Создаём ID (с импортированным time)
                msg_id = msg.get('message_id')
                if not msg_id:
                    msg_id = f"msg_{i}_{int(time.time())}"
                    msg['message_id'] = msg_id
                
                # Создаём виджет
                from client.ui.message_bubble import MessageBubble
                is_own = msg['from'] == self.username
                
                bubble = MessageBubble(
                    self.scrollable_frame,
                    msg,
                    self.ui_settings,
                    is_own=is_own,
                    on_image_click=client.show_image if hasattr(client, 'show_image') else None,
                    on_video_click=client.play_video if hasattr(client, 'play_video') else None,
                    on_reaction_click=client.add_reaction if hasattr(client, 'add_reaction') else None,
                    on_voice_play=client.play_voice_message if hasattr(client, 'play_voice_message') else None,
                    on_audio_file_click=client.play_audio_file if hasattr(client, 'play_audio_file') else None,
                    message_id=msg_id,
                    status_manager=client.status_manager if is_own else None,
                    current_username=self.username
                )
                
                # Измеряем
                bubble.update_idletasks()
                height = bubble.winfo_reqheight()
                
                # Сохраняем
                self.message_widgets[msg_id] = bubble
                self.message_heights[msg_id] = height
                
                # ВАЖНО: регистрируем виджет в клиенте
                if client:
                    client.message_bubbles[msg_id] = bubble
                    print(f"   ✅ Виджет {msg_id[:10]}... зарегистрирован в клиенте")
                
                # Позиционируем
                bubble.place(x=5, y=total_height, width=canvas_width-10, anchor='nw')
                
                print(f"   [{i}] Создан виджет на y={total_height}, высота={height}")
                total_height += height
                
            except Exception as e:
                print(f"❌ Ошибка создания сообщения {i}: {e}")
                import traceback
                traceback.print_exc()
        
        self.total_height = total_height + 10
        
        # Настраиваем область прокрутки
        self.scrollable_frame.configure(height=self.total_height)
        self.canvas.configure(scrollregion=(0, 0, 0, self.total_height))
        
        print(f"📏 Общая высота: {self.total_height}px")
        
        # Прокручиваем в самый низ
        self.root.after(100, self._try_scroll_to_bottom)

    def _find_canvas(self):
        """Поиск canvas в виджетах"""
        try:
            # Пробуем найти canvas по имени
            for widget in self.root.winfo_children():
                if isinstance(widget, tk.Canvas):
                    print("✅ Canvas найден")
                    return widget
                # Рекурсивно ищем в дочерних виджетах
                for child in widget.winfo_children():
                    if isinstance(child, tk.Canvas):
                        print("✅ Canvas найден в дочерних виджетах")
                        return child
        except:
            pass
        return None

    def _try_scroll_to_bottom(self):
        """Попытка прокрутки вниз"""
        try:
            if hasattr(self, 'canvas') and self.canvas:
                self.canvas.yview_moveto(1.0)
                self.canvas.update_idletasks()
                print("📜 Прокрутка вниз выполнена")
        except Exception as e:
            print(f"❌ Ошибка прокрутки: {e}")

    def _clear_all(self):
        """Очистить все сообщения"""
        print("🧹 Очистка всех сообщений")
        
        # Удаляем все виджеты
        for widget in self.message_widgets.values():
            try:
                widget.destroy()
            except:
                pass
        
        # Очищаем словари
        self.message_widgets.clear()
        self.message_heights.clear()
        self.all_messages = []
        self.total_height = 10
        
        # Очищаем scrollable_frame
        if hasattr(self, 'scrollable_frame') and self.scrollable_frame:
            for widget in self.scrollable_frame.winfo_children():
                try:
                    widget.destroy()
                except:
                    pass
    
    def update_progress(self, text, maximum, value):
        """Обновление прогресс-бара"""
        self.progress_label.config(text=text)
        self.progress_bar['maximum'] = maximum
        self.progress_bar['value'] = value
        self.progress_bar.pack(side=tk.RIGHT, padx=5)
    
    def hide_progress(self):
        """Скрыть прогресс-бар"""
        self.progress_bar.pack_forget()
        self.progress_label.config(text="")
    
    def scroll_to_bottom(self):
        """Прокрутка в самый низ"""
        self._try_scroll_to_bottom()
    
    def set_client(self, client):
        """Установить ссылку на клиента"""
        self.client = client
        if hasattr(self, 'virtual_list'):
            self.virtual_list.client = client
        print(f"✅ MainWindow: клиент установлен для {client.username if client else 'None'}")

    def _set_final_statuses(self, user):
        """Установка статусов для всех своих сообщений"""
        print(f"\n📊 УСТАНОВКА ФИНАЛЬНЫХ СТАТУСОВ для чата с {user}")
        
        if user not in self.all_messages:
            print(f"❌ Нет сообщений для {user}")
            return
        
        # Отладка: что есть в message_bubbles
        print(f"📋 message_bubbles содержит {len(self.message_bubbles)} виджетов:")
        for msg_id in list(self.message_bubbles.keys())[:5]:
            print(f"   - {msg_id}")
        
        total_own = 0
        updated = 0
        not_found = 0
        
        for msg in self.all_messages[user]:
            if msg['from'] == self.username:
                total_own += 1
                message_id = msg.get('message_id')
                
                if message_id and message_id in self.message_bubbles:
                    self.status_manager.update_status(message_id, MessageStatus.DELIVERED)
                    updated += 1
                    print(f"   ✅ Статус для {message_id} обновлён")
                else:
                    not_found += 1
                    print(f"   ⚠️ Виджет для {message_id} не найден")
        
        print(f"📊 ИТОГО: своих: {total_own}, обновлено: {updated}, не найдено: {not_found}")
        
        if not_found > 0:
            print(f"🔄 Повторная попытка через 1 секунду...")
            self.root.after(1000, lambda: self._retry_missing_statuses(user))
