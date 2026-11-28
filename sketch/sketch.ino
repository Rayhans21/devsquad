#include <Arduino_RouterBridge.h>  // VERIFY ON BOARD
#include <Arduino_LED_Matrix.h>    // VERIFY ON BOARD

ArduinoLEDMatrix matrix;

// Expects 104 bytes (8 rows x 13 cols, grayscale 0-255) from Python Bridge.call("draw", bytes(frame))
void draw_frame(String raw_bytes) {  // VERIFY ON BOARD: confirm Bridge.provide byte/String payload signature
  uint8_t frame[8][13];
  memset(frame, 0, sizeof(frame));

  size_t len = raw_bytes.length();
  for (size_t i = 0; i < 104 && i < len; i++) {
    uint8_t r = i / 13;
    uint8_t c = i % 13;
    frame[r][c] = static_cast<uint8_t>(raw_bytes[i]);
  }

  matrix.renderBitmap(frame, 8, 13);  // VERIFY ON BOARD: confirm 8-bit grayscale bitmap method vs matrix.draw()
}

void setup() {
  matrix.begin();
  matrix.setGrayscaleBits(8);  // VERIFY ON BOARD

  Bridge.begin();              // VERIFY ON BOARD
  delay(3000);                 // Wait for Linux Router Bridge service
  Bridge.provide("draw", draw_frame);  // VERIFY ON BOARD
}

void loop() {
  // Keep loop non-blocking so Router Bridge callbacks stay responsive
  delay(20);
}
