import cv2
import numpy as np

KNOWN_WIDTH = 0.393701  # Маркердің нақты ені (дюйм)
KNOWN_DISTANCE = 215.0  # Нақты қашықтық (дюйм)

def calibrate_camera(image_path):
    image = cv2.imread(image_path)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edged = cv2.Canny(gray, 50, 100)
    edged = cv2.dilate(edged, None, iterations=1)
    edged = cv2.erode(edged, None, iterations=1)

    contours, _ = cv2.findContours(edged.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(contours, key=cv2.contourArea)
    marker = cv2.minAreaRect(c)

    focal_length = (marker[1][0] * KNOWN_DISTANCE) / KNOWN_WIDTH
    return focal_length

if __name__ == "__main__":
    focal_length = calibrate_camera("calibration_images/calibration_image.jpg")
    print(f"Calculated Focal Length: {focal_length}")