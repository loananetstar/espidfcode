/* minimal_uart_test.c
   * Flash this to verify you can receive bytes from a separate USB-TTL adapter
   */

#include "driver/uart.h"
#include "esp_log.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "string.h"

#define DATA_UART UART_NUM_0
#define DATA_BAUD 115200
#define DATA_TX_PIN 17 // change to the pin you will wire to USB-TTL RX
#define DATA_RX_PIN 16 // not used here, set for completeness

    void app_main(void) {
  esp_log_level_set("*", ESP_LOG_INFO);
  ESP_LOGI("uart_test", "Starting minimal UART test on UART%d @ %d", DATA_UART,
           DATA_BAUD);

  uart_config_t cfg = {
      .baud_rate = DATA_BAUD,
      .data_bits = UART_DATA_8_BITS,
      .parity = UART_PARITY_DISABLE,
      .stop_bits = UART_STOP_BITS_1,
      .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
      .source_clk = UART_SCLK_APB,
  };

  uart_driver_install(DATA_UART, 0, 1024, 0, NULL, 0);
  uart_param_config(DATA_UART, &cfg);
  uart_set_pin(DATA_UART, DATA_TX_PIN, DATA_RX_PIN, UART_PIN_NO_CHANGE,
               UART_PIN_NO_CHANGE);

  const char *msg = "MINIMAL UART TEST: HELLO FROM ESP32\r\n";
  while (1) {
    uart_write_bytes(DATA_UART, msg, strlen(msg));
    vTaskDelay(pdMS_TO_TICKS(1000));
  }
}
