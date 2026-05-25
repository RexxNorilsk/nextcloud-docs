# nextcloud-docs — Claude Code skill

Скилл для [Claude Code](https://claude.com/claude-code), позволяющий агенту
**создавать, читать, редактировать и конвертировать документы в Nextcloud** с
интеграцией [OnlyOffice](https://www.onlyoffice.com/).

Работает программно через **WebDAV** (операции с файлами) и **OnlyOffice
ConvertService** (конвертация форматов, экспорт в PDF) — без необходимости
открывать что-либо в браузере. При этом обычное редактирование в OnlyOffice в
вебе продолжает работать как обычно.

## Возможности

- Файловые операции по WebDAV: `ls`, `get`, `put`, `cat`, `rm`, `mkdir`, `mv`, `cp`, `exists`
- Публичные ссылки: `share` / `unshare`
- Конвертация через OnlyOffice: `convert` (например `docx → pdf`, `xlsx → pdf`)
- Ссылка на открытие файла в браузере: `editlink`
- Создание/правка контента: `python-docx` (Word), `openpyxl` (Excel), `python-pptx` (PowerPoint)

## Требования

- Python 3.8+
- Развёрнутый Nextcloud (включён WebDAV — по умолчанию включён)
- OnlyOffice Document Server, подключённый к Nextcloud (нужен только для `convert`)
- Python-пакеты:

  ```bash
  pip install python-docx openpyxl python-pptx PyJWT
  ```

## Установка

1. Скопируй каталог скилла туда, где Claude Code ищет скиллы:

   ```bash
   # пользовательский уровень (доступен во всех проектах)
   cp -r nextcloud-docs ~/.claude/skills/

   # или уровень проекта
   cp -r nextcloud-docs .claude/skills/
   ```

2. Создай конфиг из шаблона и заполни его:

   ```bash
   cd ~/.claude/skills/nextcloud-docs
   cp config.example.json config.json
   chmod 600 config.json   # доступ только владельцу
   ```

   ```json
   {
     "nextcloud_url": "https://your-nextcloud.example.com",
     "user": "your-username",
     "app_password": "xxxxx-xxxxx-xxxxx-xxxxx-xxxxx",
     "onlyoffice_url": "https://your-onlyoffice.example.com",
     "onlyoffice_jwt_secret": "..."
   }
   ```

   `config.json` уже в `.gitignore` — он **не** попадёт в репозиторий.

### Где взять параметры

**App-пароль Nextcloud** (рекомендуется вместо основного пароля):

- Веб-интерфейс: *Настройки → Безопасность → Пароли приложений* → создать.
- Или из консоли сервера:

  ```bash
  occ user:auth-tokens:add --password-from-env <user>   # OC_PASS=<пароль аккаунта>
  ```

**OnlyOffice JWT secret** нужен только для команды `convert`. Это тот же секрет,
которым связаны Document Server и коннектор Nextcloud (в Nextcloud:
*Настройки → OnlyOffice → Секретный ключ*). Если JWT в твоей инсталляции
отключён — оставь поле пустым и не используй `convert`.

> Переопределить конфиг можно переменными окружения: `NC_URL`, `NC_USER`,
> `NC_PASS`, `OO_URL`, `OO_SECRET`.

## Использование

Обычно скилл вызывает сам Claude Code, когда просишь поработать с документами.
Скрипт можно запускать и вручную:

```bash
python3 scripts/nc.py ls
python3 scripts/nc.py put /tmp/report.docx Documents/report.docx
python3 scripts/nc.py convert Documents/report.docx pdf
python3 scripts/nc.py get Documents/report.pdf /tmp/report.pdf
```

Полный список команд и сценарии — в [SKILL.md](SKILL.md).

## Как это работает

- **WebDAV** (`/remote.php/dav/files/<user>/…`) — все операции с файлами, авторизация по app-паролю.
- **OnlyOffice ConvertService** — Document Server скачивает исходник по URL и
  возвращает сконвертированный файл. Так как ему нужен публично доступный URL,
  команда `convert` создаёт **временную** публичную ссылку на файл, конвертирует
  и сразу удаляет ссылку.

## Безопасность

- Реальные креды лежат только в `config.json` (gitignored, `chmod 600`).
- Используй **app-пароль**, а не основной пароль аккаунта — его можно отозвать
  отдельно, не меняя пароль пользователя.
- Если используешь HTTP (а не HTTPS) — делай это только в доверенной сети.

## Лицензия

MIT — см. [LICENSE](LICENSE).
