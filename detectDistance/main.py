import cv2
import numpy as np
import imutils
KNOWN_WIDTH = 2  # Маркердің нақты ені (дюйм)

def distance_to_camera(known_width, focal_length, per_width):
    return (known_width * focal_length) / per_width

def main(focal_length):
    cap = cv2.VideoCapture(1)

    while True:
        ret, frame = cap.read()
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        edged = cv2.Canny(gray, 50, 100)
        edged = cv2.dilate(edged, None, iterations=1)
        edged = cv2.erode(edged, None, iterations=1)

        contours, _ = cv2.findContours(edged.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if len(contours) > 0:
            c = max(contours, key=cv2.contourArea)
            marker = cv2.minAreaRect(c)
            
            # Объектке дейінгі қашықтықты есептеу
            inches = distance_to_camera(KNOWN_WIDTH, focal_length, marker[1][0])
            
            box = cv2.boxPoints(marker) if imutils.is_cv2() else cv2.boxPoints(marker)
            box = np.int0(box)
            cv2.drawContours(frame, [box], -1, (0, 255, 0), 2)
            cv2.putText(frame, "%.2fft" % (inches / 12), (frame.shape[1] - 200, frame.shape[0] - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 2.0, (0, 255, 0), 3)
        
        cv2.imshow("Frame", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

if __name__ == "__main__":
    focal_length = 506872.6590861664  # calibration.py арқылы алынған фокус ұзындығы мәнін енгізіңіз
    main(focal_length)