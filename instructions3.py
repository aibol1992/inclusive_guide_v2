import numpy as np
import math
import pygame
import os
from pydub import AudioSegment
from pydub.playback import play
import subprocess


def find_turns(path):
    reversed_path = path[::-1]
    print("vfdbgfdbfbfd")
    turns = []  # Coordinates of turns
    directions = []  # Turn directions ('turn left' or 'turn right')
    distances = []  # Distances after each turn
    total_distance = 0  # Total length of the route
    previous_direction = None
    min_distance_threshold = 1  # Minimum distance threshold for recording a turn

    for i in range(1, len(reversed_path)):
        # Start and end point
        (x1, y1) = reversed_path[i - 1]
        (x2, y2) = reversed_path[i]
        
        # Find direction
        current_direction = (x2 - x1, y2 - y1)
        
        # If this is not the first step and direction changes
        if previous_direction is not None and current_direction != previous_direction:
            # If the total distance exceeds the threshold, record the turn
            if total_distance >= min_distance_threshold:
                # Determine turn direction (left or right)
                cross_product = previous_direction[0] * current_direction[1] - previous_direction[1] * current_direction[0]
                if cross_product > 0:
                    turn_direction = 'turn right'
                else:
                    turn_direction = 'turn left'
                
                # Save the turn location, direction, and distance
                turns.append(reversed_path[i - 1])
                directions.append(turn_direction)
                distances.append(round(total_distance, 2))
            
            # Reset the total distance after recording the turn
            total_distance = 0
        
        # Calculate distance for the current segment
        distance = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)
        total_distance += distance  # Removed /10 for precise calculation
        
        # Update the previous direction
        previous_direction = current_direction
    
    # Add the final part of the route
    if total_distance >= min_distance_threshold:
        distances.append(round(total_distance, 2))
    
    return turns, directions, distances

audio_folder = 'audio'
def play_audio_sequence(audio_files, gain_increase=15):
    """
    Аудио файлдарды ойнатады. Егер файлдың аты "merged" сөзінен басталса, оны ойнатылғаннан кейін өшіреді.

    :param audio_files: Ойнатылатын аудио файлдардың тізімі.
    :param audio_folder: Аудио файлдар орналасқан папка.
    :param gain_increase: Дыбыс деңгейін арттыру (децибелмен).
    """
    for audio_file in audio_files:
        audio_path = os.path.join(audio_folder, audio_file)
        if os.path.exists(audio_path):
            #print(f"Файл табылды: {audio_path}")  # Лог: Файл табылды
            try:
                # MP3 файлды жүктеу
                audio = AudioSegment.from_mp3(audio_path)
                #print(f"Файл жүктелді: {audio_file}")  # Лог: Файл жүктелді
                
                # Дыбыс деңгейін арттыру
                amplified_audio = audio + gain_increase
                
                # Уақытша файл жасау
                temp_path = "temp_amplified_audio.mp3"
                amplified_audio.export(temp_path, format="mp3")
                
                # Аудионы ойнату
                with subprocess.Popen(
                    ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", temp_path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL
                ) as proc:
                    proc.wait()  # Аудио аяқталғанша күту
                print(f"Аудио ойнатылды: {audio_file}")  # Лог: Аудио ойнатылды
                
                # Уақытша файлды өшіру
                os.remove(temp_path)
                #print("Уақытша файл өшірілді.")  # Лог: Уақытша файл өшірілді
                
                audio_name=os.path.basename(audio_file)
                
                # Егер файлдың аты "merged" сөзінен басталса, оны өшіру
                if audio_name.startswith("merged"):
                    os.remove(audio_path)
                    #print(f"Файл өшірілді: {audio_name}")  # Лог: Файл өшірілді
            except Exception as e:
                print(f"Файлды өңдеу кезінде қате орын алды: {audio_path}\nҚате: {e}")
        else:
            print(f"Файл табылған жоқ: {audio_path}")    
