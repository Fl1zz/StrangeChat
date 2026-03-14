import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import base64
import os
import subprocess
import time

class VideoPlayer:
    """Проигрыватель видео"""
    
    def __init__(self, parent, video_data, filename):
        self.window = tk.Toplevel(parent)
        self.window.title(f"Видео: {filename}")
        self.window.geometry("800x600")
        
        self.temp_file = f"temp_video_{int(time.time())}.mp4"
        video_bytes = base64.b64decode(video_data)
        with open(self.temp_file, 'wb') as f:
            f.write(video_bytes)
        
        main_frame = ttk.Frame(self.window)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        info_frame = ttk.Frame(main_frame)
        info_frame.pack(fill=tk.X, pady=5)
        
        size_str = self.get_file_size_str(len(video_bytes))
        ttk.Label(info_frame, text=f"Файл: {filename} ({size_str})").pack(side=tk.LEFT)
        
        btn_frame = ttk.Frame(main_frame)
        btn_frame.pack(fill=tk.X, pady=10)
        
        ttk.Button(btn_frame, text="▶️ Воспроизвести", 
                  command=self.play_video).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="💾 Сохранить", 
                  command=self.save_video).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="❌ Закрыть", 
                  command=self.cleanup).pack(side=tk.RIGHT, padx=5)
        
        self.info_text = tk.Text(main_frame, height=5, wrap=tk.WORD)
        self.info_text.pack(fill=tk.X, pady=5)
        self.info_text.insert('1.0', f"Видеофайл готов к воспроизведению.\n")
        self.info_text.insert('end', f"Размер: {size_str}\n")
        self.info_text.config(state='disabled')
        
        self.window.protocol("WM_DELETE_WINDOW", self.cleanup)
    
    def get_file_size_str(self, size_bytes):
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024**2:
            return f"{size_bytes/1024:.1f} KB"
        elif size_bytes < 1024**3:
            return f"{size_bytes/1024**2:.1f} MB"
        return f"{size_bytes/1024**3:.1f} GB"
    
    def play_video(self):
        try:
            if os.name == 'nt':
                os.startfile(self.temp_file)
            else:
                subprocess.run(['xdg-open', self.temp_file])
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось воспроизвести видео:\n{str(e)}")
    
    def save_video(self):
        filename = filedialog.asksaveasfilename(
            defaultextension=".mp4",
            filetypes=[("MP4 files", "*.mp4"), ("All files", "*.*")]
        )
        if filename:
            import shutil
            shutil.copy2(self.temp_file, filename)
            messagebox.showinfo("Успех", f"Видео сохранено:\n{filename}")
    
    def cleanup(self):
        try:
            if os.path.exists(self.temp_file):
                os.remove(self.temp_file)
        except:
            pass
        self.window.destroy()
