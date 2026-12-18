/*
 * ota.cpp — ArduinoOTA envuelto para la red bajo demanda de NEO, con rollback.
 */

#include "ota.h"
#include <ArduinoOTA.h>
#include <WiFi.h>
#include <esp_heap_caps.h>
#include <esp_ota_ops.h>

// El core llama a esta función al arrancar. Con true, la app recién subida por OTA queda
// "pendiente de verificar" hasta marcarValida(); si antes hay un reinicio, el bootloader
// (compilado con CONFIG_BOOTLOADER_APP_ROLLBACK_ENABLE) vuelve al firmware anterior.
extern "C" bool verifyRollbackLater() { return true; }

void Ota::begin(const char* hostname, const char* password) {
    if (_activo) return;
    if (!password || !password[0]) {
        if (!_avisado) Serial.println("[OTA] desactivada: define NEO_OTA_PASS en src/config_local.h");
        _avisado = true;
        return;
    }
    if (!_config) {
        // Los setters de ArduinoOTA solo valen antes del primer begin().
        ArduinoOTA.setHostname(hostname);
        ArduinoOTA.setPassword(password);
        // Sin mDNS: su tarea y sus búferes viven en la DRAM interna, que NEO tiene al límite
        // (con mDNS quedaban ~9 KB y el WebSocket dejaba de enviar). Se sube por IP.
        ArduinoOTA.setMdnsEnabled(false);
        ArduinoOTA.onStart([this]() {
            _progreso = 0;
            _enCurso  = true;
            Serial.println("[OTA] inicio");
        });
        ArduinoOTA.onProgress([this](unsigned int hecho, unsigned int total) {
            _progreso = total ? (uint8_t)(hecho * 100ULL / total) : 0;
        });
        ArduinoOTA.onEnd([]() { Serial.println("[OTA] fin — reiniciando"); });
        // Un error a mitad de subida deja tareas a medio parar: reiniciar es lo más limpio.
        // La ranura activa no se tocó, así que arranca el firmware de siempre.
        ArduinoOTA.onError([](ota_error_t e) {
            Serial.printf("[OTA] error %u — reiniciando\n", (unsigned)e);
            Serial.flush();
            ESP.restart();
        });
        _config = true;
    }
    ArduinoOTA.begin();
    _activo = true;
    Serial.printf("[OTA] escuchando en %s:3232  heap DRAM: %u\n", WiFi.localIP().toString().c_str(),
                  heap_caps_get_free_size(MALLOC_CAP_INTERNAL));
}

void Ota::end() {
    if (!_activo) return;
    ArduinoOTA.end();
    _activo = false;
}

void Ota::tick() {
    if (_activo) ArduinoOTA.handle();
}

void Ota::marcarValida() {
    esp_ota_img_states_t estado;
    const esp_partition_t* app = esp_ota_get_running_partition();
    if (esp_ota_get_state_partition(app, &estado) == ESP_OK && estado == ESP_OTA_IMG_PENDING_VERIFY) {
        esp_ota_mark_app_valid_cancel_rollback();
        Serial.printf("[OTA] firmware nuevo confirmado en %s\n", app->label);
    }
}
