import cv2,numpy as np,pytesseract,tkinter as tk,threading,time,math,sqlite3,os
from PIL import Image, ImageTk
from object_ident import getObjects
from picamera2 import Picamera2
from instructions import find_turns,play_audio_sequence
from qr_reader import decodeQR
from digital_construction import save_number_audio
from lidar import read_distance_from_lidar
from queue import Queue 
from vosk_recog.recognition_audio import recognize_and_enqueue 
from route_find_algorithm import a_star
from pydub import AudioSegment
number_queue = Queue()
audio_queue = Queue()

org_name="enu-ulk"
window_size="1200x668"
map2D=""

audio_files=[]
road_traveled=[]
detected_room_qr=[]
turns=[]
detected_objects = []
floor=0
target_floor=0
another_floor=False

def get_floor_from_room_number(room_number):
    """ in cabinet number find floor """
    global floor
    try:
        # room_number-ды бүтін санға түрлендіру                
        if (99 < int(room_number) <= 200) or (int(room_number)==1):
            return 1
        elif (199 < int(room_number) <= 300)or (int(room_number)==2):
            return 2
        elif (299 < int(room_number) <= 400) or (int(room_number)==3):
            return 3        
        else:
            return floor
    except ValueError:
        print(f"Қате: {room_number} мәні бүтін санға түрленбейді!")
        return None

def get_map(org_name,floor):
    print("ORGNAME :",org_name," FLOOR:",floor)
    try:
        global map2D
        if floor==0:
            floor=1
            
        connection = sqlite3.connect("application.db")  # SQLite дерекқорына қосылу
        cursor = connection.cursor()     
        query = ("SELECT m.name FROM organizations o LEFT JOIN maps m ON o.org_id = m.org_id WHERE o.name = ? AND m.floor_id = ?")
        
        cursor.execute(query, (org_name,floor))
        #print(f"SQL Query: {query}")  # SQL сұрауды көрсету
        result = cursor.fetchone()      
        if result:
            if isinstance(result, tuple):
                result = result[0]  
            name = "map/"+result
            print("Map Name :",name)
            map2D=name
            return (name)
        else:
            print(f"Map notfound")
            return None
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return None
    finally:
        connection.close()

def merge_audio_file(file_list, folder_path="/home/pi/Desktop/inclusive_guide_v2/audio"):
    
    if not file_list:
        raise ValueError("Аудио файлдардың тізімі бос болмауы керек.")
    if not os.path.exists(folder_path):
        raise FileNotFoundError(f"Көрсетілген папка табылмады: {folder_path}")
   
   # Толық файл жолдарын құру
    file_paths = [os.path.join(folder_path, file) for file in file_list]
    if not all(os.path.exists(file) for file in file_paths):
        raise FileNotFoundError("Тізімдегі кейбір файлдар көрсетілген папкада табылмады.")
   
   # Біріктірілген файлдың атын құру
    merged_file_name = "merged_" + "_".join([os.path.splitext(file)[0] for file in file_list]) + ".mp3"
    output_path = os.path.join(folder_path, merged_file_name)
    
    # Бірінші файлды негіз ретінде жүктеу
    combined = AudioSegment.from_file(file_paths[0])
    # Қалған файлдарды біріктіру
    for file in file_paths[1:]:
        next_audio = AudioSegment.from_file(file)
        combined += next_audio
   
    combined.export(output_path, format="mp3")
    #print(f"Файлдар сәтті біріктіріліп, {output_path} атауымен сақталды.")
    return output_path

def add_object(obj_name):
   # Массивте бар-жоғын тексеру
    if any(obj['object'] == obj_name for obj in detected_objects):
        #print(f"Объект массивте бар: {obj_name}")
        return
              
    if obj_name not in detected_objects:
        if obj_name == "person":
            audio_files = ["warning_front_person.mp3"]
            enqueue_audio_files(audio_files)                        
        elif obj_name == "chair":
            audio_files = ["warning_front_chair.mp3"]
            enqueue_audio_files(audio_files)
        elif obj_name == "table":
            audio_files = ["warning_front_table.mp3"]
            enqueue_audio_files(audio_files)

    # Объектіні уақыт меткасымен қосу
    detected_objects.append({'object': obj_name, 'time_added': time.time()})
    #print(f"Объект қосылды: {obj_name}")
  
def remove_expired_objects():
    """
    5 секундтан асқан объектілерді массивтен алып тастайды.
    """
    while True:
        current_time = time.time()
        # Уақыты асқан объектілерді анықтау
        detected_objects[:] = [
            obj for obj in detected_objects 
            if current_time - obj['time_added'] < 5
        ]            
        
        time.sleep(1)  # 1 секунд сайын тексеру

def get_room_coordinates_from_db(qr_room):
    try:
        global map2D,org_name,floor,another_floor,road_traveled     
        map_name = map2D.split("/", 1)[1].strip()
        connection = sqlite3.connect("application.db")  # SQLite дерекқорына қосылу
        cursor = connection.cursor()
           
        query = (
            "SELECT c.x as x, c.y as y FROM coordinates c LEFT JOIN maps m ON m.id = c.map_id "
            "WHERE m.name = ? AND c.room_number = ?"
        )
        
        cursor.execute(query, (map_name, qr_room))
        result = cursor.fetchone()       
                
        if result:
            x, y = result
            return int(x), int(y)        
        else:
            print(f"No coordinates found for room {qr_room} in map {map_name}. Searching other floors...")
            # Барлық қабаттар карталарын іздеу
            query_all_maps = (
                "SELECT m.name FROM maps m left join organizations o on o.org_id=m.org_id where o.name=?"
            )
            cursor.execute(query_all_maps, (org_name,))
            maps = cursor.fetchall()
            
            for other_map in maps:
                other_map_name = other_map[0]
                if other_map_name != map_name:  # Қазіргі картаны елемеу
                    cursor.execute(query, (other_map_name, qr_room))
                    result = cursor.fetchone()
                    if result:
                        x, y = result
                        map2D="map/"+other_map_name
                        floor=get_floor_from_room_number(qr_room)
                        another_floor=True
                        print(f"Coordinates found in map {other_map_name}: {x}, {y}")
                        return int(x), int(y)
            print(f"No coordinates found for room {qr_room} in any map of {org_name}.")
            return None
    except sqlite3.Error as e:
        print(f"Database error: {e}")
        return None
    finally:
        if 'connection' in locals() and connection:
            connection.close()

def check_for_target_room():
    global target_floor
    if not number_queue.empty():
        room_number = number_queue.get_nowait()
        print(f"Target room number received: {room_number}")
        
        target_floor=get_floor_from_room_number(room_number)
                          
        if room_number==-1:
            audio_files = ["not_recog.mp3"]
            enqueue_audio_files(audio_files)  # Кезекке қосу
        else :
            save_number_audio(round(room_number), "audio/output_digital1.mp3")
            audio_files = ["input_cabinet_number.mp3", "output_digital1.mp3"]
            enqueue_audio_files(audio_files)  # Кезекке қосу
                 
        app.target_entry.delete(0, tk.END)
        app.target_entry.insert(0, str(room_number))
        app.target_room = room_number        
        app.update_route(app.start_entry.get(), app.target_room)
    app.after(100, check_for_target_room)

def reset_guide():
    global road_traveled, detected_room_qr, audio_files    
    road_traveled = []
    detected_room_qr = []
    floor=0
    target_floor=0
    app.start_entry.delete(0, tk.END)
    app.target_entry.delete(0, tk.END)
    app.start_entry.insert(0, "Start")
    app.target_entry.insert(0, "Target")
    app.target_room = None
      
def enqueue_audio_files(files):
    
    if len(files)==1:
        for file in files:
            audio_queue.put(file)
    else:        
        merged_audio=merge_audio_file(files)
        audio_queue.put(merged_audio)
           
def audio_player():
    while True:
        if not audio_queue.empty():
            audio_file = audio_queue.get()
            play_audio_sequence([audio_file])
            audio_queue.task_done()  
        else:
            time.sleep(0.1) 
    audio_files=[]

def start_lidar_listener():
    lidar_thread = threading.Thread(target=read_distance_from_lidar)
    lidar_thread.daemon = True  
    lidar_thread.start()

# Route finding functions
def detect_rooms(image):
    # Суретті GRAYSCALE форматқа ауыстыру
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Бинаризация жасау
    _, binary = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
    
    # Контурларды табу
    contours, _ = cv2.findContours(binary, cv2.RETR_TREE, cv2.CHAIN_APPROX_SIMPLE)
    
    rooms = {}
    room_id = 1  # Бөлмелерді нөмірлеу үшін
    for contour in contours:
        # Контурдың шекарасын алу
        epsilon = 0.02 * cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, epsilon, True)
        
        # Егер контур төртбұрыш болса
        if len(approx) > 3 and cv2.contourArea(contour) > 500:  # Төрт қабырға және минималды өлшем
            x, y, w, h = cv2.boundingRect(contour)
            
            # Бөлме ортасының координаттарын сақтау
            rooms[f"Room_{room_id}"] = (x + w // 2, y + h // 2)
            room_id += 1
            
            # Контурды суретке салу
            cv2.rectangle(image, (x, y), (x + w, y + h), (60, 50, 255), 2)
    
    # Егер бөлмелер табылмаса
    if not rooms:
        print("Бөлмелер табылмады!")
    output_file = 'enhanced_img.png'
    cv2.imwrite(output_file, image)
    return rooms, image

def calculate_distance(qr_coords, target_coords):
    if qr_coords is None or target_coords is None:
        print("Error: qr_coords or target_coords is None")
        return None
  
    distance = math.sqrt((qr_coords[0] - target_coords[0]) ** 2 + (qr_coords[1] - target_coords[1]) ** 2)/10
    return distance

def image_config (): 
    image = cv2.imread(map2D, cv2.IMREAD_COLOR)
    print("Image_config :",map2D)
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
    
    return image,obstacles,paths

def update_map_and_find_route(start_room_number, target_number, qr_room=None):
    global floor,target_floor,another_floor
    try:        
        image, obstacles, paths = image_config() 
        _, annotated_image = detect_rooms(image)
        start_coords = get_room_coordinates_from_db(int(start_room_number))        
                
        if floor!=target_floor:
            end_coords = get_room_coordinates_from_db("ladder")
            path = a_star(start_coords, end_coords, obstacles, paths)
        else:
            end_coords = get_room_coordinates_from_db(int(target_number))
            path = a_star(start_coords, end_coords, obstacles, paths)
            
        #print(f"COORD! Start: {start_coords}, Target: {end_coords}")
        
        if path:
            global turns,road_traveled
            if len(detected_room_qr) == 1:
                audio_files = ["route_found.mp3"]
                enqueue_audio_files(audio_files)  # Кезекке қосу                
                
            turns, directions, dist = find_turns(path)
            print(f"turns :{turns}")           
                        
            if len(directions) != 0:             
                
                if len(road_traveled) == 0:
                    
                    if turns[0][0]<start_coords[0]:
                        audio_files = ["turn_left.mp3"]
                        enqueue_audio_files(audio_files)
                    if turns[0][0]>start_coords[0]:
                        audio_files = ["turn-right.mp3"]
                        enqueue_audio_files(audio_files)
                        
                    print(f"Тура {round(dist[0])} метр жүріп {directions[0]}")
                                                                            
                    if directions and len(directions) > 0:
                        if directions[0] == 'turn left':
                            turn = "meter_run_left.mp3"
                        elif directions[0] == 'turn right':
                            turn = "meter_run_right.mp3"
                    else:
                        print("Directions бос!")
                        return None
                        
                    save_number_audio(round(dist[0]), "audio/output_digital.mp3")
                    if turn:
                        audio_files = ["forward.mp3", "output_digital.mp3",turn]
                        enqueue_audio_files(audio_files)  # Кезекке қосу
                    else:
                        audio_files = ["forward.mp3", "output_digital.mp3", "step.mp3", "run.mp3"]
                        enqueue_audio_files(audio_files)  # Кезекке қосу                        
                        
                    road_traveled.append(directions[0])
                    print("road_traveled:", len(road_traveled))
                else :
                   #print(f"Тура {round(dist[1])} метр жүріп {directions[1]}")
                   #road_traveled.append(directions[1])
                    print("Burilis jok ")
                    
            for i in range(len(path) - 1):
                cv2.line(image, path[i], path[i + 1], (0, 255, 0), thickness=3)
 
            if turns and len(turns) > 0:                    
                first_turn = turns[0]
                if isinstance(first_turn[0], tuple):
                    turn_x, turn_y = first_turn[0]
                else:
                    turn_x, turn_y = first_turn[0], first_turn[1]
                cv2.circle(annotated_image, (turn_x, turn_y), 3, (0, 0, 255), -1)
            else:
                print("Turns бос!")
                        
            if qr_room :
                qr_coords = get_room_coordinates_from_db(qr_room)
                closest_point = min(path, key=lambda p: np.linalg.norm(np.array(p) - np.array(qr_coords)))
                cv2.circle(annotated_image, closest_point, 8, (255, 0, 0), -1)
                text = f"Turn"
                cv2.putText(annotated_image, text, (turn_x + 10, turn_y - 10), 
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 28, 120), 1)
           
        if path==False :
            print ("Route Not Defined")
                
        output_file = 'annotated_map.png'                
        annotated_image_resized =image    
        cv2.imwrite(output_file, annotated_image_resized)
        return output_file  # file jolyn kaitary 
        
        if image is None:
            raise ValueError("Маршрут суреті жарамсыз немесе жүктеу сәтсіз болды.")
        return None
        
    except Exception as e:
        print(f"Маршрутты жаңарту барысында қате шықты: {e}")
    return None

# handle_qr
def handle_qr_detection(app, qr_room):
    try:
        global detected_room_qr,floor,another_floor
        if qr_room:
            if qr_room not in detected_room_qr:
                detected_room_qr.append(qr_room)

                # QR кодқа сәйкес координаттарды дерекқордан алу
                qr_coords = get_room_coordinates_from_db(qr_room)
                                        
                if len(detected_room_qr) == 1:                   
                    # Бастапқы бөлме ретінде QR код мәнін орнату
                    if app.start_entry.get() == "Start" or not app.start_entry.get():
                        app.start_entry.delete(0, tk.END)
                        app.start_entry.insert(0, qr_room)
                        floor=get_floor_from_room_number(qr_room)
                        
                        print(f"Бастапқы бөлме ретінде {qr_room} FLOOR {floor} анықталды")
                        
                        if qr_room.isdigit()==True:
                            save_number_audio(round(int(qr_room)), "audio/output_digital.mp3")                        
                            audio_files = ["output_digital.mp3","input_need_number.mp3"]
                            enqueue_audio_files(audio_files)
                        else:
                            save_number_audio(round(int(qr_room)), "audio/output_digital.mp3")                        
                            audio_files = ["output_digital.mp3","input_need_number.mp3"]
                            enqueue_audio_files(audio_files)
                else:
                    
                    if qr_room.isdigit()==True:
                        save_number_audio(int(qr_room), "audio/output_digital3.mp3")
                        audio_files = [ "output_digital3.mp3"]
                        enqueue_audio_files(audio_files)
                
                        # Маршрутты жаңарту
                        app.update_route(qr_room, app.target_room)

                        # calculate target distanse
                        qr_coords = get_room_coordinates_from_db(qr_room)
                        target_coords = get_room_coordinates_from_db(app.target_room)
                        
                        if qr_coords and target_coords:
                            
                            distance = calculate_distance(qr_coords, target_coords)
                            print(f"Calculated distance: {distance}")
                        
                            if distance is not None:
                                if distance == 0:
                                    audio_files = ["0_kz.mp3"]
                                    enqueue_audio_files(audio_files)
                                    time.sleep(5)
#                                   reset_guide()                            
                                else:
                                    if qr_room =="turn" :
                                        if turns[0][1]<qr_coords[1]:
                                            audio_files = ["turn_left.mp3"]
                                            enqueue_audio_files(audio_files)
                                        if turns[0][1]>qr_coords[1]:
                                            audio_files = ["turn-right.mp3"]
                                            enqueue_audio_files(audio_files)
                                                            
                                    save_number_audio(round(int(distance)), "audio/output_digital.mp3")
                                    audio_files = ["before_target_place.mp3", "output_digital.mp3", "left_meter.mp3"]
                                    enqueue_audio_files(audio_files)  # Кезекке қосу
                            
                            
                        else:
                            print(f"Qr_room have in detected_room_qr : {qr_room}")
                    else:
                        if int(app.target_room)>int(detected_room_qr[0]):
                            print("Ladder : UP")
                            app.update_route(qr_room, app.target_room)
                            audio_files = ["ladder_up.mp3"]
                            enqueue_audio_files(audio_files)
                        else:
                            print("Ladder : DOWN")
                            app.update_route(qr_room, app.target_room)
                            audio_files = ["ladder_down.mp3"]
                            enqueue_audio_files(audio_files)
                        
    except Exception as e:
        print(f" Error when read qr: {e}")
    
def process_camera_feed(image_queue, app):
    picam2 = Picamera2()
    picam2.configure(picam2.create_preview_configuration(main={"size": (640, 640)}))
    controls = {
        "AeEnable": False,  
        "AnalogueGain": 4.0,  
        "ExposureTime": 20000,
    }
    picam2.set_controls(controls)
    picam2.start()
       
    while True:
        img = picam2.capture_array()
        img = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)
              
        # QR кодты анықтау
        _, qr_room = decodeQR(img)
        if qr_room:         
            threading.Thread(target=handle_qr_detection, args=(app, qr_room), daemon=True).start()

        # Нысандарды анықтау
        result, objectInfo = getObjects(img, 0.6, 0.2, draw=True)
        for box, className, confidence in objectInfo:
            add_object(className)           
            cv2.rectangle(img, box, color=(0, 255, 0), thickness=2)
            cv2.putText(img, className.upper(), (box[0] + 10, box[1] + 30),
                        cv2.FONT_HERSHEY_COMPLEX, 1, (0, 255, 0), 2)             
        
        # PIL және Tkinter форматына ауыстыру
        img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        img_tk = ImageTk.PhotoImage(image=img_pil)
        image_queue.put(img_tk)
   
class RouteFinderApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Route Finder with Object Detection")
        self.geometry(window_size)
        original_image = Image.open(get_map(org_name,floor))
        # Target room атрибутын анықтау
        self.target_room = None  # Мұнда target_room атрибутын анықтап жатырмыз

        # Map on the left
        #resized_image = original_image.resize((800,800))
        self.map_image = ImageTk.PhotoImage(original_image)

        self.map_label = tk.Label(self, image=self.map_image)
        self.map_label.grid(row=0, column=0, rowspan=7, padx=1, pady=1, sticky="nsew")

        # Camera feed on the right
        self.camera_label = tk.Label(self)
        self.camera_label.grid(row=0, column=1)

        # Start and target room inputs
        self.start_entry = tk.Entry(self)
        self.start_entry.insert(0, "Start")
        self.start_entry.grid(row=1, column=1, padx=1, pady=1)

        self.target_entry = tk.Entry(self)
        self.target_entry.insert(0, "Target")
        self.target_entry.grid(row=2, column=1, padx=2, pady=2)
        

        # Find route button
        self.update_button = tk.Button(self, text="Find route", command=self.update_route)
        self.update_button.grid(row=3, column=1, padx=2, pady=2)

        # Grid column/row configuration for flexibility
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)
        self.grid_rowconfigure(2, weight=0)
        self.grid_rowconfigure(3, weight=1)

    def update_route(self, qr_room=None, target_number=None):
        start_room_number = self.start_entry.get()
        target_number = self.target_entry.get()
        self.target_room = target_number
                    
        route_image = update_map_and_find_route(start_room_number, target_number, qr_room)
        if route_image:  #eger file joli dyris bolsa
            self.map_image = Image.open(route_image)
            self.map_image = ImageTk.PhotoImage(self.map_image)
            self.map_label.config(image=self.map_image)
            self.map_label.update()

    def update_camera_image(self, image_queue):
        if not image_queue.empty():
            img_tk = image_queue.get()
            self.camera_label.img_tk = img_tk
            self.camera_label.config(image=img_tk)
        self.after(10, self.update_camera_image, image_queue)

if __name__ == "__main__":
        
    #start_lidar_listener()
    recognition_thread = threading.Thread(target=recognize_and_enqueue, args=(number_queue,), daemon=True)
    recognition_thread.start()
    app = RouteFinderApp()
    app.after(100, check_for_target_room)
    image_queue = Queue()
    audio_thread = threading.Thread(target=audio_player, daemon=True)
    audio_thread.start()   
    threading.Thread(target=remove_expired_objects, daemon=True).start()   
    threading.Thread(target=process_camera_feed, args=(image_queue, app), daemon=True).start()
    app.update_camera_image(image_queue)
    audio_files = ["gid_run_read_start_qr.mp3"]
    enqueue_audio_files(audio_files)
    app.mainloop()
    
