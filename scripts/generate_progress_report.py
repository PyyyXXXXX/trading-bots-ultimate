#!/usr/bin/env python3
"""
📊 Генерация отчета о прогрессе создания ботов
"""
import os
from pathlib import Path
from datetime import datetime

def check_bot_status(bot_number):
    """Проверяет статус создания бота"""
    bot_dir = Path(f"Bot_{bot_number}_*")
    
    # Поиск папки бота
    matching_dirs = list(Path(".").glob(str(bot_dir)))
    
    if not matching_dirs:
        return "❌ Не создан", 0
    
    bot_path = matching_dirs[0]
    
    # Подсчет файлов
    py_files = list(bot_path.glob("**/*.py"))
    html_files = list(bot_path.glob("**/*.html"))
    total_files = len(py_files) + len(html_files)
    
    if total_files == 0:
        return "⚠️ Пустая папка", 0
    elif total_files < 3:
        return "🔄 В процессе", total_files
    else:
        return "✅ Создан", total_files

def generate_report():
    """Генерирует полный отчет"""
    print("═" * 60)
    print("📊 ОТЧЕТ О ПРОГРЕССЕ СОЗДАНИЯ БОТОВ")
    print("═" * 60)
    print()
    
    report_lines = []
    report_lines.append("# 📊 ОТЧЕТ О ПРОГРЕССЕ\n")
    report_lines.append(f"**Дата**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
    
    total_progress = 0
    
    bots = {
        1: "ADAPTIVE TRADER",
        2: "SAFE PUMP",
        3: "DIVERSIFIED PUMP",
        4: "PYRAMID SAFE",
        5: "ML TRADER",
        6: "ULTIMATE AI",
        7: "ULTIMATE SCALPER"
    }
    
    report_lines.append("| # | Название | Статус | Файлов |\n")
    report_lines.append("|---|----------|--------|--------|\n")
    
    for num, name in bots.items():
        status, files = check_bot_status(num)
        report_lines.append(f"| {num} | {name} | {status} | {files} |\n")
        print(f"Bot #{num} ({name}): {status} ({files} файлов)")
        
        if "✅" in status:
            total_progress += 1
    
    print()
    print(f"📈 Общий прогресс: {total_progress}/7 ботов ({int(total_progress/7*100)}%)")
    print("═" * 60)
    
    report_lines.append(f"\n**Прогресс**: {total_progress}/7 ботов ({int(total_progress/7*100)}%)\n")
    
    # Следующие шаги
    if total_progress < 7:
        next_bot = total_progress + 1
        report_lines.append(f"\n**Следующий**: Bot #{next_bot}\n")
        report_lines.append(f"**Следующий запуск**: Через 6 часов\n")
    else:
        report_lines.append("\n🎉 **ВСЕ БОТЫ СОЗДАНЫ!**\n")
    
    # Сохранение отчета
    with open("PROGRESS_REPORT.md", "w", encoding="utf-8") as f:
        f.writelines(report_lines)
    
    print(f"\n✅ Отчет сохранен: PROGRESS_REPORT.md")
    return total_progress

if __name__ == "__main__":
    progress = generate_report()
    exit(0 if progress > 0 else 1)

