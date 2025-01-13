from gtts import gTTS
import os

def text_to_speech_kazakh(text, filename="output.mp3"):
    tts = gTTS(text=text, lang='kk')
    tts.save(filename)
    os.system(f"mpg321 {filename}")
    
text_to_speech_kazakh("Сәлем, бұл қазақ тіліндегі аудио!")
