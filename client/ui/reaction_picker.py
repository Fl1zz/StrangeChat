import tkinter as tk
from client.config import REACTION_EMOJI

class ReactionPicker:
    """Виджет для выбора реакции"""
    
    def __init__(self, parent, message_id, on_reaction):
        self.parent = parent
        self.message_id = message_id
        self.on_reaction = on_reaction
        self.window = None
        print(f"🎯 ReactionPicker создан для сообщения {message_id}")
        
    def show(self, x, y):
        """Показать окно с реакциями"""
        print(f"🎯 Показ окна выбора реакции в координатах {x}, {y}")
        
        if self.window and self.window.winfo_exists():
            self.window.destroy()
        
        try:
            self.window = tk.Toplevel(self.parent)
            
            window_width = 450
            window_height = 100
            
            self.window.geometry(f"{window_width}x{window_height}+{x}+{y}")
            self.window.resizable(False, False)
            self.window.transient(self.parent)
            self.window.overrideredirect(True)
            self.window.attributes('-topmost', True)
            self.window.focus_set()
            self.window.configure(bg='#f0f0f0')
            
            # Основной фрейм
            frame = tk.Frame(self.window, bg='white', relief='solid', bd=1)
            frame.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)
            
            # Заголовок
            title_label = tk.Label(frame, text="Реакции:", 
                                  font=('Arial', 10, 'bold'),
                                  bg='white', fg='#333333')
            title_label.pack(anchor='w', padx=5, pady=(3, 0))
            
            # Фрейм для кнопок
            buttons_frame = tk.Frame(frame, bg='white')
            buttons_frame.pack(pady=5, padx=5)
            
            # Кнопки с реакциями в один ряд
            for i, emoji in enumerate(REACTION_EMOJI):
                btn = tk.Button(buttons_frame, text=emoji, font=('Arial', 16),
                              width=2, height=1, bd=1, relief='raised',
                              bg='#f8f8f8', activebackground='#e0e0e0',
                              command=lambda e=emoji: self.select_reaction(e))
                btn.grid(row=0, column=i, padx=3, pady=2)
            
            # Закрытие
            self.window.bind("<FocusOut>", lambda e: self.safe_destroy())
            self.window.bind("<Escape>", lambda e: self.safe_destroy())
            self.window.lift()
            self.window.focus_force()
            
        except Exception as e:
            print(f"❌ Ошибка при создании окна: {e}")
    
    def safe_destroy(self):
        try:
            if self.window and self.window.winfo_exists():
                self.window.destroy()
        except:
            pass
    
    def select_reaction(self, emoji):
        """Выбор реакции"""
        print(f"🎯 Выбрана реакция {emoji} для сообщения {self.message_id}")
        if self.on_reaction:
            try:
                self.on_reaction(self.message_id, emoji, False)
            except Exception as e:
                print(f"❌ Ошибка при вызове on_reaction: {e}")
        self.safe_destroy()
