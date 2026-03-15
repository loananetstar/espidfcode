/* SPDX-License-Identifier: MIT
 *
 * Optimized CSI -> USB serial binary dumper for ESP32 (ESP-IDF)
 *
 * Improvements:
 * - Dedicated data UART (default UART1) so UART0 console/logging is preserved
 * - Correct uart_driver_install(rx, tx) usage
 * - Backpressure: drop-oldest when queue full
 * - Minimal runtime checks and compile-time assertions
 * - Keep CSI callback heap-free and non-blocking
 */

#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include <stdint.h>
#include <assert.h>

#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"

#include "nvs_flash.h"
#include "esp_event.h"
#include "esp_log.h"
#include "esp_wifi.h"
#include "esp_netif.h"
#include "esp_system.h"

#include "driver/uart.h"

static const char *TAG = "csi_prod";

/* ---------------- Configuration ---------------- */

// Define this if you ONLY have one USB cable (UART0). 
// IMPORTANT: Text logs will be mixed with binary data, but the v2 parser handles it.
#define SINGLE_UART_MODE 1 

#ifdef SINGLE_UART_MODE
    #define DATA_UART_PORT_NUM UART_NUM_0
#else
    #define DATA_UART_PORT_NUM UART_NUM_1
#endif

// We use 921600 as the safest maximum standard speed
#define DATA_UART_BAUD       921600   
#define DATA_UART_TX_BUF     (32 * 1024)
#define DATA_UART_RX_BUF     256
#define DATA_UART_QUEUE_LEN  128

#define MAX_CSI_LEN          1024
#define PACKET_POOL_SIZE     32

/* Magic header */
#define MAGIC_WORD_0 'E'
#define MAGIC_WORD_1 'P'
#define MAGIC_WORD_2 'S'
#define MAGIC_WORD_3 'C'

/* ---------------- Data structures ---------------- */

typedef struct {
    uint8_t magic[4];           // "EPSC"
    uint16_t payload_len;       // little-endian
    uint8_t mac[6];
    uint8_t first_word_invalid;
    uint8_t channel;
    uint8_t reserved[2];        // Padding to align payload to 16 bytes
    uint8_t payload[MAX_CSI_LEN];
} __attribute__((packed)) csi_packet_t;

_Static_assert(offsetof(csi_packet_t, payload) == 16, "Header must be exactly 16 bytes");

/* ---------------- Globals ---------------- */

static csi_packet_t s_packet_pool[PACKET_POOL_SIZE];
static uint8_t s_pool_busy[PACKET_POOL_SIZE] = {0};
static SemaphoreHandle_t s_pool_mux = NULL;
static uint8_t s_current_channel = 1;

static QueueHandle_t s_write_queue = NULL;

/* ---------------- Pool management ---------------- */

static inline csi_packet_t *get_free_packet(void)
{
    if (!s_pool_mux) return NULL;
    csi_packet_t *pkt = NULL;
    /* Non-blocking try: if pool locked, drop the sample rather than block in ISR-like context */
    if (xSemaphoreTake(s_pool_mux, 0) == pdTRUE) {
        for (int i = 0; i < PACKET_POOL_SIZE; ++i) {
            if (s_pool_busy[i] == 0) {
                s_pool_busy[i] = 1;
                pkt = &s_packet_pool[i];
                break;
            }
        }
        xSemaphoreGive(s_pool_mux);
    }
    return pkt;
}

static inline void release_packet(csi_packet_t *pkt)
{
    if (!s_pool_mux || !pkt) return;
    int idx = (int)(pkt - s_packet_pool);
    if (idx < 0 || idx >= PACKET_POOL_SIZE) return;
    if (xSemaphoreTake(s_pool_mux, portMAX_DELAY) == pdTRUE) {
        s_pool_busy[idx] = 0;
        xSemaphoreGive(s_pool_mux);
    }
}

/* ---------------- UART writer task ---------------- */

static bool queue_send_with_drop_oldest(QueueHandle_t q, csi_packet_t *pkt)
{
    if (xQueueSend(q, &pkt, 0) == pdTRUE) return true;

    csi_packet_t *dropped = NULL;
    if (xQueueReceive(q, &dropped, 0) == pdTRUE) {
        if (dropped) release_packet(dropped);
    }

    if (xQueueSend(q, &pkt, 0) == pdTRUE) return true;

    release_packet(pkt);
    return false;
}

static void uart_writer_task(void *arg)
{
    (void)arg;
    for (;;) {
        csi_packet_t *pkt = NULL;
        if (xQueueReceive(s_write_queue, &pkt, portMAX_DELAY) == pdTRUE) {
            size_t total = 16 + pkt->payload_len; // 16 byte aligned header + payload
            int written = uart_write_bytes(DATA_UART_PORT_NUM, (const char *)pkt, total);
            (void)written;
            release_packet(pkt);
        }
    }
}

/* ---------------- CSI callback ---------------- */

static void wifi_csi_rx_cb(void *ctx, wifi_csi_info_t *info)
{
    (void)ctx;
    if (!info || !info->buf || info->len == 0 || info->len > MAX_CSI_LEN) return;

    csi_packet_t *pkt = get_free_packet();
    if (!pkt) return;

    pkt->magic[0] = MAGIC_WORD_0;
    pkt->magic[1] = MAGIC_WORD_1;
    pkt->magic[2] = MAGIC_WORD_2;
    pkt->magic[3] = MAGIC_WORD_3;
    pkt->payload_len = (uint16_t)info->len;
    memcpy(pkt->mac, info->mac, 6);
    pkt->first_word_invalid = info->first_word_invalid ? 1 : 0;
    pkt->channel = s_current_channel;
    pkt->reserved[0] = 0;
    pkt->reserved[1] = 0;
    memcpy(pkt->payload, info->buf, info->len);

    queue_send_with_drop_oldest(s_write_queue, pkt);

    static uint32_t s_count = 0;
    if ((++s_count % 100) == 0) {
        ESP_EARLY_LOGI(TAG, "CSI Received (Total: %u)", s_count);
    }
}

/* ---------------- Channel hopping / heartbeat ---------------- */

static void channel_hopping_task(void *arg)
{
    (void)arg;
    s_current_channel = 6;
    ESP_LOGI(TAG, "Locked to channel %d", s_current_channel);
    esp_wifi_set_channel(s_current_channel, WIFI_SECOND_CHAN_NONE);

    for (;;) {
        vTaskDelay(pdMS_TO_TICKS(5000));
        ESP_LOGI(TAG, "alive");
    }
}

/* ---------------- Wifi + CSI init ---------------- */

static void wifi_init_sta_for_csi(void)
{
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_start());

    ESP_ERROR_CHECK(esp_wifi_set_promiscuous(true));
}

static void wifi_csi_init_and_enable(void)
{
    wifi_csi_config_t csi_cfg = {
        .lltf_en = true,
        .htltf_en = true,
        .stbc_htltf2_en = true,
        .ltf_merge_en = true,
        .channel_filter_en = true,
        .manu_scale = false,
        .shift = false,
    };
    ESP_ERROR_CHECK(esp_wifi_set_csi_config(&csi_cfg));
    ESP_ERROR_CHECK(esp_wifi_set_csi_rx_cb(wifi_csi_rx_cb, NULL));
    ESP_ERROR_CHECK(esp_wifi_set_csi(true));
}

/* ---------------- Application entry ---------------- */

void app_main(void)
{
    esp_log_level_set("*", ESP_LOG_INFO);

    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    s_pool_mux = xSemaphoreCreateMutex();
    assert(s_pool_mux);

    s_write_queue = xQueueCreate(DATA_UART_QUEUE_LEN, sizeof(csi_packet_t *));
    assert(s_write_queue);

    ESP_LOGI(TAG, "CSI production starting. Data UART: %d @ %d", DATA_UART_PORT_NUM, DATA_UART_BAUD);

    uart_config_t uart_conf = {
        .baud_rate = DATA_UART_BAUD,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE,
        .source_clk = UART_SCLK_APB,
    };

    ESP_ERROR_CHECK(uart_driver_install(DATA_UART_PORT_NUM, DATA_UART_RX_BUF, DATA_UART_TX_BUF, 0, NULL, 0));
    ESP_ERROR_CHECK(uart_param_config(DATA_UART_PORT_NUM, &uart_conf));

#ifndef SINGLE_UART_MODE
    ESP_ERROR_CHECK(uart_set_pin(DATA_UART_PORT_NUM, 17, 16, UART_PIN_NO_CHANGE, UART_PIN_NO_CHANGE));
#endif

    xTaskCreatePinnedToCore(uart_writer_task, "uart_writer", 4096, NULL, 10, NULL, 1);

    wifi_init_sta_for_csi();
    wifi_csi_init_and_enable();

    xTaskCreatePinnedToCore(channel_hopping_task, "hopping", 2048, NULL, 5, NULL, 0);

    ESP_LOGI(TAG, "Ready");
}
