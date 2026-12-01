# Prueba de acceso saliente a OpenF1 desde Databricks (S1-CA-06)

| Dato | Valor |
|---|---|
| Fecha | 01/12/2026 |
| Cómputo | Serverless de Databricks Free Edition (notebook) |
| Solicitud | Una sola, `GET https://api.openf1.org/v1/sessions?session_key=9472` |
| Resultado | `OK 200`, 352 bytes, 0,47 s |
| Región del workspace | No registrada |
| Captura | [egress_test_serverless_openf1_2026-12-01.png](egress_test_serverless_openf1_2026-12-01.png), sin modificar: no muestra correo, URL ni identificadores del workspace |

## Celda utilizada

Transcripta de la captura.

```text
import urllib.request, time
url = "https://api.openf1.org/v1/sessions?session_key=9472"
t0 = time.time()
try:
    req = urllib.request.Request(url, headers={"User-Agent": "pitwall-lakehouse-egress-test"})
    with urllib.request.urlopen(req, timeout=15) as r:
        print("OK", r.status, len(r.read()), "bytes", round(time.time() - t0, 2), "s")
except Exception as e:
    print("FALLÓ", type(e).__name__, e)
```

## Alcance

Una solicitud, un workspace, un momento. No prueba estabilidad en el tiempo ni el comportamiento con respuestas grandes. Tampoco prueba que el acceso saliente a otros destinos esté permitido.
