import cv2
import numpy as np
import pytesseract
from heapq import heappush, heappop
from numba import jit
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image, ImageTk
from pyzbar.pyzbar import decode
from picamera2 import Picamera2
import threading

# Object detection setup
thres = 0.25
classNames = []
classFile = "models/coco.names"
with open(classFile, "rt") as f:
    classNames = f.read().rstrip("\n").split("\n")

configPath = "models/ssd_mobilenet_v3_large_coco_2020_01_14.pbtxt"
weightsPath = "models/frozen_inference_graph.pb"
net = cv2.dnn_DetectionModel(weightsPath, configPath)
net.setInputSize(480, 240)
net.setInputScale(1.0 / 127.5)
net.setInputMean((127.5, 127.5, 127.5))
net.setInputSwapRB(True)

KNOWN_DISTANCE = 60.96
KNOWN_WIDTH = 27.94
focalLength = 0.0

def getObjects(img, thres, nms, draw=True, objects=[]):
    global focalLength
    classIds, confs, bbox = net.detect(img, confThreshold=thres, nmsThreshold=nms)
    if len(objects) == 0: objects = classNames
    objectInfo = []
    if len(classIds) != 0:
        for classId, confidence, box in zip(classIds.flatten(), confs.flatten(), bbox):
            className = classNames[classId - 1]
            if className in objects:
                objectInfo.append([box, className, confidence])
    return img, objectInfo

# Route finding functions
def detect_rooms(image):
    config = '-l eng --oem 3 --psm 6'
    results = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT, config=config)
    rooms = {}
    for i in range(len(results['text'])):
        if int(results['conf'][i]) > 51:
            x, y, w, h = results['left'][i], results['top'][i], results['width'][i], results['height'][i]
            room_number = results['text'][i].strip()
            if room_number.isdigit():
                rooms[room_number] = (x + w // 4, y + h // 4)
                cv2.rectangle(image, (x, y), (x + w, y + h), (255, 50, 60), 2)
                cv2.putText(image, room_number, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 1)
    return rooms, image

@jit
def heuristic(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])

@jit
def neighbors(node, obstacles, paths):
    neighbors_list = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    result = []
    for n in neighbors_list:
        new_node = (node[0] + n[0], node[1] + n[1])
        if 0 <= new_node[1] < obstacles.shape[0] and 0 <= new_node[0] < obstacles.shape[1]:
            if paths[new_node[1], new_node[0]] == 255 and obstacles[new_node[1], new_node[0]] == 0:
                result.append(new_node)
    return result

def a_star(start, goal, obstacles, paths):
    start = tuple(start)
    goal = tuple(goal)
    close_set = set()
    came_from = {}
    gscore = {start: 0}
    fscore = {start: heuristic(start, goal)}
    oheap = []
    heappush(oheap, (fscore[start], start))
    while oheap:
        current = heappop(oheap)[1]
        if current == goal:
            data = []
            while current in came_from:
                data.append(current)
                current = came_from[current]
            return data
        close_set.add(current)
        for neighbor in neighbors(current, obstacles, paths):
            tentative_g_score = gscore[current] + heuristic(current, neighbor)
            if neighbor in close_set and tentative_g_score >= gscore.get(neighbor, 0):
                continue
            if tentative_g_score < gscore.get(neighbor, 0) or neighbor not in [i[1] for i in oheap]:
                came_from[neighbor] = current
                gscore[neighbor] = tentative_g_score
                fscore[neighbor] = tentative_g_score + heuristic(neighbor, goal)
                heappush(oheap, (fscore[neighbor], neighbor))
    return False

def update_map_and_find_route(start_room_number, target_number, qr_room=None):
    image = cv2.imread('map/floor2.png', cv2.IMREAD_COLOR)
    scale_percent = 100
    width = int(image.shape[1] * scale_percent / 100)
    height = int(image.shape[0] * scale_percent / 100)
    dim = (width, height)
    image = cv2.resize(image, dim)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    blur = cv2.GaussianBlur(gray, (5, 5), 0)
    _, binary = cv2.threshold(blur, 128, 255, cv2.THRESH_BINARY_INV)
    obstacles = cv2.inRange(image, (200, 0, 0), (255, 50, 50))
    paths = cv2.inRange(image, (200, 200, 200), (255, 255, 255))
    room_coords, annotated_image = detect_rooms(image)
    if start_room_number not in room_coords or target_number not in room_coords:
        print("Rooms are not defined")
    else:
        start_coords = room_coords[start_room_number]
        end_coords = room_coords[target_number]
        path = a_star(start_coords, end_coords, obstacles, paths)
        if path:
            for i in range(len(path) - 1):
                cv2.line(annotated_image, path[i], path[i + 1], (0, 255, 0), thickness=5)
            if qr_room and qr_room in room_coords:
                qr_coords = room_coords[qr_room]
                cv2.circle(annotated_image, qr_coords, 10, (0, 0, 255), -1)
        else:
            print('Route is not defined')
        output_file = 'annotated_map.png'
        cv2.imwrite(output_file, annotated_image)
        return output_file

def decodeQR(img):
    decoded_objects = decode(img)
    qr_data = None 
    for obj in decoded_objects:
        points = obj.polygon
        if len(points) > 4:
            hull = cv2.convexHull(np.array([point for point in points], dtype=np.float32))
            points = hull
        else:
            for j in range(len(points)):
                cv2.line(img, tuple(points[j]), tuple(points[(j+1) % len(points)]), (255, 0, 0), 3)
        x, y, w, h = obj.rect
        qr_data = obj.data.decode('utf-8')
        cv2.putText(img, qr_data, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
        print("Data:", qr_data)
    return img, qr_data

def process_camera_feed(app):
    picam2 = Picamera2()
    picam2.configure(picam2.create_preview_configuration(main={"size": (320, 240)}))
    picam2.start()
    
    while True:
        img = picam2.capture_array()
        if img.shape[2] == 4:
            img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
        
        img, qr_room = decodeQR(img)
        result, objectInfo = getObjects(img, 0.45, 0.2, draw=True)
        
        if qr_room:
            app.update_route(qr_room, target_room)

        for box, className, confidence in objectInfo:
            cv2.rectangle(img, box, color=(0, 255, 0), thickness=2)
            cv2.putText(img, className.upper(), (box[0] + 10, box[1] + 30), cv2.FONT_HERSHEY_COMPLEX, 1, (0, 255, 0), 2)
            cv2.putText(img, f"{confidence:.2f}", (box[0] + 10, box[1] + 60), cv2.FONT_HERSHEY_COMPLEX, 1, (0, 255, 0), 2)
        
        img = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        img_pil = Image.fromarray(img)
        img_tk = ImageTk.PhotoImage(image=img_pil)
        app.camera_label.img_tk = img_tk
        app.camera_label.config(image=img_tk)
        app.camera_label.update()

class RouteFinderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Route Finder with Object Detection")
        self.geometry("1024x768")
        
        # Map on the left
        self.map_image = tk.PhotoImage(file="map/floor2.png")
        self.map_label = tk.Label(self, image=self.map_image)
        self.map_label.grid(row=0, column=0, rowspan=5, sticky="nsew")
        
        # Camera feed on the right
        self.camera_label = tk.Label(self)
        self.camera_label.grid(row=0, column=1, rowspan=1, sticky="nsew")
        
        # Start and target room inputs (above the camera feed)
        self.start_entry = tk.Entry(self)
        self.start_entry.insert(0, "Start Room")
        self.start_entry.grid(row=1, column=1, padx=10, pady=5)

        self.target_entry = tk.Entry(self)
        self.target_entry.insert(0, "Target Room")
        self.target_entry.grid(row=2, column=1, padx=10, pady=5)

        # Find route button (below the inputs)
        self.update_button = tk.Button(self, text="Find route", command=self.update_route)
        self.update_button.grid(row=3, column=1, padx=10, pady=10)
        
        # Grid column/row configuration for flexibility
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(2, weight=0)
        self.grid_rowconfigure(3, weight=0)

    def update_route(self, qr_room=None, target_number=None):
        start_room_number = self.start_entry.get()
        target_number = self.target_entry.get()
        global target_room
        target_room=target_number
        if not target_number:
            target_number = qr_room
        route_image = update_map_and_find_route(start_room_number, target_number, qr_room)
        self.map_image = Image.open(route_image)
        self.map_image = ImageTk.PhotoImage(self.map_image)
        self.map_label.config(image=self.map_image)
        self.map_label.update()

if __name__ == "__main__":
    app = RouteFinderApp()
    threading.Thread(target=process_camera_feed, args=(app,), daemon=True).start()
    app.mainloop()
