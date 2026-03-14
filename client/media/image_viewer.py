import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from PIL import Image, ImageTk
import io
import base64

class ImageViewer:
    """Просмотр изображений"""
    
    def __init__(self, parent, image_data, filename):
        self.window = tk.Toplevel(parent)
        self.window.title(f"Просмотр: {filename}")
        self.window.geometry("800x600")
        
        image_bytes = base64.b64decode(image_data)
        image = Image.open(io.BytesIO(image_bytes))
        image.thumbnail((780, 520), Image.Resampling.LANCZOS)
        self.photo = ImageTk.PhotoImage(image)
        
        canvas = tk.Canvas(self.window, bg='black')
        canvas.pack(fill=tk.BOTH, expand=True)
        canvas.create_image(400, 300, image=self.photo, anchor=tk.CENTER)
        
        info_frame = ttk.Frame(self.window)
        info_frame.pack(fill=tk.X, padx=5, pady=5)
        
        ttk.Label(info_frame, text=f"Файл: {filename}").pack(side=tk.LEFT)
        ttk.Button(info_frame, text="Сохранить как...", 
                  command=lambda: self.save_image(image_bytes)).pack(side=tk.RIGHT)
        
        self.window.bind("<Escape>", lambda e: self.window.destroy())
    
    def save_image(self, image_bytes):
        filename = filedialog.asksaveasfilename(
            defaultextension=".png",
            filetypes=[("PNG files", "*.png"), ("JPEG files", "*.jpg"), ("All files", "*.*")]
        )
        if filename:
            with open(filename, 'wb') as f:
                f.write(image_bytes)
            messagebox.showinfo("Успех", f"Изображение сохранено:\n{filename}")
