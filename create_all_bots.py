"""
Автоматическое создание структуры для всех оставшихся ботов
"""
import os

base_path = r"C:\Users\lenovo\Desktop\варианты умных роботов"

bots = {
    "Bot_3_Diversified_Pump": {
        "folders": ["templates", "static/css", "static/js"],
        "port": 5003
    },
    "Bot_4_Pyramid_Safe": {
        "folders": ["templates", "static/css", "static/js"],
        "port": 5004
    },
    "Bot_5_ML_Trader": {
        "folders": ["templates", "static/css", "static/js", "models"],
        "port": 5005
    },
    "Bot_6_Ultimate_AI": {
        "folders": ["templates", "static/css", "static/js", "models", "strategies"],
        "port": 5006
    }
}

for bot_name, config in bots.items():
    bot_path = os.path.join(base_path, bot_name)
    
    # Создаем основную папку
    os.makedirs(bot_path, exist_ok=True)
    print(f"✅ Created: {bot_name}")
    
    # Создаем субпапки
    for folder in config['folders']:
        folder_path = os.path.join(bot_path, folder)
        os.makedirs(folder_path, exist_ok=True)
        print(f"   └─ {folder}")

print("\n🎉 All bot structures created successfully!")

