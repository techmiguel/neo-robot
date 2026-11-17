#pragma once
/*
 * dispatcher.h — Router de comandos reconocidos (Fase 4)
 * Recibe un ID de comando y ejecuta la acción correspondiente:
 * comandos directos al servidor via JSON, locales, o inicio de grabación para híbridos.
 */

#include <Arduino.h>
#include <functional>
#include "../display/oled.h"

enum class Comando {
    DESCONOCIDO,
    HOLA_NEO,
    CLIMA,
    NOTICIAS,
    ELTOQUE,
    CRIPTO,
    TEMPORIZADOR,
    BUSCAR,
    TRADUCIR,
    RECORDATORIO,
    CALCULAR,
    TRIVIA,
    DADO,
    // Comandos locales del modelo de comandos (tras el wake word). Añadir al
    // final: los ordinales están en tools/gen_vocabulario.py (COMANDO_ORDINALES).
    RELE_ENCENDER,
    RELE_APAGAR,
};

class Dispatcher {
public:
    // oled          — para mostrar estado durante el comando
    // cbEnviarTexto — encola un JSON en la cola FreeRTOS hacia tareaWs
    // cbGrabar      — inicia grabarYEnviar() para comandos híbridos
    // cbRele        — conmuta el relé SmartRele (true = encender); opcional
    Dispatcher(Oled* oled,
               std::function<void(const char*)> cbEnviarTexto,
               std::function<void()> cbGrabar,
               std::function<void(bool)> cbRele = nullptr);

    // Ejecuta la acción correspondiente al comando reconocido.
    // confianza_wake: probabilidad 0..1 del modelo (solo HOLA_NEO); si es < 0, no se muestra.
    void despachar(Comando cmd, float confianza_wake = -1.0f);

private:
    Oled*                            _oled;
    std::function<void(const char*)> _cbEnviarTexto;
    std::function<void()>            _cbGrabar;
    std::function<void(bool)>        _cbRele;

    // Helper para comandos híbridos: muestra label en OLED y arranca grabación.
    void _grabar(const char* label);
};
