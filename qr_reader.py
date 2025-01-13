import cv2
from pyzbar.pyzbar import decode

def decodeQR(img):
     # QR кодты іздеу үшін бейнені алдын ала өңдеу
    gray_img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)  # Грейскейлге айналдыру
    blurred_img = cv2.GaussianBlur(gray_img, (5, 5), 0)  # Шуды азайту
    enhanced_img = cv2.adaptiveThreshold(blurred_img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                            cv2.THRESH_BINARY, 11, 2)  # Контрастты арттыру
    #output_file = 'enhanced_img.png'
    #cv2.imwrite(output_file, enhanced_img)
    
    decoded_objects = decode(enhanced_img)
    qr_data = None 
    for obj in decoded_objects:
        points = obj.polygon
        if len(points) > 4:
            hull = cv2.convexHull(np.array([point for point in points], dtype=np.float32))
            points = hull
        else:
            for j in range(len(points)):
                cv2.line(img, tuple(points[j]), tuple(points[(j+1) % len(points)]), (255, 0, 0), 3)
        x, y, w, h = obj.rect
        qr_data = obj.data.decode('utf-8')
        cv2.putText(img, qr_data, (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
        # print("Data:", qr_data)
    return img, qr_data
