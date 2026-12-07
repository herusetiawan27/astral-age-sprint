import os
import shutil

os.makedirs("/output", exist_ok=True)
shutil.copyfile("keyframes.jpg", "/output/entry.png")
print("/output/entry.png")
