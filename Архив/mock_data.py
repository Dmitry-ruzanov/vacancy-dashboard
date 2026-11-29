MOCK_VACANCIES = {
    "found": 5,  # <-- важно: должно быть 5, а не 3
    "items": [
        {
            "name": "Аналитик данных",
            "employer": {"name": "ООО Ромашка"},
            "area": {"name": "Самара"},
            "salary": {"from": 80000, "to": 120000, "currency": "RUR"}
        },
        {
            "name": "Python-разработчик",
            "employer": {"name": "ПАО Вектор"},
            "area": {"name": "Москва"},
            "salary": {"from": 150000, "to": 250000, "currency": "RUR"}
        },
        {
            "name": "Инженер по тестированию",
            "employer": {"name": "ООО Код"},
            "area": {"name": "Казань"},
            "salary": {"from": 70000, "to": 90000, "currency": "RUR"}
        },
        # Вакансия без зарплаты (None)
        {
            "name": "Менеджер по продажам",
            "employer": {"name": "ООО Горизонт"},
            "area": {"name": "Уфа"},
            "salary": None
        },
        # Вакансия с частичной зарплатой (нет "from")
        {
            "name": "Системный администратор",
            "employer": {"name": "ООО Пиксель"},
            "area": {"name": "Самара"},
            "salary": {"from": None, "to": 60000, "currency": "RUR"}
        }
    ]
}