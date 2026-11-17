/*
 * inference.cpp — Clasificador de voz con TFLite Micro (wake word y comandos)
 *
 * Ops del modelo (CONV_2D, MAX_POOL_2D, MEAN, FULLY_CONNECTED, SOFTMAX):
 *   Input  [1, 148, 40, 1] int8  — MFCC cuantizado
 *   Output [1, N]          int8  — scores por clase (ver ModeloVoz)
 *
 * La cuantización (scale / zero_point) se lee de los propios tensores del
 * modelo en tiempo de ejecución, NO se hardcodea: así al reentrenar con un
 * vocabulario distinto no hay que tocar este archivo.
 */

#include "inference.h"
#include "audio/mfcc.h"
#include "models/modelo_wake_word.h"  // g_modelo_wake_word, g_modelo_wake_word_len

#include <Arduino.h>
#include <esp_heap_caps.h>

// TFLite Micro
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/schema/schema_generated.h"

// ── Tamano de la arena TFLite ─────────────────────────────────────────────────
// Conv2D (1,148,40,16) domina: ~94 KB de activaciones.
// 150 KB deja margen para buffers internos del operador.
static const size_t kArenaSize = 150 * 1024;

// Piso de c0 relativo al frame más fuerte. Debe coincidir con C0_PISO de
// tools/train_model.py (normalizar_c0): el modelo se entrena así.
static const float kC0Piso = -40.0f;

// ── Tipos internos ────────────────────────────────────────────────────────────
using OpResolver = tflite::MicroMutableOpResolver<5>;

const ModeloVoz MODELO_WAKE = {
    "wake", g_modelo_wake_word, VOCAB_N_CLASES, VOCAB_CLASES,
    VOCAB_ES_COMANDO, VOCAB_UMBRALES, VOCAB_COMANDO, false,
};

Inference::Inference() : _m(MODELO_WAKE) {}
Inference::Inference(const ModeloVoz& modelo) : _m(modelo) {}

// Reserva primero en la memoria preferida y, si no hay, en la otra.
static void* reservar(size_t bytes, bool psram) {
    const uint32_t interna = MALLOC_CAP_INTERNAL | MALLOC_CAP_8BIT;
    const uint32_t externa = MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT;
    void* p = heap_caps_malloc(bytes, psram ? externa : interna);
    return p ? p : heap_caps_malloc(bytes, psram ? interna : externa);
}


// ── begin() ──────────────────────────────────────────────────────────────────

bool Inference::begin() {
    if (_iniciado) return true;

    if (_m.n_clases > MAX_CLASES) {
        Serial.printf("[INF] Error (%s): %d clases, máximo %d\n", _m.nombre, _m.n_clases, MAX_CLASES);
        return false;
    }

    // Buffer MFCC (148 frames * 40 coefs * 4 bytes = 23.7 KB).
    // Wake word: en SRAM INTERNA, no PSRAM. mfcc_extract() escribe/lee por
    // acceso aleatorio cada frame; sobre PSRAM con el stack WiFi activo la
    // contención de bus multiplica el tiempo y dispara el task watchdog.
    // El modelo de comandos (arena_psram) corre una vez por consulta: va a PSRAM
    // para no quitarle SRAM al wake word ni a las tareas.
    _mfcc_buf = (float*)reservar(MFCC_NUM_FRAMES * MFCC_NUM_COEFFS * sizeof(float), _m.arena_psram);
    if (!_mfcc_buf) {
        Serial.printf("[INF] Error (%s): sin memoria para buffer MFCC\n", _m.nombre);
        return false;
    }

    // Arena TFLite (SRAM: latencia menor; PSRAM si arena_psram o si no hay SRAM)
    _arena = (uint8_t*)reservar(kArenaSize, _m.arena_psram);
    if (!_arena) {
        Serial.printf("[INF] Error (%s): sin memoria para arena TFLite\n", _m.nombre);
        free(_mfcc_buf); _mfcc_buf = nullptr;
        return false;
    }

    // Validar modelo
    const tflite::Model* model = tflite::GetModel(_m.datos);
    if (model->version() != TFLITE_SCHEMA_VERSION) {
        Serial.printf("[INF] Error: version del schema %d (esperado %d)\n",
                      (int)model->version(), (int)TFLITE_SCHEMA_VERSION);
        return false;
    }

    // Registrar solo los ops que usa el modelo
    auto* resolver = new OpResolver();
    resolver->AddConv2D();
    resolver->AddMaxPool2D();
    resolver->AddMean();          // GlobalAveragePooling2D
    resolver->AddFullyConnected();
    resolver->AddSoftmax();
    _resolver = resolver;

    auto* interp_nuevo = new tflite::MicroInterpreter(
        model, *resolver, _arena, kArenaSize);

    TfLiteStatus status = interp_nuevo->AllocateTensors();
    if (status != kTfLiteOk) {
        Serial.println("[INF] Error: AllocateTensors fallo (arena demasiado pequena?)");
        return false;
    }

    // ── Verificar coherencia modelo ↔ vocabulario ─────────────────────────────
    TfLiteTensor* out = interp_nuevo->output(0);
    if (out == nullptr) {
        Serial.println("[INF] Error: output tensor es null");
        return false;
    }
    if (out->dims == nullptr || out->dims->size < 2) {
        Serial.printf("[INF] Error: output tensor dims invalid (size=%d)\n",
                      out->dims ? out->dims->size : 0);
        return false;
    }
    int n_modelo = out->dims->data[out->dims->size - 1];
    _n_clases_modelo = n_modelo;
    if (n_modelo != _m.n_clases) {
        Serial.printf("[INF] ADVERTENCIA (%s): modelo con %d clases, vocabulario con %d.\n",
                      _m.nombre, n_modelo, _m.n_clases);
        Serial.println("        Reentrena (train_model.py) y regenera el header del modelo.");
    }

    // Cuantización de entrada (leida del tensor, no hardcodeada)
    TfLiteTensor* in = interp_nuevo->input(0);
    if (in == nullptr) {
        Serial.println("[INF] Error: input tensor es null");
        return false;
    }
    Serial.printf("[INF] Entrada  scale=%.7f  zero_point=%d\n",
                  in->params.scale, (int)in->params.zero_point);
    Serial.printf("[INF] Salida   scale=%.7f  zero_point=%d  clases=%d\n",
                  out->params.scale, (int)out->params.zero_point, n_modelo);

    _interpreter = (void*)interp_nuevo;
    _iniciado    = true;

    Serial.printf("[INF] Modelo %s cargado (%s). Arena: %u KB. MFCC buf: %u KB\n",
                  _m.nombre, _m.arena_psram ? "PSRAM" : "SRAM",
                  (unsigned)(kArenaSize / 1024),
                  (unsigned)(MFCC_NUM_FRAMES * MFCC_NUM_COEFFS * 4 / 1024));
    return true;
}


// ── clasificar() ─────────────────────────────────────────────────────────────

Comando Inference::clasificar(const int16_t* muestras, size_t n_muestras) {
    for (int i = 0; i < MAX_CLASES; i++) _scores[i] = 0.0f;
    _clase_top = 0;
    if (!_iniciado) return Comando::DESCONOCIDO;

    // 1. Extraer MFCC (148 frames × 40 coefs)
    int frames = mfcc_extract(muestras, (int)n_muestras,
                               _mfcc_buf, MFCC_NUM_FRAMES);
    if (frames < MFCC_NUM_FRAMES) {
        Serial.printf("[INF] Advertencia: solo %d/%d frames\n", frames, MFCC_NUM_FRAMES);
        // Rellenar frames faltantes con ceros
        memset(_mfcc_buf + frames * MFCC_NUM_COEFFS, 0,
               (MFCC_NUM_FRAMES - frames) * MFCC_NUM_COEFFS * sizeof(float));
    }

    // 1b. Normalización por clip, igual que normalizar_c0() de train_model.py:
    //   - c0 (energía) relativo al frame más fuerte, con piso → no depende del
    //     volumen (distancia al micro).
    //   - CMN: a c1.. se le resta su media en los frames con audio (los que no
    //     quedan en el piso) → quita la coloración fija del canal/posición.
    //   Los frames de relleno (ceros tras la palabra) quedan en [piso, 0, 0…].
    float c0_max = -1e30f;
    for (int f = 0; f < frames; f++) {
        c0_max = fmaxf(c0_max, _mfcc_buf[f * MFCC_NUM_COEFFS]);
    }
    // Local, no static: el wake word (tareaInf) y los comandos (loop) son tareas distintas.
    float media[MFCC_NUM_COEFFS] = {};
    int n_audio = 0;
    for (int f = 0; f < MFCC_NUM_FRAMES; f++) {
        float* v = &_mfcc_buf[f * MFCC_NUM_COEFFS];
        bool relleno = (f >= frames) || (v[0] - c0_max <= kC0Piso);
        v[0] = relleno ? kC0Piso : v[0] - c0_max;
        if (relleno) {
            memset(v + 1, 0, (MFCC_NUM_COEFFS - 1) * sizeof(float));
        } else {
            for (int k = 1; k < MFCC_NUM_COEFFS; k++) media[k] += v[k];
            n_audio++;
        }
    }
    if (n_audio > 0) {
        for (int k = 1; k < MFCC_NUM_COEFFS; k++) media[k] /= (float)n_audio;
        for (int f = 0; f < MFCC_NUM_FRAMES; f++) {
            float* v = &_mfcc_buf[f * MFCC_NUM_COEFFS];
            if (v[0] <= kC0Piso) continue;   // relleno
            for (int k = 1; k < MFCC_NUM_COEFFS; k++) v[k] -= media[k];
        }
    }

    auto* interp = (tflite::MicroInterpreter*)_interpreter;
    TfLiteTensor* input  = interp->input(0);
    TfLiteTensor* output = interp->output(0);

    // 2. Cuantizar MFCC → int8 con los params del tensor de entrada
    const float scale_in = input->params.scale;
    const int   zp_in    = (int)input->params.zero_point;
    int8_t* in_data = input->data.int8;

    for (int i = 0; i < MFCC_NUM_FRAMES * MFCC_NUM_COEFFS; i++) {
        float v = _mfcc_buf[i] / scale_in + (float)zp_in;
        int32_t q = (int32_t)(v + (v >= 0.0f ? 0.5f : -0.5f));  // round
        if (q < -128) q = -128;
        if (q >  127) q =  127;
        in_data[i] = (int8_t)q;
    }

    // 3. Ejecutar inferencia
    TfLiteStatus status = interp->Invoke();
    if (status != kTfLiteOk) {
        Serial.println("[INF] Error: Invoke fallo");
        return Comando::DESCONOCIDO;
    }

    // 4. Descuantizar salida → probabilidad por clase
    const float scale_out = output->params.scale;
    const int   zp_out    = (int)output->params.zero_point;
    const int8_t* out_data = output->data.int8;

    // Limitar al numero real de clases del modelo (defensa si difiere del vocab)
    int n = _n_clases_modelo;
    if (n > _m.n_clases) n = _m.n_clases;
    for (int i = 0; i < n; i++) {
        _scores[i] = ((float)out_data[i] - (float)zp_out) * scale_out;
    }

    // 5. Clase con mayor score
    _clase_top = 0;
    for (int i = 1; i < n; i++) {
        if (_scores[i] > _scores[_clase_top]) _clase_top = i;
    }

    Serial.printf("[INF] %s top=%d (%s) score=%.3f\n",
                  _m.nombre, _clase_top, _m.clases[_clase_top], _scores[_clase_top]);

    // 6. Decidir: solo clases accionables superando su umbral particular
    if (_m.es_comando[_clase_top] && _scores[_clase_top] >= _m.umbrales[_clase_top]) {
        return (Comando)_m.comando[_clase_top];
    }
    return Comando::DESCONOCIDO;
}
