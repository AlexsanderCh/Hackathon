# AI AgentHub — запуск платформы

## Быстрый старт (после установки)

1. Двойной щелчок по **`start.bat`** — скрипт сам:
   - проверит наличие Python (`.venv`), npm, frontend и backend;
   - проверит, не запущен ли уже AgentHub (если запущен — просто откроет браузер);
   - соберёт frontend (`npm run build`);
   - запустит backend через `backend\.venv\Scripts\python.exe` (Uvicorn на `127.0.0.1:8000`);
   - дождётся готовности и откроет `http://127.0.0.1:8000` в браузере.
2. Готово. Окно браузера откроется автоматически.

## Ярлык на рабочем столе (один раз)

Запустите **`create_shortcut.bat`** — он создаст на рабочем столе ярлык
**«AI AgentHub»** (запуск `start.bat`, рабочая папка проекта, фирменная иконка
`assets\AgentHub.ico`). Автозапуск вместе с Windows **не** добавляется.

## Остановка

- Запустите **`stop.bat`** — безопасно завершит только процесс AgentHub,
  слушающий порт 8000 (другие программы не трогаются).
- Либо нажмите **Ctrl+C** в окне «AI AgentHub Backend».

## Предварительные требования (один раз, вручную)

Скрипты **не устанавливают зависимости автоматически**. Установите их вручную:

```powershell
# Backend: виртуальное окружение + зависимости
cd E:\harness\AgentHub\backend
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# Frontend: зависимости (Node.js уже установлен)
cd E:\harness\AgentHub\frontend
npm install
```

Требуются: **Python 3.14**, **Node.js + npm**.

### Зависимости этапов 3A.2 и 3A.3 (вложения, файлы, голос)

Для **загрузки файлов** обязателен `python-multipart`; для **чтения содержимого**
XLSX/DOCX/PPTX/PDF — `openpyxl`, `python-docx`, `python-pptx`, `pypdf`;
для **генерации PDF с кириллицей** — `fpdf2` (все уже в `requirements.txt` —
команда выше их устанавливает).

Если установка из сети заблокирована, установите их отдельно (без прав администратора):

```powershell
cd E:\harness\AgentHub\backend
.\.venv\Scripts\python.exe -m pip install python-multipart openpyxl python-docx python-pptx pypdf fpdf2
```

Без этих библиотек: загрузка файлов недоступна (покажет ошибку), а чтение
содержимого работает только для TXT/MD/JSON/CSV/TSV.

## Диагностика

- При ошибке `start.bat` не закрывается и показывает конкретную причину
  (нет Python/npm, порт 8000 занят другой программой, сбой сборки, сервер не ответил).
- Если порт 8000 занят **другой** программой — AgentHub её не завершает;
  освободите порт и повторите.
- Журнал запуска пишется в `logs\startup.log` (события и ошибки запуска).
- Загрузку тарифов можно проверить отдельно:
  ```powershell
  cd E:\harness\AgentHub\backend
  py -3.14 diagnose_pricing.py
  ```

## Файлы

| Файл | Назначение |
|---|---|
| `start.bat` | Единый запуск (проверка → сборка → backend → браузер) |
| `stop.bat` | Безопасная остановка backend |
| `create_shortcut.bat` | Создание ярлыка на рабочем столе |
| `backend\run_backend.bat` | Запуск только backend (Uvicorn) |
| `start.bat.bak`, `backend\run_backend.bat.bak` | Резервные копии прежних скриптов |
