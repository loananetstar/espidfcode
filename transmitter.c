/* SPDX-License-Identifier: MIT
 *
 * Minimal CSI Transmitter for ESP32 (ESP-IDF)
 *
 * This firmware sends raw broadcast packets at a high rate
 * to provide a steady source for CSI capture on a second ESP32.
 */

#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "esp_netif.h"

static const char *TAG = "csi_tx";

// Broadcast packet payload
static const uint8_t raw_pkt_header[] = {
    0x08, 0x00, 0x00, 0x00,                         // Frame Control, Duration
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff,             // Destination (Broadcast)
    0x22, 0x22, 0x22, 0x22, 0x22, 0x22,             // Source (Arbitrary)
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff,             // BSSID
    0x00, 0x00                                      // Sequence Control
};

static void transmitter_task(void *pvParameters) {
    uint8_t channel = 1;
    uint8_t pkt[128];
    memset(pkt, 0, sizeof(pkt));
    memcpy(pkt, raw_pkt_header, sizeof(raw_pkt_header));

    while (1) {
        // Option A: Single Channel Capture (Highest Stability)
        // Comment out the channel hopping logic below if you want to stay on one channel.
        
        ESP_LOGI(TAG, "Sending on channel %d", channel);
        esp_wifi_set_channel(channel, WIFI_SECOND_CHAN_NONE);
        
        for (int i = 0; i < 100; i++) { // Send 100 packets per channel
            esp_wifi_80211_tx(WIFI_IF_STA, pkt, sizeof(pkt), true);
            vTaskDelay(pdMS_TO_TICKS(10)); // 100Hz packet rate
        }

        channel++;
        if (channel > 13) channel = 1;
    }
}

void app_main(void) {
    // NVS init
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    // Wi-Fi init
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_start());

    // Start Transmitter
    xTaskCreate(transmitter_task, "tx_task", 4096, NULL, 5, NULL);
}
