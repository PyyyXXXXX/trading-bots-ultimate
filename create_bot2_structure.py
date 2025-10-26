import os

base = r"C:\Users\lenovo\Desktop\варианты умных роботов\Bot_2_Safe_Pump"

folders = [
    base,
    os.path.join(base, "templates"),
    os.path.join(base, "static"),
    os.path.join(base, "static", "css"),
    os.path.join(base, "static", "js"),
]

for folder in folders:
    os.makedirs(folder, exist_ok=True)
    print(f"Created: {folder}")

print("\n✅ All folders created successfully!")

