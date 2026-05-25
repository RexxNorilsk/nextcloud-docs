---
name: nextcloud-docs
description: >-
  Создание, чтение, редактирование и конвертация файлов в Nextcloud с
  интеграцией OnlyOffice. Используй когда пользователь просит
  создать/изменить/скачать/залить документ Word (.docx), Excel (.xlsx) или
  другой файл «на сервере», «в облаке», «в Nextcloud», «в OnlyOffice»,
  экспортировать в PDF, или дать ссылку на файл для редактирования в браузере.
---

# Работа с документами в Nextcloud + OnlyOffice

Файлы хранятся в Nextcloud, интерактивное редактирование в браузере — через
OnlyOffice. Этот скилл работает программно через **WebDAV**
(создать/скачать/залить/удалить) и через **OnlyOffice ConvertService**
(конвертация форматов, экспорт в PDF).

URL-адреса и креды берутся из `config.json` рядом со скиллом (скопируй из
`config.example.json` и заполни — см. README). **Не показывай содержимое
`config.json` и не коммить его.** Все пути к файлам задаются относительно корня
пользователя, например `Documents/отчёт.docx`.

## Инструмент: scripts/nc.py

Запуск: `python3 <путь-к-скиллу>/scripts/nc.py <команда> ...`

| Команда | Назначение |
|---|---|
| `ls [dir]` | список файлов в папке (по умолчанию корень) |
| `get <remote> <local>` | скачать файл локально |
| `put <local> <remote>` | залить/перезаписать (родительские папки создаются авто) |
| `cat <remote>` | вывести текстовый файл в stdout |
| `rm <remote>` | удалить файл или папку |
| `mkdir <dir>` | создать папку (рекурсивно) |
| `mv <src> <dst>` | переместить/переименовать |
| `cp <src> <dst>` | копировать |
| `exists <remote>` | есть ли файл (печатает yes/no, exit 0/1) |
| `share <remote> [--password P]` | публичная ссылка (token + url + download) |
| `unshare <token>` | удалить публичную ссылку |
| `convert <remote> <fmt> [--out R]` | конвертация через OnlyOffice (`pdf`,`docx`,`xlsx`,`txt`,…) |
| `editlink <remote>` | ссылка на папку в веб-UI для открытия в OnlyOffice |

## Рабочие сценарии

### Создать документ Word
1. Сгенерировать `.docx` локально через `python-docx`.
2. Залить: `nc.py put /tmp/файл.docx Папка/Имя.docx`.

```python
from docx import Document
d = Document()
d.add_heading("Заголовок", level=0)
d.add_paragraph("Текст абзаца.")
t = d.add_table(rows=1, cols=2); t.style = "Light Grid Accent 1"
t.rows[0].cells[0].text = "A"; t.rows[0].cells[1].text = "B"
d.save("/tmp/out.docx")
```

### Создать таблицу Excel
1. Сгенерировать `.xlsx` через `openpyxl`.
2. Залить через `nc.py put`.

```python
import openpyxl
wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Лист1"
ws.append(["Дата", "Сумма"]); ws.append(["2026-05-25", 1500])
ws["B2"].number_format = "#,##0.00"
wb.save("/tmp/out.xlsx")
```

### Отредактировать существующий документ
1. `nc.py get Папка/Имя.docx /tmp/f.docx` — скачать.
2. Изменить через python-docx / openpyxl (открыть, поменять, сохранить в тот же файл).
3. `nc.py put /tmp/f.docx Папка/Имя.docx` — залить обратно (перезапись).

⚠️ Если файл, возможно, открыт кем-то в OnlyOffice в браузере — предупреди
пользователя: перезапись через WebDAV и правки в браузере могут конфликтовать.
Лучше убедиться, что файл закрыт.

### Экспорт в PDF (и другие конвертации)
`nc.py convert Папка/Отчёт.docx pdf` → создаст `Папка/Отчёт.pdf` рядом.
Можно указать `--out Папка/другое-имя.pdf`. Работает и для xlsx→pdf, docx↔odt и т.п.
(внутри: временная публичная ссылка → OnlyOffice ConvertService → заливка
результата, шара удаляется автоматически).

### Дать ссылку для ручного редактирования в браузере
`nc.py editlink Папка/Имя.docx` — пользователь откроет файл в OnlyOffice в браузере.

## Заметки по окружению
- Нужны Python-пакеты: `python-docx`, `openpyxl`, `python-pptx`, `PyJWT`.
- OnlyOffice конвертация требует, чтобы исходник был доступен по публичной ссылке —
  `convert` делает это сам и подчищает за собой.
- WebDAV-доступ работает по **app-паролю** Nextcloud (не основной пароль аккаунта).
