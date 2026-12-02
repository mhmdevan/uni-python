# Мини-IPFS

Хранилище делит файл на чанки по 64 КиБ. CID чанка — SHA-256 его байтов в шестнадцатеричном виде. Файл описывает JSON-манифест `{"chunks":[...]}`, в котором CID чанков записаны по порядку. Хэш этого JSON служит CID файла. У каждой ноды своя база PostgreSQL и отдельный Docker-том для данных.

## Запуск

Из корня проекта с запущенным Docker выполните:

```bash
docker compose up --build --wait
```

| Сервис | Swagger |
| --- | --- |
| Нода 1 | [localhost:8001/docs](http://localhost:8001/docs) |
| Нода 2 | [localhost:8002/docs](http://localhost:8002/docs) |
| Uploader | [localhost:8000/docs](http://localhost:8000/docs) |

Uploader по запросу `POST /upload` рисует градиент в формате PPM, отправляет его на первую ноду и возвращает CID изображения.

```bash
curl -fsS -X POST http://localhost:8000/upload
```

Свой файл можно передать в multipart-поле `file`.

```bash
curl -fsS -X PUT -F 'file=@README.md' http://localhost:8001/files
```

Подставьте CID из ответа, чтобы скачать файл со второй ноды.

```bash
CID='<CID из ответа>'
curl -fsS "http://localhost:8002/files/$CID" -o /tmp/downloaded.md
```

`GET /manifests/{cid}` возвращает список чанков в JSON, а `GET /blocks/{cid}` возвращает байты одного чанка.

## Репликация

При загрузке нода сохраняет данные и отправляет копию соседям. Если соседи настроены, для успешного ответа нужна подтверждённая запись хотя бы на одном соседе. При `503` файл уже в локальной базе. Повторная загрузка тех же байтов вернёт тот же CID и снова попробует разослать копии.

При чтении нода запрашивает недостающие манифесты и блоки у соседей, сверяет их SHA-256 и сохраняет в свою базу. Запрос с `?local=true` на `/manifests/{cid}` или `/blocks/{cid}` проверяет только локальное хранилище.

`IPFS_PEER` задаёт адрес соседа. Остальные ноды находятся по общему DNS-имени `ipfs-nodes` в сети Compose. Третья нода подключается без перезапуска первых двух. [Сеть Docker Compose](https://docs.docker.com/compose/how-tos/networking/)

```bash
docker compose --profile replica up --wait ipfs-node-3
```

Swagger третьей ноды доступен по адресу [localhost:8003/docs](http://localhost:8003/docs). Новые загрузки копируются и на неё. Ранее загруженный файл она получит при первом запросе по его CID.

Остановить проект можно командой `docker compose --profile replica down`. Данные останутся в томах.

## Тесты

### Юнит-тесты

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pytest
python -m pytest -q
```

### Интеграционный тест репликации

```bash
bash tests/replication.sh
```

Скрипт запускает две ноды в отдельном проекте Compose, загружает файл из нескольких чанков и останавливает первую ноду через `docker stop`. Затем он скачивает файл со второй ноды и сравнивает его с оригиналом побайтово. По завершении скрипт удаляет тестовые контейнеры и тома.
