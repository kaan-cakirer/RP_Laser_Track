from ultralytics import YOLO

model = YOLO("tenis_topu_model.pt")

model.export(format="ncnn", imgsz=320)