import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, colorchooser
import pickle
import webbrowser
from client.config import THEMES, FONTS

class UISettingsDialog:
    """Диалог настройки интерфейса"""
    
    def __init__(self, parent, ui_settings, on_save):
        self.ui_settings = ui_settings
        self.on_save = on_save
        self.temp_settings = self._copy_settings(ui_settings)
        
        self.window = tk.Toplevel(parent)
        self.window.title("Настройки интерфейса")
        self.window.geometry("500x400")
        self.window.resizable(False, False)
        self.window.transient(parent)
        self.window.grab_set()
        
        self.create_widgets()
    
    def _copy_settings(self, settings):
        """Копирование настроек"""
        class TempSettings:
            pass
        temp = TempSettings()
        temp.__dict__.update(settings.__dict__.copy())
        return temp
    
    def create_widgets(self):
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Вкладка "Тема"
        theme_frame = ttk.Frame(notebook)
        notebook.add(theme_frame, text="Тема")
        self.create_theme_tab(theme_frame)
        
        # Вкладка "Шрифты"
        font_frame = ttk.Frame(notebook)
        notebook.add(font_frame, text="Шрифты")
        self.create_font_tab(font_frame)
        
        # Вкладка "Чат"
        chat_frame = ttk.Frame(notebook)
        notebook.add(chat_frame, text="Чат")
        self.create_chat_tab(chat_frame)
        
        # Кнопки
        btn_frame = ttk.Frame(self.window)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(btn_frame, text="Применить", command=self.apply).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Сохранить", command=self.save).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="Отмена", command=self.window.destroy).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="Сброс", command=self.reset).pack(side=tk.RIGHT, padx=5)
    
    def create_theme_tab(self, parent):
        theme_frame = ttk.LabelFrame(parent, text="Выберите тему", padding=10)
        theme_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        self.theme_var = tk.StringVar(value=self.temp_settings.theme)
        
        for i, (theme_name, colors) in enumerate(THEMES.items()):
            rb = ttk.Radiobutton(theme_frame, text=theme_name, variable=self.theme_var,
                                value=theme_name, command=self.on_theme_change)
            rb.grid(row=i, column=0, sticky='w', padx=10, pady=5)
            
            color_frame = tk.Frame(theme_frame, bg=colors['bg'], width=30, height=20)
            color_frame.grid(row=i, column=1, padx=5)
            
            text_frame = tk.Frame(theme_frame, bg=colors['text_bg'], width=30, height=20)
            text_frame.grid(row=i, column=2, padx=5)
    
    def create_font_tab(self, parent):
        font_frame = ttk.LabelFrame(parent, text="Выберите шрифт", padding=10)
        font_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        self.font_var = tk.StringVar()
        current_font = next((name for name, f in FONTS.items() if f == self.temp_settings.main_font), "Средний")
        self.font_var.set(current_font)
        
        for i, font_name in enumerate(FONTS.keys()):
            rb = ttk.Radiobutton(font_frame, text=font_name, variable=self.font_var,
                                value=font_name, command=self.on_font_change)
            rb.grid(row=i, column=0, sticky='w', padx=10, pady=5)
    
    def create_chat_tab(self, parent):
        settings_frame = ttk.Frame(parent, padding=10)
        settings_frame.pack(fill=tk.BOTH, expand=True)
        
        # Ширина чата
        width_frame = ttk.Frame(settings_frame)
        width_frame.pack(fill=tk.X, pady=5)
        ttk.Label(width_frame, text="Ширина сообщений:").pack(side=tk.LEFT)
        self.width_var = tk.IntVar(value=self.temp_settings.chat_width)
        width_scale = ttk.Scale(width_frame, from_=400, to=1000, variable=self.width_var,
                               orient=tk.HORIZONTAL, command=self.on_width_change)
        width_scale.pack(side=tk.LEFT, padx=10, fill=tk.X, expand=True)
        self.width_label = ttk.Label(width_frame, text=str(self.width_var.get()))
        self.width_label.pack(side=tk.RIGHT)
        
        # Опции
        self.timestamps_var = tk.BooleanVar(value=self.temp_settings.show_timestamps)
        ttk.Checkbutton(settings_frame, text="Показывать время сообщений",
                       variable=self.timestamps_var).pack(anchor='w', pady=5)
        
        self.auto_scroll_var = tk.BooleanVar(value=self.temp_settings.auto_scroll)
        ttk.Checkbutton(settings_frame, text="Автоматическая прокрутка",
                       variable=self.auto_scroll_var).pack(anchor='w', pady=5)
        
        # Выравнивание сообщений
        align_frame = ttk.LabelFrame(settings_frame, text="Выравнивание сообщений", padding=10)
        align_frame.pack(fill=tk.X, pady=10)
        
        self.align_var = tk.StringVar(value=self.temp_settings.message_align)
        ttk.Radiobutton(align_frame, text="Слева", variable=self.align_var,
                       value="left").pack(anchor='w')
        ttk.Radiobutton(align_frame, text="Справа", variable=self.align_var,
                       value="right").pack(anchor='w')
    
    def on_theme_change(self):
        self.temp_settings.theme = self.theme_var.get()
        self.temp_settings.colors = THEMES[self.temp_settings.theme].copy()
    
    def on_font_change(self):
        font_name = self.font_var.get()
        self.temp_settings.main_font = FONTS[font_name]
        self.temp_settings.bold_font = (self.temp_settings.main_font[0], self.temp_settings.main_font[1], 'bold')
        self.temp_settings.small_font = (self.temp_settings.main_font[0], self.temp_settings.main_font[1]-2)
    
    def on_width_change(self, value):
        self.width_label.config(text=str(int(float(value))))
        self.temp_settings.chat_width = int(float(value))
    
    def apply(self):
        """Применить изменения без сохранения"""
        self.ui_settings.__dict__.update(self.temp_settings.__dict__)
        self.on_save()
        self.window.destroy()
    
    def save(self):
        self.ui_settings.__dict__.update(self.temp_settings.__dict__)
        self.ui_settings.save()
        self.on_save()
        self.window.destroy()
    
    def reset(self):
        self.temp_settings = self._copy_settings(self.ui_settings.__class__())
        self.theme_var.set(self.temp_settings.theme)
        self.font_var.set(next((name for name, f in FONTS.items() if f == self.temp_settings.main_font), "Средний"))
        self.width_var.set(self.temp_settings.chat_width)
        self.timestamps_var.set(self.temp_settings.show_timestamps)
        self.auto_scroll_var.set(self.temp_settings.auto_scroll)
        self.align_var.set(self.temp_settings.message_align)
        self.width_label.config(text=str(self.temp_settings.chat_width))

class AudioSettingsDialog:
    """Диалог настройки аудио"""
    
    def __init__(self, parent, audio_manager, on_save):
        self.audio_manager = audio_manager
        self.on_save = on_save
        self.temp_manager = audio_manager  # Временная ссылка
        
        self.window = tk.Toplevel(parent)
        self.window.title("Настройки аудио")
        self.window.geometry("600x700")
        self.window.resizable(False, False)
        self.window.transient(parent)
        self.window.grab_set()
        
        self.create_widgets()
    
    def create_widgets(self):
        # Создаем вкладки
        notebook = ttk.Notebook(self.window)
        notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Вкладка устройств
        devices_frame = ttk.Frame(notebook)
        notebook.add(devices_frame, text="Устройства")
        self.create_devices_tab(devices_frame)
        
        # Громкость
        volume_frame = ttk.Frame(notebook)
        notebook.add(volume_frame, text="Громкость")
        self.create_volume_tab(volume_frame)
        
        # Кнопки
        btn_frame = ttk.Frame(self.window)
        btn_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(btn_frame, text="✅ Сохранить", command=self.save).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="❌ Отмена", command=self.window.destroy).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="🔄 Сброс", command=self.reset).pack(side=tk.RIGHT, padx=5)
    
    def create_devices_tab(self, parent):
        """Вкладка выбора устройств"""
        main_frame = ttk.Frame(parent, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Информация
        info_text = "Выберите устройства для входа (микрофон) и выхода (динамики)"
        ttk.Label(main_frame, text=info_text, foreground="blue").pack(pady=5)
        
        # Входное устройство
        input_frame = ttk.LabelFrame(main_frame, text="🎤 Микрофон (вход)", padding=10)
        input_frame.pack(fill=tk.X, pady=10)
        
        self.input_var = tk.StringVar()
        input_values = [f"{d['name']} ({d['channels']} каналов, {d['rate']} Hz)" 
                       for d in self.audio_manager.input_devices]
        
        self.input_combo = ttk.Combobox(input_frame, textvariable=self.input_var,
                                       values=input_values, width=60, state='readonly')
        self.input_combo.pack(pady=5)
        
        # Устанавливаем текущее выбранное устройство
        if self.audio_manager.input_device:
            for i, device in enumerate(self.audio_manager.input_devices):
                if device['id'] == self.audio_manager.input_device['id']:
                    self.input_combo.current(i)
                    break
        elif input_values:
            self.input_combo.current(0)
        
        ttk.Button(input_frame, text="🎤 Тест микрофона", 
                  command=self.test_microphone).pack(pady=5)
        
        # Выходное устройство
        output_frame = ttk.LabelFrame(main_frame, text="🔊 Динамики (выход)", padding=10)
        output_frame.pack(fill=tk.X, pady=10)
        
        self.output_var = tk.StringVar()
        output_values = [f"{d['name']} ({d['channels']} каналов, {d['rate']} Hz)" 
                        for d in self.audio_manager.output_devices]
        
        self.output_combo = ttk.Combobox(output_frame, textvariable=self.output_var,
                                        values=output_values, width=60, state='readonly')
        self.output_combo.pack(pady=5)
        
        # Устанавливаем текущее выбранное устройство
        if self.audio_manager.output_device:
            for i, device in enumerate(self.audio_manager.output_devices):
                if device['id'] == self.audio_manager.output_device['id']:
                    self.output_combo.current(i)
                    break
        elif output_values:
            self.output_combo.current(0)
        
        ttk.Button(output_frame, text="🔊 Тест динамиков", 
                  command=self.test_speakers).pack(pady=5)
        
        # Качество звука
        quality_frame = ttk.LabelFrame(main_frame, text="⚡ Качество звука", padding=10)
        quality_frame.pack(fill=tk.X, pady=10)
        
        rate_frame = ttk.Frame(quality_frame)
        rate_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(rate_frame, text="Частота дискретизации:").pack(side=tk.LEFT)
        
        self.rate_var = tk.IntVar(value=self.audio_manager.sample_rate)
        rates = [8000, 16000, 22050, 44100, 48000, 96000]
        rate_combo = ttk.Combobox(rate_frame, textvariable=self.rate_var,
                                  values=rates, width=10, state='readonly')
        rate_combo.pack(side=tk.LEFT, padx=5)
        ttk.Label(rate_frame, text="Гц").pack(side=tk.LEFT)
    
    def create_volume_tab(self, parent):
        """НОВАЯ ВКЛАДКА: Настройки громкости"""
        main_frame = ttk.Frame(parent, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Заголовок
        ttk.Label(main_frame, text="Настройка громкости", 
                 font=('Arial', 14, 'bold')).pack(pady=10)
        
        # Информация
        info_text = "Регулировка громкости для разных источников (0-200%)"
        ttk.Label(main_frame, text=info_text, foreground="blue").pack(pady=5)
        
        # === Громкость микрофона ===
        mic_frame = ttk.LabelFrame(main_frame, text="🎤 Громкость микрофона", padding=15)
        mic_frame.pack(fill=tk.X, pady=10)
        
        mic_slider_frame = ttk.Frame(mic_frame)
        mic_slider_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(mic_slider_frame, text="0%").pack(side=tk.LEFT)
        
        self.mic_volume_var = tk.DoubleVar(value=self.audio_manager.microphone_volume)
        mic_slider = ttk.Scale(mic_slider_frame, from_=0, to=200, 
                               orient=tk.HORIZONTAL,
                               variable=self.mic_volume_var,
                               command=lambda v: self.mic_label.config(text=f"{int(float(v))}%"))
        mic_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)
        
        ttk.Label(mic_slider_frame, text="200%").pack(side=tk.RIGHT)
        
        # Значение
        value_frame = ttk.Frame(mic_frame)
        value_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(value_frame, text="Текущее значение:").pack(side=tk.LEFT, padx=5)
        self.mic_label = ttk.Label(value_frame, text=f"{self.audio_manager.microphone_volume}%", 
                                   font=('Arial', 10, 'bold'))
        self.mic_label.pack(side=tk.LEFT, padx=5)
        
        # Пояснение
        ttk.Label(mic_frame, text="Громкость вашего микрофона (для собеседника)", 
                 font=('Arial', 8), foreground='gray').pack(anchor='w', padx=5)
        
        # === Громкость динамиков ===
        speaker_frame = ttk.LabelFrame(main_frame, text="🔊 Громкость динамиков", padding=15)
        speaker_frame.pack(fill=tk.X, pady=10)
        
        speaker_slider_frame = ttk.Frame(speaker_frame)
        speaker_slider_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(speaker_slider_frame, text="0%").pack(side=tk.LEFT)
        
        self.speaker_volume_var = tk.DoubleVar(value=self.audio_manager.speaker_volume)
        speaker_slider = ttk.Scale(speaker_slider_frame, from_=0, to=200, 
                                   orient=tk.HORIZONTAL,
                                   variable=self.speaker_volume_var,
                                   command=lambda v: self.speaker_label.config(text=f"{int(float(v))}%"))
        speaker_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)
        
        ttk.Label(speaker_slider_frame, text="200%").pack(side=tk.RIGHT)
        
        # Значение
        value_frame = ttk.Frame(speaker_frame)
        value_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(value_frame, text="Текущее значение:").pack(side=tk.LEFT, padx=5)
        self.speaker_label = ttk.Label(value_frame, text=f"{self.audio_manager.speaker_volume}%", 
                                       font=('Arial', 10, 'bold'))
        self.speaker_label.pack(side=tk.LEFT, padx=5)
        
        # Пояснение
        ttk.Label(speaker_frame, text="Громкость звуков приложения (системные звуки)", 
                 font=('Arial', 8), foreground='gray').pack(anchor='w', padx=5)
        
        # === Громкость звонка ===
        call_frame = ttk.LabelFrame(main_frame, text="📞 Громкость собеседника в звонке", padding=15)
        call_frame.pack(fill=tk.X, pady=10)
        
        call_slider_frame = ttk.Frame(call_frame)
        call_slider_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(call_slider_frame, text="0%").pack(side=tk.LEFT)
        
        self.call_volume_var = tk.DoubleVar(value=self.audio_manager.call_volume)
        call_slider = ttk.Scale(call_slider_frame, from_=0, to=200, 
                                orient=tk.HORIZONTAL,
                                variable=self.call_volume_var,
                                command=lambda v: self.call_label.config(text=f"{int(float(v))}%"))
        call_slider.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=10)
        
        ttk.Label(call_slider_frame, text="200%").pack(side=tk.RIGHT)
        
        # Значение
        value_frame = ttk.Frame(call_frame)
        value_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(value_frame, text="Текущее значение:").pack(side=tk.LEFT, padx=5)
        self.call_label = ttk.Label(value_frame, text=f"{self.audio_manager.call_volume}%", 
                                    font=('Arial', 10, 'bold'))
        self.call_label.pack(side=tk.LEFT, padx=5)
        
        # Пояснение
        ttk.Label(call_frame, text="Громкость голоса собеседника во время звонка", 
                 font=('Arial', 8), foreground='gray').pack(anchor='w', padx=5)
        
        # Кнопки быстрой настройки
        quick_frame = ttk.Frame(main_frame)
        quick_frame.pack(fill=tk.X, pady=15)
        
        ttk.Label(quick_frame, text="Быстрая установка:").pack(side=tk.LEFT, padx=5)
        
        ttk.Button(quick_frame, text="50%", width=5,
                  command=lambda: self.set_all_volumes(50)).pack(side=tk.LEFT, padx=2)
        ttk.Button(quick_frame, text="75%", width=5,
                  command=lambda: self.set_all_volumes(75)).pack(side=tk.LEFT, padx=2)
        ttk.Button(quick_frame, text="100%", width=5,
                  command=lambda: self.set_all_volumes(100)).pack(side=tk.LEFT, padx=2)
        ttk.Button(quick_frame, text="125%", width=5,
                  command=lambda: self.set_all_volumes(125)).pack(side=tk.LEFT, padx=2)
        ttk.Button(quick_frame, text="150%", width=5,
                  command=lambda: self.set_all_volumes(150)).pack(side=tk.LEFT, padx=2)
    
    def set_all_volumes(self, value):
        """Установить все ползунки на одно значение"""
        self.mic_volume_var.set(value)
        self.speaker_volume_var.set(value)
        self.call_volume_var.set(value)
        self.mic_label.config(text=f"{value}%")
        self.speaker_label.config(text=f"{value}%")
        self.call_label.config(text=f"{value}%")
    
    def test_microphone(self):
        """Тест выбранного микрофона"""
        idx = self.input_combo.current()
        if idx >= 0:
            old_device = self.audio_manager.input_device
            self.audio_manager.input_device = self.audio_manager.input_devices[idx]
            
            if self.audio_manager.test_microphone():
                messagebox.showinfo("Тест", "✅ Микрофон работает!\n\nВы услышали свой голос?")
            else:
                messagebox.showerror("Ошибка", "❌ Ошибка теста микрофона")
            
            self.audio_manager.input_device = old_device
    
    def test_speakers(self):
        """Тест выбранных динамиков"""
        idx = self.output_combo.current()
        if idx >= 0:
            old_device = self.audio_manager.output_device
            self.audio_manager.output_device = self.audio_manager.output_devices[idx]
            
            if self.audio_manager.test_speakers():
                messagebox.showinfo("Тест", "✅ Динамики работают!\n\nВы слышали звук?")
            else:
                messagebox.showerror("Ошибка", "❌ Ошибка теста динамиков")
            
            self.audio_manager.output_device = old_device
    
    def save(self):
        """Сохранение настроек"""
        # Сохраняем устройства
        in_idx = self.input_combo.current()
        out_idx = self.output_combo.current()
        
        if in_idx >= 0:
            self.audio_manager.input_device = self.audio_manager.input_devices[in_idx]
        if out_idx >= 0:
            self.audio_manager.output_device = self.audio_manager.output_devices[out_idx]
        
        # Сохраняем частоту
        self.audio_manager.sample_rate = self.rate_var.get()
        
        # Сохраняем настройки громкости
        self.audio_manager.microphone_volume = int(self.mic_volume_var.get())
        self.audio_manager.speaker_volume = int(self.speaker_volume_var.get())
        self.audio_manager.call_volume = int(self.call_volume_var.get())
        
        # Сохраняем в файл
        self.audio_manager.save_volume_settings()
        
        self.on_save(self.audio_manager)
        self.window.destroy()
        messagebox.showinfo("Успех", "✅ Настройки аудио сохранены!")
    
    def reset(self):
        """Сброс настроек"""
        self.audio_manager.input_device = self.audio_manager.input_devices[0] if self.audio_manager.input_devices else None
        self.audio_manager.output_device = self.audio_manager.output_devices[0] if self.audio_manager.output_devices else None
        self.audio_manager.sample_rate = 48000
        self.audio_manager.microphone_volume = 100
        self.audio_manager.speaker_volume = 100
        self.audio_manager.call_volume = 100
        
        # Обновляем интерфейс
        if self.audio_manager.input_devices:
            self.input_combo.current(0)
        if self.audio_manager.output_devices:
            self.output_combo.current(0)
        self.rate_var.set(48000)
        self.mic_volume_var.set(100)
        self.speaker_volume_var.set(100)
        self.call_volume_var.set(100)
        self.mic_label.config(text="100%")
        self.speaker_label.config(text="100%")
        self.call_label.config(text="100%")
        
        messagebox.showinfo("Сброс", "Настройки сброшены к значениям по умолчанию")
        
class HelpWindow:
    """Окно помощи"""
    
    def __init__(self, parent):
        self.window = tk.Toplevel(parent)
        self.window.title("Помощь")
        self.window.geometry("500x400")
        self.window.resizable(True, True)
        self.window.transient(parent)
        
        self.create_widgets()
    
    def create_widgets(self):
        text_area = scrolledtext.ScrolledText(self.window, wrap=tk.WORD, font=('Arial', 10))
        text_area.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        help_text = """
        📱 sᴛʀᴀɴɢᴇ ᴄʜᴀᴛ - РУКОВОДСТВО ПОЛЬЗОВАТЕЛЯ
        ==========================================

        💬 ОТПРАВКА СООБЩЕНИЙ
        --------------------
        • Текстовые сообщения: введите текст и нажмите Ctrl+Enter
        • Эмодзи: нажмите кнопку 😊 рядом с полем ввода
        • Голосовые сообщения: нажмите "Голосовое" и запишите голосовое сообщение
        • Любые файлы отправляются через кнопки рядом с полем ввода 
        
        📊 СТАТУСЫ СООБЩЕНИЙ
        -------------------
        • ⏳ - отправляется
        • ✓ - отправлено
        • ✓✓ - доставлено
        • ❌ - ошибка доставки
        
        👍 РЕАКЦИИ НА СООБЩЕНИЯ
        ----------------------
        • Нажмите кнопку ➕ рядом с сообщением
        • Выберите эмодзи из появившегося окна
        
        📞 ЗВОНКИ
        ---------
        • Начать звонок: выберите пользователя и нажмите "Позвонить"
        Для групповых звонков:
        • Нажмите "создать комнату" либо,
        если вы подключаетесь к уже существующей комнате:
        • Нажмите "Обновить список"
        • Нажмите "Подключиться"
        • Введите код комнаты
        • Подключитесь
        
        ⌨️ ГОРЯЧИЕ КЛАВИШИ
        ------------------
        • Ctrl+Enter: отправить сообщение
        • Escape: закрыть окно
        """
        
        text_area.insert('30.0', help_text)
        text_area.config(state='disabled')

class AboutWindow:
    """Окно о программе"""
    
    def __init__(self, parent):
        self.window = tk.Toplevel(parent)
        self.window.title("О программе")
        self.window.geometry("500x400")
        self.window.resizable(False, False)
        self.window.transient(parent)
        
        self.create_widgets()
    
    def create_widgets(self):
        main_frame = ttk.Frame(self.window, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        ttk.Label(main_frame, text="▼sᴛʀᴀɴɢᴇ ᴄʜᴀᴛ▼", 
                 font=('Arial', 16, 'bold')).pack(pady=10)
        
        ttk.Label(main_frame, text="Версия 33.0", 
                 font=('Arial', 10)).pack()
        
        ttk.Separator(main_frame, orient='horizontal').pack(fill=tk.X, pady=10)
        
        # Создаем фрейм для текста с прокруткой
        text_frame = ttk.Frame(main_frame)
        text_frame.pack(fill=tk.BOTH, expand=True, pady=10)
        
        # Текст с прокруткой
        text_widget = tk.Text(text_frame, wrap=tk.WORD, font=('Arial', 9), 
                             height=12, relief=tk.FLAT, borderwidth=0)
        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # Скроллбар
        scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL, command=text_widget.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text_widget.config(yscrollcommand=scrollbar.set)
        
        info_text = """
    ▼P2P-мессенджер StrangeChat▼

    Разработан участником команды StrangeTeam
    Создатель: Fl1z (Григорий Рудских)
    Создан быть безопасным и свободным.
    Соц. сети команды:
    Telegram channel: https://t.me/StrangeZone
    Telegram profile: @StrangeHillCo
    YouTube: www.youtube.com/@StrangeH1ll
    Pinterest: https://pin.it/xJVvMzm94

    (Код был отредактирован при помощи DeepSeek)
    © 2026 StrangeTeam
        """
        
        text_widget.insert('1.0', info_text)
        
        # Делаем ссылки кликабельными
        def make_link_clickable(text_widget, url, start_idx, end_idx):
            text_widget.tag_add(url, start_idx, end_idx)
            text_widget.tag_config(url, foreground="blue", underline=1)
            text_widget.tag_bind(url, "<Button-1>", lambda e, url=url: webbrowser.open(url))
            text_widget.tag_bind(url, "<Enter>", lambda e: text_widget.config(cursor="hand2"))
            text_widget.tag_bind(url, "<Leave>", lambda e: text_widget.config(cursor=""))
        
        # Находим и делаем кликабельными все ссылки
        text_content = text_widget.get('1.0', 'end-1c')
        lines = text_content.split('\n')
        
        current_pos = '1.0'
        urls = [
            'https://t.me/StrangeZone',
            'www.youtube.com/@StrangeH1ll',
            'https://pin.it/xJVvMzm94'
        ]
        
        for line_num, line in enumerate(lines, start=1):
            for url in urls:
                if url in line:
                    start_char = line.find(url)
                    if start_char >= 0:
                        start_idx = f"{line_num}.{start_char}"
                        end_idx = f"{line_num}.{start_char + len(url)}"
                        make_link_clickable(text_widget, url, start_idx, end_idx)
        
        text_widget.config(state='disabled')
        
        ttk.Separator(main_frame, orient='horizontal').pack(fill=tk.X, pady=10)
        
        ttk.Button(main_frame, text="Закрыть", 
                  command=self.window.destroy).pack(pady=10)
