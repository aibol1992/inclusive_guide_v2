import cv2,numpy as np,pytesseract,tkinter as tk,threading,time,math,sqlite3,os
from PIL import Image, ImageTk
from object_ident import getObjects,detect_rooms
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
height=0

audio_files=[]
road_traveled=[]
detected_room_qr=[]
turns=[]
detected_objects = []

floor=0
target_floor=0
another_floor=False
qr_direction=None

def get_floor_from_room_number(room_number):
    """ in cabinet number find floor """
    #print("room_number-ды бүтін санға түрлендіру ",room_number)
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

def get_room_coordinates_from_db(qr_room,sequence):
    try:
        global map2D,org_name,floor,another_floor,road_traveled,qr_direction   
        map_name = map2D.split("/", 1)[1].strip()
        connection = sqlite3.connect("application.db")  # SQLite дерекқорына қосылу
        cursor = connection.cursor()
           
        query = (
            "SELECT c.x as x, c.y as y ,direction as qr_direction FROM coordinates c LEFT JOIN maps m ON m.id = c.map_id "
            "WHERE m.name = ? AND c.room_number = ?"
        )
        
        cursor.execute(query, (map_name, qr_room))
        result = cursor.fetchone()       
                
        if result:
            x, y,direction = result
            if sequence=="first":
                qr_direction=direction
                print("Qr_direction1 :",qr_direction ," qr_room1 :",qr_room)
            return int(x), int(y)        
        else:
            #print(f"No coordinates found for room {qr_room} in map {map_name}. Searching other floors...")
            # Барлық қабаттар карталарын іздеу
            query_all_maps = (
                "SELECT m.name,m.floor_id FROM maps m left join organizations o on o.org_id=m.org_id where o.name=?"
            )
            cursor.execute(query_all_maps, (org_name,))
            maps = cursor.fetchall()
            
            for other_map in maps:
                other_map_name = other_map[0]
                map_floor = other_map[1]
                if other_map_name != map_name:  # Қазіргі картаны елемеу
                    cursor.execute(query, (other_map_name, qr_room))
                    result = cursor.fetchone()        
                    if result:
                        x, y ,direction = result
                        if sequence=="first":
                            qr_direction=direction
                            print("Qr_direction2 :",qr_direction ," qr_room2 :",qr_room)
                        map2D = "map/"+other_map_name
                        if floor!=map_floor:
                            print("kirdime")
                            if len(detected_room_qr)!=1:
                                another_floor = True                            
                            floor = map_floor
                        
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
        
        target_floor = get_floor_from_room_number(room_number)
                          
        if room_number == -1:
            audio_files = ["not_recog.mp3"]
            enqueue_audio_files(audio_files)  # Кезекке қосу
        else:
            save_number_audio(round(room_number), "audio/output_digital1.mp3")
            audio_files = ["input_cabinet_number.mp3", "output_digital1.mp3"]
            enqueue_audio_files(audio_files)  # Кезекке қосу
            
        # detected_room_qr тізімінің бос емес екенін тексеру
        if detected_room_qr:
            app.target_room = str(room_number)  # Нысана бөлмені жаңарту
            app.update_route(detected_room_qr[0], app.target_room)
        else:
            print("Error: detected_room_qr тізімі бос!")
    app.after(100, check_for_target_room)


def reset_guide():
    global road_traveled, detected_room_qr, audio_files
    road_traveled = []
    detected_room_qr = []
    floor=0
    target_floor=0
    app.start_entry.delete(0, tk.END)
    app.target_entry.delete(0, tk.END)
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

def calculate_distance(qr_coords, target_coords):
    if qr_coords is None or target_coords is None:
        print("Error: qr_coords or target_coords is None")
        return None
  
    distance = math.sqrt((qr_coords[0] - target_coords[0]) ** 2 + (qr_coords[1] - target_coords[1]) ** 2)/10
    return distance

def image_config ():
    global height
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

def preprocess_image(image):    
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) 
    _, binary = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
    processed_image = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)
    
    return processed_image

def calculate_turn(current_direction, current_coordinates, next_coordinates):
    print(f"Keldime : current_direction - {current_direction}  current_coordinates -  {current_coordinates}  next_coordinates -  {next_coordinates}")
    global height

    # Y осін инверсиялау
    current_coordinates = (current_coordinates[0], height - current_coordinates[1])
    next_coordinates = (next_coordinates[0], height - next_coordinates[1])
    
    # Координаттардың айырмасы
    delta_x = next_coordinates[0] - current_coordinates[0]
    delta_y = next_coordinates[1] - current_coordinates[1]

    # Қажетті бағыт бұрышын есептеу
    target_angle = math.degrees(math.atan2(delta_y, delta_x))
    target_angle = (target_angle + 360) % 360
    print("Target_angle : ", target_angle)

    # Ағымдағы бағыт
    direction_angles = {"left": 180, "front": 90, "right": 0, "back": 270}
    current_angle = direction_angles[current_direction]

    # Бұрыштық айырмашылық
    angle_diff = (target_angle - current_angle + 360) % 360
    print("Current_angle :== ", current_angle, "angle_diff :==", angle_diff)

   
    if current_angle==90:
    
        if 80 <= target_angle <= 100:
            return "straight"
        elif 50<= target_angle < 80:
            return "half_right"
        elif  350<= target_angle or  target_angle < 50:
            return "turn_right" 
        elif 350 > target_angle > 280:
            return "one_half_right"
        
        elif 260 <= target_angle <= 280:
            return "back"
        
        elif 100 < target_angle < 170:
            return "half_left"
        elif 170 <= target_angle <= 190:
            return "left"
        elif 190 < target_angle < 260:
            return "one_half_left"
        else:
            print("Tabilmadi current_angle :",current_angle," target_angle :",target_angle)
            
    elif current_angle==270:
        
        if 260 <= target_angle <= 280:
            return "straight"
        elif 190< target_angle < 260:
            return "half_right"
        elif  190>= target_angle  >= 170:
            return "turn_right" 
        elif 170 > target_angle > 100:
            return "one_half_right"
        
        elif 80 <= target_angle <= 100:
            return "back"
        
        elif 280 < target_angle < 350:
            return "half_left"
        elif 350 <= target_angle or target_angle <= 10:
            return "left"
        elif 10 < target_angle < 80:
            return "one_half_left"
        else:
            print("Tabilmadi current_angle :",current_angle," target_angle :",target_angle)
            
    elif current_angle==180:
        
        if 190 >= target_angle >= 170:
            return "straight"
        elif 170> target_angle > 100:
            return "half_right"
        elif  100>= target_angle  >= 80:
            return "turn_right" 
        elif 80 > target_angle > 10:
            return "one_half_right"
        
        elif 10 >= target_angle  or  target_angle>= 350:
            return "back"
        
        elif 190 < target_angle < 260:
            return "half_left"
        elif 260 <= target_angle <= 280:
            return "left"
        elif 280 < target_angle < 350:
            return "one_half_left"
        else:
            print("Tabilmadi current_angle :",current_angle," target_angle :",target_angle)
    else:
        if 10 >= target_angle or  target_angle >= 350:
            return "straight"
        elif 350 > target_angle > 280:
            return "half_right"
        elif  280 >= target_angle  >=260:
            return "turn_right" 
        elif 260 > target_angle > 190:
            return "one_half_right"
        
        elif 190 >= target_angle >= 170:
            return "back"
        
        elif 10 < target_angle < 80:
            return "half_left"
        elif 80 <= target_angle <= 110:
            return "left"
        elif 110 < target_angle < 170:
            return "one_half_left"
        else:
            print("Tabilmadi current_angle :",current_angle," target_angle :",target_angle)

def route_first_direction(direction):
    if direction=="back" :
        audio_files = ["turn_left.mp3"]
        enqueue_audio_files(audio_files)
        
    elif direction=="half_right" :
        audio_files = ["half_right.mp3"]
        enqueue_audio_files(audio_files)
        
    elif direction=="turn_right" :
        audio_files = ["turn-right.mp3"]
        enqueue_audio_files(audio_files)
        
    elif direction=="one_half_right" :
        audio_files = ["one_half_right.mp3"]
        enqueue_audio_files(audio_files)
        
    elif direction=="straight" :
        audio_files = ["go_straigth.mp3"]
        enqueue_audio_files(audio_files)
        
    elif direction=="one_hulf_left" :
        audio_files = ["one_half_left.mp3"]
        enqueue_audio_files(audio_files)
        
    elif direction=="left" :
        audio_files = ["turn_left.mp3"]
        enqueue_audio_files(audio_files)
        
    elif direction=="hulf_left" :
        audio_files = ["turn-right.mp3"]
        enqueue_audio_files(audio_files)
    else:
        print("Белгісіз бағыт")
        

def update_map_and_find_route(start_room_number, target_number):
    global floor,target_floor,another_floor
    try:        
        image, obstacles, paths = image_config()
        annotated_image = preprocess_image(image)
        start_coords = get_room_coordinates_from_db(start_room_number,"first")
        #print("Floor :",floor," Target_floor :",target_floor," target_number :",target_number)       
        
        if int(floor)!=int(target_floor):
            end_coords = get_room_coordinates_from_db("ladder","second")
            path = a_star(start_coords, end_coords, obstacles, paths)
        else:
            end_coords = get_room_coordinates_from_db(int(target_number),"second")
            path = a_star(start_coords, end_coords, obstacles, paths)
        if path:
            global turns,road_traveled
            if len(detected_room_qr) == 1:
                audio_files = ["route_found.mp3"]
                enqueue_audio_files(audio_files)  # Кезекке қосу                
            
            turns, directions, dist,straight_dist,end,first_direction = find_turns(path)
            print(f"turns :{turns}, directions :{directions} , dist5:{dist} ,straight_dist:{straight_dist},end:{end},first_direction:{first_direction}")           
                        
            if len(directions) != 0:           
             
                turnn=calculate_turn(qr_direction,start_coords,end)                 
                                
                print("qr_direction3 :",qr_direction," Turnn=====> ", turnn)
                route_first_direction(turnn)
                
                '''
                if Qr_direction=="back" and :
                    audio_files = ["turn_left.mp3"]
                    enqueue_audio_files(audio_files)
                if turns[0][0]>start_coords[0]:
                    audio_files = ["turn-right.mp3"]
                    enqueue_audio_files(audio_files)
                '''        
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
            
            else:
                if end is not None:
                    turnn=calculate_turn(qr_direction,start_coords,end)
                    print("Turnn1=====> ",turnn)
                save_number_audio(round(int(straight_dist)), "audio/output_digital.mp3")
                audio_files = ["output_digital.mp3", "go_straigth.mp3"]
                enqueue_audio_files(audio_files)
                                    
            for i in range(len(path) - 1):
                cv2.line(image, path[i], path[i + 1], (0, 255, 0), thickness=2)
          
        if path==False :
            print ("Route Not Defined")
                
        output_file = 'annotated_map.png'                
        annotated_image_resized =image    
        cv2.imwrite(output_file, annotated_image_resized)
        app.update_image(output_file)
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
        global detected_room_qr, floor, another_floor,target_floor
        
        if qr_room:           
            
            if qr_room not in detected_room_qr:
                               
                print('Detected qr_room :',qr_room)
                detected_room_qr.append(qr_room)
                
                if qr_room=="left":
                    audio_files = ["turn_left.mp3"]
                    enqueue_audio_files(audio_files)
                if qr_room=="right":
                    audio_files = ["turn-right.mp3"]
                    enqueue_audio_files(audio_files)
                
                if app.target_room==qr_room:
                    audio_files = ["0_kz.mp3"]
                    enqueue_audio_files(audio_files) 
                    reset_guide()

                # QR кодқа сәйкес координаттарды дерекқордан алу
                qr_coords = get_room_coordinates_from_db(qr_room,None)
                
                if another_floor != True:
                    if len(detected_room_qr) == 1:
                        # Бастапқы бөлме ретінде QR код мәнін орнату
                        floor = get_floor_from_room_number(qr_room)
                        print(f"Бастапқы бөлме ретінде {qr_room} FLOOR {floor} анықталды")
                        
                        if qr_room.isdigit():
                            save_number_audio(round(int(qr_room)), "audio/output_digital.mp3")
                            audio_files = ["output_digital.mp3", "input_need_number.mp3"]
                            enqueue_audio_files(audio_files)
                    else:                                       
                        if qr_room.isdigit():
                            save_number_audio(int(qr_room), "audio/output_digital3.mp3")
                            audio_files = ["output_digital3.mp3"]
                            enqueue_audio_files(audio_files)
                    
                            # Маршрутты жаңарту                     
                            app.update_route(qr_room, app.target_room)
                                                    
                        else:
                            if qr_room=="ladder":
                                if int(app.target_room) > int(detected_room_qr[0]):
                                    print("Ladder : UP")
                                    #app.update_route(qr_room, app.target_room)
                                    audio_files = ["ladder_up.mp3"]
                                    enqueue_audio_files(audio_files)
                                else:
                                    print("Ladder : DOWN")
                                    #app.update_route(qr_room, app.target_room)
                                    audio_files = ["ladder_down.mp3"]
                                    enqueue_audio_files(audio_files)
                   
                else:
                    print("Another_floor", another_floor)
                    app.update_route(qr_room, app.target_room)
                    another_floor=False
                    
            #else:
                #print("Qr burin aniktalgan")
                
    except Exception as e:
        print(f"Error when reading QR: {e}")

    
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
        original_image = Image.open(get_map(org_name, floor))

        self.target_room = None  # Мұнда target_room атрибутын анықтап жатырмыз        
        self.map_image = ImageTk.PhotoImage(original_image)# Map on the left

        self.map_label = tk.Label(self, image=self.map_image)
        self.map_label.grid(row=0, column=0, rowspan=7, padx=1, pady=1, sticky="nsew")
       
        self.camera_label = tk.Label(self) # Camera feed on the right
        self.camera_label.grid(row=0, column=1)
        
        self.grid_columnconfigure(0, weight=0) # Grid column/row configuration for flexibility
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
    
    def update_image(self,route_image):
        self.map_image = Image.open(route_image)
        self.map_image = ImageTk.PhotoImage(self.map_image)
        self.map_label.config(image=self.map_image)

    def update_route(self, qr_room=None, target_number=None):
        
        start_room_number = qr_room
        target_number = self.target_room
        
        if not start_room_number or not target_number:
            print("Start room not found!")
            return
                        
        route_image = update_map_and_find_route(start_room_number, target_number)
        
        if route_image:  # Егер файл жолы дұрыс болса
            self.update_image(route_image)
               
    def update_camera_image(self, image_queue):
        if not image_queue.empty():
            img_tk = image_queue.get()
            self.camera_label.img_tk = img_tk
            self.camera_label.config(image=img_tk)
        self.after(10, self.update_camera_image, image_queue)

if __name__ == "__main__":
    
    start_lidar_listener()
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
    
