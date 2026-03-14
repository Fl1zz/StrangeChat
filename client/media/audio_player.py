import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import os
import base64
import tempfile
import subprocess
import sys

class AudioFilePlayer:
    """Плеер для аудиофайлов - открывает системным плеером"""
    
    def __init__(self, parent, audio_data, filename):
        self.parent = parent
        self.audio_data = audio_data
        self.filename = filename
        self.temp_file = None
        
        self.create_window()
    
    def create_window(self):
        """Создание окна с информацией и кнопками"""
        self.window = tk.Toplevel(self.parent)
        self.window.title(f"Аудиофайл: {self.filename}")
        self.window.geometry("450x450")
        self.window.resizable(False, False)
        self.window.transient(self.parent)
        self.window.grab_set()
        
        main_frame = ttk.Frame(self.window, padding=20)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Заголовок
        title_label = tk.Label(main_frame, text="🎵 Аудиофайл", 
                               font=('Arial', 16, 'bold'))
        title_label.pack(pady=(0, 10))
        
        # Иконка
        icon_label = tk.Label(main_frame, text="🎵", font=('Arial', 48))
        icon_label.pack(pady=5)
        
        # Название файла
        name_label = tk.Label(main_frame, text=self.filename, 
                              font=('Arial', 12, 'bold'),
                              wraplength=400)
        name_label.pack(pady=5)
        
        # Информация о размере
        size_kb = len(self.audio_data) / 1024
        size_mb = size_kb / 1024
        if size_mb >= 1:
            size_text = f"Размер: {size_mb:.1f} МБ"
        else:
            size_text = f"Размер: {size_kb:.0f} КБ"
        
        ttk.Label(main_frame, text=size_text).pack()
        
        # Информация о формате
        ext = os.path.splitext(self.filename)[1].upper()
        if ext:
            ttk.Label(main_frame, text=f"Формат: {ext}").pack()
        
        ttk.Separator(main_frame, orient='horizontal').pack(fill=tk.X, pady=15)
        
        # Кнопки
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(pady=10)
        
        # Кнопка воспроизведения
        self.play_btn = tk.Button(btn_frame, text="▶ Открыть в системном плеере", 
                                   font=('Arial', 11, 'bold'),
                                   bg='#4CAF50', fg='white',
                                   width=25, height=2,
                                   command=self.play_with_system_player)
        self.play_btn.pack(pady=5)
        
        # Кнопка сохранения
        self.save_btn = tk.Button(btn_frame, text="💾 Сохранить файл", 
                                   font=('Arial', 11),
                                   bg='#2196F3', fg='white',
                                   width=20, height=1,
                                   command=self.save_file)
        self.save_btn.pack(pady=5)
        
        # Кнопка закрытия
        self.close_btn = tk.Button(btn_frame, text="❌ Закрыть", 
                                    font=('Arial', 10),
                                    bg='#f44336', fg='white',
                                    width=15, height=1,
                                    command=self.on_close)
        self.close_btn.pack(pady=5)
        
        # Пояснение
        ttk.Label(main_frame, text="Файл будет открыт в вашей стандартной программе\nдля прослушивания аудио", 
                 font=('Arial', 8), foreground='gray').pack(pady=(10, 0))
        
        # Статус
        self.status_label = ttk.Label(main_frame, text="", foreground='blue')
        self.status_label.pack(pady=5)
        
        # Привязка закрытия
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)
    
    def play_with_system_player(self):
        """Открыть файл в системном плеере"""
        try:
            self.status_label.config(text="Подготовка файла...")
            self.play_btn.config(state='disabled')
            self.window.update()
            
            # Декодируем base64
            audio_bytes = base64.b64decode(self.audio_data)
            
            # Создаем временный файл с оригинальным расширением
            ext = os.path.splitext(self.filename)[1] or '.mp3'
            with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as f:
                f.write(audio_bytes)
                self.temp_file = f.name
            
            print(f"📁 Временный файл создан: {self.temp_file}")
            
            self.status_label.config(text="Открытие в плеере...")
            self.window.update()
            
            # Открываем системным плеером
            if sys.platform == 'win32':
                # Windows
                os.startfile(self.temp_file)
            elif sys.platform == 'darwin':
                # macOS
                subprocess.run(['open', self.temp_file])
            else:
                # Linux
                subprocess.run(['xdg-open', self.temp_file])
            
            self.status_label.config(text="✅ Файл открыт в плеере")
            
            # Показываем сообщение
            messagebox.showinfo("Информация", 
                               f"Файл открыт в системном плеере.\n\n"
                               f"После прослушивания вы можете закрыть это окно.\n"
                               f"Временный файл будет удалён автоматически.")
            
        except Exception as e:
            print(f"❌ Ошибка открытия файла: {e}")
            self.status_label.config(text="❌ Ошибка открытия файла")
            messagebox.showerror("Ошибка", 
                               f"Не удалось открыть файл в плеере:\n{str(e)}\n\n"
                               f"Попробуйте сохранить файл и открыть его вручную.")
        finally:
            self.play_btn.config(state='normal')
    
    def save_file(self):
        """Сохранить файл на диск"""
        filename = filedialog.asksaveasfilename(
            initialfile=self.filename,
            defaultextension=os.path.splitext(self.filename)[1],
            filetypes=[("Аудиофайлы", f"*{os.path.splitext(self.filename)[1]}"), 
                      ("Все файлы", "*.*")]
        )
        
        if filename:
            try:
                self.status_label.config(text="Сохранение...")
                self.window.update()
                
                audio_bytes = base64.b64decode(self.audio_data)
                with open(filename, 'wb') as f:
                    f.write(audio_bytes)
                
                self.status_label.config(text="✅ Файл сохранён")
                messagebox.showinfo("Успех", f"Файл сохранён:\n{filename}")
            except Exception as e:
                self.status_label.config(text="❌ Ошибка сохранения")
                messagebox.showerror("Ошибка", f"Не удалось сохранить файл:\n{str(e)}")
    
    def on_close(self):
        """Закрытие окна и удаление временного файла"""
        if self.temp_file and os.path.exists(self.temp_file):
            try:
                os.unlink(self.temp_file)
                print(f"🗑️ Временный файл удалён: {self.temp_file}")
            except:
                pass
        self.window.destroy()
