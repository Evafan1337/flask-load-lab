# Практикум JMeter для интернет-магазина

Проверьте путь покупателя и сопоставьте клиентские замеры JMeter с серверными метриками каталога и оформления заказа.

## Docker перед практикумом

Docker CLI отправляет команды движку Docker Desktop. `build` собирает образ, `run` запускает контейнер из образа, а Compose описывает несколько связанных сервисов и их настройки.

В [Dockerfile](../Dockerfile) покажите, как собирается образ Flask. Обратите внимание на базовый образ, установку зависимостей, копирование приложения, запуск от пользователя `lab` и `HEALTHCHECK` для `/health`. В [Dockerfile.jmeter](../Dockerfile.jmeter) проследите сборку образа JMeter, проверку контрольной суммы дистрибутива и переход из `ENTRYPOINT` в [скрипт запуска](../scripts/jmeter-container.sh). [.dockerignore](../.dockerignore) исключает из контекста сборки локальное окружение, отчёты и историю Git.

В [compose.yml](../compose.yml) найдите сборку обоих образов, проброс порта Flask, ожидание `service_healthy` перед запуском JMeter и два подключения каталогов. JMeter читает планы из `/plans` и сохраняет отчёты в `/reports`. Файл, записанный в `/reports` внутри контейнера, появляется в `reports/` на компьютере. Prometheus и Grafana запускаются из готовых образов и сохраняют данные в именованных томах Compose.

### Собрать, запустить и проверить

Запустите Docker Desktop в режиме Linux containers и выполните команды из корня репозитория. Если Flask уже запущен напрямую в Windows, остановите его перед контейнерным запуском, чтобы освободить порт 5000.

```sh
docker version
docker compose version
docker compose --profile jmeter config --services
docker compose --profile jmeter config flask jmeter
docker compose build flask jmeter
docker compose up -d --wait
docker compose up -d jmeter
docker compose wait jmeter
docker compose ps -a
docker compose logs --tail 40 flask jmeter
```

Откройте [магазин](http://127.0.0.1:5000/) и [проверку Flask](http://127.0.0.1:5000/health). В Docker Desktop раскройте **Containers → flask-load-lab**. Flask остаётся запущен. JMeter выполняет один прогон Smoke и завершает работу с кодом 0. Его контейнер остаётся в списке, чтобы можно было открыть **Logs** и **Inspect**. Путь к HTML-отчёту указан в логе JMeter. Для повторного прогона используйте `docker compose start jmeter`, затем `docker compose wait jmeter`. [Документация по вкладке Containers](https://docs.docker.com/desktop/use-desktop/container/)

### Посмотреть, что создал Compose

```sh
docker compose images
docker image history flask-load-lab-flask
docker image history flask-load-lab-jmeter
docker compose top flask
docker compose port flask 5000
docker inspect flask-load-lab-flask-1 --format '{{json .State.Health}}'
docker inspect flask-load-lab-jmeter-1 --format '{{json .Mounts}}'
docker network inspect flask-load-lab_default --format '{{json .Containers}}'
```

В Docker Desktop откройте **Images** и найдите оба собранных образа. У контейнера Flask посмотрите процесс и порт через **Inspect**. Затем откройте оболочку на базе образа JMeter и проверьте сетевой маршрут и подключённые файлы.

```sh
docker compose run --rm --no-deps --entrypoint sh jmeter
```

Внутри контейнера выполните следующие команды.

```sh
curl -fsS http://flask:5000/health
ls -l /plans /reports
jmeter --version
exit
```

Для браузера на компьютере адрес Flask — `127.0.0.1:5000`. Внутри общей сети Compose JMeter обращается к имени сервиса `flask` и к порту контейнера `5000`. Сравните адреса в выводе `docker compose port` и в команде `curl`.

### Повторить инспектирование из WSL

В Docker Desktop включите **Settings → Resources → WSL Integration → Ubuntu** и примените настройки. Откройте Ubuntu командой `wsl -d Ubuntu` из PowerShell, затем перейдите в каталог репозитория через `/mnt/c/...`. [Интеграция Docker Desktop с WSL 2](https://docs.docker.com/desktop/features/wsl/)

```sh
docker version
docker compose ps -a
docker inspect flask-load-lab-jmeter-1 --format '{{.State.ExitCode}}'
docker compose logs --tail 30 jmeter
```

Сравните результаты с PowerShell и Docker Desktop. При включённой интеграции все три интерфейса обращаются к одному Docker Engine. После занятия команда `docker compose --profile jmeter down` остановит стенд и удалит его контейнеры и сеть. Отчёты останутся в каталоге `reports/`.

## Нумерация кейсов

| Кейс | Запрос |
| --- | --- |
| UC01 | `GET /health` — состояние сервера |
| UC02 | `GET /api/categories` — категории |
| UC03 | `GET /api/products` — каталог |
| UC04 | `GET /api/products?q=…` — поиск |
| UC05 | `GET /api/products?category=…` — фильтр по категории |
| UC06 | `GET /api/products/notebook` — карточка товара |
| UC07 | `POST /api/cart` — расчёт корзины |
| UC08 | `POST /api/orders` — создание заказа |

Номера используются в обоих CSV, контроллерах JMX, именах запросов в JTL, папках результатов и мониторе. Ранее сохранённые отчёты остаются с прежними именами.

## 1. Smoke

[Запустите стенд](../README.md#быстрый-запуск-в-docker) и выполните команду запуска smoke.

```sh
docker compose run --rm --build jmeter smoke
```

Группа Smoke в [profiles.jmx](../jmeter/profiles.jmx) проверяет состояние сервера, категории, каталог, поиск, фильтрацию по категории, карточку тетради, расчёт корзины и демо-заказ. Каждый запрос выполняется ровно один раз в порядке строк файла кейсов. Первые семь ответов должны вернуть HTTP 200, заказ — HTTP 201. Для корзины из двух тетрадей по 79 ₽ ожидается сумма 158 ₽. Откройте HTML-отчёт по пути из терминала.

## 2. Стабильность и максперф

```sh
docker compose run --rm jmeter stability -JSTABILITY_DURATION_SECONDS=180
docker compose run --rm jmeter maxperf -JMAXPERF_STEP_SECONDS=30 -JMAXPERF_STEPS=4
```

[cases.csv](../jmeter/cases.csv) задаёт имена HTTP-кейсов и их целевую интенсивность в операциях в час. Стабильность удерживает суммарную интенсивность из CSV в течение заданного времени. Для каждого запроса JMeter выбирает кейс с вероятностью, пропорциональной его интенсивности. Фактический RPS отдельных кейсов может отклоняться от цели, особенно на коротком прогоне.

Максперф начинает с тех же интенсивностей и на каждой ступени добавляет к ним исходные значения, умноженные на `MAXPERF_STEP_MULTIPLIER`. В поставляемой конфигурации это 20, 40, 60 и 80 RPS по 30 секунд. Сравните фактический RPS, p95 и ошибки по ступеням. Для коротких ступеней в HTML-отчёте можно задать меньший интервал графиков через `-Jjmeter.reportgenerator.overall_granularity=1000` (в миллисекундах).

### Внешняя конфигурация и запуск из Jenkins

[profiles.properties](../jmeter/profiles.properties) задаёт цель, таймауты, данные запроса, число потоков, разгон и длительность профилей. Из корня репозитория запустите JMeter с `-q` и при необходимости переопределите свойства через `-J`. На Windows используйте `jmeter.bat`.

```sh
jmeter -n -t jmeter/profiles.jmx -q jmeter/profiles.properties -JPROFILE=stability -JSTABILITY_THREADS=8 -l reports/ci-stability.jtl -j reports/ci-stability.log -e -o reports/ci-stability-html
```

Свойство `PROFILE` принимает `smoke`, `stability` или `maxperf` и запускает одну группу. Путь `CASES_FILE` указывается относительно каталога JMX или как абсолютный путь. В CSV должны присутствовать все восемь имён кейсов по одному разу. Используйте положительные значения интенсивности и точку для дробных чисел.

Чтобы тот же запуск работал в Jenkins через Compose, передайте профиль первым аргументом, а параметры сборки через `-JNAME=value`. Штатный запуск в Compose использует хост `flask`. Для своего файла свойств положите его в каталог `jmeter/`, укажите в нём `HOST` и передайте `-e JMETER_PROPERTIES=/plans/ci.properties` в `docker compose run`.

Архивируйте в Jenkins каталог `reports/jmeter-<профиль>-*/` с JTL, журналом и HTML. Docker-команда возвращает ненулевой код при ошибке конфигурации, отсутствии результатов или падении smoke. Ошибки HTTP и проверок в нагрузочных группах сохраняются в JTL для анализа и порогов сборки.

### Параллельный запуск из CSV

[load-profile.csv](../jmeter/load-profile.csv) задаёт отдельную задачу в каждой строке: имя кейса, интенсивность в операциях в час, длительность в секундах и путь к JMX относительно корня репозитория. Поле `operations_per_hour` — положительное число операций в час; например, 3600 означает 1 операцию в секунду. Дробные числа записывайте с точкой. По умолчанию запускаются восемь задач одновременно; суммарная цель — 72 000 операций в час (20 RPS).

```sh
./scripts/run-profile.sh
./scripts/run-profile.sh /path/to/profile.csv
JMETER=/path/to/apache-jmeter-5.6.3/bin/jmeter HOST=127.0.0.1 PORT=5000 THREADS=8 ./scripts/run-profile.sh
```

Для запуска нужны Python 3, Java 17 или новее и JMeter 5.6.3. Скрипт ищет JMeter сначала в переменной `JMETER`, затем в `.runtime/apache-jmeter-5.6.3`, затем в `PATH`. Bash нужен для Linux-обёртки; Windows использует PowerShell. Скрипт проверяет все строки перед стартом, запускает отдельный процесс JMeter на строку, ждёт завершения всех процессов и возвращает ненулевой код при ошибке процесса, отсутствии результатов или неуспешном запросе. Результаты и журналы лежат в отдельных каталогах внутри `reports/profile-*/`. При прерывании скрипт останавливает дочерние процессы.

[case.jmx](../jmeter/case.jmx) получает свойства `CASE`, `INTENSITY`, `TARGET_RPM` и `DURATION_SECONDS` от скрипта. Таймер использует `TARGET_RPM`: скрипт делит операции в час из CSV на 3600 для получения RPS и умножает результат на 60 для получения запросов в минуту. `INTENSITY` передаётся в запросах в секунду после применения коэффициента. Файл `profile.tsv` содержит итоговые операции в час, RPS и RPM. Планы, указанные в CSV, должны самостоятельно использовать эти свойства. Настройки подключения и данных берутся из `profiles.properties`; `HOST`, `PORT` и `THREADS` можно переопределить через переменные окружения. Отдельные процессы независимы, заданный RPS является целью, а не гарантией: он зависит от числа потоков и времени ответа. Длительность ограничена 86400 секундами.

## 3. Упражнение с задержками и HTTP 503

Запускайте [load.jmx](../jmeter/load.jmx) последовательно с одинаковым числом виртуальных покупателей и одинаковой длительностью.

```sh
docker compose run --rm jmeter load -JUSERS=10 -JDURATION=30
docker compose run --rm jmeter load -JUSERS=10 -JDURATION=30 "-JPATH=/api/products?delay_ms=250"
docker compose run --rm jmeter load -JUSERS=10 -JDURATION=30 -JMETHOD=POST "-JPATH=/api/orders?error_rate=0.15"
```

Первый запуск читает каталог. Второй добавляет 250 мс к обработке каталога. Третий повторяет демо-заказ двух тетрадей с заданной вероятностью ответа HTTP 503. Успешный заказ в этом сценарии отвечает HTTP 201. Фактическая доля ответов 503 зависит от выборки.

В режиме Docker задайте `-JUSERS` от 1 до 50 и `-JDURATION` от 1 до 300 секунд. Если нужен короткий контрольный прогон, начните с 2 пользователей и 10 секунд.

| Сценарий | RPS JMeter | p95 JMeter, мс | Ошибки JMeter, % | Что видно в Grafana |
| --- | ---: | ---: | ---: | --- |
| Каталог | | | | |
| Каталог, задержка 250 мс | | | | |
| Заказ, вероятность 503 — 15% | | | | |

В [Grafana магазина](http://127.0.0.1:3000/d/flask-load-lab) выберите период тестов. Для анализа каталога и заказа используйте фильтр маршрутов.

1. Сравните RPS и p95 двух прогонов каталога. Почему при одинаковом числе покупателей RPS может снизиться после добавления задержки?
2. Отдельно посчитайте скорость успешных заказов и скорость всех ответов. Как влияют 503 на обе величины?
3. Сопоставьте p95 JMeter с p95 Flask. JMeter измеряет запрос со стороны клиента, а серверная гистограмма показывает время внутри Flask. Учитывайте выбранное окно и очередь ожидания.

## Локальный JMeter

Установите Java 17 или новее, Python 3 и Apache JMeter 5.6.3. JMeter можно разместить в `.runtime/apache-jmeter-5.6.3`, добавить его `bin` в `PATH` или передать явный путь. Запустите магазин перед тестом.

**Linux** — открыть JMeter и запустить профиль:

```sh
./scripts/run-jmeter.sh
DURATION_SECONDS=60 LOAD_MULTIPLIER=2 THREADS=8 ./scripts/run-profile.sh
JMETER=/path/to/apache-jmeter-5.6.3/bin/jmeter ./scripts/run-profile.sh
```

**Windows PowerShell** — запуск без Docker, Bash и WSL:

```powershell
.\scripts\Start-JMeter.ps1 -JMeter "C:\tools\apache-jmeter-5.6.3\bin\jmeter.bat"
.\scripts\Run-JMeter.ps1 -JMeter "C:\tools\apache-jmeter-5.6.3\bin\jmeter.bat" -DurationSeconds 60 -LoadMultiplier 2 -Threads 8
```

Если JMeter доступен в `.runtime` или `PATH`, параметр `-JMeter` не нужен. `-Profile` указывает другой CSV, `-ServerHost` и `-ServerPort` — адрес сервиса. Если длительность не указана, используется значение каждой строки CSV. Коэффициент по умолчанию — 1. Если PowerShell запрещает запуск локального скрипта, можно выполнить его через `powershell.exe -ExecutionPolicy Bypass -File .\scripts\Run-JMeter.ps1`.

Все варианты используют общий `scripts/run_profile.py`, выполняют каждый кейс отдельным процессом и возвращают ненулевой код при ошибках. CSV читается в UTF-8 (BOM допустим), JTL и журнал JMeter записываются в UTF-8. Результаты находятся в `reports/profile-*/`. На Windows откройте монитор в отдельном окне: `.\.venv\Scripts\python.exe .\monitor\server.py` или `py -3 .\monitor\server.py`; затем откройте http://127.0.0.1:8765/.

В GUI для smoke нажмите **Ctrl+R**, затем откройте **Smoke → View Results Tree**. Должны появиться восемь успешных запросов. Перед повторным прогоном очистите результаты через **Ctrl+E**.

### Временный каталог результатов

По умолчанию каждый прогон создаёт `reports/profile-*/`. Внутри каждого кейса: `results.jtl` — семплы, `jmeter.log` — журнал JMeter, `console.log` — вывод процесса. Эти файлы пополняются во время теста.

Чтобы записать отдельный прогон во временный каталог:

```sh
JMETER_OUTPUT_DIR=/tmp/flask-load-lab-jmeter DURATION_SECONDS=30 ./scripts/run-profile.sh
```

```powershell
.\scripts\Run-JMeter.ps1 -DurationSeconds 30 -OutputDir "$env:TEMP\flask-load-lab-jmeter"
```

Скрипт выводит путь к созданной папке. Штатный монитор читает `reports/` и `/tmp/flask-load-lab-jmeter`; другие каталоги можно открыть отдельным монитором: `python3 monitor/server.py --reports /путь/к/каталогу --port 8766`.

## Локальный монитор и Jenkins

Монитор без внешних зависимостей читает JTL, который пишет листенер `Запись результатов JTL` в `case.jmx`. Во время прогона он показывает число семплов, ошибки, среднее время и число семплов в секунду за последнюю минуту. Обновление — каждые две секунды. Таймер задаёт целевой RPS; фактическая интенсивность зависит от времени ответа и числа потоков.

Из корня проекта запустите магазин и отдельные контейнеры Jenkins и монитора. На Linux сначала создайте временный каталог для логов, если его ещё нет:

```sh
mkdir -p /tmp/flask-load-lab-jmeter
docker compose up -d --wait
docker compose -f compose.jenkins.yml up -d --build
```

На Windows или при другом расположении временного каталога перед запуском Compose задайте `JMETER_LOG_DIR` — абсолютный путь к каталогу, доступному Docker.

Монитор: http://127.0.0.1:8765/ . Jenkins: http://127.0.0.1:8081/ . У Jenkins локальная учётная запись `admin`; её пароль генерируется при первом запуске и хранится в томе Jenkins. Чтобы прочитать пароль:

```sh
docker compose -f compose.jenkins.yml exec jenkins cat /var/jenkins_home/local-admin-password
```

В Jenkins откройте задачу `load-test` и нажмите **Build with Parameters**. `DURATION_SECONDS` задаёт общую длительность каждого кейса, `LOAD_MULTIPLIER` умножает все интенсивности из `jmeter/load-profile.csv`, `THREADS` задаёт число потоков на кейс. Например, множитель `2` превращает профиль с суммарной целью 20 RPS в 40 RPS. Кнопка запускает один процесс JMeter на строку CSV; последующие сборки ждут завершения текущей. Jenkins пишет журналы в `/tmp/flask-load-lab-jmeter/jenkins/<задача>/<номер-сборки>/`: общий `run.log` и отдельный каталог для каждого кейса с JTL и журналами. Те же файлы сохраняются как артефакты сборки. Изменения файлов в рабочем каталоге используются без коммита.

Те же параметры доступны локально:

```sh
DURATION_SECONDS=60 LOAD_MULTIPLIER=2 THREADS=8 ./scripts/run-profile.sh
python3 monitor/server.py
```

Без переопределения используется длительность каждой строки CSV и коэффициент 1. Для пользовательского JMX скрипт передаёт `CASE`, `INTENSITY`, `TARGET_RPM`, `DURATION_SECONDS` и `RESULT_FILE`; стандартный CLI-листенер записывает результаты в JTL. При любом неуспешном семпле сборка завершается с ошибкой. Jenkins и монитор доступны только на этом компьютере. Чтобы остановить их, выполните `docker compose -f compose.jenkins.yml down`; данные Jenkins останутся в томе.
