// Firmware ESP32 — Rover ENG4061 — Versao 3 (DRV8833 + servos + encoders + PI)
//
// Acrescenta a 2b:
//   - Leitura dos encoders em "quadratura completa": conta as bordas dos dois
//     fios (amarelo e azul), o que DOBRA a resolucao em relacao a versao 2b.
//   - Controle PI de velocidade em cada roda: compara a velocidade pedida com
//     a medida pelo encoder e corrige o PWM ate as duas baterem.
//
// IMPORTANTE:
//   - DRV8833 (VCC) com no maximo ~9 V. NUNCA 12 V.
//   - Servos com 5 a 6 V de fonte separada, NAO pelo ESP32.
//   - Todos os terras (ESP32, fontes, encoders, servos) comuns.
//
// Dependencias: ArduinoJson e ESP32Servo.

#include <Arduino.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>

// ---------------------------------------------------------------------------
// Pinos (esquerdo e direito vistos com o robo andando para frente)
// ---------------------------------------------------------------------------
// CORRECAO DE LADOS (V3-lados), 10/12/2026. Gravar so depois dos testes fisicos.
// No V3 original, o conjunto "E" era motor 14/32 + encoder 21/22 e o conjunto
// "D" era motor 27/26 + encoder 4/13. Os testes indicaram que esses conjuntos
// estao fisicamente do lado oposto ao nome: o robo anda para frente certo, mas
// gira ao contrario. Aqui os DOIS conjuntos inteiros sao trocados de nome:
// cada roda fisica continua com os mesmos pinos de motor, a mesma polaridade
// (IN1/IN2) e o mesmo encoder com o mesmo sinal. So muda qual delas o codigo
// chama de esquerda e qual chama de direita. A cinematica, a odometria, o PI e o
// protocolo nao mudam (w > 0 = anti-horario, visto de cima).
const int MOTOR_E_IN1 = 27;  // motor esquerdo  (no V3 original: 14)
const int MOTOR_E_IN2 = 26;  //                 (no V3 original: 32)
const int MOTOR_D_IN1 = 14;  // motor direito   (no V3 original: 27)
const int MOTOR_D_IN2 = 32;  //                 (no V3 original: 26)

const int PINO_SERVO1 = 18;  // sinal do servo q1
const int PINO_SERVO2 = 19;  // sinal do servo q2

const int ENC_E_A = 4;       // encoder esquerdo, fio amarelo (no V3 original: 21)
const int ENC_E_B = 13;      // encoder esquerdo, fio azul    (no V3 original: 22)
const int ENC_D_A = 21;      // encoder direito, fio amarelo  (no V3 original: 4)
const int ENC_D_B = 22;      // encoder direito, fio azul     (no V3 original: 13)

const int PINO_BATERIA = 34;

// ---------------------------------------------------------------------------
// Geometria e medidas
// ---------------------------------------------------------------------------
const float L_RODAS   = 0.12f;     // distancia entre rodas, m (confirmar)
const float RAIO_RODA = 0.02808f;  // medido: diametro 56,16 mm
const int   PWM_MAX   = 255;

// Contagens por volta DA RODA. Com a contagem nos dois fios, deve dar o
// DOBRO do que foi medido na versao 2b (~48 -> ~96). Medir de novo com
// esta versao: 5 voltas, (valor final - valor inicial) / 5. (confirmar)
const float CONTAGENS_VOLTA = 219.0f;

// Sinal de cada encoder (motores espelhados no chassi).
const int ENC_E_SINAL = -1;
const int ENC_D_SINAL = -1;

// ---------------------------------------------------------------------------
// Controle PI
// ---------------------------------------------------------------------------
// O PWM final de cada roda e a soma de tres partes:
//   - antecipacao: um chute inicial proporcional a velocidade pedida;
//   - P: corrige proporcional ao erro de agora;
//   - I: acumula o erro ao longo do tempo e elimina a diferenca que sobra.
const float V_MAX = 0.30f;   // velocidade com PWM maximo, m/s (usada no chute inicial)
const float KP    = 300.0f;  // ganho proporcional (PWM por m/s de erro) (ajustar)
const float KI    = 600.0f;  // ganho integral (ajustar)
const float INTEGRAL_MAX = 0.3f;   // limite do acumulador, evita "embalar" (anti-windup)
const float FILTRO_ALFA  = 0.5f;   // suaviza a velocidade medida (0 a 1; menor = mais suave)

const unsigned long CONTROLE_MS = 100;  // periodo do controle e da medicao de velocidade

// ---------------------------------------------------------------------------
// Outras constantes
// ---------------------------------------------------------------------------
const int Q1_MIN = 0, Q1_MAX = 180;  // (confirmar)
const int Q2_MIN = 0, Q2_MAX = 180;  // (confirmar)

const unsigned long WATCHDOG_MS   = 200;
const unsigned long TELEMETRIA_MS = 50;
const float BATERIA_FATOR = 0.0085f;

// ---------------------------------------------------------------------------
// Estado
// ---------------------------------------------------------------------------
float ref_v = 0.0f;
float ref_w = 0.0f;
int   ref_q1 = 90;
int   ref_q2 = 90;

unsigned long ultimo_comando_ms = 0;
unsigned long ultima_telemetria_ms = 0;
unsigned long ultimo_controle_ms = 0;
bool watchdog_ativo = false;
String buffer_serial = "";

Servo servo1;
Servo servo2;

// Encoders
volatile long cont_e = 0;
volatile long cont_d = 0;
volatile uint8_t estado_e = 0;  // ultimos dois estados (A,B) do encoder esquerdo
volatile uint8_t estado_d = 0;

long cont_e_ant = 0;
long cont_d_ant = 0;

// Velocidades medidas (m/s)
float vel_roda_e = 0.0f;
float vel_roda_d = 0.0f;
float v_med = 0.0f;
float w_med = 0.0f;

// Controle
float ref_roda_e = 0.0f;  // velocidade pedida para cada roda (m/s)
float ref_roda_d = 0.0f;
float integ_e = 0.0f;     // acumuladores do I
float integ_d = 0.0f;
int   pwm_e = 0;          // PWM aplicado (para ver na telemetria)
int   pwm_d = 0;

// ---------------------------------------------------------------------------
// Encoders em quadratura completa.
// Cada mudanca em qualquer um dos dois fios gera uma interrupcao. A tabela
// diz, a partir do estado anterior e do atual, se foi +1, -1 ou ruido (0).
// ---------------------------------------------------------------------------
const int8_t TABELA_QUAD[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};

void IRAM_ATTR isrEncoderE() {
  uint8_t agora = (digitalRead(ENC_E_A) << 1) | digitalRead(ENC_E_B);
  estado_e = ((estado_e << 2) | agora) & 0x0F;
  cont_e += TABELA_QUAD[estado_e];
}

void IRAM_ATTR isrEncoderD() {
  uint8_t agora = (digitalRead(ENC_D_A) << 1) | digitalRead(ENC_D_B);
  estado_d = ((estado_d << 2) | agora) & 0x0F;
  cont_d += TABELA_QUAD[estado_d];
}

// ---------------------------------------------------------------------------
// Mede a velocidade de cada roda no intervalo dt (segundos).
// ---------------------------------------------------------------------------
void calculaVelocidades(float dt) {
  long ce = cont_e;
  long cd = cont_d;

  long delta_e = (ce - cont_e_ant) * ENC_E_SINAL;
  long delta_d = (cd - cont_d_ant) * ENC_D_SINAL;
  cont_e_ant = ce;
  cont_d_ant = cd;

  float m_por_contagem = 2.0f * PI * RAIO_RODA / CONTAGENS_VOLTA;
  float nova_e = delta_e * m_por_contagem / dt;
  float nova_d = delta_d * m_por_contagem / dt;

  // filtro passa-baixa: mistura a medida nova com a anterior
  vel_roda_e = FILTRO_ALFA * nova_e + (1.0f - FILTRO_ALFA) * vel_roda_e;
  vel_roda_d = FILTRO_ALFA * nova_d + (1.0f - FILTRO_ALFA) * vel_roda_d;

  v_med = (vel_roda_e + vel_roda_d) / 2.0f;
  w_med = (vel_roda_d - vel_roda_e) / L_RODAS;
}

// ---------------------------------------------------------------------------
// Controle PI de uma roda. Devolve o PWM a aplicar.
// ---------------------------------------------------------------------------
int controlePI(float ref, float medida, float &integ, float dt) {
  // pedido de velocidade zero: desliga o motor e zera o acumulador
  if (fabs(ref) < 0.001f) {
    integ = 0.0f;
    return 0;
  }

  float erro = ref - medida;

  integ += erro * dt;
  integ = constrain(integ, -INTEGRAL_MAX, INTEGRAL_MAX);

  float antecipacao = (ref / V_MAX) * PWM_MAX;
  float u = antecipacao + KP * erro + KI * integ;

  return constrain((int)u, -PWM_MAX, PWM_MAX);
}

// ---------------------------------------------------------------------------
// Motores (DRV8833): frente -> PWM no IN1 e 0 no IN2; tras -> o contrario.
// ---------------------------------------------------------------------------
void acionaMotor(int pino_in1, int pino_in2, int pwm) {
  if (pwm > PWM_MAX)  pwm = PWM_MAX;
  if (pwm < -PWM_MAX) pwm = -PWM_MAX;

  if (pwm > 0) {
    analogWrite(pino_in1, pwm);
    analogWrite(pino_in2, 0);
  } else if (pwm < 0) {
    analogWrite(pino_in1, 0);
    analogWrite(pino_in2, -pwm);
  } else {
    analogWrite(pino_in1, 0);
    analogWrite(pino_in2, 0);
  }
}

void paraMotores() {
  acionaMotor(MOTOR_E_IN1, MOTOR_E_IN2, 0);
  acionaMotor(MOTOR_D_IN1, MOTOR_D_IN2, 0);
  integ_e = 0.0f;
  integ_d = 0.0f;
  pwm_e = 0;
  pwm_d = 0;
}

// ---------------------------------------------------------------------------
// Ciclo de controle: mede, calcula o PI das duas rodas e aplica.
// ---------------------------------------------------------------------------
void cicloControle() {
  unsigned long agora = millis();
  float dt = (agora - ultimo_controle_ms) / 1000.0f;
  ultimo_controle_ms = agora;
  if (dt <= 0) return;

  calculaVelocidades(dt);

  if (watchdog_ativo) return;  // motores ja parados pelo watchdog

  // converte (v, w) do rover na velocidade de cada roda
  ref_roda_e = ref_v - (ref_w * L_RODAS / 2.0f);
  ref_roda_d = ref_v + (ref_w * L_RODAS / 2.0f);

  pwm_e = controlePI(ref_roda_e, vel_roda_e, integ_e, dt);
  pwm_d = controlePI(ref_roda_d, vel_roda_d, integ_d, dt);

  acionaMotor(MOTOR_E_IN1, MOTOR_E_IN2, pwm_e);
  acionaMotor(MOTOR_D_IN1, MOTOR_D_IN2, pwm_d);
}

// ---------------------------------------------------------------------------
void aplicaServos() {
  servo1.write(constrain(ref_q1, Q1_MIN, Q1_MAX));
  servo2.write(constrain(ref_q2, Q2_MIN, Q2_MAX));
}

float leBateria() {
  return analogRead(PINO_BATERIA) * BATERIA_FATOR;
}

// ---------------------------------------------------------------------------
void processaComando(const String& linha) {
  StaticJsonDocument<256> doc;
  if (deserializeJson(doc, linha)) return;

  if (doc.containsKey("v") && doc.containsKey("w")) {
    ref_v = doc["v"];
    ref_w = doc["w"];
    ref_q1 = doc["q1"] | ref_q1;
    ref_q2 = doc["q2"] | ref_q2;
    ultimo_comando_ms = millis();
    watchdog_ativo = false;
  }
}

void leSerial() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '\n') {
      processaComando(buffer_serial);
      buffer_serial = "";
    } else {
      buffer_serial += c;
    }
  }
}

void verificaWatchdog() {
  if (millis() - ultimo_comando_ms > WATCHDOG_MS) {
    ref_v = 0.0f;
    ref_w = 0.0f;
    if (!watchdog_ativo) paraMotores();
    watchdog_ativo = true;
  }
}

void enviaTelemetria() {
  StaticJsonDocument<512> doc;
  doc["v_ref"] = ref_v;
  doc["v_med"] = v_med;
  doc["w_med"] = w_med;
  doc["ref_e"] = ref_roda_e;   // velocidade pedida para a roda esquerda
  doc["vel_e"] = vel_roda_e;   // velocidade medida da roda esquerda
  doc["ref_d"] = ref_roda_d;
  doc["vel_d"] = vel_roda_d;
  doc["pwm_e"] = pwm_e;        // PWM que o PI esta aplicando
  doc["pwm_d"] = pwm_d;
  doc["enc_e"] = cont_e * ENC_E_SINAL;
  doc["enc_d"] = cont_d * ENC_D_SINAL;
  doc["q1"] = ref_q1;
  doc["q2"] = ref_q2;
  doc["bateria"] = leBateria();
  JsonArray falhas = doc.createNestedArray("falhas");
  if (watchdog_ativo) falhas.add("watchdog");
  serializeJson(doc, Serial);
  Serial.print('\n');
}

// ---------------------------------------------------------------------------
void setup() {
  Serial.begin(115200);

  pinMode(MOTOR_E_IN1, OUTPUT);
  pinMode(MOTOR_E_IN2, OUTPUT);
  pinMode(MOTOR_D_IN1, OUTPUT);
  pinMode(MOTOR_D_IN2, OUTPUT);

  pinMode(ENC_E_A, INPUT_PULLUP);
  pinMode(ENC_E_B, INPUT_PULLUP);
  pinMode(ENC_D_A, INPUT_PULLUP);
  pinMode(ENC_D_B, INPUT_PULLUP);

  // estado inicial dos encoders, antes de ligar as interrupcoes
  estado_e = (digitalRead(ENC_E_A) << 1) | digitalRead(ENC_E_B);
  estado_d = (digitalRead(ENC_D_A) << 1) | digitalRead(ENC_D_B);

  // interrupcao nos DOIS fios de cada encoder
  attachInterrupt(digitalPinToInterrupt(ENC_E_A), isrEncoderE, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_E_B), isrEncoderE, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_D_A), isrEncoderD, CHANGE);
  attachInterrupt(digitalPinToInterrupt(ENC_D_B), isrEncoderD, CHANGE);

  servo1.attach(PINO_SERVO1, 500, 2500);
  servo2.attach(PINO_SERVO2, 500, 2500);

  paraMotores();
  aplicaServos();
  ultimo_comando_ms = millis();
  ultimo_controle_ms = millis();
}

void loop() {
  leSerial();
  verificaWatchdog();
  aplicaServos();

  if (millis() - ultimo_controle_ms >= CONTROLE_MS) {
    cicloControle();
  }

  if (millis() - ultima_telemetria_ms > TELEMETRIA_MS) {
    enviaTelemetria();
    ultima_telemetria_ms = millis();
  }
}