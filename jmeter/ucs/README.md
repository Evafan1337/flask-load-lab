# Один UC — один файл

Интенсивность кейса — `requests_per_hour` в `jmeter/load-profile.csv`. Поправочный коэффициент задаётся в Jenkins (`COEFFICIENT`): целевые запросы/с = `requests_per_hour / 3600 × COEFFICIENT`.

```text
ucXX.jmx
  ├─ Smoke            один проход, каждый запрос один раз
  ├─ Стабильность     долгий разгон и одна ступень на 90% профиля
  ├─ Максперф         ступени «разгон + полка», число ступеней задаёт Jenkins
  └─ Test Fragment
       └─ Transaction Controller по смыслу шага
            └─ HTTP-семплы
```

UC01–UC04 бьют в Flask. Интенсивность держит Constant Throughput Timer.

UC05 бьёт в Java-склад (`inventory-service`). Только в нём стоит `lab.jmeter.PacingTimer`: пауза в конце итерации, чтобы выдержать профиль. Класс собирается из `pacing/src` в `jmeter/lib/pacing-timer.jar`.

В каждом UC на уровне плана: View Results Tree, Summary Report, Aggregate Report, Aggregate Graph, Response Time Graph. Grafana: железо, JVM склада, семплы JMeter (`/d/lab-hardware`, `/d/lab-java`, `/d/lab-jmeter`).
