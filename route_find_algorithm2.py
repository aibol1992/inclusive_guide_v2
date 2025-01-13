from heapq import heappush, heappop
import numpy as np

# Евристикалық функция: евклидтік қашықтықты пайдалану
def heuristic(a, b):
    dx = abs(a[0] - b[0])
    dy = abs(a[1] - b[1])
    return np.sqrt(dx**2 + dy**2)

# Көрші нүктелерді анықтау
def neighbors(node, obstacles, paths):
    neighbors_list = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    result = []
    for n in neighbors_list:
        new_node = (node[0] + n[0], node[1] + n[1])
        if 0 <= new_node[1] < obstacles.shape[0] and 0 <= new_node[0] < obstacles.shape[1]:
            if paths[new_node[1], new_node[0]] == 255 and obstacles[new_node[1], new_node[0]] == 0:
                result.append(new_node)
    return result

# Бұрылыс тексеру (тек 90 градусқа рұқсат беру)
def is_turn_90_degrees(prev_dir, new_dir):
    if prev_dir == (0, 0):  # Алғашқы қозғалыс үшін бағыт жоқ
        return True
    dot_product = prev_dir[0] * new_dir[0] + prev_dir[1] * new_dir[1]
    return dot_product == 0  # 90 градус болса, скалярлық көбейтінді 0 болады

# A* алгоритмі: барлық бұрылыстарды 90 градусқа сәйкес ету
def a_star(start, goal, obstacles, paths):
    print("START :", start, " GOAL :", goal)
    start = tuple(start)
    goal = tuple(goal)
    close_set = set()
    came_from = {}
    gscore = {start: 0}
    fscore = {start: heuristic(start, goal)}
    oheap = []
    heappush(oheap, (fscore[start], start, (0, 0)))  # Соңғы қозғалыс бағыты қосылды

    while oheap:
        current_f, current, last_direction = heappop(oheap)

        if current == goal:
            data = []
            while current in came_from:
                data.append(current)
                current = came_from[current]
            data.append(start)
            return data[::-1]

        close_set.add(current)

        for neighbor in neighbors(current, obstacles, paths):
            direction = (neighbor[0] - current[0], neighbor[1] - current[1])

            # Тек 90 градусқа бұрылуға мүмкіндік беру
            if not is_turn_90_degrees(last_direction, direction):
                continue

            tentative_g_score = gscore[current] + heuristic(current, neighbor)

            if neighbor in close_set and tentative_g_score >= gscore.get(neighbor, float('inf')):
                continue
            if tentative_g_score < gscore.get(neighbor, float('inf')) or neighbor not in [i[1] for i in oheap]:
                came_from[neighbor] = current
                gscore[neighbor] = tentative_g_score
                fscore[neighbor] = tentative_g_score + heuristic(neighbor, goal)
                heappush(oheap, (fscore[neighbor], neighbor, direction))

    return False
