from ._detail import detail

STEP = detail("hands", "Hands", 20, "hand", "bbox/hand_yolov8s.pt",
              {"name": "hand_yolov8s.pt", "url": "https://huggingface.co/Bingsu/adetailer/resolve/main/hand_yolov8s.pt", "where": "models/ultralytics/bbox"},
              optional_in_all=True)
