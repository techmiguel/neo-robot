# Actualización por WiFi (OTA)

NEO se puede actualizar por la red, sin abrir la caja. Esta guía explica cómo funciona, cómo dejarlo listo una vez por USB y cómo subir cada versión nueva.

## Concepto

**Dos ranuras de aplicación.** La flash de 8 MB está dividida en particiones (`default_8MB.csv`): `nvs` (WiFi guardado), `otadata`, **`app0` y `app1`** (3,25 MB cada una), `spiffs` y `coredump`. El firmware que corre ocupa una ranura de app; el nuevo se escribe en la otra mientras NEO sigue funcionando. Solo cuando la escritura termina y se verifica, `otadata` apunta a la ranura nueva y NEO reinicia desde ella. Es como instalar una actualización en otra carpeta y cambiar el acceso directo al final: si la subida se corta a medias, el acceso directo sigue apuntando a la versión de siempre.

Por eso la app está limitada a 3,25 MB aunque la flash sea de 8 MB. Hoy el firmware ocupa 2,45 MB (73 %).

**Rollback: la red de seguridad.** El bootloader de este core se compila con `CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE`. NEO lo aprovecha así:

1. El firmware recién subido arranca en estado *pendiente de verificar*.
2. Si llega a conectarse al WiFi (es decir, se podría volver a actualizar por red), se confirma (`Ota::marcarValida()`, en el log `[OTA] firmware nuevo confirmado`).
3. Si se reinicia **antes** de confirmarse (se cuelga, entra en un bucle de reinicios, no levanta el WiFi y alguien lo apaga), el bootloader vuelve solo a la versión anterior.

Lo que el rollback **no** cubre: un firmware que conecta al WiFi pero tiene OTA rota (por ejemplo, compilado sin `NEO_OTA_PASS`). Para eso queda el USB: **deja el puerto USB accesible en la caja.**

**Cuándo escucha NEO.** La red de NEO es bajo demanda: se apaga tras 10 min de reposo para ahorrar batería. OTA solo escucha mientras hay WiFi, o sea:

- los 10 minutos siguientes a encenderlo, y
- los 10 minutos siguientes a cada «Hola NEO» (o a la pulsación de BOOT).

Durante la subida, la OLED muestra `OTA` y el porcentaje, y NEO no atiende el wake word. Al terminar, reinicia solo.

**Ejemplo mínimo** (lo que hace `src/network/ota.cpp`, sin la red bajo demanda):

```cpp
#include <WiFi.h>
#include <ArduinoOTA.h>

void setup() {
    WiFi.begin("red", "clave");
    while (WiFi.status() != WL_CONNECTED) delay(200);
    ArduinoOTA.setHostname("neo");          // el PC lo encuentra como neo.local (mDNS)
    ArduinoOTA.setPassword("una-clave");    // sin clave, cualquiera en la red podría reflashearlo
    ArduinoOTA.begin();                     // escucha en el puerto UDP 3232
}

void loop() {
    ArduinoOTA.handle();                    // si llega un pedido, recibe y escribe la otra ranura
}
```

## Preparación (una sola vez, por USB)

1. Elegir una clave para OTA y ponerla en `firmware/src/config_local.h` (no se versiona):
   ```cpp
   #define NEO_OTA_PASS "tu-clave"
   ```
2. Flashear por USB como siempre:
   ```powershell
   pio run -e esp32dev -t upload
   ```
3. En el monitor, al conectar el WiFi debe aparecer `[OTA] escuchando en neo.local:3232`. Si sale `[OTA] desactivada`, falta la clave del paso 1.
4. Guardar la misma clave en el PC como variable de entorno (PowerShell, una vez; abre una terminal nueva después):
   ```powershell
   setx NEO_OTA_PASS "tu-clave"
   ```

## Subir una versión nueva

1. Despertar a NEO («Hola NEO») o encenderlo: tienes 10 minutos.
2. Desde `firmware/`:
   ```powershell
   pio run -e esp32dev_ota -t upload
   ```
   Si el PC no resuelve `neo.local` (Windows sin Bonjour, o algunos routers), usa la IP que muestra el monitor o tu router:
   ```powershell
   pio run -e esp32dev_ota -t upload --upload-port 192.168.1.50
   ```
3. NEO muestra `OTA nn %`, reinicia y, al conectar, confirma el firmware nuevo.

El env `esp32dev_ota` compila el mismo firmware que `esp32dev`. Como sus rutas de TFLite apuntan a `.pio/libdeps/esp32dev`, compila `esp32dev` al menos una vez antes (ya lo está si has flasheado por USB).

## Problemas comunes

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| `No response from device` | NEO tiene la red apagada (más de 10 min en reposo) | Decir «Hola NEO» y repetir |
| `Authentication Failed` | La clave del PC no es la de `config_local.h` | Revisar `NEO_OTA_PASS` en los dos lados; `setx` solo afecta a terminales nuevas |
| `Host neo.local not found` | El PC no resuelve mDNS | Usar `--upload-port <IP>` |
| La subida se corta a mitad | WiFi débil o NEO se quedó sin batería | Repetir: la versión anterior sigue intacta |
| Tras actualizar, NEO vuelve a la versión anterior | El firmware nuevo se reinició antes de conectar al WiFi | Revisar el firmware nuevo por USB (monitor serie) |
| El firewall de Windows pregunta por Python | espota recibe la respuesta de NEO por la red | Permitir en redes privadas |

## Limitaciones

- Sin logs por red: con la caja cerrada no hay monitor serie. Las mediciones (latencia, consumo) se hacen con el cable puesto.
- Solo se actualiza el firmware. Las frases pregrabadas van dentro del firmware (`audio/frases.h`), así que también se actualizan; la partición `spiffs` no se usa.
- Sin actualización desde el navegador ni descarga automática desde el servidor: subir desde PlatformIO cubre el caso de uso (un solo dispositivo, el desarrollador en la misma red).
