# Интернет-магазин канцтоваров

Учебный проект на Flask. Можно найти товар, открыть его карточку, собрать корзину и оформить демо-заказ. JMeter проверяет те же HTTP-маршруты, Prometheus собирает метрики, Grafana показывает RPS, задержки и ошибки.

## Быстрый запуск в Docker

Нужен Docker с Compose. Склонируйте открытый репозиторий или скачайте ZIP через **Code → Download ZIP**.

```sh
git clone https://github.com/Evafan1337/flask-load-lab.git
cd flask-load-lab
docker compose up --build -d --wait
docker compose run --rm --build jmeter smoke
```

При первой сборке Docker скачает образы, соберёт Flask и Java-склад. Smoke проходит четыре UC-файла (`jmeter/ucs/`) с несколькими семплами в каждом. Склад: [inventory-service](inventory-service/README.md), план `jmeter/inventory.jmx`.

| Что открыть | Адрес |
| --- | --- |
| Магазин и корзина | [127.0.0.1:5000](http://127.0.0.1:5000/) |
| Документация магазина | [Справка и API](http://127.0.0.1:5000/docs) |
| Склад (Spring) | [127.0.0.1:8088/actuator/health](http://127.0.0.1:8088/actuator/health) |
| JMX склада | `localhost:9010` MBean `lab.inventory:type=Warehouse,name=stats` |
| Метрики магазина | [Grafana](http://127.0.0.1:3000/d/flask-load-lab) |
| Сбор метрик | [Цели Prometheus](http://127.0.0.1:9090/targets) |

В Prometheus проверьте статус **UP** у цели `flask`. В Grafana выберите последние 15 минут. Для графиков скорости нужно несколько сборов метрик.

## Запуск в Windows без Docker

Из корня проекта выполните команды PowerShell.

```powershell
.\scripts\Setup-Windows.ps1
.\scripts\Start-Lab.ps1 -OpenBrowser
.\scripts\Status-Lab.ps1
```

Установщик рассчитан на Windows x64. Он скачивает и сверяет контрольные суммы инструментов, затем сохраняет их в каталоге проекта. Магазин, Grafana и Prometheus доступны по тем же адресам. Перед переключением между способами запуска остановите текущий стенд, чтобы освободить порты.

Для JMeter нужны Java 17 или новее, Python 3 и Apache JMeter 5.6.3. Укажите путь к `jmeter.bat`, если он отсутствует в `PATH`.

```powershell
.\scripts\Start-JMeter.ps1 -JMeter "C:\tools\apache-jmeter-5.6.3\bin\jmeter.bat"
.\scripts\Run-JMeter.ps1 -JMeter "C:\tools\apache-jmeter-5.6.3\bin\jmeter.bat" -DurationSeconds 60 -LoadMultiplier 2
```

Первая команда открывает JMeter GUI, вторая запускает все кейсы из CSV параллельно. На Linux используйте `./scripts/run-jmeter.sh` для GUI и `./scripts/run-profile.sh` для нагрузки. [Настройка и параметры запуска](docs/lesson.md#локальный-jmeter).

## Нагрузка в JMeter

В [практикуме](docs/lesson.md) есть три профиля JMeter. Smoke выполняет каждый запрос один раз. Стабильность держит заданный RPS, максперф повышает его по ступеням. В отдельном упражнении сравните каталог с задержкой и без неё и посмотрите, как HTTP 503 при оформлении заказа влияют на метрики.

В практикуме используются следующие маршруты.

| Запрос | Назначение |
| --- | --- |
| `GET /api/categories` | Категории товаров |
| `GET /api/products` | Каталог. Параметры `q`, `category` и `sort` задают поиск, фильтр и порядок `default`, `low` или `high`. |
| `GET /api/products/notebook` | Карточка тетради |
| `POST /api/cart` | Расчёт корзины по текущим ценам |
| `POST /api/orders` | Создание демо-заказа, HTTP 201 |

Демо-заказ возвращает номер и итоговую стоимость. Интерфейс сохраняет их в браузере. Учебный сценарий заканчивается показом подтверждения.

## Остановка

Для контейнерного запуска подойдёт команда Compose.

```sh
docker compose down
```

В нативном режиме выполните скрипт остановки.

```powershell
.\scripts\Stop-Lab.ps1
```

Если при запуске занят порт, проверьте `5000`, `9090` и `3000`. Если JMeter в Docker на Linux не может записать отчёт, задайте в `.env` свои `LOCAL_UID` и `LOCAL_GID` из команд `id -u` и `id -g`. Формат переменных приведён в `.env.example`. Сгенерированные отчёты и локальные настройки хранятся в рабочей копии. [Проверки GitHub Actions](https://github.com/Evafan1337/flask-load-lab/actions)

## Монитор и Jenkins

Простой монитор JMeter и локальный Jenkins с запуском профиля по кнопке: [инструкция](docs/lesson.md#локальный-монитор-и-jenkins).
