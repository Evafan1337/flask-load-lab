# Inventory service (Spring)

Лёгкий склад канцтоваров. Flask ходит в него за `GET /api/stock/<id>`.

| Что | Где |
|---|---|
| HTTP API | http://127.0.0.1:8088/api/skus/notebook |
| Резерв | `POST /api/skus/notebook/reserve` `{"quantity":1}` |
| Health | http://127.0.0.1:8088/actuator/health |
| Prometheus | http://127.0.0.1:8088/actuator/prometheus |
| JMX MBean | `lab.inventory:type=Warehouse,name=stats` на порту **9010** |

JMeter: `../jmeter/inventory.jmx` (`-JHOST=127.0.0.1 -JINVENTORY_PORT=8088`).

В VisualVM / JConsole: `localhost:9010`, без SSL и пароля (только учебный контур).
