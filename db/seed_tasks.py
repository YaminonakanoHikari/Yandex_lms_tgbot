import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from db.database import Database

db = Database("db/tasks.db")

tasks = [
    {
        "title": "Сумма двух чисел",
        "description": "Дано два числа через пробел. Выведи их сумму.",
        "difficulty": "easy", "topic": "Математика",
        "points": 10, "time_limit": 2.0, "memory_limit": 32,
        "example_input": "3 5", "example_output": "8",
        "test_cases": [
            {"input": "3 5",     "expected": "8"},
            {"input": "0 0",     "expected": "0"},
            {"input": "-1 5",    "expected": "4"},
            {"input": "100 200", "expected": "300"},
        ]
    },
    {
        "title": "Чётное или нечётное",
        "description": "Дано число n. Выведи Even если чётное, иначе Odd.",
        "difficulty": "easy", "topic": "Математика",
        "points": 10, "time_limit": 2.0, "memory_limit": 32,
        "example_input": "4", "example_output": "Even",
        "test_cases": [
            {"input": "4",  "expected": "Even"},
            {"input": "7",  "expected": "Odd"},
            {"input": "0",  "expected": "Even"},
            {"input": "-3", "expected": "Odd"},
        ]
    },
    {
        "title": "Числа Фибоначчи",
        "description": "Дано n от 1 до 30. Выведи n-е число Фибоначчи.\nF(1)=1, F(2)=1, F(n)=F(n-1)+F(n-2)",
        "difficulty": "medium", "topic": "Рекурсия",
        "points": 25, "time_limit": 3.0, "memory_limit": 64,
        "example_input": "7", "example_output": "13",
        "test_cases": [
            {"input": "1",  "expected": "1"},
            {"input": "2",  "expected": "1"},
            {"input": "7",  "expected": "13"},
            {"input": "10", "expected": "55"},
            {"input": "20", "expected": "6765"},
        ]
    },
    {
        "title": "Переворот строки",
        "description": "Дана строка. Выведи её в обратном порядке.",
        "difficulty": "easy", "topic": "Строки",
        "points": 10, "time_limit": 2.0, "memory_limit": 32,
        "example_input": "hello", "example_output": "olleh",
        "test_cases": [
            {"input": "hello",   "expected": "olleh"},
            {"input": "python",  "expected": "nohtyp"},
            {"input": "abcde",   "expected": "edcba"},
            {"input": "racecar", "expected": "racecar"},
        ]
    },
    {
        "title": "Сумма элементов списка",
        "description": "Первая строка — число n. Следующие n строк — числа. Выведи их сумму.",
        "difficulty": "easy", "topic": "Циклы",
        "points": 15, "time_limit": 2.0, "memory_limit": 32,
        "example_input": "3\n1\n2\n3", "example_output": "6",
        "test_cases": [
            {"input": "3\n1\n2\n3",    "expected": "6"},
            {"input": "1\n42",         "expected": "42"},
            {"input": "4\n10\n20\n30\n40", "expected": "100"},
        ]
    },
]

for task in tasks:
    tid = db.add_task(**task)
    print(f"✅ #{tid}: {task['title']} [{task['topic']}]")
print("Готово!")