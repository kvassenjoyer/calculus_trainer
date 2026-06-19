# Математический анализ: подготовка к экзамену

Локальный веб-сайт для подготовки к экзамену по математическому анализу. Backend индексирует все PDF из `data/raw`, парсит экзаменационные вопросы из `Вопросы_4_семестр.pdf`, ищет релевантные фрагменты через SQLite/FTS и передает в AI только короткий контекст из локальных материалов.

## Что реализовано

- 3 режима подготовки: теория, тесты, собеседование.
- Индексация всех PDF-файлов из `data/raw`.
- OCR-индексация scan-only PDF через Tesseract, если в странице нет текстового слоя.
- Парсинг фиксированных вопросов из `data/raw/Вопросы_4_семестр.pdf`.
- Разделение теоретических вопросов на домены `Вопросы 1-7` и `Вопросы 8-14`.
- RAG-поиск по чанкам материалов через SQLite FTS5.
- AI через Yandex Cloud OpenAI-compatible API, модель `deepseek-v4-flash/latest`.
- История попыток и собеседований в локальной SQLite.
- Понятная обработка ошибок API, отсутствующего индекса и невалидного JSON.

## Запуск через Docker

Нужны Docker Desktop или Docker Engine с Compose.

1. Подготовьте `.env`:

```powershell
Copy-Item .env.example .env
```

2. Заполните в `.env`:

```env
YANDEX_CLOUD_API_KEY=...
YANDEX_CLOUD_FOLDER=...
OPENAI_BASE_URL=https://llm.api.cloud.yandex.net/v1
AI_MODEL=deepseek-v4-flash/latest
OCR_ENABLED=1
OCR_LANG=rus+eng
OCR_DPI=200
```

3. Соберите и запустите проект:

```powershell
docker compose up --build
```

4. Откройте сайт:

```text
http://127.0.0.1:8000
```

Контейнер один: frontend собирается внутри Docker и отдается FastAPI. Папка `./data` подключена в контейнер как `/app/data`, поэтому материалы, SQLite-индекс, история и кэш остаются на вашем компьютере.

## Индексация материалов

Все учебные PDF должны лежать в `data/raw`. В репозитории могут храниться не все источники, чтобы не раздувать историю Git. Можно использовать свои PDF-материалы или скачать подготовленный набор источников из Google Drive:

```text
https://drive.google.com/drive/folders/1zAzstbMJYIU9YhD_X-Hk0eSON2-nq9eY?usp=sharing
```

Скачанные или свои файлы положите в `data/raw` перед индексацией. Экзаменационный список вопросов ожидается здесь:

```text
data/raw/Вопросы_4_семестр.pdf
```

После запуска откройте главную страницу и нажмите `Перестроить индекс материалов`.

Если PDF состоит из сканов страниц, индексатор автоматически применит OCR. Первый проход по большим учебникам и задачникам может занять много времени. Распознанный текст кэшируется в `data/ocr_cache`, поэтому повторная переиндексация тех же файлов будет заметно быстрее.

Для обновления одного PDF используйте блок `Пофайловая индексация` на главной странице.

То же через API:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/index/rebuild
```

Проверка статуса:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/index/status
```

## Команды Docker

Остановить:

```powershell
docker compose down
```

Пересобрать после изменений кода:

```powershell
docker compose up --build
```

Посмотреть логи:

```powershell
docker compose logs -f
```

Зайти в контейнер:

```powershell
docker compose exec calculus-trainer bash
```

## Важные ограничения

- AI-запросы строятся только на контексте, найденном в локальном индексе PDF.
- Если контекст не найден, backend возвращает понятную ошибку и не отправляет пустую проверку.
- PDF целиком не отправляются в AI API, только короткие релевантные текстовые фрагменты.
- API-ключ хранится в `.env`, попадает только в backend-контейнер и не передается во frontend.

## Ручной запуск без Docker

Docker-режим основной. Ручной запуск оставлен только для разработки:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt

cd frontend
npm install
npm run build
cd ..

uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```
