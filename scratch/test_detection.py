import cv2
import os
import sys
from dotenv import load_dotenv

# Add parent dir to path to import services/models
sys.path.append(os.getcwd())

import detection
from services.camera_service import camera_service
from extensions import SessionLocal

def test_camera_detection(url):
    print(f"Testing detection on: {url}")
    
    # Initialize model
    detection.init_model()
    
    # Try to get one frame
    ret, frame = camera_service.get_frame(url, with_detection=True, resize=(640, 480))
    
    if not ret:
        print("Failed to get frame from camera.")
        return

    print("Frame captured successfully.")
    
    # Run detection manually to see what's happening
    faces = detection.get_face_detections(frame)
    print(f"Detection returned {len(faces)} faces.")
    
    for i, f in enumerate(faces):
        print(f"Face {i}: bbox={f['bbox']}, name={f['name']}, score={f['score']}")
        
    # Save the frame to see if boxes are drawn
    output_path = "scratch/test_output.jpg"
    os.makedirs("scratch", exist_ok=True)
    cv2.imwrite(output_path, frame)
    print(f"Test frame saved to {output_path}")

if __name__ == "__main__":
    load_dotenv()
    # Get first camera from DB
    with SessionLocal() as db:
        from models.camera import CctvCamera
        cam = db.query(CctvCamera).first()
        if cam:
            test_camera_detection(cam.rtsp_url)
        else:
            print("No cameras found in database.")
