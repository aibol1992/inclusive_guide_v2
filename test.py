import math

def analyze_path(path):
    # Нәтижелер тізімдерін дайындау
    turns = []  # Бұрылыстардың координаттары
    directions = []  # Қозғалыс бағыты (алға, артқа, оңға, солға)
    distances = []  # Бұрылыстар арасындағы қашықтық

    # Алғашқы параметрлер
    total_distance = 0
    previous_direction = None

    for i in range(1, len(path)):
        # Екі нүктені таңдау
        (x1, y1) = path[i - 1]
        (x2, y2) = path[i]

        # Бағытты анықтау
        if x2 > x1:
            current_direction = 'оңға'
        elif x2 < x1:
            current_direction = 'солға'
        elif y2 > y1:
            current_direction = 'алға'
        else:
            current_direction = 'артқа'

        # Егер бұрылыс болса (бағыт өзгерсе)
        if previous_direction is not None and current_direction != previous_direction:
            turns.append(path[i - 1])  # Бұрылыстың координаттарын сақтау
            distances.append(total_distance)  # Бұрылысқа дейінгі қашықтықты сақтау
            total_distance = 0  # Қашықтықты қайта есептеу

        # Қашықтықты есептеу
        distance = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
        total_distance += distance

        # Бағытты жаңарту
        previous_direction = current_direction
        directions.append(current_direction)

    # Соңғы бұрылыс аралық қашықтықты қосу
    if total_distance > 0:
        distances.append(total_distance)

    return turns, directions, distances

# Мысал жол
'''
path = [
    (0, 0), (0, 1), (0, 2), (1, 2), (2, 2), (2, 3), (2, 4), (1, 4), (0, 4), (0, 5)
]
'''
  
path = [
    (196, 302), (196, 301), (196, 300), (196, 299), (196, 298), (196, 297), 
    (196, 296), (196, 295), (196, 294), (196, 293), (196, 292), (196, 291), 
    (196, 290), (196, 289), (196, 288), (196, 287), (196, 286), (196, 285), 
    (196, 284), (196, 283), (196, 282), (196, 281), (196, 280), (196, 279), 
    (196, 278), (196, 277), (196, 276), (196, 275), (196, 274), (196, 273), 
    (196, 272), (196, 271), (196, 270), (196, 269), (196, 268), (196, 267), 
    (196, 266), (196, 265), (196, 264), (196, 263), (196, 262), (196, 261), 
    (196, 260), (196, 259), (196, 258), (196, 257), (196, 256), (196, 255), 
    (196, 254), (196, 253), (196, 252), (197, 252), (197, 256), (197, 255), 
    (197, 254), (197, 253), (197, 252)
]


# Функцияны шақыру
turns, directions, distances = analyze_path(path)

# Нәтижелерді шығару
print("Бұрылыстардың координаттары:", turns)
print("Қозғалыс бағыттары:", directions)
print("Бұрылыстар арасындағы қашықтықтар:", distances)



