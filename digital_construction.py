import os
from pydub import AudioSegment
from pydub.playback import play

audio_folder = 'audio'

def save_number_audio(number, output_file):
    
    thousands = (number // 1000) * 1000
    hundreds = (number % 1000 // 100) * 100
    tens = (number % 100 // 10) * 10
    ones = number % 10
    
    audio_sequence = []    
    if thousands > 0:
        audio_sequence.append(f"{thousands}_kz.mp3")
    if hundreds > 0:
        audio_sequence.append(f"{hundreds}_kz.mp3")
    if tens > 0:
        audio_sequence.append(f"{tens}_kz.mp3")
    if ones > 0 or number == 0:
        audio_sequence.append(f"{ones}_kz.mp3")
      
    combined_audio = None
    for audio_file in audio_sequence:
        audio_path = os.path.join(audio_folder, audio_file)
        if combined_audio is None:
            combined_audio = AudioSegment.from_mp3(audio_path)
        else:
            combined_audio += AudioSegment.from_mp3(audio_path)
        
    if combined_audio:
        combined_audio.export(output_file, format="mp3")
        #print(f"Audio saved as {output_file}")


