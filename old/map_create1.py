import tkinter as tk
from tkinter import filedialog, messagebox
import sqlite3
from PIL import Image, ImageTk

# Дерекқорды дайындау
def init_database():
    connection = sqlite3.connect("application.db")
    cursor = connection.cursor()
    
    cursor.execute(""" 
        CREATE TABLE IF NOT EXISTS organizations (
            org_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS maps (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            org_id INTEGER NOT NULL,
            floor_id TEXT NOT NULL,
            FOREIGN KEY (org_id) REFERENCES organizations (org_id)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS coordinates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            map_id INTEGER NOT NULL,
            room_number TEXT NOT NULL,
            x INTEGER NOT NULL,
            y INTEGER NOT NULL,
            direction TEXT NOT NULL,
            FOREIGN KEY (map_id) REFERENCES maps (id)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_id INTEGER NOT NULL,
            service TEXT NOT NULL,
            FOREIGN KEY (room_id) REFERENCES coordinates (id)
        )
    """)

    # `direction` бағанын тексеріп, қажет болса қосу
    try:
        cursor.execute("ALTER TABLE coordinates ADD COLUMN direction TEXT")
    except sqlite3.OperationalError:
        pass

    connection.commit()
    connection.close()

# Жаңа ұйым қосу
def add_organization(org_name):
    connection = sqlite3.connect("application.db")
    cursor = connection.cursor()
    cursor.execute("INSERT INTO organizations (name) VALUES (?)", (org_name,))
    connection.commit()
    org_id = cursor.lastrowid
    connection.close()
    return org_id

# Ұйымды таңдау немесе қосу
def select_organization(callback):
    def save_organization():
        org_name = org_entry.get()
        if org_name:
            connection = sqlite3.connect("application.db")
            cursor = connection.cursor()
            cursor.execute("SELECT org_id FROM organizations WHERE name = ?", (org_name,))
            result = cursor.fetchone()
            if result:
                org_id = result[0]
            else:
                org_id = add_organization(org_name)
            org_window.destroy()
            callback(org_id)
        else:
            messagebox.showerror("Қате", "Ұйым атауын енгізіңіз!")

    org_window = tk.Toplevel(root)
    org_window.title("Ұйымды таңдау")

    tk.Label(org_window, text="Ұйым атауы:").pack(pady=5)
    org_entry = tk.Entry(org_window)
    org_entry.pack(pady=5)
    tk.Button(org_window, text="Сақтау", command=save_organization).pack(pady=10)

# Қабатты сұрау
def ask_floor(callback, org_id):
    def save_floor():
        floor = floor_entry.get()
        if floor:
            floor_window.destroy()
            callback(org_id, floor)
        else:
            messagebox.showerror("Қате", "Қабатты енгізіңіз!")

    floor_window = tk.Toplevel(root)
    floor_window.title("Қабатты енгізіңіз")

    tk.Label(floor_window, text="Қабат:").pack(pady=5)
    floor_entry = tk.Entry(floor_window)
    floor_entry.pack(pady=5)
    tk.Button(floor_window, text="Сақтау", command=save_floor).pack(pady=10)

# Карта жүктеу
def load_map():
    global map_image, map_id, canvas, img, map_name_label
    file_path = filedialog.askopenfilename(filetypes=[("Image Files", "*.png *.jpg *.jpeg")])
    if not file_path:
        return
    
    map_name = file_path.split("/")[-1]
    connection = sqlite3.connect("application.db")
    cursor = connection.cursor()

    cursor.execute("SELECT id, org_id FROM maps WHERE name = ?", (map_name,))
    result = cursor.fetchone()

    if result:
        map_id, org_id = result
        messagebox.showinfo("Карта табылды", f"Карта '{map_name}' дерекқордан жүктелді.")
        connection.close()
    else:
        def save_map(org_id, floor):
            nonlocal connection, cursor
            try:
                cursor.execute("INSERT INTO maps (name, org_id, floor_id) VALUES (?, ?, ?)", 
                               (map_name, org_id, floor))
                connection.commit()
                global map_id
                map_id = cursor.lastrowid
                messagebox.showinfo("Сақталды", f"Карта '{map_name}' дерекқорға сақталды!")
            finally:
                connection.close()
            update_coordinate_list()

        def callback(org_id):
            ask_floor(save_map, org_id)

        select_organization(callback)

    # Суретті жүктеу және оның өлшемін анықтау
    img = Image.open(file_path)
    img_width, img_height = img.size

    # Canvas құру немесе конфигурациялау
    global canvas
    if canvas:
        canvas.config(width=img_width, height=img_height)
    else:
        canvas = tk.Canvas(canvas_frame, width=img_width, height=img_height, bg="gray")
        canvas.pack()
        canvas.bind("<Button-1>", on_canvas_click)

    # Canvas-қа суретті көрсету
    map_image = ImageTk.PhotoImage(img)
    canvas.create_image(0, 0, anchor=tk.NW, image=map_image)

    # Карта атауын көрсету
    map_name_label.config(text=f"Карта: {map_name}")

    # Картаға қатысты координаттарды жаңарту
    if 'map_id' in globals():
        update_coordinate_list()

# Координаттарды сақтау
def save_coordinates(room_number, x, y, direction):
    connection = sqlite3.connect("application.db")
    cursor = connection.cursor()
    cursor.execute("INSERT INTO coordinates (map_id, room_number, x, y, direction) VALUES (?, ?, ?, ?, ?)", 
                   (map_id, room_number, x, y, direction))
    connection.commit()
    connection.close()

# Тінтуір оқиғасы
def on_canvas_click(event):
    x, y = event.x, event.y

    def save_room():
        room_number = room_entry.get()
        direction = direction_entry.get()
        if room_number and direction:
            save_coordinates(room_number, x, y, direction)
            room_window.destroy()
            update_coordinate_list()
        else:
            messagebox.showerror("Қате", "Барлық өрістерді толтырыңыз!")

    room_window = tk.Toplevel(root)
    room_window.title("Координаттарды сақтау")
    tk.Label(room_window, text=f"Координаттар: X={x}, Y={y}").pack(pady=10)
    tk.Label(room_window, text="Кабинет нөмірін енгізіңіз:").pack(pady=5)
    room_entry = tk.Entry(room_window)
    room_entry.pack(pady=5)

    tk.Label(room_window, text="Белгі орналасуы (алдыңғы, артқы, сол, оң):").pack(pady=5)
    direction_entry = tk.Entry(room_window)
    direction_entry.pack(pady=5)

    tk.Button(room_window, text="Сақтау", command=save_room).pack(pady=10)

# Координаттарды жаңарту
def update_coordinate_list():
    for widget in list_frame.winfo_children():
        widget.destroy()

    # Баған атауларын көрсету
    header_frame = tk.Frame(list_frame)
    header_frame.pack(fill="x", pady=5)

    tk.Label(header_frame, text="Номер", width=10, anchor="w", font=("Arial", 12, "bold")).pack(side=tk.LEFT, padx=5)
    tk.Label(header_frame, text="Координаттар", width=20, anchor="w", font=("Arial", 12, "bold")).pack(side=tk.LEFT, padx=5)
    tk.Label(header_frame, text="Бағыт", width=15, anchor="w", font=("Arial", 12, "bold")).pack(side=tk.LEFT, padx=5)
    tk.Label(header_frame, text="Әрекеттер", anchor="w", font=("Arial", 12, "bold")).pack(side=tk.LEFT, padx=5)

    # Координаттарды тізімдеу
    connection = sqlite3.connect("application.db")
    cursor = connection.cursor()
    cursor.execute("SELECT id, room_number, x, y, direction FROM coordinates WHERE map_id = ?", (map_id,))
    rows = cursor.fetchall()
    connection.close()

    for row in rows:
        room_id, room_number, x, y, direction = row

        frame = tk.Frame(list_frame)
        frame.pack(fill="x", pady=2)

        tk.Label(frame, text=room_number, width=10, anchor="w").pack(side=tk.LEFT, padx=5)
        tk.Label(frame, text=f"X={x}, Y={y}", width=20, anchor="w").pack(side=tk.LEFT, padx=5)
        tk.Label(frame, text=direction, width=15, anchor="w").pack(side=tk.LEFT, padx=5)

        tk.Button(frame, text="Өзгерту", command=lambda r=row: edit_coordinate(r)).pack(side=tk.LEFT, padx=2)
        tk.Button(frame, text="Қызметтер", command=lambda r=room_id: show_services(r)).pack(side=tk.LEFT, padx=2)
        tk.Button(frame, text="Өшіру", command=lambda r=room_id: delete_coordinate(r)).pack(side=tk.LEFT, padx=2)

# Координаттарды өзгерту
def edit_coordinate(row):
    room_id, room_number, x, y, direction = row

    def save_changes():
        new_room_number = room_entry.get()
        new_x = x_entry.get()
        new_y = y_entry.get()
        new_direction = direction_entry.get()

        if new_room_number and new_x.isdigit() and new_y.isdigit() and new_direction:
            connection = sqlite3.connect("application.db")
            cursor = connection.cursor()
            cursor.execute("UPDATE coordinates SET room_number = ?, x = ?, y = ?, direction = ? WHERE id = ?",
                           (new_room_number, int(new_x), int(new_y), new_direction, room_id))
            connection.commit()
            connection.close()
            edit_window.destroy()
            update_coordinate_list()
        else:
            messagebox.showerror("Қате", "Барлық деректерді дұрыс енгізіңіз!")

    edit_window = tk.Toplevel(root)
    edit_window.title("Координатты өзгерту")

    tk.Label(edit_window, text="Кабинет нөмірі:").pack(pady=5)
    room_entry = tk.Entry(edit_window)
    room_entry.insert(0, room_number)
    room_entry.pack(pady=5)

    tk.Label(edit_window, text="X координаты:").pack(pady=5)
    x_entry = tk.Entry(edit_window)
    x_entry.insert(0, str(x))
    x_entry.pack(pady=5)

    tk.Label(edit_window, text="Y координаты:").pack(pady=5)
    y_entry = tk.Entry(edit_window)
    y_entry.insert(0, str(y))
    y_entry.pack(pady=5)

    tk.Label(edit_window, text="Бағыт (алдыңғы, артқы, сол, оң):").pack(pady=5)
    direction_entry = tk.Entry(edit_window)
    direction_entry.insert(0, direction)
    direction_entry.pack(pady=5)

    tk.Button(edit_window, text="Сақтау", command=save_changes).pack(pady=10)

# Қызметтерді көрсету және басқару
def show_services(room_id):
    def add_service():
        service_name = service_entry.get()
        if service_name:
            connection = sqlite3.connect("application.db")
            cursor = connection.cursor()
            cursor.execute("INSERT INTO services (room_id, service) VALUES (?, ?)", (room_id, service_name))
            connection.commit()
            connection.close()
            update_services()
        else:
            messagebox.showerror("Қате", "Қызмет атауын енгізіңіз!")

    def update_services():
        for widget in service_frame.winfo_children():
            widget.destroy()

        connection = sqlite3.connect("application.db")
        cursor = connection.cursor()
        cursor.execute("SELECT id, service FROM services WHERE room_id = ?", (room_id,))
        rows = cursor.fetchall()
        connection.close()

        for service_id, service in rows:
            frame = tk.Frame(service_frame)
            frame.pack(anchor="w", fill="x", pady=2)

            tk.Label(frame, text=service, width=25, anchor="w").pack(side=tk.LEFT)
            tk.Button(frame, text="Өшіру", command=lambda s=service_id: delete_service(s)).pack(side=tk.LEFT)

    def delete_service(service_id):
        connection = sqlite3.connect("application.db")
        cursor = connection.cursor()
        cursor.execute("DELETE FROM services WHERE id = ?", (service_id,))
        connection.commit()
        connection.close()
        update_services()

    service_window = tk.Toplevel(root)
    service_window.title("Қызметтерді басқару")

    tk.Label(service_window, text="Қызмет қосу:").pack(pady=5)
    service_entry = tk.Entry(service_window)
    service_entry.pack(pady=5)
    tk.Button(service_window, text="Қосу", command=add_service).pack(pady=5)

    service_frame = tk.Frame(service_window)
    service_frame.pack(pady=10)

    update_services()

# Координаттарды өшіру
def delete_coordinate(room_id):
    if not messagebox.askyesno("Сұрау", "Бұл координатты және оған тиесілі барлық қызметтерді өшіруге сенімдісіз бе?"):
        return

    connection = sqlite3.connect("application.db")
    cursor = connection.cursor()
    cursor.execute("DELETE FROM services WHERE room_id = ?", (room_id,))
    cursor.execute("DELETE FROM coordinates WHERE id = ?", (room_id,))
    connection.commit()
    connection.close()
    update_coordinate_list()

# Негізгі интерфейс
root = tk.Tk()
root.title("Карта басқару жүйесі")
root.geometry("1100x700")

# Сол жақ жоғарғы бұрышта жүктеу батырмасы
tk.Button(root, text="Карта жүктеу", command=load_map).place(x=10, y=10)

# Карта атауын көрсетуге арналған Label
map_name_label = tk.Label(root, text="Карта: Жүктелмеген", font=("Arial", 12))
map_name_label.place(x=150, y=15)

# Карта көрсету аймағы
canvas_frame = tk.Frame(root)
canvas_frame.pack(side=tk.LEFT, padx=10, pady=10)

canvas = None  # Canvas алдын ала анықталды

# Координаттар тізімі
list_frame = tk.Frame(root)
list_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=10, pady=10)

tk.Label(list_frame, text="Координаттар тізімі:", font=("Arial", 14)).pack(pady=5)

init_database()
root.mainloop()
