# Практикум JMeter для интернет-магазина

Проверьте путь покупателя и сопоставьте клиентские замеры JMeter с серверными метриками каталога и оформления заказа.

## Docker перед практикумом

Docker CLI отправляет команды движку Docker Desktop. `build` собирает образ, `run` запускает контейнер из образа, а Compose описывает несколько связанных сервисов и их настройки.

В [Dockerfile](../Dockerfile) покажите, как собирается образ Flask. Обратите внимание на базовый образ, установку зависимостей, копирование приложения, запуск от пользователя `lab` и `HEALTHCHECK` для `/health`. В [Dockerfile.jmeter](../Dockerfile.jmeter) проследите сборку образа JMeter, проверку контрольной суммы дистрибутива и переход из `ENTRYPOINT` в [скрипт запуска](../scripts/run-jmeter.sh). [.dockerignore](../.dockerignore) исключает из контекста сборки локальное окружение, отчёты и историю Git.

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

## 1. Smoke

[Запустите стенд](../README.md#быстрый-запуск-в-docker) и выполните команду запуска smoke.

```sh
docker compose run --rm --build jmeter smoke
```

Группа Smoke в [profiles.jmx](../jmeter/profiles.jmx) проверяет состояние сервера, категории, каталог, карточку тетради, расчёт корзины и демо-заказ. Каждый запрос выполняется ровно один раз в порядке строк файла кейсов. Первые пять ответов должны вернуть HTTP 200, заказ — HTTP 201. Для корзины из двух тетрадей по 79 ₽ ожидается сумма 158 ₽. Откройте HTML-отчёт по пути из терминала.

## 2. Стабильность и максперф

```sh
docker compose run --rm jmeter stability -JSTABILITY_DURATION_SECONDS=180
docker compose run --rm jmeter maxperf -JMAXPERF_STEP_SECONDS=30 -JMAXPERF_STEPS=4
```

[cases.csv](../jmeter/cases.csv) задаёт имена HTTP-кейсов и их целевую интенсивность в запросах в секунду. Стабильность удерживает суммарную интенсивность из CSV в течение заданного времени. Для каждого запроса JMeter выбирает кейс с вероятностью, пропорциональной его интенсивности. Фактический RPS отдельных кейсов может отклоняться от цели, особенно на коротком прогоне.

Максперф начинает с тех же интенсивностей и на каждой ступени добавляет к ним исходные значения, умноженные на `MAXPERF_STEP_MULTIPLIER`. В поставляемой конфигурации это 16, 32, 48 и 64 RPS по 30 секунд. Сравните фактический RPS, p95 и ошибки по ступеням. Для коротких ступеней в HTML-отчёте можно задать меньший интервал графиков через `-Jjmeter.reportgenerator.overall_granularity=1000` (в миллисекундах).

### Внешняя конфигурация и запуск из Jenkins

[profiles.properties](../jmeter/profiles.properties) задаёт цель, таймауты, данные запроса, число потоков, разгон и длительность профилей. Из корня репозитория запустите JMeter с `-q` и при необходимости переопределите свойства через `-J`. На Windows используйте `jmeter.bat`.

```sh
jmeter -n -t jmeter/profiles.jmx -q jmeter/profiles.properties -JPROFILE=stability -JSTABILITY_THREADS=8 -l reports/ci-stability.jtl -j reports/ci-stability.log -e -o reports/ci-stability-html
```

Свойство `PROFILE` принимает `smoke`, `stability` или `maxperf` и запускает одну группу. Путь `CASES_FILE` указывается относительно каталога JMX или как абсолютный путь. В CSV должны присутствовать все шесть имён кейсов по одному разу. Используйте положительные значения интенсивности и точку для дробных чисел.

Чтобы тот же запуск работал в Jenkins через Compose, передайте профиль первым аргументом, а параметры сборки через `-JNAME=value`. Штатный запуск в Compose использует хост `flask`. Для своего файла свойств положите его в каталог `jmeter/`, укажите в нём `HOST` и передайте `-e JMETER_PROPERTIES=/plans/ci.properties` в `docker compose run`.

Архивируйте в Jenkins каталог `reports/jmeter-<профиль>-*/` с JTL, журналом и HTML. Docker-команда возвращает ненулевой код при ошибке конфигурации, отсутствии результатов или падении smoke. Ошибки HTTP и проверок в нагрузочных группах сохраняются в JTL для анализа и порогов сборки.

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

Установите Java 17 и Apache JMeter 5.6.3. Для проверки в графическом интерфейсе запустите Flask и откройте план командой из корня репозитория. В Windows используйте `jmeter.bat`.

```sh
jmeter -q jmeter/profiles.properties -t jmeter/profiles.jmx -JPROFILE=smoke
```

В JMeter нажмите **Ctrl+R**, затем откройте **Smoke → View Results Tree**. Должны появиться шесть успешных запросов. Перед повторным прогоном очистите результаты через **Ctrl+E**. По умолчанию запросы идут на `127.0.0.1:5000`.

Для замеров используйте запуск без GUI. Команда для Linux или macOS выполняется из корня репозитория.

```sh
jmeter -n -t jmeter/load.jmx -JUSERS=10 -JDURATION=30 "-JPATH=/api/products?delay_ms=250" -l reports/local-catalog-slow.jtl -j reports/local-catalog-slow.log -e -o reports/local-catalog-slow-html
```

При каждом запуске указывайте новое имя JTL и новый каталог HTML.
