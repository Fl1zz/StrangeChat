import tkinter as tk
from tkinter import ttk
from client.config import EMOJI_LIST

class EmojiPicker:
    """Виджет для выбора эмодзи"""
    
    def __init__(self, parent, text_widget):
        self.parent = parent
        self.text_widget = text_widget
        self.window = None
        
    def show(self, x=None, y=None):
        """Показать окно с эмодзи"""
        if self.window and self.window.winfo_exists():
            self.window.destroy()
        
        self.window = tk.Toplevel(self.parent)
        self.window.title("Выберите эмодзи")
        self.window.geometry("500x300")
        self.window.resizable(True, True)
        self.window.transient(self.parent)
        
        if x and y:
            self.window.geometry(f"+{x}+{y}")
        
        # Создаем холст с прокруткой
        canvas = tk.Canvas(self.window)
        scrollbar = ttk.Scrollbar(self.window, orient="vertical", command=canvas.yview)
        scrollable_frame = ttk.Frame(canvas)
        
        scrollable_frame.bind(
            "<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
        )
        
        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)
        
        # Создаем кнопки с эмодзи
        row, col = 0, 0
        for emoji in EMOJI_LIST:
            btn = tk.Button(scrollable_frame, text=emoji, font=('Arial', 14),
                          width=3, height=1,
                          command=lambda e=emoji: self.insert_emoji(e))
            btn.grid(row=row, column=col, padx=2, pady=2, sticky='nsew')
            
            col += 1
            if col > 9:
                col = 0
                row += 1
        
        # Добавляем часто используемые
        ttk.Label(scrollable_frame, text="Часто используемые:", 
                 font=('Arial', 10, 'bold')).grid(row=row+1, column=0, columnspan=10, pady=10)
        
        frequent = ["😊", "👍", "❤️", "😂", "🔥", "✅", "❌", "❗", "❓", "🎉"]
        row += 2
        for i, emoji in enumerate(frequent):
            btn = tk.Button(scrollable_frame, text=emoji, font=('Arial', 14),
                          width=3, height=1,
                          command=lambda e=emoji: self.insert_emoji(e))
            btn.grid(row=row, column=i, padx=2, pady=2)
        
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # Привязываем колесико мыши
        def on_mousewheel(event):
            canvas.yview_scroll(int(-1*(event.delta/120)), "units")
        
        canvas.bind_all("<MouseWheel>", on_mousewheel)
        
        # Закрытие по Escape
        self.window.bind("<Escape>", lambda e: self.window.destroy())
    
    def insert_emoji(self, emoji):
        """Вставить эмодзи в текстовое поле"""
        self.text_widget.insert(tk.INSERT, emoji)
        self.text_widget.focus()
        if self.window:
            self.window.destroy()
