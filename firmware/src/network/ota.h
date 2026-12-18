#pragma once
/*
 * ota.h — Actualización del firmware por WiFi (ArduinoOTA) con rollback.
 *
 * La flash tiene dos ranuras de app (app0/app1 en default_8MB.csv). El firmware
 * nuevo se escribe en la ranura libre; al terminar, el bootloader arranca desde
 * ella. Si el firmware nuevo se reinicia antes de llamar a marcarValida(), el
 * bootloader vuelve solo a la ranura anterior (rollback).
 *
 * Solo escucha mientras hay WiFi: la red de NEO es bajo demanda (ver main.cpp).
 * Subir: pio run -e esp32dev_ota -t upload  (contraseña en NEO_OTA_PASS).
 */

#include <Arduino.h>

class Ota {
public:
    // Sin contraseña no se activa: OTA sin clave dejaría reflashear NEO a cualquiera en la red.
    void begin(const char* hostname, const char* password);  // llamar con el WiFi conectado
    void end();                                                // llamar antes de apagar el WiFi
    void tick();     // atiende pedidos; bloquea durante toda la subida

    bool    enCurso()  const { return _enCurso; }
    uint8_t progreso() const { return _progreso; }   // 0–100

    // Confirma que el firmware que corre funciona (cancela el rollback pendiente).
    static void marcarValida();

private:
    bool             _activo   = false;
    bool             _config   = false;   // callbacks y clave puestos (solo una vez)
    bool             _avisado  = false;   // aviso de "sin contraseña" ya impreso
    volatile bool    _enCurso  = false;
    volatile uint8_t _progreso = 0;
};
