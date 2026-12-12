from ._detail import detail

STEP = detail("people", "People", 30, "person", "segm/person_yolov8m-seg.pt",
              {"name": "person_yolov8m-seg.pt", "url": "https://huggingface.co/Bingsu/adetailer/resolve/main/person_yolov8m-seg.pt",
               "where": "models/ultralytics/segm"}, optional_in_all=True)
