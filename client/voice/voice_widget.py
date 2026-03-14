import tkinter as tk
from tkinter import ttk

class VoiceMessageWidget(tk.Frame):
    """Виджет голосового сообщения с кнопками управления"""
    
    def __init__(self, parent, message_data, on_play, on_pause, on_resume, on_stop, on_seek):
        super().__init__(parent)
        
        self.message_data = message_data
        self.on_play = on_play
        self.on_pause = on_pause
        self.on_resume = on_resume
        self.on_stop = on_stop
        self.on_seek = on_seek
        self.is_playing = False
        self.is_paused = False
        
        self.setup_ui()
    
    def setup_ui(self):
        main_frame = ttk.Frame(self)
        main_frame.pack(fill=tk.X, padx=5, pady=2)
        
        info_frame = ttk.Frame(main_frame)
        info_frame.pack(fill=tk.X)
        
        icon_label = ttk.Label(info_frame, text="🎵", font=('Arial', 12))
        icon_label.pack(side=tk.LEFT, padx=2)
        
        duration = self.message_data.get('duration', 0)
        self.duration_label = ttk.Label(info_frame, text=f"Голосовое сообщение ({duration} сек)")
        self.duration_label.pack(side=tk.LEFT, padx=5)
        
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=2)
        
        self.play_btn = ttk.Button(btn_frame, text="▶", width=3,
                                   command=self.toggle_play)
        self.play_btn.pack(side=tk.LEFT, padx=2)
        
        self.stop_btn = ttk.Button(btn_frame, text="⏹", width=3,
                                   command=self.stop, state='disabled')
        self.stop_btn.pack(side=tk.LEFT, padx=2)
        
        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(btn_frame, length=200,
                                            mode='determinate',
                                            variable=self.progress_var)
        self.progress_bar.pack(side=tk.LEFT, padx=5, fill=tk.X, expand=True)
        
        self.time_label = ttk.Label(btn_frame, text="0:00 / 0:00")
        self.time_label.pack(side=tk.LEFT, padx=5)
        
        self.progress_bar.bind('<Button-1>', self.on_progress_click)
    
    def toggle_play(self):
        if not self.is_playing:
            self.play()
        elif self.is_paused:
            self.resume()
        else:
            self.pause()
    
    def play(self):
        self.is_playing = True
        self.is_paused = False
        self.play_btn.config(text='⏸')
        self.stop_btn.config(state='normal')
        if self.on_play:
            self.on_play(self.message_data)
    
    def pause(self):
        self.is_paused = True
        self.play_btn.config(text='▶')
        if self.on_pause:
            self.on_pause()
    
    def resume(self):
        self.is_paused = False
        self.play_btn.config(text='⏸')
        if self.on_resume:
            self.on_resume()
    
    def stop(self):
        self.is_playing = False
        self.is_paused = False
        self.play_btn.config(text='▶')
        self.stop_btn.config(state='disabled')
        self.progress_var.set(0)
        self.time_label.config(text="0:00 / 0:00")
        if self.on_stop:
            self.on_stop()
    
    def update_progress(self, current, total):
        self.progress_var.set((current / total) * 100)
        current_min = int(current // 60)
        current_sec = int(current % 60)
        total_min = int(total // 60)
        total_sec = int(total % 60)
        self.time_label.config(text=f"{current_min}:{current_sec:02d} / {total_min}:{total_sec:02d}")
    
    def on_progress_click(self, event):
        if self.is_playing and self.on_seek:
            widget_width = self.progress_bar.winfo_width()
            click_x = event.x
            progress = click_x / widget_width
            position = progress * self.message_data.get('duration', 0)
            self.on_seek(position)
