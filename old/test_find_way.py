import cv2
import numpy as np

# Суретті жүктеу
input_image_path = 'map/ulk-floor1.png'  # Сіздің суретіңіздің жолы
output_path = 'output_image.png'

# Суретті оқу
image = cv2.imread(input_image_path, cv2.IMREAD_COLOR)

# Суретті GRAYSCALE форматқа ауыстыру
gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

# Ақ түсті жолдарды табу үшін бинаризациялау
_, binary = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)

# Бинарлық суреттен кедергілерді анықтау
obstacles = cv2.bitwise_not(binary)

# Нәтижелерді сақтау
cv2.imwrite('white_paths.png', binary)       # Ақ жолдар
cv2.imwrite('obstacles.png', obstacles)     # Кедергілер

# Нәтижені көрсету (қосымша)
cv2.imshow("Original Image", image)
cv2.imshow("White Paths", binary)
cv2.imshow("Obstacles", obstacles)
cv2.waitKey(0)
cv2.destroyAllWindows()
